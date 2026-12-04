"""No-network checks for the standing cumulative-budget runner."""
import json
from concurrent.futures import ThreadPoolExecutor

import pytest

from scripts.run_natural_10k_final import AUTHORITY, CARRY, FinalBudget


@pytest.fixture
def budget(tmp_path):
    b = FinalBudget(tmp_path / 'budget.sqlite')
    b.create(CARRY)
    return b


def reserve(b):
    return b.reserve(model='deepseek-flash', messages=[{'role': 'user', 'content': 'test'}],
                     response_format={'type': 'json_object'})


def test_pure_quote_matches_actual_reservation_without_touching_ledger(budget):
    before = budget.path.read_bytes()
    args = {'model': 'deepseek-flash', 'messages': [{'role': 'user', 'content': 'test'}],
            'response_format': {'type': 'json_object'}}
    quote = budget.request_quote(**args)
    assert budget.path.read_bytes() == before
    call = budget.reserve(**args)
    with budget.connect() as db:
        assert db.execute('SELECT reserved,input_bound FROM calls WHERE id=?', (call,)).fetchone() == (
            quote['reservation_micro_cny'], quote['input_token_bound'])
    assert quote['max_output_tokens'] == 8192


@pytest.mark.parametrize('damage', ['none', 'hash', 'amount', 'authority', 'error'])
def test_conservative_closure_never_refunds_or_claims_known_usage(budget, tmp_path, damage):
    from scripts.run_natural_10k_final import sha
    call = reserve(budget)
    before = budget.status()['accounted_cny']
    with budget.connect() as db:
        amount = db.execute('SELECT reserved FROM calls WHERE id=?', (call,)).fetchone()[0]
        if damage == 'authority': db.execute("UPDATE authority SET digest='changed'")
    evidence = tmp_path / 'error.json'
    evidence.write_text(json.dumps({'status': 'NO_STRUCTURED_RESPONSE',
        'error_type': 'OtherError' if damage == 'error' else 'APIConnectionError'}))
    args = {'expected_reserved': amount + (damage == 'amount'), 'evidence_path': evidence,
            'evidence_sha256': 'changed' if damage == 'hash' else sha(evidence), 'reason': 'Audited lost response'}
    if damage != 'none':
        with pytest.raises(ValueError): budget.close_unknown_at_full_reservation(call, **args)
        assert budget.status()['settled_attempts'] == 0
    else:
        receipt = budget.close_unknown_at_full_reservation(call, **args)
        assert receipt['refund_micro_cny'] == 0 and not receipt['actual_usage_known']
        assert budget.status()['usage_settled_attempts'] == 0
        assert budget.status()['conservatively_closed_attempts'] == 1
        with pytest.raises(ValueError): budget.close_unknown_at_full_reservation(call, **args)
        with pytest.raises(ValueError): budget.settle(call, 1, 1)
    assert budget.status()['accounted_cny'] == before


def test_closed_unknown_still_counts_toward_total_cap(budget, tmp_path):
    from scripts.run_natural_10k_final import sha
    with budget.connect() as db:
        db.execute('INSERT INTO calls VALUES(1,4060000,4060000,1,0)')
    evidence = tmp_path / 'error.json'
    evidence.write_text(json.dumps({'status': 'NO_STRUCTURED_RESPONSE', 'error_type': 'APIConnectionError'}))
    budget.close_unknown_at_full_reservation(1, expected_reserved=4060000,
        evidence_path=evidence, evidence_sha256=sha(evidence), reason='Audited unknown usage')
    with pytest.raises(ValueError, match='BUDGET_EXHAUSTED'): reserve(budget)


def test_balance_settlement_and_no_recreate(budget):
    call = reserve(budget)
    with pytest.raises(ValueError, match='UNSETTLED'):
        reserve(budget)
    budget.settle(call, 100, 200)
    assert budget.status()['accounted_cny'] == (CARRY + 1800) / 1000000
    with pytest.raises(ValueError, match='INVALID_SETTLEMENT'):
        budget.settle(call, 100, 200)
    with pytest.raises(FileExistsError):
        budget.create(CARRY)


def test_cap_and_frozen_carry(budget):
    with budget.connect() as db:
        db.execute('INSERT INTO calls VALUES(1,4060000,4060000,1,1)')
    with pytest.raises(ValueError, match='BUDGET_EXHAUSTED'):
        reserve(budget)
    assert budget.status()['new_attempts'] == 1
    with budget.connect() as db:
        db.execute('UPDATE budget SET carry=0')
    with pytest.raises(ValueError, match='BINDING_CHANGED'):
        reserve(budget)


def test_authority_binding_and_missing_ledger(budget, tmp_path):
    assert AUTHORITY['cumulative_limit_micro_cny'] == 10000000
    assert json.dumps(AUTHORITY, ensure_ascii=False).find('不用申请') != -1
    with budget.connect() as db:
        db.execute("UPDATE authority SET digest='changed'")
    with pytest.raises(ValueError, match='BINDING_CHANGED'):
        reserve(budget)
    import sqlite3
    with pytest.raises(sqlite3.OperationalError):
        reserve(FinalBudget(tmp_path / 'missing.sqlite'))


