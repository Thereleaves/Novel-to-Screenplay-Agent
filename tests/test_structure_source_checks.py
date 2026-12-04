"""Authored cross-text controls for lexical risks and bounded orchestration.

These are development fixtures, not a held-out literary-quality evaluation.
"""
import asyncio
import json
import os
from copy import deepcopy

import pytest

from packages.agent.chapter_analysis import ChapterAnalysisSession
from packages.agent.state import AgentState
from packages.agent.structure_review import StructureReviewSnapshot
from packages.agent.vs1a import VS1AExecutionError
from packages.domain import SourceSpan
from scripts import structure_source_checks as subject


@pytest.fixture(autouse=True)
def forbid_online_provider(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError('NO_LIVE_MODEL_IN_THIS_TEST_SUITE')
    monkeypatch.setattr('packages.infra.llm.DeepSeekProvider.__init__', forbidden)


def source(texts):
    return [SourceSpan(id=f'src:checks:0:{i}', document_id='checks', chapter_index=0,
        paragraph_index=i, original_text=text, normalized_text=text) for i, text in enumerate(texts)]


def review(texts, *, names=('林夏',), location=None, time='UNKNOWN', summary='人物交谈。', beats=None):
    spans = source(texts)
    return StructureReviewSnapshot(project_id='checks', chapter_id='chapter:checks:0001', source_spans=spans,
        raw={'characters': [{'mention': name, 'aliases': [], 'traits': [], 'confidence': 0.95,
                             'evidence_span_ids': [spans[0].id]} for name in names],
             'scenes': [{'start_span_id': spans[0].id, 'end_span_id': spans[-1].id,
                         'location': location, 'time_of_day': time, 'summary': summary,
                         'beats': beats or [], 'cast_mentions': list(names),
                         'confidence': 0.95, 'evidence_span_ids': [s.id for s in spans]}]})


def codes(snapshot):
    return {r['code'] for r in subject.inspect_structure(snapshot)['risks']}


def test_location_risk_binds_source_without_changing_original():
    value = review(['林夏先在书铺碰面，后来到客厅交谈。'], location='书铺的客厅')
    before = deepcopy(value.model_dump())
    report = subject.inspect_structure(value)
    assert codes(value) == {'LOCATION_LITERAL_ANCHOR_MISSING'}
    assert value.model_dump() == before
    assert not report['semantic_fidelity_certified']
    assert report['status'] == 'REVIEW_REQUIRED'
    for risk in report['risks']:
        for cite in risk['citations']:
            span = next(s for s in value.source_spans if s.id == cite['span_id'])
            assert span.normalized_text[cite['start']:cite['end']] == cite['quote']


@pytest.mark.parametrize('time,text', [('DAY', '上午，赵宁到了办公室。'), ('NIGHT', '深夜，赵宁到了办公室。'),
    ('DAWN', '拂晓，赵宁到了办公室。'), ('DUSK', '黄昏，赵宁到了办公室。'),
    ('NIGHT', 'At midnight, Zhao entered the office.')])
def test_explicit_time_controls(time, text):
    name = 'Zhao' if 'Zhao' in text else '赵宁'
    assert not subject.inspect_structure(review([text], names=(name,), time=time))['risks']


@pytest.mark.parametrize('text', ['许岚说：“晚上再来。”', '许岚听见天真的孩子在隔壁玩。',
                                  'Xu describes a nightmare.'])
def test_quote_only_or_accidental_words_do_not_prove_scene_time(text):
    name = 'Xu' if 'Xu' in text else '许岚'
    assert 'TIME_EXPLICIT_ANCHOR_MISSING' in codes(review([text], names=(name,), time='NIGHT'))


@pytest.mark.parametrize('quote', ['“房东已经走了。”', '“房东，请坐。”'])
def test_only_quoted_names_are_reviewed_not_automatically_deleted(quote):
    value = review(['李冬说：' + quote], names=('李冬', '房东'))
    assert 'CAST_ONLY_IN_QUOTES' in codes(value)
    assert value.raw.scenes[0].cast_mentions == ['李冬', '房东']


def test_name_outside_quote_or_alias_is_not_flagged_as_quote_only():
    value = review(['陈旭坐在门边，李冬说：“房东，请坐。”'], names=('李冬', '房东'))
    value.raw.characters[1].aliases = ['陈旭']
    assert 'CAST_ONLY_IN_QUOTES' not in codes(value)


def test_pronoun_and_broken_quotes_abstain_from_identity_claims():
    assert 'CAST_LITERAL_ANCHOR_MISSING' in codes(review(['她坐在门边。']))
    result = subject.inspect_structure(review(['林夏说：“她来了。']))
    assert {r['code'] for r in result['risks']} == {'QUOTE_SCOPE_UNRESOLVED'}


@pytest.mark.parametrize('field', ['summary', 'beat'])
def test_modality_loss_in_both_supported_fields(field):
    kwargs = {'summary': '她不介意。'} if field == 'summary' else {'beats': ['她不介意。']}
    value = review(['林夏似乎并不介意。'], **kwargs)
    assert 'MODALITY_POSSIBLY_DROPPED' in codes(value)
    assert 'MODALITY_POSSIBLY_DROPPED' not in codes(review(
        ['林夏似乎并不介意。'], summary='林夏似乎不介意。'))


def test_quoted_uncertainty_is_not_promoted_into_narrator_uncertainty():
    assert 'MODALITY_POSSIBLY_DROPPED' not in codes(review(
        ['林夏说：“可能赶不上了。”'], summary='林夏说赶不上了。'))


def test_report_is_deterministic_and_changes_when_source_or_candidate_changes():
    value = review(['林夏到了图书馆。'], location='图书馆')
    first = subject.inspect_structure(value)
    assert first == subject.inspect_structure(value)
    value.raw.scenes[0].location = '资料室'
    assert first['report_sha256'] != subject.inspect_structure(value)['report_sha256']


@pytest.mark.parametrize('marker', ['第二天', '第三天', '次日', '翌日', '数日后', '几天后'])
def test_scene_day_transition_requires_review_with_exact_citation(marker):
    value = review(['林夏回到家中。', f'{marker}林夏再去书铺。'])
    before = value.model_dump()
    risks = [r for r in subject.inspect_structure(value)['risks']
             if r['code'] == 'SCENE_DAY_TRANSITION_REVIEW']
    assert len(risks) == 1
    cite = risks[0]['citations'][0]
    assert cite['quote'] == f'{marker}林夏再去书铺'
    assert value.source_spans[1].normalized_text[cite['start']:cite['end']] == cite['quote']
    assert not risks[0]['semantic_error_certified']
    assert value.model_dump() == before


@pytest.mark.parametrize('texts', [
    ['次日林夏到书铺。'], ['第三天林夏到书铺。', '林夏坐下。'],
    ['林夏说：“第二天我会再来。”'], ['林夏回家。她说：“次日我再来。”'],
    ['林夏回家。如果第二天下雨就不去了。'], ['林夏回家。她盼望第二天的会面。'],
    ['林夏说：“第二天我会再来。'],
])
def test_transition_check_does_not_split_initial_time_dialogue_or_hypothetical(texts):
    assert 'SCENE_DAY_TRANSITION_REVIEW' not in codes(review(texts))


class Responses:
    def __init__(self, modes):
        self.modes = iter(modes)
        self.calls = []

    async def generate_json(self, **kwargs):
        self.calls.append(deepcopy({k: v for k, v in kwargs.items() if k not in {'response_model', 'trace'}}))
        if kwargs['stage'] == 'ATTRIBUTE_DIALOGUE':
            return kwargs['response_model'].model_validate({'lines': []})
        mode = next(self.modes)
        if mode == 'cancel':
            raise asyncio.CancelledError
        if mode == 'fail':
            raise RuntimeError('synthetic transport error')
        payload = json.loads(kwargs['messages'][1]['content'])
        sid = payload['source_spans'][0]['id']
        bad = mode in {'bad', 'bad_metadata'}
        value = review([payload['source_spans'][0]['normalized_text']],
            names=('林夏', '房东'), location='书铺的客厅' if bad else '书房',
            time='DAY' if bad else 'UNKNOWN',
            beats=['她不介意。'] if bad else ['她似乎并不介意。']).raw.model_dump(mode='json')
        for char in value['characters']:
            char['evidence_span_ids'] = [sid]
        for scene in value['scenes']:
            scene.update(start_span_id=sid, end_span_id=sid, evidence_span_ids=[sid])
            if mode != 'bad':
                scene['cast_mentions'] = ['林夏']
        if mode == 'invalid':
            value['scenes'][0]['end_span_id'] = 'src:checks:0:999'
        return kwargs['response_model'].model_validate(value)


@pytest.mark.parametrize('fails', [False, True])
async def test_adapter_forwards_actual_logger_records_even_on_failure_without_duplicates(fails):
    from packages.infra.llm import LLMCallLogger, LLMCallRecord

    class LoggedResponse(Responses):
        def __init__(self):
            super().__init__(['good'])
            self.logger = LLMCallLogger()

        async def generate_json(self, **kwargs):
            record = LLMCallRecord(stage='EXTRACT_STRUCTURE', model='synthetic', model_tier='FAST',
                prompt_tokens=11, completion_tokens=7, total_tokens=18, latency_ms=2, ok=not fails)
            self.logger.log(record)
            if not fails:
                kwargs['trace'].append(record)  # Some Providers already populate the trace.
            else:
                raise RuntimeError('synthetic failure with real logger record')
            return await super().generate_json(**kwargs)

    provider, trace = LoggedResponse(), []
    adapter = subject._StructureAttempt(provider)
    kwargs = {'stage': 'EXTRACT_STRUCTURE', 'response_model': subject.RawStoryStructure,
        'prompt_version': 'synthetic@v1', 'trace': trace,
        'messages': [{'role': 'system', 'content': 'synthetic'},
            {'role': 'user', 'content': json.dumps({'source_spans': [
            {'id': 'src:checks:0:0', 'normalized_text': '林夏在书房等候。'}]})}]}
    if fails:
        with pytest.raises(RuntimeError, match='synthetic failure'):
            await adapter.generate_json(**kwargs)
    else:
        await adapter.generate_json(**kwargs)
    assert trace == provider.logger.records and len(trace) == 1
    assert trace[0].total_tokens == 18 and trace[0].ok is not fails
    assert adapter.calls[0]['status'] == ('FAILED_OR_CANCELLED' if fails else 'RETURNED')


def session(*, policy=True):
    return ChapterAnalysisSession(source(['林夏在书房等候。她似乎并不介意。林夏说：“房东还没来。”']),
        state=AgentState(project_id='checks', run_id='run:checks', source_artifact_id='source:checks:1'),
        require_structure_review=policy)


async def test_bounded_retry_preserves_parent_source_and_both_model_responses():
    run, provider = session(), Responses(['bad_metadata', 'good'])
    original = deepcopy(run.checkpoint())
    result = await subject.checked_analyze(run, provider, max_structure_calls=2)
    assert run.checkpoint() == original
    assert len(provider.calls) == len(result.attempts) == 2
    assert result.attempts[0]['report']['status'] == 'REVIEW_REQUIRED'
    assert result.report()['status'] == 'NO_CONFIGURED_RISKS_DETECTED'
    assert result.attempts[0]['call']['raw_response']['scenes'][0]['location'] == '书铺的客厅'
    assert result.attempts[1]['call']['raw_response']['scenes'][0]['location'] == '书房'
    old, new = [json.loads(call['messages'][1]['content']) for call in provider.calls]
    assert old['source_spans'] == new['source_spans']
    assert 'structure_source_feedback' not in old and 'structure_source_feedback' in new
    assert provider.calls[1]['prompt_version'].endswith('+structure-source-recheck@v0.1')
    assert result.session.snapshot()['accepted_structure'] == run.snapshot()['accepted_structure']
    assert result.session.snapshot()['receipts'] == []
    await subject.checked_continue(result, provider, expected_report_sha256=result.report()['report_sha256'])
    assert [call['stage'] for call in provider.calls] == ['EXTRACT_STRUCTURE', 'EXTRACT_STRUCTURE', 'ATTRIBUTE_DIALOGUE']


@pytest.mark.parametrize('count', [1, 2])
async def test_remaining_risks_block_before_attribution_and_never_loop(count):
    provider = Responses(['bad'] * count)
    result = await subject.checked_analyze(session(), provider, max_structure_calls=count)
    assert len(result.attempts) == len(provider.calls) == count
    with pytest.raises(ValueError, match='STRUCTURE_SOURCE_REVIEW_REQUIRED'):
        await subject.checked_continue(result, provider, expected_report_sha256=result.report()['report_sha256'])
    assert len(provider.calls) == count


async def test_default_has_no_extra_structure_request_and_large_feedback_is_not_truncated(monkeypatch):
    provider = Responses(['bad'])
    result = await subject.checked_analyze(session(), provider)
    assert len(provider.calls) == 1
    monkeypatch.setattr(subject, 'MAX_FEEDBACK_CHARS', 1)
    provider = Responses(['bad'])
    result = await subject.checked_analyze(session(), provider, max_structure_calls=2)
    assert len(provider.calls) == 1 and result.attempts[0]['recheck_skipped'] == 'FEEDBACK_INPUT_LIMIT'


async def test_recheck_cannot_pass_by_deleting_a_questionable_cast_member():
    provider = Responses(['bad', 'good'])
    result = await subject.checked_analyze(session(), provider, max_structure_calls=2)
    assert any(r['code'] == 'RECHECK_CAST_REMOVAL_REQUIRES_REVIEW' for r in result.report()['risks'])
    with pytest.raises(ValueError, match='STRUCTURE_SOURCE_REVIEW_REQUIRED'):
        await subject.checked_continue(result, provider, expected_report_sha256=result.report()['report_sha256'])
    assert len(provider.calls) == 2


@pytest.mark.parametrize('mode', ['fail', 'invalid', 'cancel'])
async def test_technical_failure_or_cancellation_never_spends_a_second_logical_request(mode):
    run, provider = session(), Responses([mode, 'good'])
    original = deepcopy(run.checkpoint())
    with pytest.raises(asyncio.CancelledError if mode == 'cancel' else VS1AExecutionError):
        await subject.checked_analyze(run, provider, max_structure_calls=2)
    assert run.checkpoint() == original and len(provider.calls) == 1


@pytest.mark.parametrize('limit', [0, 3, True, None])
async def test_invalid_call_limit_rejected_before_provider(limit):
    provider = Responses([])
    with pytest.raises(ValueError, match='ONE_OR_TWO'):
        await subject.checked_analyze(session(), provider, max_structure_calls=limit)
    assert not provider.calls


async def test_stale_report_and_missing_structure_first_policy_rejected():
    provider = Responses(['good'])
    with pytest.raises(ValueError, match='READY_STRUCTURE_FIRST'):
        await subject.checked_analyze(session(policy=False), provider)
    assert provider.calls == []
    result = await subject.checked_analyze(session(), provider)
    with pytest.raises(ValueError, match='STALE_STRUCTURE_SOURCE_REPORT'):
        await subject.checked_continue(result, provider, expected_report_sha256='0' * 64)
    assert len(provider.calls) == 1
    old_report = result.report()['report_sha256']
    result.session._state.progress = 0.5  # Simulate a changed session after an operator read its report.
    with pytest.raises(ValueError, match='STALE_STRUCTURE_SOURCE_REPORT'):
        await subject.checked_continue(result, provider, expected_report_sha256=old_report)
    assert len(provider.calls) == 1


async def test_recheck_preserves_prior_context_in_a_later_capacity_unit():
    texts = ['林夏在书房等候。她似乎并不介意。林夏说：“房东还没来。”'] * 2
    run = ChapterAnalysisSession(source(texts), state=AgentState(project_id='checks', run_id='run:checks',
        source_artifact_id='source:checks:1'), require_structure_review=True,
        split_long_chapters=True, max_chapter_chars=len(texts[0]) + 1)
    first = Responses(['good'])
    value = await run.analyze_next(first)
    value = await run.continue_current(first, expected_fingerprint=value['fingerprint'])
    run.accept_current({c['id']: None for c in value['candidate']['story_structure']['characters']},
                       expected_fingerprint=value['fingerprint'])
    before = deepcopy(run.checkpoint())
    provider = Responses(['bad_metadata', 'good'])
    result = await subject.checked_analyze(run, provider, max_structure_calls=2)
    payloads = [json.loads(c['messages'][1]['content']) for c in provider.calls]
    assert payloads[0]['prior_chapter_context'] == payloads[1]['prior_chapter_context']
    assert [s['id'] for s in payloads[1]['source_spans']] == ['src:checks:0:1']
    assert [s['span_id'] for s in payloads[1]['prior_chapter_context']['source_excerpts']] == ['src:checks:0:0']
    assert '+chapter-context@v0.3-units+' in provider.calls[1]['prompt_version']
    assert run.checkpoint() == before and result.session.snapshot()['analysis_units']['accepted_units'] == 1


async def test_cli_exports_private_report_once_without_changing_checkpoint(tmp_path, capsys):
    from packages.storage.chapter_checkpoints import ChapterCheckpointStore

    result = await subject.checked_analyze(session(), Responses(['good']))
    store = ChapterCheckpointStore(tmp_path / 'chapter.sqlite')
    store.save(result.session, expected_revision=0, request_id='synthetic-import')
    before = store.path.read_bytes()
    args = ['--checkpoint', str(store.path), '--project-id', 'checks', '--run-id', 'run:checks',
            '--source-sha256', result.session.snapshot()['source_sha256']]
    subject.main(args)
    assert json.loads(capsys.readouterr().out)['new_model_calls'] == 0
    output = tmp_path / 'report.json'
    subject.main([*args, '--output', str(output)])
    capsys.readouterr()
    assert output.stat().st_mode & 0o777 == 0o600
    assert json.loads(output.read_text())['report'] == result.report()
    with pytest.raises(FileExistsError):
        subject.main([*args, '--output', str(output)])
    assert store.path.read_bytes() == before


def test_private_real_candidate_detects_known_risks_and_discloses_lexical_false_positives():
    if os.environ.get('STRUCTURE_SOURCE_CHECKS_REAL_EVIDENCE') != '1':
        pytest.skip('opt-in previous real structure response; no new calls')
    from packages.storage.chapter_checkpoints import ChapterCheckpointStore
    from scripts.run_natural_10k_second_unit import OUTPUT, inspect_saved, load_store, prepare, read

    _, packet = prepare()
    inspect_saved(OUTPUT, packet)
    run, _ = load_store(ChapterCheckpointStore(OUTPUT / 'chapters.sqlite', read_only=True), packet)
    before = deepcopy(run.checkpoint())
    result = subject.inspect_session(run)
    found = {r['code'] for r in result['risks']}
    assert {'LOCATION_LITERAL_ANCHOR_MISSING', 'TIME_EXPLICIT_ANCHOR_MISSING',
            'CAST_ONLY_IN_QUOTES', 'MODALITY_POSSIBLY_DROPPED'} <= found
    cast = [r['candidate_value'] for r in result['risks'] if r['code'] == 'CAST_ONLY_IN_QUOTES']
    assert {'房主人', '大良', '二良'} <= set(cast)  # Both real risks and plausible on-scene vocatives.
    assert not result['semantic_fidelity_certified']
    assert run.checkpoint() == before
    assert read(OUTPUT / 'STOP.json')['retry_allowed'] is False
