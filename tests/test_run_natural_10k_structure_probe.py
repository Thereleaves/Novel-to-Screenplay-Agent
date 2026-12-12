"""One-call probe safety using invented fixtures only; no paid/model-quality evidence."""
import asyncio
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy

import pytest

from packages.agent.structure_normalization import RawStoryStructure
from packages.infra.llm import LLMCallLogger, LLMCallRecord
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts import run_natural_10k_structure_probe as probe
from scripts.run_capacity_200k import RecordedProvider

TEXT = '甲站在门前。\n\n甲说：“我回来了。”'
HISTORICAL_PROMPT_VERSION = probe.PROMPT_VERSION


@pytest.fixture(autouse=True)
def synthetic_source(monkeypatch):
    monkeypatch.setattr(probe, 'SOURCE_HASH', hashlib.sha256(TEXT.encode()).hexdigest())
    # Exercise generic safety guards with a synthetic current-version packet.
    # The archived production runner keeps its original pinned version/STOP.
    monkeypatch.setattr(probe, 'PROMPT_VERSION',
                        f'{probe.prompt.PROMPT_ID}@{probe.prompt.PROMPT_VERSION}')


def test_archived_probe_refuses_current_prompt_version(monkeypatch):
    monkeypatch.setattr(probe, 'PROMPT_VERSION', HISTORICAL_PROMPT_VERSION)
    assert HISTORICAL_PROMPT_VERSION == 'structure_extract@v0.1.8'
    with pytest.raises(ValueError, match='PROBE_PROMPT_VERSION_CHANGED'):
        probe.preparation(TEXT, {})


def authority(**updates):
    return {'version': 1, 'scope': 'NATURAL_10K_STRUCTURE_PROBE_20261129', 'granted': True,
        'source_file_sha256': probe.SOURCE_HASH, 'parent_ledger_sha256': probe.PARENT_LEDGER_HASH,
        'carry_micro_cny': probe.CARRY, 'max_new_requests': 1,
        'additional_micro_cny_limit': probe.ADDITIONAL_LIMIT,
        'original_round_ceiling_micro_cny': probe.ROUND_CEILING,
        'cumulative_ceiling_micro_cny': probe.TOTAL_CEILING,
        'stage': 'EXTRACT_STRUCTURE', 'unit_index': 0, 'first_failure_stop': True,
        'approval_text': 'SYNTHETIC TEST ONLY; not human authorization',
        'pricing_checked': 'SYNTHETIC TEST ONLY', **updates}


@pytest.mark.parametrize('change', [None, {'scope': 'NATURAL_10K_SUCCESSOR_20261129'},
    {'granted': False}, {'max_new_requests': 40}, {'max_new_requests': True},
    {'additional_micro_cny_limit': 200001}, {'carry_micro_cny': 5744232},
    {'parent_ledger_sha256': 'old'}, {'source_file_sha256': 'wrong'},
    {'stage': 'ATTRIBUTE_DIALOGUE'}, {'unit_index': 1}, {'first_failure_stop': False},
    {'approval_text': ''}, {'pricing_checked': ''}, {'cumulative_ceiling_micro_cny': 20000000}])
def test_wrong_authority_cannot_initialize(tmp_path, change):
    run, packet = probe.preparation(TEXT, {})
    directory = tmp_path / 'probe'
    with pytest.raises(ValueError, match='ONE_STRUCTURE_CALL_AUTHORIZATION_REQUIRED'):
        probe.initialize(directory, run, packet, None if change is None else authority(**change))
    assert not directory.exists()


@pytest.mark.parametrize('change', ['source_file_sha256', 'source_sha256', 'snapshot_fingerprint'])
def test_wrong_source_cannot_initialize(tmp_path, change):
    run, packet = probe.preparation(TEXT, {})
    packet[change] = 'wrong'
    with pytest.raises(ValueError, match='FRESH_STRUCTURE_FIRST_SOURCE_REQUIRED'):
        probe.initialize(tmp_path / 'probe', run, packet, authority())
    assert not (tmp_path / 'probe').exists()


def reserve(budget, text='fixture'):
    return budget.reserve(model='deepseek-flash', messages=[{'role': 'user', 'content': text}],
                          response_format={'type': 'json_object'})


@pytest.mark.parametrize('settled', [False, True])
def test_one_request_remains_consumed_after_reopen(tmp_path, settled):
    path = tmp_path / 'budget.sqlite'
    budget = probe.ProbeBudget(path, authority())
    budget.create(probe.CARRY)
    budget.require_calls(0)
    call_id = reserve(budget)
    if settled:
        budget.settle(call_id, 100, 20)
        budget.require_calls(1)
        assert budget.status()['accounted_cny'] == (probe.CARRY + 360) / 1000000
    else:
        budget.settle(call_id, 0, 0)
        with pytest.raises(ValueError, match='SETTLEMENT_MISMATCH'):
            budget.require_calls(1)
    reopened = probe.ProbeBudget(path, authority())
    with pytest.raises(ValueError, match='ONE_REQUEST_ALREADY_RESERVED'):
        reserve(reopened)
    before = path.read_bytes()
    with pytest.raises(FileExistsError):
        reopened.create(probe.CARRY)
    assert path.read_bytes() == before
    assert reopened.status()['new_attempts'] == 1


