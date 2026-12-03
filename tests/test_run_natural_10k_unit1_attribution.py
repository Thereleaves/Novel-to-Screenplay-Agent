"""No online providers: new second-unit scope, frozen context and sequential fences."""
import asyncio
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy

import pytest

from packages.agent.chapter_analysis import ChapterAnalysisSession, fingerprint
from packages.agent.state import AgentState
from packages.agent.structure_normalization import RawStoryStructure
from packages.infra.parsing import parse_text
from scripts import run_natural_10k_unit1_attribution as trial
from tests.test_run_natural_10k_attribution import factory_for


@pytest.fixture(autouse=True)
def no_online(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError('NO_ONLINE_PROVIDERS_IN_UNIT1_ATTRIBUTION_TESTS')
    monkeypatch.setattr('packages.infra.llm.DeepSeekProvider.__init__', forbidden)


@pytest.fixture
async def prepared(monkeypatch):
    doc = parse_text('\n\n'.join(f'林青在第{i}间屋子说：“先等消息。”' for i in range(1, 6)), filename='synthetic.txt')

    class Structure:
        async def generate_json(self, **kwargs):
            assert kwargs['stage'] == 'EXTRACT_STRUCTURE'
            return RawStoryStructure.model_validate({'characters': [{'mention': '林青', 'confidence': 0.95,
                'evidence_span_ids': [doc.spans[0].id]}], 'scenes': [
                {'start_span_id': s.id, 'end_span_id': s.id, 'location': None, 'time_of_day': 'UNKNOWN',
                 'summary': '林青说话', 'cast_mentions': ['林青'], 'confidence': 0.95,
                 'evidence_span_ids': [s.id]} for s in doc.spans], 'unresolved': []})

    run = ChapterAnalysisSession(doc.spans, state=AgentState(project_id='p', run_id='run:p', source_artifact_id='src:p:1'),
                                 require_structure_review=True, require_source_checks=True)
    await run.analyze_next(Structure())
    current = run.snapshot()['structure_source_checks']['current']
    assert current['report']['risks'] == []
    run.review_source_checks(expected_fingerprint=run.snapshot()['fingerprint'],
                             review={'context_sha256': current['context_sha256'], 'decisions': []})
    monkeypatch.setattr(trial, 'CHECKPOINT', fingerprint(run.checkpoint()))
    return run, await trial.project(run, {})


def authority(**updates):
    return {'version': 1, 'scope': 'NATURAL_10K_UNIT1_ATTRIBUTION_20261130', 'granted': True,
        'prepared_checkpoint_sha256': trial.CHECKPOINT, 'parent_ledger_sha256': trial.LEDGER_HASH,
        'carry_micro_cny': trial.CARRY, 'max_new_requests': 5, 'additional_micro_cny_limit': 300000,
        'original_round_ceiling_micro_cny': 7348624, 'cumulative_ceiling_micro_cny': 10000000,
        'stage': 'ATTRIBUTE_DIALOGUE', 'unit_index': 1, 'first_failure_stop': True,
        'acceptance_allowed': False, 'generation_allowed': False, 'publication_allowed': False,
        'approval_text': 'SYNTHETIC TEST ONLY; not human approval', 'pricing_checked': 'SYNTHETIC', **updates}


def reserve(budget):
    return budget.reserve(model='deepseek-flash',
        messages=trial.prior.http_messages(budget.frozen['preparation']['requests'][budget.index - 1]),
        response_format={'type': 'json_object'})


@pytest.mark.parametrize('change', [None, {'granted': False}, {'max_new_requests': 6}, {'max_new_requests': True},
    {'additional_micro_cny_limit': 300001}, {'prepared_checkpoint_sha256': 'wrong'}, {'parent_ledger_sha256': 'wrong'},
    {'carry_micro_cny': 0}, {'unit_index': 0}, {'stage': 'ADAPT_SCENE'}, {'first_failure_stop': False},
    {'acceptance_allowed': True}, {'generation_allowed': True}, {'publication_allowed': True},
    {'approval_text': ''}, {'pricing_checked': ''}, {'extra': True}])
async def test_bad_authority_never_initializes(prepared, tmp_path, change):
    run, packet = prepared
    with pytest.raises(ValueError, match='AUTHORIZATION_REQUIRED'):
        await trial.initialize(tmp_path / 'absent', run, packet, None if change is None else authority(**change))
    assert not (tmp_path / 'absent').exists()


@pytest.mark.parametrize('field', ['messages', 'story', 'source', 'code'])
async def test_initialization_reconstructs_requests_before_writes(prepared, tmp_path, field):
    run, packet = prepared
    packet = deepcopy(packet)
    if field == 'messages':
        packet['requests'][0]['messages'][1]['content'] += 'oracle'
    elif field == 'story':
        packet['story']['characters'][0]['traits'] = ['invented']
    elif field == 'source':
        packet['source_spans'][0]['normalized_text'] += 'invented'
    else:
        packet['implementation']['packages/agent/chapter_analysis.py'] = 'changed'
    with pytest.raises(ValueError, match='BINDING_CHANGED'):
        await trial.initialize(tmp_path / 'absent', run, packet, authority())
    assert not (tmp_path / 'absent').exists()


def test_five_request_and_currency_bound_pending_and_wrong_transport(prepared, tmp_path):
    _, packet = prepared
    frozen = trial.plan(packet, authority())
    path = tmp_path / 'ledger.sqlite'
    trial.Budget(path, frozen).create(trial.CARRY)
    for index in range(1, 6):
        budget = trial.Budget(path, frozen, index)
        with pytest.raises(ValueError, match='FROZEN_HTTP'):
            budget.reserve(model='deepseek-v4-pro', messages=[], response_format={})
        call = reserve(budget)
        with pytest.raises(ValueError, match='UNSETTLED'):
            reserve(budget)
        budget.settle(call, 100, 20)
        budget.require_calls(index)
        with pytest.raises(ValueError, match='SEQUENCE'):
            reserve(budget)
    with pytest.raises(ValueError, match='RANGE_1_TO_5'):
        trial.Budget(path, frozen, 6).reserve(model='deepseek-flash', messages=[], response_format={})
    assert budget.status()['new_attempts'] == 5
    assert budget.status()['accounted_cny'] == (trial.CARRY + 1800) / 1000000
    with pytest.raises(FileExistsError):
        budget.create(trial.CARRY)
    changed = deepcopy(frozen)
    changed['authority']['approval_text'] += 'different'
    with pytest.raises(ValueError, match='BINDING_CHANGED'):
        trial.Budget(path, changed).require_calls(5)


@pytest.mark.parametrize('usage', [(0, 0), (None, None), (True, 20), (100, 4097)])
def test_no_refund_on_unknown_or_excess_usage(prepared, tmp_path, usage):
    _, packet = prepared
    budget = trial.Budget(tmp_path / 'budget.sqlite', trial.plan(packet, authority()), 1)
    budget.create(trial.CARRY)
    call = reserve(budget)
    before = budget.status()
    if usage[1] == 4097:
        with pytest.raises(ValueError, match='USAGE_EXCEEDS'):
            budget.settle(call, *usage)
    else:
        budget.settle(call, *usage)
    assert budget.status() == before
    with pytest.raises(ValueError, match='SETTLEMENT'):
        budget.require_calls(1)


def test_concurrent_reservations_once_and_currency_reservation_checked(prepared, tmp_path):
    _, packet = prepared
    frozen = trial.plan(packet, authority())
    path = tmp_path / 'budget.sqlite'
    trial.Budget(path, frozen).create(trial.CARRY)

    def compete(_):
        try:
            reserve(trial.Budget(path, frozen, 1))
            return 'reserved'
        except ValueError as exc:
            return str(exc)

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(compete, range(2))) == ['UNSETTLED_REQUEST_STOP', 'reserved']
    budget = trial.Budget(path, frozen, 1)
    budget.settle(1, 100, 20)
    with budget.connect() as db:
        db.execute('UPDATE calls SET charged=?', (trial.LIMIT - 1,))
    with pytest.raises(ValueError, match='CURRENCY_BUDGET'):
        reserve(trial.Budget(path, frozen, 2))


