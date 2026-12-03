"""Bounded unit-one execution uses synthetic responses and transport accounting."""
import asyncio
import json
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy

import pytest

from packages.agent.chapter_analysis import fingerprint
from packages.infra.llm import DeepSeekProvider
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts import run_natural_10k_second_unit as subject
from scripts.run_capacity_200k import RecordedProvider
from tests.test_prepare_natural_10k_second_unit import ready_parent
from tests.test_run_natural_10k_structure_probe import FakeStructure


@pytest.fixture(autouse=True)
def forbid_online(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError('SYNTHETIC_TEST_ONLY')
    monkeypatch.setattr(DeepSeekProvider, '__init__', forbidden)


@pytest.fixture
async def inputs():
    run = await ready_parent()
    request = await subject.prep.capture_request(run)
    transport = {'messages': DeepSeekProvider._with_schema(
        request['messages'], json.dumps(request['response_schema'], ensure_ascii=False)),
        'response_format': {'type': 'json_object'}}
    packet = {'summary': {'request_sha256': fingerprint(request),
        'parent_checkpoint_sha256': fingerprint(run.checkpoint()),
        'transport_preview_sha256': fingerprint(transport)},
        'request': request, 'transport_preview': transport,
        'identity': {key: run.snapshot()[key] for key in ('project_id', 'run_id', 'source_sha256')},
        'accepted_structure_sha256': fingerprint(run.snapshot()['accepted_structure']),
        'guarded_sha256': {}, 'implementation_sha256': {}}
    authority = {'version': 1, 'scope': 'NATURAL_10K_UNIT1_STRUCTURE_20261130', 'granted': True,
        'parent_checkpoint_sha256': packet['summary']['parent_checkpoint_sha256'],
        'request_sha256': packet['summary']['request_sha256'],
        'parent_ledger_sha256': '17f0ab4f47e340eb9cb5ab5a2cee6572aea910010a82f6a1f795d26631390682',
        'carry_micro_cny': subject.CARRY, 'max_new_requests': 1, 'additional_micro_cny_limit': subject.LIMIT,
        'original_round_ceiling_micro_cny': subject.ROUND_CEILING,
        'cumulative_ceiling_micro_cny': subject.TOTAL_CEILING,
        'stage': 'EXTRACT_STRUCTURE', 'unit_index': 1, 'first_failure_stop': True,
        'approval_text': 'SYNTHETIC ONLY', 'pricing_checked': 'SYNTHETIC ONLY'}
    return run, packet, authority


def reserve(budget, packet):
    return budget.reserve(model='deepseek-flash', **packet['transport_preview'])


@pytest.mark.parametrize('update', [None, {'granted': False}, {'max_new_requests': 2},
    {'additional_micro_cny_limit': 200001}, {'carry_micro_cny': 5790336},
    {'unit_index': 0}, {'stage': 'ATTRIBUTE_DIALOGUE'}, {'request_sha256': 'stale'},
    {'parent_checkpoint_sha256': 'stale'}, {'first_failure_stop': False}])
async def test_wrong_authority_cannot_initialize(inputs, tmp_path, update):
    run, packet, authority = inputs
    with pytest.raises(ValueError, match='AUTHORIZATION_REQUIRED'):
        subject.initialize(tmp_path / 'new', run, packet, None if update is None else authority | update)
    assert not (tmp_path / 'new').exists()


async def test_money_limits_and_exact_transport_checked_before_reservation(inputs, tmp_path):
    _, packet, authority = inputs
    budget = subject.UnitBudget(tmp_path / 'budget.sqlite', authority, packet)
    with pytest.raises(ValueError, match='WRONG_CARRY'):
        budget.create(subject.CARRY - 1)
    budget.create(subject.CARRY)
    for transport in ({'messages': [], 'response_format': {'type': 'json_object'}},
                      packet['transport_preview'] | {'response_format': None}):
        with pytest.raises(ValueError, match='ONLY_FROZEN'):
            budget.reserve(model='deepseek-flash', **transport)
    with pytest.raises(ValueError, match='BUDGET_EXHAUSTED'):
        subject.reservation({'messages': [{'role': 'user', 'content': '字' * 12000}], 'response_format': None})
    assert budget.status()['new_attempts'] == 0
    changed = subject.UnitBudget(budget.path, authority | {'approval_text': 'changed'}, packet)
    with pytest.raises(ValueError, match='BINDING_CHANGED'):
        changed.require_calls(0)


async def test_only_one_competing_reservation_and_no_unknown_usage_refund(inputs, tmp_path):
    _, packet, authority = inputs
    path = tmp_path / 'budget.sqlite'
    budget = subject.UnitBudget(path, authority, packet)
    budget.create(subject.CARRY)

    def compete(_):
        try:
            return reserve(subject.UnitBudget(path, authority, packet), packet)
        except ValueError as exc:
            return str(exc)

    with ThreadPoolExecutor(max_workers=2) as pool:
        values = list(pool.map(compete, range(2)))
    assert sum(type(value) is int for value in values) == 1
    assert 'SECOND_UNIT_REQUEST_ALREADY_RESERVED' in values
    before = budget.status()
    budget.settle(1, 0, 0)
    assert budget.status() == before and before['settled_attempts'] == 0
    with pytest.raises(ValueError, match='SETTLEMENT_MISMATCH'):
        budget.require_calls(1)


class UnitResponse(FakeStructure):
    def __init__(self, budget, mode):
        super().__init__(None, mode)
        self.unit_budget = budget

    async def generate_json(self, **kwargs):
        wire = {'messages': DeepSeekProvider._with_schema(kwargs['messages'], json.dumps(
            kwargs['response_model'].model_json_schema(), ensure_ascii=False)),
            'response_format': {'type': 'json_object'}}
        call_id = self.unit_budget.reserve(model='deepseek-flash', **wire)
        response = await super().generate_json(**kwargs)
        if self.mode != 'unknown_usage':
            self.unit_budget.settle(call_id, 100, 20)
        response.characters[0].mention = '苏晚'
        response.scenes[0].cast_mentions = ['苏晚']
        if self.mode == 'invalid_interval':
            response.scenes[0].end_span_id = 'src:book:0:2'
        return response


@pytest.mark.parametrize('mode', ['valid', 'invalid_interval', 'provider_failed', 'unknown_usage', 'interrupted'])
async def test_single_use_after_success_failure_missing_usage_and_cancellation(inputs, tmp_path, mode):
    run, packet, authority = inputs
    original = deepcopy(run.checkpoint())
    directory = tmp_path / 'live'
    subject.initialize(directory, run, packet, authority)
    providers = []

    def factory(budget, output, request):
        fake = UnitResponse(budget, mode)
        providers.append(fake)
        return RecordedProvider(fake, output, request)

    if mode == 'interrupted':
        with pytest.raises(asyncio.CancelledError):
            await subject.analyze(directory, packet, factory=factory)
    elif mode in ('unknown_usage', 'provider_failed'):
        with pytest.raises(ValueError, match='SETTLEMENT_MISMATCH'):
            await subject.analyze(directory, packet, factory=factory)
    else:
        receipt = await subject.analyze(directory, packet, factory=factory)
        assert receipt['status'] == ('STRUCTURE_ONLY_REQUIRES_CONTENT_REVIEW' if mode == 'valid'
                                     else 'FAILED_STOPPED')
        assert subject.inspect_saved(directory, packet)['readback'] == 'PASS_NO_CALLS_NO_MUTATION'
    assert run.checkpoint() == original
    assert len(providers) == 1 and len(providers[0].calls) == 1 and providers[0].closed
    assert (directory / 'STOP.json').exists() is (mode != 'valid')
    restored, _ = subject.load_store(ChapterCheckpointStore(directory / 'chapters.sqlite', read_only=True), packet)
    snapshot = restored.snapshot()
    assert snapshot['accepted_structure'] == run.snapshot()['accepted_structure']
    assert snapshot['analysis_units']['accepted_units'] == 1
    assert restored.generation_result() is None
    if mode == 'valid':
        assert snapshot['candidate']['dialogue_results'] == []
        trace, = snapshot['candidate']['call_traces']
        assert (trace['model'], trace['input_tokens'], trace['output_tokens']) == ('SYNTHETIC_FIXTURE', 100, 20)
        assert snapshot['context_receipts'][-1]['prompt_version'].endswith('+chapter-context@v0.3-units')
    with pytest.raises(ValueError, match='SECOND_UNIT_SINGLE_USE'):
        await subject.analyze(directory, packet, factory=factory)
    assert len(providers) == 1


@pytest.mark.parametrize('damage', ['plan', 'started', 'stop', 'budget', 'source', 'implementation'])
async def test_preflight_blockers_do_not_construct_provider(inputs, tmp_path, damage):
    run, packet, authority = inputs
    directory = tmp_path / 'live'
    subject.initialize(directory, run, packet, authority)
    if damage == 'plan':
        value = subject.read(directory / 'plan.json')
        value['sdk_retries'] = 1
        (directory / 'plan.json').write_text(json.dumps(value))
    elif damage in ('started', 'stop'):
        subject.write(directory / ('started.json' if damage == 'started' else 'STOP.json'), {})
    elif damage == 'budget':
        reserve(subject.UnitBudget(directory / 'budget.sqlite', authority, packet), packet)
    elif damage == 'source':
        packet['summary']['parent_checkpoint_sha256'] = 'wrong'
    else:
        packet['implementation_sha256']['scripts/missing.py'] = 'wrong'

    def forbidden(*args):
        pytest.fail('BLOCKER_MUST_PRECEDE_PROVIDER')

    with pytest.raises((ValueError, FileNotFoundError)):
        await subject.analyze(directory, packet, factory=forbidden)


@pytest.mark.parametrize('damage', ['receipt', 'raw'])
async def test_readonly_inspection_rejects_rewritten_outcome_or_model_response(inputs, tmp_path, damage):
    run, packet, authority = inputs
    directory = tmp_path / 'live'
    subject.initialize(directory, run, packet, authority)

    def factory(budget, output, request):
        return RecordedProvider(UnitResponse(budget, 'valid'), output, request)

    await subject.analyze(directory, packet, factory=factory)
    assert subject.inspect_saved(directory, packet)['accepted_units'] == 1
    path = directory / ('FINISHED.json' if damage == 'receipt' else 'structured-unit-one-structure-001.json')
    value = subject.read(path)
    if damage == 'receipt':
        value['generation_performed'] = True
    else:
        value['response']['scenes'][0]['summary'] = '篡改保存响应'
    path.write_text(json.dumps(value, ensure_ascii=False))
    with pytest.raises(ValueError, match='SAVED_RESULT_CHANGED'):
        subject.inspect_saved(directory, packet)