def test_currency_envelope_and_binding(tmp_path):
    budget = probe.ProbeBudget(tmp_path / 'budget.sqlite', authority())
    with pytest.raises(ValueError, match='WRONG_CARRY'):
        budget.create(5744232)
    assert not budget.path.exists()
    budget.create(probe.CARRY)
    with pytest.raises(ValueError, match='BUDGET_EXHAUSTED'):
        reserve(budget, '字' * 12000)
    with pytest.raises(ValueError, match='INPUT_ENVELOPE'):
        reserve(budget, '字' * 40000)
    assert budget.status()['new_attempts'] == 0
    reopened = probe.ProbeBudget(budget.path, authority(approval_text='changed'))
    with pytest.raises(ValueError, match='BINDING_CHANGED'):
        reopened.require_calls(0)
    with budget.connect() as db:
        db.execute('UPDATE budget SET carry=0')
    with pytest.raises(ValueError, match='BINDING_CHANGED'):
        reserve(budget)


def test_competing_requests_only_reserve_once(tmp_path):
    path = tmp_path / 'budget.sqlite'
    probe.ProbeBudget(path, authority()).create(probe.CARRY)

    def compete(_):
        try:
            reserve(probe.ProbeBudget(path, authority()))
            return 'reserved'
        except ValueError as exc:
            return str(exc)

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(compete, range(2))) == ['ONE_REQUEST_ALREADY_RESERVED', 'reserved']


class FakeStructure:
    def __init__(self, budget=None, mode='valid'):
        self.budget, self.mode, self.calls, self.closed = budget, mode, [], False
        self.logger = LLMCallLogger()

    async def close(self):
        self.closed = True

    async def generate_json(self, **kwargs):
        self.calls.append(kwargs)
        assert kwargs['stage'] == 'EXTRACT_STRUCTURE'
        assert kwargs['response_model'] is RawStoryStructure
        if self.budget:
            call_id = self.budget.reserve(model='deepseek-flash', messages=kwargs['messages'],
                                          response_format={'type': 'json_object'})
            if self.mode != 'unknown_usage':
                self.budget.settle(call_id, 100, 20)
        if self.mode == 'interrupted':
            raise asyncio.CancelledError
        if self.mode == 'provider_failed':
            raise ValueError('SYNTHETIC_FAILURE')
        if self.mode == 'valid':
            # Match DeepSeek's logger-only contract: it does not fill kwargs['trace'].
            self.logger.log(LLMCallRecord(stage=kwargs['stage'], model='SYNTHETIC_FIXTURE',
                model_tier='fast', prompt_version=kwargs['prompt_version'],
                prompt_tokens=100, completion_tokens=20, total_tokens=120, latency_ms=7))
        spans = json.loads(kwargs['messages'][-1]['content'])['source_spans']
        first, last = spans[0]['id'], spans[-1]['id']
        raw = {'characters': [{'mention': '甲', 'aliases': [], 'confidence': 0.95,
                               'evidence_span_ids': [first]}], 'scenes': [
            {'start_span_id': first, 'end_span_id': last, 'location': '门前', 'time_of_day': 'DAY',
             'summary': '甲在门前说话', 'cast_mentions': ['甲'], 'confidence': 0.95,
             'evidence_span_ids': [first, last]}], 'unresolved': []}
        if self.mode == 'invalid_interval':
            raw['scenes'][0]['end_span_id'] = first
        return RawStoryStructure.model_validate(raw)


@pytest.mark.asyncio
async def test_wrapper_rejects_other_stage_prompt_and_second_call():
    _, packet = probe.preparation(TEXT, {})
    fake = FakeStructure()
    provider = probe.StructureOnly(fake, packet['request'])
    kwargs = {**packet['request'], 'response_model': RawStoryStructure}
    for mutation in ({'stage': 'ATTRIBUTE_DIALOGUE'}, {'messages': []},
                     {'prompt_version': 'older'}, {'response_model': dict}):
        with pytest.raises(ValueError, match='ONLY_FROZEN_STRUCTURE_REQUEST_ALLOWED'):
            await provider.generate_json(**(kwargs | mutation))
    assert not fake.calls
    await provider.generate_json(**kwargs)
    with pytest.raises(ValueError, match='ONLY_FROZEN_STRUCTURE_REQUEST_ALLOWED'):
        await provider.generate_json(**kwargs)
    await provider.close()
    assert len(fake.calls) == 1 and fake.closed


