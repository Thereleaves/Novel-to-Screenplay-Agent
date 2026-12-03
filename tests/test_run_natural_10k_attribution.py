"""Hermetic authorization, one-request fencing and first-failure tests."""
import asyncio
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy

import pytest

from packages.agent.chapter_analysis import ChapterAnalysisSession
from packages.agent.dialogue_normalization import RawDialogueSet
from packages.agent.state import AgentState
from packages.agent.structure_normalization import RawStoryStructure
from packages.infra.llm import LLMCallLogger, LLMCallRecord
from packages.infra.parsing import parse_text
from scripts import run_natural_10k_attribution as trial
from scripts.run_capacity_200k import RecordedProvider

TEXT = '\n\n'.join(f'林青在第{i}间屋子说：“先等消息。”' for i in range(1, 8))


@pytest.fixture
async def prepared(monkeypatch):
    doc = parse_text(TEXT, filename='synthetic-attribution.txt')

    class Structure:
        async def generate_json(self, **kwargs):
            assert kwargs['stage'] == 'EXTRACT_STRUCTURE'
            return RawStoryStructure.model_validate({'characters': [{'mention': '林青', 'aliases': [],
                'confidence': 0.95, 'evidence_span_ids': [doc.spans[0].id]}], 'scenes': [
                {'start_span_id': s.id, 'end_span_id': s.id, 'location': '屋内', 'time_of_day': 'DAY',
                 'summary': '林青说话', 'cast_mentions': ['林青'], 'confidence': 0.95,
                 'evidence_span_ids': [s.id]} for s in doc.spans], 'unresolved': []})

    run = ChapterAnalysisSession(doc.spans, state=AgentState(project_id='p', run_id='run:p', source_artifact_id='source:p:1'),
                                 require_structure_review=True)
    await run.analyze_next(Structure())
    monkeypatch.setattr(trial, 'SOURCE_HASH', hashlib.sha256(TEXT.encode()).hexdigest())
    monkeypatch.setattr(trial, 'SNAPSHOT', run.snapshot()['fingerprint'])
    return run, trial.packet_for(run, {})


def authority(**updates):
    return {'version': 1, 'scope': 'NATURAL_10K_ATTRIBUTION_20261129', 'granted': True,
        'source_file_sha256': trial.SOURCE_HASH, 'prepared_snapshot_fingerprint': trial.SNAPSHOT,
        'parent_ledger_sha256': trial.LEDGER_HASH, 'carry_micro_cny': trial.CARRY,
        'max_new_requests': 7, 'additional_micro_cny_limit': 200000,
        'original_round_ceiling_micro_cny': 7348624, 'cumulative_ceiling_micro_cny': 10000000,
        'stage': 'ATTRIBUTE_DIALOGUE', 'unit_index': 0, 'first_failure_stop': True,
        'approval_text': 'SYNTHETIC TEST ONLY, not human authorization',
        'pricing_checked': 'SYNTHETIC TEST ONLY', **updates}


@pytest.mark.parametrize('change', [None, {'granted': False}, {'max_new_requests': 8}, {'max_new_requests': True},
    {'additional_micro_cny_limit': 200001}, {'source_file_sha256': 'wrong'}, {'prepared_snapshot_fingerprint': 'wrong'},
    {'parent_ledger_sha256': 'old'}, {'carry_micro_cny': 5744232}, {'stage': 'ADAPT_SCENE'}, {'unit_index': 1},
    {'first_failure_stop': False}, {'approval_text': ''}, {'pricing_checked': ''}, {'extra': True}])
def test_authorization_cannot_expand_scope_or_initialize(prepared, tmp_path, change):
    run, packet = prepared
    output = tmp_path / 'trial'
    with pytest.raises(ValueError, match='AUTHORIZATION_REQUIRED'):
        trial.initialize(output, run, packet, None if change is None else authority(**change))
    assert not output.exists()


@pytest.mark.parametrize('field', ['messages', 'story', 'source', 'snapshot'])
def test_import_rejects_changed_candidate_before_writes(prepared, tmp_path, field):
    run, packet = prepared
    packet = deepcopy(packet)
    if field == 'messages':
        packet['requests'][0]['messages'][1]['content'] += 'oracle'
    elif field == 'story':
        packet['story']['characters'][0]['traits'] = ['invented']
    elif field == 'source':
        packet['source_spans'][0]['normalized_text'] += '改动'
    else:
        packet['snapshot_fingerprint'] = 'wrong'
    with pytest.raises(ValueError, match='PREPARED_CANDIDATE'):
        trial.initialize(tmp_path / 'changed', run, packet, authority())
    assert not (tmp_path / 'changed').exists()