async def test_all_five_require_separate_review_do_not_import_or_accept(prepared, tmp_path):
    run, packet = prepared
    checkpoint = run.checkpoint()
    directory = tmp_path / 'trial'
    await trial.initialize(directory, run, packet, authority())
    providers = []
    for index in range(1, 6):
        result = await trial.run_scene(directory, packet, index, factory=factory_for(providers))
        assert result['status'] == 'NORMALIZED_REQUIRES_CONTENT_REVIEW'
        if index < 5:
            with pytest.raises(ValueError, match='PREVIOUS_CONTENT_REVIEW'):
                await trial.run_scene(directory, packet, index + 1, factory=factory_for(providers))
        trial.review_scene(directory, packet, index, 'PASS', 'SYNTHETIC: verified source quote, speaker, completeness and narrative form.')
    assert run.checkpoint() == checkpoint
    assert not (directory / 'chapters.sqlite').exists()
    assert len(providers) == 5 and all(p.closed and len(p.calls) == 1 for p in providers)
    before = {p.name: p.read_bytes() for p in directory.iterdir()}
    result = trial.verify_saved(directory, packet)
    assert not result['stopped'] and result['budget']['new_attempts'] == 5
    assert result['applied_to_session'] is result['generated'] is result['published'] is False
    assert {p.name: p.read_bytes() for p in directory.iterdir()} == before
    with pytest.raises(ValueError, match='NO_REPEAT'):
        await trial.run_scene(directory, packet, 1, factory=factory_for(providers))


