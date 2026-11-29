"""Offline fail-stop/budget tests. Fake outputs are not literary acceptance."""
import json
import os
from copy import deepcopy

import pytest

from packages.agent.screenplay_normalization import RawBlock, RawScreenplayScene
from packages.infra.llm import DeepSeekProvider, LLMOutputTruncatedError
from scripts import run_kong_yiji_generation as live
from scripts.run_last_ferry import write

private = pytest.mark.skipif(os.environ.get('KONG_ASSEMBLY_EVIDENCE') != '1',
                             reason='private prepared seven-scene input opt-in')


def reserve(budget, messages=None):
    return budget.reserve(model='deepseek-flash', messages=messages or [], response_format={})


def test_seven_request_cap_and_unsettled_stop(tmp_path):
    budget = live.GenerationBudget(tmp_path / 'budget.sqlite')
    budget.create(live.CARRY)
    first = reserve(budget)
    with pytest.raises(ValueError, match='UNSETTLED'):
        reserve(budget)
    budget.settle(first, 100, 100)
    for _ in range(6):
        budget.settle(reserve(budget), 100, 100)
    with pytest.raises(ValueError, match='REQUEST_LIMIT'):
        reserve(budget)
    assert budget.status()['new_attempts'] == 7
    assert budget.status()['accounted_cny'] == (live.CARRY + 7000) / 1000000


@pytest.mark.parametrize('which', ['sample', 'round', 'total'])
def test_every_cost_cap_prevents_the_first_reservation(tmp_path, monkeypatch, which):
    budget = live.GenerationBudget(tmp_path / 'budget.sqlite')
    budget.create(live.CARRY)
    field, limit = {'sample': ('SAMPLE_CAP', live.SAMPLE_PRIOR),
                    'round': ('ROUND_CEILING', live.CARRY), 'total': ('TOTAL_CEILING', live.CARRY)}[which]
    monkeypatch.setattr(live, field, limit)
    with pytest.raises(ValueError, match='BUDGET_EXHAUSTED'):
        reserve(budget)
    assert budget.status()['new_attempts'] == 0


@pytest.mark.parametrize('usage', [(0, 0), (None, None), (1, 8193), (1000000, 1)])
def test_unknown_or_out_of_range_usage_never_refunds_reservation(tmp_path, usage):
    budget = live.GenerationBudget(tmp_path / 'budget.sqlite')
    budget.create(live.CARRY)
    first = reserve(budget)
    before = budget.status()
    if usage in [(0, 0), (None, None)]:
        budget.settle(first, *usage)
    else:
        with pytest.raises(ValueError, match='USAGE_EXCEEDS'):
            budget.settle(first, *usage)
    assert budget.status() == before
    with pytest.raises(ValueError, match='UNSETTLED'):
        reserve(budget)


def test_wrong_ledger_or_model_does_not_spend(tmp_path):
    budget = live.GenerationBudget(tmp_path / 'budget.sqlite')
    budget.create(live.CARRY - 1)
    with pytest.raises(ValueError, match='LEDGER_CHANGED'):
        reserve(budget)
    with pytest.raises(ValueError, match='UNPRICED'):
        budget.reserve(model='another', messages=[], response_format={})


@pytest.mark.asyncio
async def test_wrapper_forbids_quote_retry_changed_prompt_and_json_repair_without_network(monkeypatch):
    provider = object.__new__(live.OneSceneProvider)
    provider.expected_messages, provider.used = [], False
    calls = []

    async def fake(self, **kwargs):
        calls.append(kwargs)
        return 'fake-response'

    monkeypatch.setattr(live.TrialProvider, 'generate_json', fake)
    kwargs = {'stage': 'ADAPT_SCENE', 'messages': [], 'response_model': RawScreenplayScene,
              'model_tier': 'quality', 'prompt_version': live.PROMPT_VERSION}
    with pytest.raises(ValueError, match='ONLY_ONE_FROZEN'):
        await provider.generate_json(**{**kwargs, 'messages': [{'role': 'user', 'content': 'changed'}]})
    assert calls == [] and provider.used is False
    assert await provider.generate_json(**kwargs) == 'fake-response'
    with pytest.raises(ValueError, match='ONLY_ONE_FROZEN'):
        await provider.generate_json(**kwargs)
    with pytest.raises(ValueError, match='ONLY_ONE_FROZEN'):
        await provider.generate_json(**{**kwargs, 'prompt_version': 'screenplay_quote_repair@v0.1'})
    with pytest.raises(ValueError, match='AUTOMATIC_REPAIR_NOT_AUTHORIZED'):
        await provider._generate_text(repaired=True)
    assert len(calls) == 1