@pytest.mark.asyncio
@pytest.mark.parametrize('mode', ['valid', 'invalid_interval', 'provider_failed', 'unknown_usage', 'interrupted'])
async def test_probe_is_structure_only_and_single_use_for_every_outcome(tmp_path, mode):
    run, packet = probe.preparation(TEXT, {})
    directory = tmp_path / 'probe'
    assert probe.initialize(directory, run, packet, authority())['status'] == 'INITIALIZED_NO_CALLS'
    providers = []

    def factory(budget, output, request):
        fake = FakeStructure(budget, mode)
        providers.append(fake)
        return RecordedProvider(fake, output, request)

    if mode == 'interrupted':
        with pytest.raises(asyncio.CancelledError):
            await probe.analyze(directory, packet, factory=factory)
    elif mode == 'unknown_usage':
        with pytest.raises(ValueError, match='SETTLEMENT_MISMATCH'):
            await probe.analyze(directory, packet, factory=factory)
    else:
        receipt = await probe.analyze(directory, packet, factory=factory)
        assert receipt['status'] == ('STRUCTURE_ONLY_REQUIRES_CONTENT_REVIEW' if mode == 'valid'
                                     else 'FAILED_STOPPED')
        assert not receipt['candidate_accepted'] and not receipt['publication_allowed']
    assert len(providers) == 1 and len(providers[0].calls) == 1 and providers[0].closed
    assert (directory / 'STOP.json').exists() is (mode != 'valid')
    store = ChapterCheckpointStore(directory / 'chapters.sqlite', read_only=True)
    restored, revision = store.load(project_id=probe.PROJECT, run_id=probe.RUN,
                                    expected_source_sha256=packet['source_sha256'])
    snapshot = restored.snapshot()
    assert snapshot['require_structure_review'] is True and revision == 2
    assert snapshot['analysis_units']['accepted_units'] == 0 and restored.generation_result() is None
    if mode in ('valid', 'unknown_usage'):
        candidate = snapshot['candidate']
        assert candidate['structure_review_snapshot'] and not candidate['dialogue_results']
        assert not candidate['pending_review_ids']  # Even high confidence pauses before attribution.
        if mode == 'valid':
            trace, = candidate['call_traces']
            assert (trace['model'], trace['input_tokens'], trace['output_tokens'], trace['latency_ms']) == (
                'SYNTHETIC_FIXTURE', 100, 20, 7)
    budget = probe.ProbeBudget(directory / 'budget.sqlite', authority())
    assert budget.status()['new_attempts'] == 1
    before = {p.name: p.read_bytes() for p in directory.iterdir() if p.is_file()}
    with pytest.raises(ValueError, match='STRUCTURE_PROBE_SINGLE_USE'):
        await probe.analyze(directory, packet, factory=factory)
    assert {p.name: p.read_bytes() for p in directory.iterdir() if p.is_file()} == before
    assert len(providers) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize('change', ['plan', 'implementation', 'stop', 'started', 'finished', 'budget', 'source'])
async def test_preflight_blockers_never_construct_provider(tmp_path, change):
    run, packet = probe.preparation(TEXT, {})
    directory = tmp_path / 'probe'
    probe.initialize(directory, run, packet, authority())
    if change in ('stop', 'started', 'finished'):
        name = {'stop': 'STOP.json', 'started': 'started.json', 'finished': 'FINISHED.json'}[change]
        probe.write(directory / name, {'synthetic': True})
    elif change == 'plan':
        frozen = probe.read(directory / 'plan.json')
        frozen['publication_allowed'] = True
        (directory / 'plan.json').write_text(json.dumps(frozen))
    elif change == 'budget':
        reserve(probe.ProbeBudget(directory / 'budget.sqlite', authority()))
    else:
        packet = deepcopy(packet)
        if change == 'implementation':
            packet['implementation']['scripts/run_natural_10k_structure_probe.py'] = 'changed'
        else:
            packet['source_sha256'] = 'wrong'

    def forbidden(*args):
        pytest.fail('PROVIDER_MUST_NOT_BE_CONSTRUCTED')

    with pytest.raises(ValueError):
        await probe.analyze(directory, packet, factory=forbidden)


def test_parent_evidence_is_checked_before_initialization(tmp_path, monkeypatch):
    run, packet = probe.preparation(TEXT, {})
    monkeypatch.setattr(probe, 'ROOT', tmp_path)
    parent = tmp_path / 'old-STOP.json'
    parent.write_text('{"retry_allowed": false}')
    packet['guarded_sha256'] = {'old-STOP.json': probe.sha(parent)}
    parent.write_text('{"retry_allowed": true}')
    with pytest.raises(ValueError, match='PARENT_EVIDENCE_CHANGED'):
        probe.initialize(tmp_path / 'probe', run, packet, authority())
    assert not (tmp_path / 'probe').exists()