@pytest.mark.parametrize('mode', ['pending', 'foreign', 'unknown', 'cancel', 'error'])
async def test_first_failure_blocks_next_and_scrubs_errors(prepared, tmp_path, mode):
    run, packet = prepared
    directory = tmp_path / 'trial'
    await trial.initialize(directory, run, packet, authority())
    providers = []
    if mode == 'pending':
        assert (await trial.run_scene(directory, packet, 1, factory=factory_for(providers, mode)))['status'] == 'PENDING_REVIEW_STOP'
    else:
        with pytest.raises(asyncio.CancelledError if mode == 'cancel' else ValueError):
            await trial.run_scene(directory, packet, 1, factory=factory_for(providers, mode))
    assert trial.verify_saved(directory, packet)['stopped']
    with pytest.raises(ValueError, match='TRIAL_STOPPED'):
        await trial.run_scene(directory, packet, 2, factory=factory_for(providers))
    assert len(providers) == 1 and providers[0].closed
    assert all('SECRET_TEST_VALUE' not in p.read_text() for p in directory.glob('*.json'))


@pytest.mark.parametrize('damage', ['result', 'raw', 'review', 'trace', 'ledger', 'permissions', 'source'])
async def test_saved_readback_rejects_tampering(prepared, tmp_path, damage):
    run, packet = prepared
    directory = tmp_path / 'trial'
    await trial.initialize(directory, run, packet, authority())
    await trial.run_scene(directory, packet, 1, factory=factory_for([]))
    trial.review_scene(directory, packet, 1, 'PASS', 'SYNTHETIC source evidence and completeness examined independently.')
    if damage in ('result', 'trace'):
        path = directory / 'result-scene-1.json'
        value = trial.read(path)
        if damage == 'result':
            value['normalized']['dialogue_lines'][0]['text'] += 'invented'
        else:
            value['traces'][0]['prompt_tokens'] += 1
        path.write_text(json.dumps(value))
    elif damage in ('raw', 'review'):
        path = directory / ('structured-scene-1-001.json' if damage == 'raw' else 'review-scene-1.json')
        value = trial.read(path)
        if damage == 'raw':
            value['response']['lines'][0]['text'] += 'invented'
        else:
            value['result_sha256'] = 'changed'
        path.write_text(json.dumps(value))
    elif damage == 'ledger':
        with trial.Budget(directory / 'budget.sqlite', trial.read(directory / 'plan.json')).connect() as db:
            db.execute('UPDATE calls SET charged=charged+1')
    elif damage == 'permissions':
        (directory / 'plan.json').chmod(0o644)
    else:
        packet['source_spans'][0]['normalized_text'] += 'invented'
    before = {p.name: p.read_bytes() for p in directory.iterdir()}
    with pytest.raises(ValueError):
        trial.verify_saved(directory, packet)
    assert {p.name: p.read_bytes() for p in directory.iterdir()} == before


