"""The next-unit preview observes runtime messages without executing a model."""
import json
import os
from copy import deepcopy

import pytest

from packages.agent.chapter_analysis import fingerprint
from packages.agent.vs1a import VS1AExecutionError
from packages.prompts import structure_extract_v0_1 as prompt
from scripts import prepare_natural_10k_second_unit as subject
from tests.agent.test_chapter_analysis import ChapterProvider
from tests.agent.test_chapter_units import session, spans


@pytest.fixture(autouse=True)
def no_online_provider(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError('OFFLINE_ONLY')
    monkeypatch.setattr('packages.infra.llm.DeepSeekProvider.__init__', forbidden)


async def ready_parent(*, review=True):
    run = session(spans(['苏晚说：“我记住了。”'] * 7), require_structure_review=review)
    provider = ChapterProvider()
    value = await run.analyze_next(provider)
    if review:
        value = await run.continue_current(provider, expected_fingerprint=value['fingerprint'])
    run.accept_current({'char:book:0001': None}, expected_fingerprint=value['fingerprint'])
    return run


@pytest.mark.asyncio
async def test_runtime_capture_current_source_context_schema_and_no_parent_mutation():
    run = await ready_parent()
    original = deepcopy(run.checkpoint())
    request = await subject.capture_request(run)
    assert run.checkpoint() == original
    assert request['stage'] == 'EXTRACT_STRUCTURE'
    assert request['prompt_version'] == f'structure_extract@{prompt.PROMPT_VERSION}+chapter-context@v0.3-units'
    assert request['response_schema']['title'] == 'RawStoryStructure'
    payload = json.loads(request['messages'][1]['content'])
    assert [s['id'] for s in payload['source_spans']] == ['src:book:0:1']
    context = payload['prior_chapter_context']
    assert [s['span_id'] for s in context['source_excerpts']] == ['src:book:0:0']
    assert 'src:book:0:2' not in json.dumps(request)
    assert await subject.capture_request(run) == request
    assert len(run.snapshot()['context_receipts']) == 0
    assert run.snapshot()['analysis_units']['accepted_units'] == 1


@pytest.mark.asyncio
@pytest.mark.parametrize('state', ['candidate', 'failure', 'no_policy', 'wrong_unit', 'no_accepted'])
async def test_reject_unready_parent_without_advancing(state):
    run = await ready_parent(review=state != 'no_policy')
    if state == 'no_accepted':
        run = session(spans(['苏晚说：“我记住了。”'] * 7), require_structure_review=True)
    elif state == 'candidate':
        await run.analyze_next(ChapterProvider())
    elif state == 'failure':
        with pytest.raises(VS1AExecutionError):
            await run.analyze_next(ChapterProvider(fail=True))
    elif state == 'wrong_unit':
        value = await run.analyze_next(ChapterProvider())
        value = await run.continue_current(ChapterProvider(), expected_fingerprint=value['fingerprint'])
        run.accept_current({'char:book:0001': 'char:book:0001'},
                           expected_fingerprint=value['fingerprint'])
    original = deepcopy(run.checkpoint())
    with pytest.raises(ValueError, match='SECOND_UNIT_ACCEPTED_PARENT_REQUIRED'):
        await subject.capture_request(run)
    assert run.checkpoint() == original


@pytest.mark.asyncio
@pytest.mark.parametrize('damage', ['future_source', 'changed_text', 'reviewer_answer'])
async def test_changed_source_or_review_answers_in_request_are_rejected(monkeypatch, damage):
    run = await ready_parent()
    original = deepcopy(run.checkpoint())
    build = prompt.build_messages

    def leaked(source):
        messages = build(source)
        payload = json.loads(messages[1]['content'])
        if damage == 'future_source':
            payload['source_spans'].append(prompt.build_payload([run._spans[2]])['source_spans'][0])
        elif damage == 'changed_text':
            payload['source_spans'][0]['normalized_text'] = '篡改原文'
        else:
            payload['expected_identity_decisions'] = {'char:book:0001': 'char:book:0001'}
        messages[1]['content'] = json.dumps(payload, ensure_ascii=False)
        return messages

    monkeypatch.setattr(prompt, 'build_messages', leaked)
    with pytest.raises(ValueError, match='SECOND_UNIT_REQUEST_SCOPE_CHANGED'):
        await subject.capture_request(run)
    assert run.checkpoint() == original


@pytest.mark.asyncio
async def test_citations_reject_future_and_changed_quotes():
    run = await ready_parent()
    current = subject.citation(run, 1, '我记住了。')
    assert current['scope'] == 'CURRENT_UNIT'
    assert subject.citation(run, 0, '我记住了。')['scope'] == 'ACCEPTED_PRIOR'
    with pytest.raises(ValueError, match='OUTSIDE_ACCEPTED_OR_CURRENT'):
        subject.citation(run, 2, '我记住了。')
    with pytest.raises(ValueError, match='QUOTE_NOT_UNIQUE'):
        subject.citation(run, 1, '我不知道。')


@pytest.mark.parametrize('flag', ['--execute', '--allow-real', '--budget', '--retry', '--generate'])
def test_no_execution_cli(flag):
    with pytest.raises(SystemExit) as error:
        subject.main([flag])
    assert error.value.code == 2


@pytest.fixture(scope='module')
def real_packet():
    if os.environ.get('NATURAL_10K_SECOND_UNIT_EVIDENCE') != '1':
        pytest.skip('opt-in private accepted first-unit evidence')
    return subject.prepare()


def test_real_request_is_bound_to_current_unit_and_reports_missing_hints(real_packet):
    summary = real_packet['summary']
    assert summary['accepted_units'] == 1 and summary['source_range'] == [19, 50]
    assert summary['source_paragraphs'] == 32 and summary['normalized_chars'] == 1986
    assert summary['context_chars'] == 3960 and summary['context_paragraphs'] == 17
    assert summary['identity_hints'] == 0 and summary['omitted_identity_hints'] == 5
    assert summary['omitted_prior_paragraphs'] == 2
    assert summary['new_model_calls'] == 0 and summary['new_accounted_micro_cny'] == 0
    assert summary['request_sha256'] == fingerprint(real_packet['request'])
    assert summary['transport_preview_sha256'] == fingerprint(real_packet['transport_preview'])
    assert len(real_packet['guarded_sha256']) == 96
    payload = json.loads(real_packet['request']['messages'][1]['content'])
    assert {s['paragraph_index'] for s in payload['source_spans']} == set(range(19, 51))
    assert all(s['paragraph_index'] < 19 for s in payload['prior_chapter_context']['source_excerpts'])
    assert all(set(c) == {'span_id', 'paragraph_index', 'quote', 'start', 'end', 'scope'}
               for item in real_packet['review_checklist'] for c in item['citations'])
    assert real_packet['identity_decisions'] is None
    assert not real_packet['reviewer_checklist_sent_to_model']
    assert all(item['review_instruction'] not in json.dumps(real_packet['request'], ensure_ascii=False)
               for item in real_packet['review_checklist'])
    run, _, _ = subject.load_parent()
    for item in real_packet['review_checklist']:
        for cite in item['citations']:
            span = next(s for s in run._spans if s.id == cite['span_id'])
            assert span.normalized_text[cite['start']:cite['end']] == cite['quote']
    subject.check_guards(real_packet['guarded_sha256'])


def test_saved_readback_no_overwrite_and_parent_unchanged(real_packet, tmp_path):
    directory = tmp_path / 'unit-one-preparation'
    value = subject.save(directory)
    assert value == subject.verify_saved(directory)
    assert value['readback'] == 'PASS_NO_CALLS_NO_MUTATION'
    with pytest.raises(FileExistsError):
        subject.save(directory)
    assert {p.name for p in directory.iterdir()} == {'preparation.json', 'receipt.json'}
    subject.check_guards(real_packet['guarded_sha256'])


@pytest.mark.parametrize('damage', ['request', 'checklist', 'receipt', 'extra', 'permission'])
def test_saved_packet_tampering_cannot_be_accepted(real_packet, tmp_path, damage):
    directory = tmp_path / 'damaged-test-packet'
    subject.save(directory)
    if damage == 'extra':
        (directory / 'extra.json').write_text('{}')
    elif damage == 'permission':
        (directory / 'receipt.json').chmod(0o644)
    elif damage == 'receipt':
        value = subject.read(directory / 'receipt.json')
        value['new_model_calls'] = 1
        (directory / 'receipt.json').write_text(json.dumps(value))
    else:
        value = subject.read(directory / 'preparation.json')
        if damage == 'request':
            value['request']['messages'][1]['content'] = '{}'
            value['summary']['request_sha256'] = fingerprint(value['request'])
        else:
            value['review_checklist'][0]['citations'][0]['quote'] = '篡改'
        (directory / 'preparation.json').write_text(json.dumps(value, ensure_ascii=False))
    with pytest.raises(ValueError):
        subject.verify_saved(directory)
    subject.check_guards(real_packet['guarded_sha256'])
