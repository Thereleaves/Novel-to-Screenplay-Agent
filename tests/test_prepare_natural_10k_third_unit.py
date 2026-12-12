"""Free follow-up previews preserve parents and never grant real-model authority."""
import json
import os
from copy import deepcopy

import pytest

from packages.agent.chapter_analysis import fingerprint
from packages.agent.chapter_context import ContextualAnalysisProvider
from packages.agent.vs1a import VS1AExecutionError
from packages.prompts import structure_extract_v0_1 as prompt
from scripts import prepare_analysis_unit_request as common
from scripts import prepare_natural_10k_third_unit as subject
from tests.agent.test_chapter_analysis import ChapterProvider
from tests.agent.test_chapter_units import session, spans


@pytest.fixture(autouse=True)
def forbid_online(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError('NO_ONLINE_PROVIDER_OR_HTTP')
    monkeypatch.setattr('packages.infra.llm.DeepSeekProvider.__init__', forbidden)
    monkeypatch.setattr('httpx.AsyncClient.send', forbidden)


async def ready_parent(accepted=2, total=7, *, policy=True, structure=True):
    run = session(spans(['苏晚说：“我记住了。”'] * total), require_structure_review=structure)
    provider = ChapterProvider()
    for index in range(accepted):
        value = await run.analyze_next(provider)
        if structure:
            value = await run.continue_current(provider, expected_fingerprint=value['fingerprint'])
        run.accept_current({'char:book:0001': 'char:book:0001' if index else None},
                           expected_fingerprint=value['fingerprint'])
    if policy:
        run.enable_source_checks(expected_fingerprint=run.snapshot()['fingerprint'])
    return run


@pytest.mark.asyncio
@pytest.mark.parametrize('accepted,total', [(1, 4), (2, 7), (3, 5)])
async def test_generic_capture_exact_source_context_schema_without_parent_mutation(accepted, total):
    run = await ready_parent(accepted, total)
    original = deepcopy(run.checkpoint())
    request = await common.capture_request(run, unit_index=accepted, total_units=total)
    assert run.checkpoint() == original
    assert request['stage'] == 'EXTRACT_STRUCTURE'
    assert request['prompt_version'] == f'structure_extract@{prompt.PROMPT_VERSION}+chapter-context@v0.3-units'
    assert request['response_schema']['title'] == 'RawStoryStructure'
    payload = json.loads(request['messages'][1]['content'])
    assert [s['paragraph_index'] for s in payload['source_spans']] == [accepted]
    assert {s['paragraph_index'] for s in payload['prior_chapter_context']['source_excerpts']} == set(range(accepted))
    assert payload['local_canon'] == {'alias_remaps': [], 'characters': []}
    assert f'src:book:0:{accepted+1}' not in json.dumps(request)
    assert request == await common.capture_request(run, unit_index=accepted, total_units=total)
    assert run.checkpoint() == original
    inventory = common.context_inventory(run, payload['prior_chapter_context'])
    assert inventory['omitted_project_character_ids'] == inventory['omitted_prior_span_ids'] == []
    assert inventory['context_paragraphs'] == accepted and inventory['identity_hints'] == 1


@pytest.mark.asyncio
@pytest.mark.parametrize('state', ['candidate', 'failure', 'no_policy', 'wrong_unit', 'no_structure',
                                  'generation_attempted', 'busy', 'future_policy'])
async def test_unready_parents_rejected_without_advancing(state):
    run = await ready_parent(policy=state not in {'no_policy', 'no_structure'},
                             structure=state != 'no_structure')
    if state == 'candidate':
        await run.analyze_next(ChapterProvider())
    elif state == 'failure':
        with pytest.raises(VS1AExecutionError):
            await run.analyze_next(ChapterProvider(fail=True))
    elif state == 'wrong_unit':
        run = await ready_parent(accepted=1)
    elif state == 'generation_attempted':
        run._generation_attempted = True
    elif state == 'busy':
        run._busy = True
    elif state == 'future_policy':
        run._source_checks_from_unit = 3
    original = deepcopy(run.snapshot())
    with pytest.raises(ValueError, match='GUARDED_FOLLOWUP_UNIT_PARENT_REQUIRED'):
        await common.capture_request(run, unit_index=2, total_units=7)
    assert run.snapshot() == original


@pytest.mark.asyncio
@pytest.mark.parametrize('index,total', [(True, 7), (2, True), (0, 7), (2, 2), (2, 6)])
async def test_invalid_requested_boundary_fails_closed(index, total):
    run = await ready_parent()
    with pytest.raises(ValueError, match='GUARDED_FOLLOWUP_UNIT_PARENT_REQUIRED'):
        await common.capture_request(run, unit_index=index, total_units=total)


@pytest.mark.asyncio
@pytest.mark.parametrize('damage', ['future_source', 'source_text', 'reviewer_answer', 'system', 'canon'])
async def test_modified_requests_or_leaked_answers_are_not_prepared(monkeypatch, damage):
    run = await ready_parent()
    before = deepcopy(run.checkpoint())
    build = prompt.build_messages

    def changed(source):
        messages = build(source)
        payload = json.loads(messages[1]['content'])
        if damage == 'future_source':
            payload['source_spans'].append(prompt.build_payload([run._spans[3]])['source_spans'][0])
        elif damage == 'source_text':
            payload['source_spans'][0]['normalized_text'] = '改写原文'
        elif damage == 'reviewer_answer':
            payload['expected_identity_decisions'] = {'new-person': None}
        elif damage == 'canon':
            payload['local_canon']['characters'] = [{'name': '预先指定人物'}]
        else:
            messages[0]['content'] += '\n额外复核答案'
        messages[1]['content'] = json.dumps(payload, ensure_ascii=False)
        return messages

    monkeypatch.setattr(prompt, 'build_messages', changed)
    with pytest.raises(ValueError, match='FOLLOWUP_ANALYSIS_REQUEST_SCOPE_CHANGED'):
        await common.capture_request(run, unit_index=2, total_units=7)
    assert run.checkpoint() == before


@pytest.mark.asyncio
async def test_context_injection_is_rejected_even_if_current_source_unchanged(monkeypatch):
    run = await ready_parent()
    before = deepcopy(run.checkpoint())
    generate = ContextualAnalysisProvider.generate_json

    async def changed(self, **kwargs):
        self.context['source_excerpts'].append({'span_id': run._spans[3].id, 'text': 'future'})
        return await generate(self, **kwargs)

    monkeypatch.setattr(ContextualAnalysisProvider, 'generate_json', changed)
    with pytest.raises(ValueError, match='FOLLOWUP_ANALYSIS_REQUEST_SCOPE_CHANGED'):
        await common.capture_request(run, unit_index=2, total_units=7)
    assert run.checkpoint() == before


@pytest.mark.asyncio
async def test_context_inventory_rejects_unsupported_context():
    run = await ready_parent()
    context = run._context(None).context
    context['omitted_characters'] += 1
    with pytest.raises(ValueError, match='FOLLOWUP_CONTEXT_NOT_ACCEPTED_SOURCE_BOUND'):
        common.context_inventory(run, context)


@pytest.mark.parametrize('flag', ['--execute', '--allow-real', '--budget', '--retry', '--generate', '--accept'])
def test_no_real_execution_or_acceptance_cli(flag):
    with pytest.raises(SystemExit) as error:
        subject.main([flag])
    assert error.value.code == 2


def test_changed_parent_report_rejected_before_directory_creation(monkeypatch, tmp_path):
    monkeypatch.setattr(subject, 'PARENT_REPORT_SHA', '0' * 64)
    directory = tmp_path / 'must-not-exist'
    with pytest.raises(ValueError, match='PARENT_EVIDENCE_CHANGED'):
        subject.save(directory)
    assert not directory.exists()


@pytest.fixture(scope='module')
def real_packet():
    if os.environ.get('NATURAL_10K_THIRD_UNIT_EVIDENCE') != '1':
        pytest.skip('opt-in private accepted second-unit evidence')
    return subject.prepare()


def test_real_preparation_exact_scope_omissions_citations_no_answers(real_packet):
    summary = real_packet['summary']
    assert summary['accepted_units'] == summary['unit_index'] == 2
    assert summary['source_range'] == [51, 80] and summary['source_paragraphs'] == 30
    assert summary['normalized_chars'] == 1949
    assert summary['context_chars'] <= 4000
    assert summary['identity_hints'] == 0 and summary['omitted_identity_hints'] == 10
    assert summary['omitted_prior_paragraphs'] == 28 and summary['context_paragraphs'] == 23
    assert summary['checklist_items'] == 12
    assert not summary['paid_authority'] and summary['identity_decisions'] is None
    assert summary['new_model_calls'] == summary['new_accounted_micro_cny'] == 0
    assert summary['accounted_micro_cny'] == 5939492
    assert summary['parent_checkpoint_sha256'] == subject.PARENT_CHECKPOINT
    assert summary['request_sha256'] == fingerprint(real_packet['request'])
    assert summary['transport_preview_sha256'] == fingerprint(real_packet['transport_preview'])
    inventory = real_packet['context_inventory']
    assert inventory['last_scene_source_range'] == {
        'chapter_index': 0, 'start_paragraph_index': 36, 'end_paragraph_index': 50,
        'adjacent_same_chapter': True}
    assert len(inventory['identity_roster_not_sent_to_model']) == 10
    assert inventory['accepted_prior_paragraphs'] == 51
    payload = json.loads(real_packet['request']['messages'][1]['content'])
    assert [s['paragraph_index'] for s in payload['source_spans']] == list(range(51, 81))
    assert max(s['paragraph_index'] for s in payload['prior_chapter_context']['source_excerpts']) == 50
    run, _, _ = subject.load_parent()
    outgoing = json.dumps(real_packet['request'], ensure_ascii=False)
    for item in real_packet['review_checklist']:
        assert item['review_instruction'] not in outgoing
        for cite in item['citations']:
            span = next(s for s in run._spans if s.id == cite['span_id'])
            assert span.normalized_text[cite['start']:cite['end']] == cite['quote']
            assert span.paragraph_index <= 80
    assert not real_packet['reviewer_checklist_sent_to_model']
    subject.check_guards(real_packet['guarded_sha256'])


def test_save_reopen_no_overwrite_parent_unchanged(real_packet, tmp_path):
    directory = tmp_path / 'private-third-unit'
    value = subject.save(directory)
    assert value['readback'] == 'PASS_NO_CALLS_NO_MUTATION'
    assert value == subject.verify_saved(directory)
    assert {p.name for p in directory.iterdir()} == {'preparation.json', 'receipt.json'}
    with pytest.raises(FileExistsError):
        subject.save(directory)
    subject.check_guards(real_packet['guarded_sha256'])


@pytest.mark.parametrize('damage', ['request', 'checklist', 'identity', 'receipt', 'extra', 'permission', 'symlink'])
def test_saved_changes_rejected_even_with_updated_outer_hash(real_packet, tmp_path, monkeypatch, damage):
    # Reuse a fully verified immutable parent packet for adversarial local-file tests.
    monkeypatch.setattr(subject, 'prepare', lambda: deepcopy(real_packet))
    directory = tmp_path / 'tampered-third-unit'
    subject.save(directory)
    if damage == 'extra':
        (directory / 'extra.json').write_text('{}')
    elif damage == 'permission':
        (directory / 'receipt.json').chmod(0o644)
    elif damage == 'symlink':
        original = directory / 'receipt.json'
        moved = tmp_path / 'moved-receipt.json'
        original.rename(moved)
        original.symlink_to(moved)
    elif damage == 'receipt':
        value = subject.read(directory / 'receipt.json')
        value['new_model_calls'] = 1
        (directory / 'receipt.json').write_text(json.dumps(value))
    else:
        value = subject.read(directory / 'preparation.json')
        if damage == 'request':
            value['request']['messages'][1]['content'] = '{}'
            value['summary']['request_sha256'] = fingerprint(value['request'])
        elif damage == 'checklist':
            value['review_checklist'][0]['citations'][0]['quote'] = '篡改'
        else:
            value['summary']['identity_decisions'] = {'char:unknown:0001': 'char:unknown:0001'}
        (directory / 'preparation.json').write_text(json.dumps(value, ensure_ascii=False))
        receipt = subject.read(directory / 'receipt.json')
        receipt['preparation_sha256'] = subject.sha(directory / 'preparation.json')
        (directory / 'receipt.json').write_text(json.dumps(receipt))
    with pytest.raises(ValueError):
        subject.verify_saved(directory)
    subject.check_guards(real_packet['guarded_sha256'])
