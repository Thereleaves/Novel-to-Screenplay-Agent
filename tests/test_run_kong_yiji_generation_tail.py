"""Bounded tail + mixed-origin assembly tests. Fake text is NOT content approval."""
import json
import os
from copy import deepcopy

import pytest

from packages.agent.multi_scene_execution import execute_multi_scene
from packages.agent.state import RunLifecycleStatus
from packages.domain import Phase
from packages.infra.llm import DeepSeekProvider
from scripts import run_kong_yiji_generation_tail as tail
from tests.test_run_kong_yiji_generation import FakeProvider

private = pytest.mark.skipif(os.environ.get('KONG_ASSEMBLY_EVIDENCE') != '1',
                             reason='private four-scene origins opt-in')


def reserve(budget):
    return budget.reserve(model='deepseek-flash', messages=[], response_format={})


def test_tail_uses_latest_carry_three_request_limit_and_pending_fence(tmp_path):
    budget = tail.TailBudget(tmp_path / 'budget.sqlite')
    budget.create(tail.CARRY)
    first = reserve(budget)
    with pytest.raises(ValueError, match='UNSETTLED'):
        reserve(budget)
    budget.settle(first, 100, 100)
    for _ in range(2):
        budget.settle(reserve(budget), 100, 100)
    assert budget.status()['new_attempts'] == 3
    assert budget.status()['accounted_cny'] == 5.678598
    with pytest.raises(ValueError, match='REQUEST_LIMIT'):
        reserve(budget)


@pytest.mark.parametrize('field,value', [('SAMPLE_CAP', tail.SAMPLE_PRIOR),
    ('ROUND_CEILING', tail.CARRY), ('TOTAL_CEILING', tail.CARRY)])
def test_each_cost_cap_independently_blocks_reservation(tmp_path, monkeypatch, field, value):
    budget = tail.TailBudget(tmp_path / 'budget.sqlite')
    budget.create(tail.CARRY)
    monkeypatch.setattr(tail, field, value)
    with pytest.raises(ValueError, match='BUDGET_EXHAUSTED'):
        reserve(budget)
    assert budget.status()['new_attempts'] == 0


@pytest.mark.parametrize('usage', [(0, 0), (None, None), (1, 8193)])
def test_uncertain_usage_does_not_reclaim_reserved_money_or_allow_next_call(tmp_path, usage):
    budget = tail.TailBudget(tmp_path / 'budget.sqlite')
    budget.create(tail.CARRY)
    first = reserve(budget)
    before = budget.status()
    if usage[-1] == 8193:
        with pytest.raises(ValueError, match='USAGE_EXCEEDS'):
            budget.settle(first, *usage)
    else:
        budget.settle(first, *usage)
    assert budget.status() == before
    with pytest.raises(ValueError, match='UNSETTLED'):
        reserve(budget)


def test_old_carry_is_not_accepted(tmp_path):
    budget = tail.TailBudget(tmp_path / 'budget.sqlite')
    budget.create(5556864)
    with pytest.raises(ValueError, match='LEDGER_CHANGED'):
        reserve(budget)


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError('NO_REAL_PROVIDER_IN_TESTS')
    monkeypatch.setattr(DeepSeekProvider, '__init__', forbidden)
    monkeypatch.setattr(tail, 'OUTPUT', tmp_path / 'tail')
    report = tail.read(tail.REPORT)
    before = {tail.PARENT / name: digest for name, digest in report['frozen_sha256'].items()}
    yield tail.inputs()
    assert {p: tail.sha(p) for p in before} == before


@private
@pytest.mark.asyncio
async def test_preflight_preserves_origins_and_does_not_bypass_current_cache_policy(isolated):
    run, packet, parent_plan, prefix = isolated
    report = await tail.execute('preflight')
    assert report['reused_reviewed_scenes'] == 4 and not tail.OUTPUT.exists()
    for i, (candidate, origin) in enumerate(prefix):
        assert origin['screenplay_prompt_version'] == 'v0.1.15'
        assert origin['request_binding'] == candidate.narrative_request_binding
        assert origin['request_binding'] != packet['requests'][i]['binding']
    state = run._state.model_copy(deep=True, update={'phase': Phase.ADAPT,
        'lifecycle_status': RunLifecycleStatus.PENDING, 'task': None,
        'structure_artifact_id': parent_plan['structure_artifact_id']})
    with pytest.raises(ValueError, match='RESUME_CANDIDATE_BINDING_MISMATCH'):
        await execute_multi_scene(tail.prior.NoCallsProvider(), run._accepted, run._spans,
            state=state, structure_artifact_id=parent_plan['structure_artifact_id'],
            target_format=tail.preparation.TARGET_FORMAT, narrative_reviews=packet['narrative_reviews'],
            resume_candidates=tuple(c for c, _ in prefix))


@private
@pytest.mark.asyncio
async def test_three_fake_tail_scenes_assemble_with_original_versions_and_no_publication(isolated):
    await tail.execute('init')
    with pytest.raises(FileExistsError):
        await tail.execute('init')
    for index in (5, 6, 7):
        result = await tail.run_scene(index, provider_factory=FakeProvider)
        assert result['status'] == 'VERIFIED_REQUIRES_CONTENT_REVIEW'
        with pytest.raises(ValueError, match='NO_REPEAT'):
            await tail.run_scene(index, provider_factory=FakeProvider)
        if index < 7:
            with pytest.raises(FileNotFoundError):
                await tail.run_scene(index + 1, provider_factory=FakeProvider)
        tail.record_review(index, accepted=True, reason='TEST ONLY, not literary acceptance',
                           checks=['fake plumbing only'])
    before = tail.TailBudget(tail.OUTPUT / 'budget.sqlite').status()
    report = tail.assemble()
    assert report['scenes'] == 7 and report['budget'] == before
    result = tail.read(tail.OUTPUT / 'assembled-result.json')
    assert len(result['screenplay']['scenes']) == len(result['origins']) == 7
    assert [o['screenplay_prompt_version'] for o in result['origins']] == ['v0.1.15'] * 4 + ['v0.1.16'] * 3
    assert result['validation']['passed']
    assert result['assembly_model_calls'] == 0
    assert result['publication_allowed'] is result['human_signoff'] is result['performance_export_ready'] is False
    assert result['not_a_current_prompt_cache_or_published_session']
    assert isolated[0].generation_result() is None
    assert tail.TailBudget(tail.OUTPUT / 'budget.sqlite').status() == before
    with pytest.raises(ValueError, match='ALREADY_COMPLETE'):
        await tail.run_scene(7, provider_factory=FakeProvider)


