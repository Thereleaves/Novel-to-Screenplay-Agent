from copy import deepcopy

import pytest

from packages.agent.chapter_analysis import ChapterAnalysisSession, fingerprint
from packages.agent.dialogue_form_review import DialogueFormDecision, apply_non_spoken_reference
from tests.agent.test_chapter_analysis import ChapterProvider, session


def decision(run):
    line = run._candidate.story_structure.dialogues[0]
    spans = {s.id: s for s in run._current_source()[0]}
    return {'review_id': line.id, 'decision_id': 'form:1',
        'expected_line_sha256': fingerprint(line.model_dump(mode='json')),
        'target_form': 'NON_SPOKEN_REFERENCE', 'reviewer': 'AGENT',
        'reason': '测试显式非口播来源复核；引文身份由审阅者判断，不是自动语义认证。',
        'citations': [{'span_id': sid, 'quote': spans[sid].normalized_text} for sid in line.source_span_ids]}


@pytest.mark.asyncio
@pytest.mark.parametrize('low', [True, False])
async def test_form_review_retains_original_and_restores_through_acceptance(low):
    run = session()
    await run.analyze_next(ChapterProvider(low_dialogue=low))
    before = deepcopy(run._candidate.dialogue_results)
    line = deepcopy(run._candidate.story_structure.dialogues[0])
    value = decision(run)
    run.review_dialogue_form(decision=value, expected_fingerprint=run.snapshot()['fingerprint'])
    assert run._candidate.dialogue_results == before
    after = run._candidate.story_structure.dialogues[0]
    assert after.speaker_type.value == 'NARRATOR' and after.speaker_id is None
    assert (after.text, after.source_span_ids, after.confidence) == (line.text, line.source_span_ids, line.confidence)
    run = ChapterAnalysisSession.from_checkpoint(run.checkpoint())
    run.accept_current({'char:book:0001': None}, expected_fingerprint=run.snapshot()['fingerprint'])
    assert ChapterAnalysisSession.from_checkpoint(run.checkpoint()).snapshot() == run.snapshot()


@pytest.mark.asyncio
@pytest.mark.parametrize('change', ['fingerprint', 'line', 'quote', 'type', 'extra', 'reason'])
async def test_form_review_invalid_input_is_atomic(change):
    run = session()
    await run.analyze_next(ChapterProvider())
    value = decision(run)
    if change == 'fingerprint':
        value['expected_line_sha256'] = '0' * 64
    elif change == 'line':
        value['review_id'] = 'foreign'
    elif change == 'quote':
        value['citations'][0]['quote'] = '编造'
    elif change == 'type':
        value['target_form'] = 'CHARACTER'
    elif change == 'extra':
        value['confidence'] = 1.0
    else:
        value['reason'] = '短'
    before = run.checkpoint()
    with pytest.raises(ValueError):
        run.review_dialogue_form(decision=value, expected_fingerprint=run.snapshot()['fingerprint'])
    assert before == run.checkpoint()


@pytest.mark.asyncio
async def test_detached_preview_matches_runtime_without_mutation():
    run = session()
    await run.analyze_next(ChapterProvider(low_dialogue=True))
    value = decision(run)
    before = run.checkpoint()
    line = run._candidate.story_structure.dialogues[0]
    preview = apply_non_spoken_reference(line, run._current_source()[0], DialogueFormDecision.model_validate(value))
    assert run.checkpoint() == before
    assert preview is not line
    run.review_dialogue_form(decision=value, expected_fingerprint=run.snapshot()['fingerprint'])
    assert preview == run._candidate.story_structure.dialogues[0]
    assert ChapterAnalysisSession.from_checkpoint(run.checkpoint()).snapshot() == run.snapshot()


@pytest.mark.asyncio
@pytest.mark.parametrize('change', ['missing_source', 'duplicate_source', 'wrong_quote', 'stale_line'])
async def test_detached_preview_rejects_unbound_evidence(change):
    run = session()
    await run.analyze_next(ChapterProvider())
    line = run._candidate.story_structure.dialogues[0]
    spans = run._current_source()[0]
    value = decision(run)
    if change == 'missing_source':
        spans = []
    elif change == 'duplicate_source':
        spans = [*spans, spans[0]]
    elif change == 'wrong_quote':
        value['citations'][0]['quote'] = '不是原文'
    else:
        value['expected_line_sha256'] = '0' * 64
    before = run.checkpoint()
    with pytest.raises(ValueError):
        apply_non_spoken_reference(line, spans, DialogueFormDecision.model_validate(value))
    assert run.checkpoint() == before