class FakeProvider:
    """Only exercise the runner. Omitting source prose here is NOT acceptable output."""
    def __init__(self, budget, expected, *, failure=None):
        self.budget, self.expected, self.failure = budget, expected, failure

    async def generate_json(self, **kwargs):
        assert kwargs['messages'] == self.expected
        wire = DeepSeekProvider._with_schema(kwargs['messages'],
            json.dumps(kwargs['response_model'].model_json_schema(), ensure_ascii=False))
        reservation = self.budget.reserve(model='deepseek-flash', messages=wire,
                                           response_format={'type': 'json_object'})
        self.budget.settle(reservation, 3000, 1000)
        if self.failure:
            raise self.failure
        payload = json.loads(kwargs['messages'][1]['content'])
        blocks = [RawBlock(block_type='SCENE_HEADING', text=payload['scene']['expected_heading_text'],
            source_span_ids=[payload['source_spans'][0]['id']], transformation_type='PARAPHRASE')]
        if payload.get('narrative_presentation'):
            blocks += [RawBlock(block_type='ACTION', text=p['prefix'] + p['quote'],
                source_span_ids=[p['span_id']], transformation_type='PARAPHRASE')
                for p in payload['narrative_presentation']]
        else:
            blocks += [RawBlock(block_type='DIALOGUE' if d['speaker_type'] == 'CHARACTER' else 'ACTION',
                text=d['text'], line_id=d['line_id'], speaker_id=d['speaker_id'], confidence=d['confidence'],
                source_span_ids=d['source_span_ids'], transformation_type='QUOTE') for d in payload['dialogues']]
        return RawScreenplayScene(source_scene_id=payload['scene']['scene_id'], blocks=blocks)

    async def close(self):
        pass


@pytest.fixture
def prepared(tmp_path, monkeypatch):
    def no_real_provider(*args, **kwargs):
        raise AssertionError('NO_LIVE_PROVIDER_ALLOWED_IN_TEST')
    monkeypatch.setattr(DeepSeekProvider, '__init__', no_real_provider)
    monkeypatch.setattr(live, 'OUTPUT', tmp_path / 'trial')
    # New prompt versions must use NEW preparation, never rewrite frozen evidence.
    # This temporary fake trial exercises current plumbing, not the old paid run.
    monkeypatch.setattr(live.preparation, 'OUTPUT', tmp_path / 'prepared')
    prepared = live.preparation.execute(save=True)
    monkeypatch.setattr(live, 'PREPARED_HASHES', prepared['files_sha256'])
    run, packet = live.inputs()
    frozen = live.plan(run, packet)
    return run, packet, frozen