def test_concurrent_reservation_serializes(budget):
    def attempt(_):
        try:
            reserve(budget)
            return 'reserved'
        except ValueError as exc:
            return str(exc)
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(attempt, range(4)))
    assert results.count('reserved') == 1
    assert results.count('UNSETTLED_REQUEST_REQUIRES_INVESTIGATION') == 3
    assert budget.status()['new_attempts'] == 1


@pytest.mark.asyncio
@pytest.mark.parametrize('changed', ['none', 'input', 'invalid_source', 'rejected'])
async def test_only_exact_valid_attribution_is_reused(tmp_path, changed):
    from scripts.run_last_ferry import write
    from scripts.run_natural_10k_final import InputRecordedProvider
    from tests.agent.test_chapter_analysis import ChapterProvider, session
    run, fake = session(), ChapterProvider()
    await run.analyze_next(fake)
    kwargs = fake.calls[-1]
    raw = await fake.generate_json(**kwargs)
    request = {**{k: v for k, v in kwargs.items() if k not in {'response_model', 'trace'}},
               'response_schema': kwargs['response_model'].model_json_schema()}
    if changed == 'input':
        request = json.loads(json.dumps(request))
        request['messages'][0]['content'] += ' Changed input'
    if changed == 'invalid_source':
        raw.lines[0].span_ids = ['src:foreign:0:0']
    write(tmp_path / 'input-old-001.json', request)
    write(tmp_path / 'structured-old-001.json', {'status': 'UNNORMALIZED_MODEL_OUTPUT',
        'stage': 'ATTRIBUTE_DIALOGUE', 'prompt_version': kwargs['prompt_version'],
        'response': raw.model_dump(mode='json'), 'published': False})
    if changed == 'rejected':
        from scripts.run_natural_10k_final import sha
        write(tmp_path / 'rejected-attribution-old.json', {'capture': 'structured-old-001.json',
            'sha256': sha(tmp_path / 'structured-old-001.json'), 'reviewer': 'AGENT',
            'reason': 'Explicit content review found missing direct speech; original capture remains unchanged.'})
    provider = ChapterProvider()
    wrapper = InputRecordedProvider(provider, tmp_path, 'new', run)
    await wrapper.generate_json(**kwargs)
    assert len(provider.calls) == (0 if changed == 'none' else 1)
    assert (tmp_path / 'reuse-new-001.json').exists() == (changed == 'none')


@pytest.mark.asyncio
@pytest.mark.parametrize('damage', ['none', 'text', 'dropped', 'heading', 'input'])
async def test_explicit_generation_reorder_preserves_fields_and_binds_request(tmp_path, damage):
    from copy import deepcopy

    from packages.agent.screenplay_normalization import RawScreenplayScene
    from scripts.run_last_ferry import write
    from scripts.run_natural_10k_final import InputRecordedProvider, fingerprint, sha
    from tests.agent.test_chapter_analysis import ChapterProvider
    raw = RawScreenplayScene(source_scene_id='scene:test:1', blocks=[
        {'block_type':'SCENE_HEADING','text':'场景 - 未知 - 未知','transformation_type':'PARAPHRASE'},
        {'block_type':'ACTION','text':'第二句。','transformation_type':'QUOTE','source_span_ids':['src:test:0:1']},
        {'block_type':'ACTION','text':'第一句。','transformation_type':'QUOTE','source_span_ids':['src:test:0:0']},
    ]).model_dump(mode='json')
    kwargs = {'stage':'ADAPT_SCENE','messages':[{'role':'user','content':'fixed input'}],
              'response_model':RawScreenplayScene}
    request = {'stage':kwargs['stage'],'messages':kwargs['messages'],
               'response_schema':RawScreenplayScene.model_json_schema()}
    write(tmp_path/'input-old-001.json',request)
    write(tmp_path/'structured-old-001.json',{'response':raw})
    after = deepcopy(raw); after['blocks'][1:3]=after['blocks'][1:3][::-1]
    if damage == 'text': after['blocks'][1]['text']='invented'
    elif damage == 'dropped': after['blocks'].pop()
    elif damage == 'heading': after['blocks']=after['blocks'][::-1]
    item={'capture':'structured-old-001.json','capture_sha256':sha(tmp_path/'structured-old-001.json'),
          'input':'input-old-001.json','request_sha256':fingerprint(request),'reviewer':'AGENT',
          'reason':'Explicit source review found inversion; preserve every field and validate again.', 'response':after}
    if damage == 'input': item['request_sha256']='0'*64
    write(tmp_path/'reviewed-generation-order.json',item)
    fake=ChapterProvider()
    if damage != 'none':
        with pytest.raises(ValueError): InputRecordedProvider(fake,tmp_path,'new')
        assert not fake.calls
        return
    wrapper=InputRecordedProvider(fake,tmp_path,'new')
    result=await wrapper.generate_json(**kwargs)
    assert result.model_dump(mode='json') == after and not fake.calls
    saved=json.loads((tmp_path/'structured-new-001.json').read_text())
    assert saved['status']=='EXPLICITLY_REORDERED_MODEL_OUTPUT' and saved['new_model_calls']==0