def reserve(budget):
    return budget.reserve(model='deepseek-flash',
        messages=trial.http_messages(budget.frozen['preparation']['requests'][budget.index - 1]),
        response_format={'type': 'json_object'})


def test_budget_is_append_only_seven_calls_total(prepared, tmp_path):
    _, packet = prepared
    frozen = trial.plan(packet, authority())
    path = tmp_path / 'budget.sqlite'
    trial.AttributionBudget(path, frozen).create(trial.CARRY)
    for index in range(1, 8):
        budget = trial.AttributionBudget(path, frozen, index)
        call_id = reserve(budget)
        with pytest.raises(ValueError, match='UNSETTLED'):
            reserve(budget)
        budget.settle(call_id, 100, 20)
        budget.require_calls(index)
        with pytest.raises(ValueError, match='REQUEST_SEQUENCE'):
            reserve(budget)
    assert budget.status()['new_attempts'] == 7
    assert budget.status()['accounted_cny'] == (trial.CARRY + 7 * 360) / 1000000
    with pytest.raises(ValueError, match='EXPLICIT_SCENE_INDEX'):
        trial.AttributionBudget(path, frozen, 8).reserve(model='deepseek-flash', messages=[], response_format={})
    before = path.read_bytes()
    with pytest.raises(FileExistsError):
        budget.create(trial.CARRY)
    assert path.read_bytes() == before


@pytest.mark.parametrize('usage', [(0, 0), (None, None), (True, 1), (100, 4097)])
def test_unknown_or_excess_usage_never_refunds(prepared, tmp_path, usage):
    _, packet = prepared
    budget = trial.AttributionBudget(tmp_path / 'budget.sqlite', trial.plan(packet, authority()), 1)
    budget.create(trial.CARRY)
    call_id = reserve(budget)
    before = budget.status()
    if usage[1] == 4097:
        with pytest.raises(ValueError, match='USAGE_EXCEEDS'):
            budget.settle(call_id, *usage)
    else:
        budget.settle(call_id, *usage)
    assert budget.status() == before
    with pytest.raises(ValueError, match='SETTLEMENT_MISMATCH'):
        budget.require_calls(1)


def test_budget_rejects_unfrozen_request_and_excess_currency(prepared, tmp_path):
    _, packet = prepared
    frozen = trial.plan(packet, authority())
    budget = trial.AttributionBudget(tmp_path / 'budget.sqlite', frozen, 1)
    budget.create(trial.CARRY)
    with pytest.raises(ValueError, match='ONLY_FROZEN_HTTP'):
        budget.reserve(model='deepseek-flash', messages=[], response_format={'type': 'json_object'})
    assert budget.status()['new_attempts'] == 0
    budget.settle(reserve(budget), 100, 20)
    with budget.connect() as db:
        db.execute('UPDATE calls SET charged=?', (trial.LIMIT - 1,))
    with pytest.raises(ValueError, match='CURRENCY_BUDGET_EXHAUSTED'):
        reserve(trial.AttributionBudget(budget.path, frozen, 2))
    changed = deepcopy(frozen)
    changed['authority']['approval_text'] += 'different'
    with pytest.raises(ValueError, match='BINDING_CHANGED'):
        trial.AttributionBudget(budget.path, changed).require_calls(1)


def test_competing_requests_reserve_once(prepared, tmp_path):
    _, packet = prepared
    frozen = trial.plan(packet, authority())
    path = tmp_path / 'budget.sqlite'
    trial.AttributionBudget(path, frozen).create(trial.CARRY)

    def compete(_):
        try:
            reserve(trial.AttributionBudget(path, frozen, 1))
            return 'reserved'
        except ValueError as exc:
            return str(exc)

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(compete, range(2))) == ['UNSETTLED_REQUEST_STOP', 'reserved']