class BadQuoteProvider(FakeProvider):
    async def generate_json(self, **kwargs):
        raw = await super().generate_json(**kwargs)
        raw.blocks[1].text = 'NOT_SOURCE_QUOTE'
        return raw


@private
@pytest.mark.asyncio
async def test_cleanup_error_does_not_allow_followup_spending_or_review(isolated):
    class FailedClose(FakeProvider):
        async def close(self):
            raise RuntimeError('TEST_CLOSE_FAILURE')

    await tail.execute('init')
    with pytest.raises(RuntimeError, match='TEST_CLOSE_FAILURE'):
        await tail.run_scene(5, provider_factory=FailedClose)
    assert tail.read(tail.OUTPUT / 'STOP.json')['reason'] == 'PROVIDER_CLOSE_FAILED'
    with pytest.raises(ValueError, match='TRIAL_STOPPED'):
        tail.record_review(5, accepted=True, reason='TEST', checks=['test'])
    assert tail.TailBudget(tail.OUTPUT / 'budget.sqlite').status()['new_attempts'] == 1


@private
@pytest.mark.asyncio
async def test_first_quote_failure_stops_one_request_and_keeps_original_diagnostic(isolated):
    await tail.execute('init')
    result = await tail.run_scene(5, provider_factory=BadQuoteProvider)
    assert result['status'] == 'FAILED' and result['budget']['new_attempts'] == 1
    failure = tail.read(tail.OUTPUT / 'result-scene-5.json')['execution']
    assert failure['candidate'] is None and failure['logical_calls'] == 1
    assert failure['state']['errors'][-1]['code'] == 'VS1B_QUOTE_FIDELITY_FAILED'
    assert not (tail.OUTPUT / 'structured-scene-5-002.json').exists()
    assert (tail.OUTPUT / 'STOP.json').is_file()
    for index in (5, 6, 7):
        with pytest.raises(ValueError, match='TRIAL_STOPPED'):
            await tail.run_scene(index, provider_factory=FakeProvider)
    with pytest.raises(ValueError, match='TRIAL_STOPPED'):
        tail.assemble()
    assert not (tail.OUTPUT / 'assembled-result.json').exists()


@private
@pytest.mark.asyncio
async def test_content_rejection_remains_a_stop_after_technical_success(isolated):
    await tail.execute('init')
    await tail.run_scene(5, provider_factory=FakeProvider)
    tail.record_review(5, accepted=False, reason='TEST ONLY: reject omitted narrative', checks=['test'])
    with pytest.raises(ValueError, match='TRIAL_STOPPED'):
        await tail.run_scene(6, provider_factory=FakeProvider)
    assert tail.TailBudget(tail.OUTPUT / 'budget.sqlite').status()['new_attempts'] == 1


@private
@pytest.mark.parametrize('damage', ['binding', 'raw', 'review'])
@pytest.mark.asyncio
async def test_changed_tail_record_is_rejected_before_next_paid_request(isolated, damage):
    await tail.execute('init')
    await tail.run_scene(5, provider_factory=FakeProvider)
    tail.record_review(5, accepted=True, reason='TEST ONLY', checks=['fake'])
    if damage == 'binding':
        path = tail.OUTPUT / 'result-scene-5.json'
        data = tail.read(path)
        data['execution']['candidate']['narrative_request_binding'] = '0' * 64
    elif damage == 'raw':
        path = tail.OUTPUT / 'structured-scene-5-001.json'
        data = tail.read(path)
        data['response']['blocks'][1]['text'] = 'CORRUPTION'
    else:
        path = tail.OUTPUT / 'review-scene-5.json'
        data = tail.read(path)
        data['result_sha256'] = '0' * 64
    path.write_text(json.dumps(data), encoding='utf-8')  # Corrupt temporary test files only.
    with pytest.raises(ValueError):
        await tail.run_scene(6, provider_factory=FakeProvider)
    assert tail.TailBudget(tail.OUTPUT / 'budget.sqlite').status()['new_attempts'] == 1


@private
def test_parent_pin_or_current_source_change_cannot_be_silently_reused(isolated, monkeypatch):
    original = tail.preparation.prepare
    def changed():
        run, packet = original()
        packet = deepcopy(packet)
        payload = json.loads(packet['requests'][0]['messages'][1]['content'])
        payload['scene']['summary'] = 'changed input'
        packet['requests'][0]['messages'][1]['content'] = json.dumps(payload)
        return run, packet
    monkeypatch.setattr(tail.preparation, 'prepare', changed)
    with pytest.raises(ValueError, match='CROSS_VERSION_SOURCE_CONTEXT_CHANGED'):
        tail.inputs()
    monkeypatch.setattr(tail, 'REPORT_HASH', '0' * 64)
    with pytest.raises(ValueError, match='PARENT_REPORT_CHANGED'):
        tail.inputs()