async def test_content_failure_writes_stop_and_cannot_replace_review(prepared, tmp_path):
    run, packet = prepared
    directory = tmp_path / 'trial'
    await trial.initialize(directory, run, packet, authority())
    await trial.run_scene(directory, packet, 1, factory=factory_for([]))
    trial.review_scene(directory, packet, 1, 'FAIL', 'SYNTHETIC content: source narrative incorrectly rendered as direct speech.')
    assert trial.verify_saved(directory, packet)['stopped']
    with pytest.raises(ValueError, match='CANNOT_APPROVE'):
        trial.review_scene(directory, packet, 1, 'PASS', 'SYNTHETIC replacement approval is not allowed after a stop.')


@pytest.mark.skipif(os.environ.get('UNIT1_ATTRIBUTION_REAL_EVIDENCE') != '1', reason='private source-reviewed evidence opt-in')
async def test_actual_context_requests_and_parent_bytes_are_unchanged():
    run, packet = await trial.prepare()
    assert packet['accepted_units'] == 1 and len(packet['source_spans']) == 32
    assert len(packet['requests']) == 5 and len(packet['guarded_sha256']) >= 116
    before = run.checkpoint()
    assert await trial.project(run, packet['guarded_sha256']) == packet
    assert run.checkpoint() == before
    assert all('chapter-context@v0.3-units' in r['prompt_version'] for r in packet['requests'])
    trial.check_guards(packet['guarded_sha256'])


@pytest.mark.skipif(os.environ.get('UNIT1_ATTRIBUTION_LIVE_EVIDENCE') != '1', reason='private saved trial opt-in, no online calls')
async def test_saved_real_trial_quotes_speakers_usage_and_parents():
    run, packet = await trial.prepare()
    directory = trial.OUTPUT
    before = {p.name: p.read_bytes() for p in directory.iterdir()}
    result = trial.verify_saved(directory, packet)
    assert result['budget']['new_attempts'] == result['budget']['settled_attempts'] == 5
    assert result['budget']['accounted_cny'] == 5.939492
    assert not result['stopped'] and result['accepted_units'] == 1
    assert all(item['review'] == 'PASS' for item in result['source_ranges'])
    expected_speakers = {i: 1 for i in (20, 22, 24, 26, 28, 31, 33, 37, 41, 43, 45, 47, 50)}
    expected_speakers.update({i: 2 for i in (25, 27, 32, 34, 38, 40, 42, 44, 46, 49)})
    expected = [(quote, [s['id']], f"char:{packet['project_id']}:{expected_speakers[s['paragraph_index']]:04d}")
        for s in packet['source_spans'] if s['paragraph_index'] in expected_speakers
        for quote in re.findall('“([^”]*)”', s['normalized_text'])]
    lines = [line for i in range(1, 6)
             for line in trial.read(directory / f'structured-scene-{i}-001.json')['response']['lines']]
    assert len(expected) == len(lines) == 25
    assert [(line['text'], line['span_ids'], line['speaker_id']) for line in lines] == expected
    assert all(line['speaker_type'] == 'CHARACTER' for line in lines)
    assert run.snapshot()['candidate']['dialogue_results'] == []
    assert run.snapshot()['candidate']['story_structure']['dialogues'] == []
    old = trial.read(trial.ROOT / 'notes/reviews/A_NATURAL_10K_SECOND_UNIT_TRIAL_2026-11-30.json')['real_evidence']
    assert {n: trial.sha(trial.ROOT / old['directory'] / n) for n in old['files_sha256']} == old['files_sha256']
    assert {p.name: p.read_bytes() for p in directory.iterdir()} == before
    trial.check_guards(packet['guarded_sha256'])