class FakeAttribution:
    def __init__(self, budget, mode='valid'):
        self.budget, self.mode, self.calls, self.closed = budget, mode, [], False
        self.logger = LLMCallLogger()

    async def close(self):
        self.closed = True

    async def generate_json(self, **kwargs):
        self.calls.append(kwargs)
        assert kwargs['stage'] == 'ATTRIBUTE_DIALOGUE' and kwargs['response_model'] is RawDialogueSet
        request = self.budget.frozen['preparation']['requests'][self.budget.index - 1]
        assert kwargs['messages'] == request['messages']
        call_id = reserve(self.budget)
        if self.mode != 'unknown':
            self.budget.settle(call_id, 100, 20)
        if self.mode == 'cancel':
            raise asyncio.CancelledError
        if self.mode == 'error':
            raise ValueError('SECRET_TEST_VALUE_MUST_NOT_BE_WRITTEN')
        self.logger.log(LLMCallRecord(stage='ATTRIBUTE_DIALOGUE', model='SYNTHETIC', model_tier='fast',
            prompt_version=request['prompt_version'], prompt_tokens=100, completion_tokens=20, latency_ms=5))
        payload = json.loads(kwargs['messages'][1]['content'])
        return RawDialogueSet.model_validate({'lines': [{'text': '先等消息。',
            'span_ids': ['src:foreign:0:0'] if self.mode == 'foreign' else [payload['source_spans'][0]['id']],
            'speaker_id': payload['cast'][0]['character_id'], 'speaker_type': 'CHARACTER', 'evidence_level': 'E1',
            'confidence': 0.5 if self.mode == 'pending' else 0.95, 'reasoning': 'Synthetic explicit speaker fixture'}]})


def factory_for(providers, mode='valid'):
    def factory(budget, directory, request):
        fake = FakeAttribution(budget, mode)
        providers.append(fake)
        return RecordedProvider(fake, directory, request)
    return factory


@pytest.mark.asyncio
async def test_success_requires_review_before_next_and_never_changes_session(prepared, tmp_path):
    run, packet = prepared
    directory = tmp_path / 'trial'
    trial.initialize(directory, run, packet, authority())
    checkpoint_bytes = (directory / 'chapters.sqlite').read_bytes()
    providers = []
    result = await trial.run_scene(directory, packet, 1, factory=factory_for(providers))
    assert result['status'] == 'NORMALIZED_REQUIRES_CONTENT_REVIEW'
    with pytest.raises(ValueError, match='PREVIOUS_CONTENT_REVIEW_REQUIRED'):
        await trial.run_scene(directory, packet, 2, factory=factory_for(providers))
    trial.review_scene(directory, packet, 1, 'PASS', 'SYNTHETIC: exact quote, evidence and explicit speaker checked.')
    await trial.run_scene(directory, packet, 2, factory=factory_for(providers))
    assert len(providers) == 2 and all(p.closed and len(p.calls) == 1 for p in providers)
    assert (directory / 'chapters.sqlite').read_bytes() == checkpoint_bytes
    result = trial.verify_saved(directory, packet)
    assert result['budget']['new_attempts'] == 2 and not result['stopped']
    assert result['accepted_units'] == 0 and not result['generated'] and not result['published']
    assert trial.read(directory / 'result-scene-1.json')['traces'][0]['model'] == 'SYNTHETIC'
    with pytest.raises(ValueError, match='NO_REPEAT'):
        await trial.run_scene(directory, packet, 1, factory=factory_for(providers))
    with pytest.raises(FileExistsError):
        trial.initialize(directory, run, packet, authority())


@pytest.mark.asyncio
@pytest.mark.parametrize('mode', ['pending', 'foreign', 'unknown', 'cancel', 'error'])
async def test_first_failure_stops_all_further_calls(prepared, tmp_path, mode):
    run, packet = prepared
    directory = tmp_path / 'trial'
    trial.initialize(directory, run, packet, authority())
    providers = []
    if mode == 'pending':
        result = await trial.run_scene(directory, packet, 1, factory=factory_for(providers, mode))
        assert result['status'] == 'PENDING_REVIEW_STOP'
    else:
        with pytest.raises(asyncio.CancelledError if mode == 'cancel' else ValueError):
            await trial.run_scene(directory, packet, 1, factory=factory_for(providers, mode))
    assert len(providers) == 1 and len(providers[0].calls) == 1 and providers[0].closed
    assert trial.verify_saved(directory, packet)['stopped']
    with pytest.raises(ValueError, match='TRIAL_STOPPED'):
        await trial.run_scene(directory, packet, 2, factory=factory_for(providers))
    assert len(providers) == 1
    assert all('SECRET_TEST_VALUE' not in p.read_text() for p in directory.glob('*.json'))
    if mode in ('foreign', 'unknown'):
        assert trial.read(directory / 'result-scene-1.json')['traces'][0]['model'] == 'SYNTHETIC'