@private
@pytest.mark.asyncio
async def test_seven_fake_scenes_review_gate_no_duplicate_call_and_zero_call_assembly(prepared):
    run, packet, frozen = prepared
    await live.execute('init')
    budget = live.GenerationBudget(live.OUTPUT / 'budget.sqlite')
    for index in range(1, 8):
        result = await live.run_scene(index, run, packet, frozen, budget, FakeProvider)
        assert result['status'] == 'VERIFIED_REQUIRES_CONTENT_REVIEW'
        with pytest.raises(ValueError, match='NO_REPEAT'):
            await live.run_scene(index, run, packet, frozen, budget, FakeProvider)
        if index < 7:
            with pytest.raises(ValueError, match='PREVIOUS_CONTENT_REVIEW_REQUIRED'):
                await live.run_scene(index + 1, run, packet, frozen, budget, FakeProvider)
        live.record_review(index, accepted=True, reason='TEST ONLY: not semantic acceptance',
                           checks=['fake runner plumbing only'])
    before = budget.status()
    result = await live.assemble(run, packet, frozen)
    assert result['status'] == 'ASSEMBLED_UNPUBLISHED_CANDIDATE' and result['revision'] == 2
    assert budget.status() == before and before['new_attempts'] == 7
    saved = json.loads((live.OUTPUT / 'assembled-result.json').read_text())
    assert len(saved['generation']['candidate']['screenplay']['scenes']) == 7
    assert not saved['publication_allowed'] and saved['assembly_model_calls'] == 0
    assert saved['narrative_output_review']['status'] == 'REQUIRES_CONTENT_REVIEW'
    with pytest.raises(ValueError, match='ALREADY_COMPLETE'):
        await live.run_scene(1, run, packet, frozen, budget, FakeProvider)


@private
@pytest.mark.asyncio
async def test_failed_scene_stops_no_partial_result_or_retry(prepared):
    run, packet, frozen = prepared
    await live.execute('init')
    budget = live.GenerationBudget(live.OUTPUT / 'budget.sqlite')
    result = await live.run_scene(1, run, packet, frozen, budget,
        lambda b, m: FakeProvider(b, m, failure=LLMOutputTruncatedError()))
    assert result['status'] == 'FAILED' and budget.status()['new_attempts'] == 1
    assert (live.OUTPUT / 'STOP.json').is_file()
    receipt = json.loads((live.OUTPUT / 'result-scene-1.json').read_text())
    assert receipt['execution']['candidate'] is None
    assert receipt['execution']['state']['errors'][-1]['code'] == 'VS1B_OUTPUT_TRUNCATED'
    for index in (1, 2):
        with pytest.raises(ValueError, match='TRIAL_STOPPED'):
            await live.run_scene(index, run, packet, frozen, budget, FakeProvider)
    assert not (live.OUTPUT / 'assembled-result.json').exists()


@private
@pytest.mark.asyncio
async def test_content_rejection_stops_even_if_deterministic_validation_passed(prepared):
    run, packet, frozen = prepared
    await live.execute('init')
    budget = live.GenerationBudget(live.OUTPUT / 'budget.sqlite')
    await live.run_scene(1, run, packet, frozen, budget, FakeProvider)
    live.record_review(1, accepted=False, reason='TEST ONLY: fake output not literary approval',
                       checks=['source perspective not reviewed'])
    with pytest.raises(ValueError, match='TRIAL_STOPPED'):
        await live.run_scene(2, run, packet, frozen, budget, FakeProvider)
    assert budget.status()['new_attempts'] == 1


@private
@pytest.mark.asyncio
async def test_source_bound_review_cannot_be_reused_after_output_changes(prepared):
    run, packet, frozen = prepared
    await live.execute('init')
    budget = live.GenerationBudget(live.OUTPUT / 'budget.sqlite')
    await live.run_scene(1, run, packet, frozen, budget, FakeProvider)
    live.record_review(1, accepted=True, reason='TEST ONLY', checks=['fixture'])
    changed = deepcopy(frozen)
    changed['source_sha256'] = '0' * 64
    with pytest.raises(ValueError, match='PREVIOUS_CONTENT_REVIEW_INVALID'):
        live.reviewed_prefix(live.OUTPUT, 1, changed)
    assert budget.status()['new_attempts'] == 1


@private
@pytest.mark.asyncio
async def test_unfinished_started_scene_and_existing_output_never_restart(prepared):
    run, packet, frozen = prepared
    await live.execute('init')
    budget = live.GenerationBudget(live.OUTPUT / 'budget.sqlite')
    write(live.OUTPUT / 'started-scene-1.json', {'simulated_process_death': True})
    with pytest.raises(ValueError, match='NO_REPEAT'):
        await live.run_scene(1, run, packet, frozen, budget, FakeProvider)
    with pytest.raises(FileExistsError):
        await live.execute('init')
    assert budget.status()['new_attempts'] == 0