@pytest.mark.asyncio
async def test_failed_content_review_blocks_reuse_and_later_scene(prepared, tmp_path):
    run, packet = prepared
    directory = tmp_path / 'trial'
    trial.initialize(directory, run, packet, authority())
    providers = []
    await trial.run_scene(directory, packet, 1, factory=factory_for(providers))
    trial.review_scene(directory, packet, 1, 'FAIL', 'SYNTHETIC failed content review')
    with pytest.raises(ValueError, match='TRIAL_STOPPED'):
        await trial.run_scene(directory, packet, 2, factory=factory_for(providers))
    with pytest.raises(ValueError, match='CANNOT_APPROVE_STOPPED'):
        trial.review_scene(directory, packet, 1, 'PASS', 'Cannot undo STOP')


@pytest.mark.asyncio
@pytest.mark.parametrize('change', ['plan', 'messages', 'stop', 'started', 'budget', 'index'])
async def test_preflight_blockers_never_construct_provider(prepared, tmp_path, change):
    run, packet = prepared
    directory = tmp_path / 'trial'
    trial.initialize(directory, run, packet, authority())
    if change == 'plan':
        frozen = trial.read(directory / 'plan.json')
        frozen['generation_allowed'] = True
        (directory / 'plan.json').write_text(json.dumps(frozen))
    elif change == 'messages':
        packet = deepcopy(packet)
        packet['requests'][0]['messages'][1]['content'] += 'changed'
    elif change in ('stop', 'started'):
        trial.write(directory / ('STOP.json' if change == 'stop' else 'started-scene-1.json'), {})
    elif change == 'budget':
        reserve(trial.AttributionBudget(directory / 'budget.sqlite', trial.read(directory / 'plan.json'), 1))
    providers = []
    with pytest.raises(ValueError):
        await trial.run_scene(directory, packet, 8 if change == 'index' else 1, factory=factory_for(providers))
    assert providers == []


@pytest.mark.asyncio
@pytest.mark.parametrize('change', ['normalized', 'raw', 'review'])
async def test_readback_rejects_result_and_review_tampering(prepared, tmp_path, change):
    run, packet = prepared
    directory = tmp_path / 'trial'
    trial.initialize(directory, run, packet, authority())
    await trial.run_scene(directory, packet, 1, factory=factory_for([]))
    trial.review_scene(directory, packet, 1, 'PASS', 'SYNTHETIC content check')
    if change == 'normalized':
        path = directory / 'result-scene-1.json'
        value = trial.read(path)
        value['normalized']['dialogue_lines'][0]['speaker_id'] = 'char:p:9999'
    elif change == 'raw':
        path = directory / 'structured-scene-1-001.json'
        value = trial.read(path)
        value['response']['lines'][0]['text'] += 'invented'
    else:
        path = directory / 'review-scene-1.json'
        value = trial.read(path)
        value['result_sha256'] = 'wrong'
    path.write_text(json.dumps(value))
    with pytest.raises(ValueError, match='CHANGED'):
        trial.verify_saved(directory, packet)


def test_interrupted_start_is_explicitly_locked_not_complete(prepared, tmp_path):
    run, packet = prepared
    directory = tmp_path / 'trial'
    trial.initialize(directory, run, packet, authority())
    request = packet['requests'][0]
    trial.write(directory / 'started-scene-1.json', {'scene_id': request['scene_id'],
        'request_fingerprint': request['fingerprint'], 'plan_sha256': trial.sha(directory / 'plan.json')})
    assert trial.verify_saved(directory, packet)['status'] == 'INCOMPLETE_LOCKED_NO_CALLS'
    with pytest.raises(ValueError, match='NO_REPEAT'):
        trial.ensure_next(directory, packet, 1)


@pytest.mark.asyncio
async def test_close_failure_also_stops_trial(prepared, tmp_path):
    run, packet = prepared
    directory = tmp_path / 'trial'
    trial.initialize(directory, run, packet, authority())

    class BadClose(FakeAttribution):
        async def close(self):
            raise ValueError('SYNTHETIC_CLOSE_FAILURE')

    with pytest.raises(ValueError, match='SYNTHETIC_CLOSE'):
        await trial.run_scene(directory, packet, 1,
            factory=lambda b, d, r: RecordedProvider(BadClose(b), d, r))
    assert trial.verify_saved(directory, packet)['stopped']
    with pytest.raises(ValueError, match='TRIAL_STOPPED'):
        trial.ensure_next(directory, packet, 2)
