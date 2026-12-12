from copy import deepcopy

import pytest

from packages.agent.chapter_analysis import ChapterAnalysisSession, fingerprint
from tests.agent.test_chapter_analysis import ChapterProvider, session


class PunctuationProvider(ChapterProvider):
    async def generate_json(self, **kwargs):
        result = await super().generate_json(**kwargs)
        if kwargs['stage'] == 'ATTRIBUTE_DIALOGUE':
            result.lines[0].text = '我记住了！'
        return result


def decision(run):
    line = run._candidate.story_structure.dialogues[0]
    spans = {s.id: s for s in run._current_source()[0]}
    source = spans[line.source_span_ids[0]].normalized_text
    text = '我记住了。'
    return {'review_id': line.id, 'decision_id': 'source-text:1',
        'expected_line_sha256': fingerprint(line.model_dump(mode='json')),
        'mode': 'RESTORE_SOURCE_PUNCTUATION', 'reviewer': 'AGENT',
        'reason': '恢复冻结原文的句末标点；不同时修改说话者、呈现方式或复核状态。',
        'citations': [{'span_id': sid, 'quote': spans[sid].normalized_text} for sid in line.source_span_ids],
        'span_id': line.source_span_ids[0], 'start': source.index(text),
        'end': source.index(text) + len(text), 'text': text}


@pytest.mark.asyncio
@pytest.mark.parametrize('low', [True, False])
async def test_source_punctuation_restores_and_keeps_raw_and_review_gates(low):
    run = session()
    await run.analyze_next(PunctuationProvider(low_dialogue=low))
    raw = deepcopy(run._candidate.dialogue_results)
    before = deepcopy(run._candidate.story_structure.dialogues[0])
    state = run._candidate.state.model_dump(mode='json')
    value = decision(run)
    run.review_dialogue_source_text(decision=value, expected_fingerprint=run.snapshot()['fingerprint'])
    after = run._candidate.story_structure.dialogues[0]
    assert after.text == '我记住了。'
    assert after.model_dump(exclude={'text'}) == before.model_dump(exclude={'text'})
    assert run._candidate.dialogue_results == raw
    expected_state = deepcopy(state)
    expected_state['correction_rule_ids'].append(value['decision_id'])
    assert run._candidate.state.model_dump(mode='json') == expected_state
    assert bool(run._candidate.pending_review_ids) is low
    checkpoint = run.checkpoint()
    run = ChapterAnalysisSession.from_checkpoint(checkpoint)
    assert run.checkpoint() == checkpoint
    if low:
        with pytest.raises(ValueError):
            run.accept_current({'char:book:0001': None}, expected_fingerprint=run.snapshot()['fingerprint'])
        run.review_dialogue(expected_fingerprint=run.snapshot()['fingerprint'], review_id=after.id,
                            decision_id='review:1', expected_speaker_id=after.speaker_id)
    run.accept_current({'char:book:0001': None}, expected_fingerprint=run.snapshot()['fingerprint'])
    assert run.snapshot()['accepted_structure']['dialogues'][0]['text'] == '我记住了。'
    assert ChapterAnalysisSession.from_checkpoint(run.checkpoint()).checkpoint() == run.checkpoint()


@pytest.mark.asyncio
@pytest.mark.parametrize('change', ['fingerprint', 'line', 'quote', 'span', 'start', 'end',
    'overflow', 'boolean', 'string', 'text', 'mode', 'extra', 'blank', 'stale'])
async def test_invalid_decision_is_atomic(change):
    run = session()
    await run.analyze_next(PunctuationProvider())
    value = decision(run)
    expected = run.snapshot()['fingerprint']
    if change == 'fingerprint':
        value['expected_line_sha256'] = '0' * 64
    elif change == 'line':
        value['review_id'] = 'foreign'
    elif change == 'quote':
        value['citations'][0]['quote'] += '伪造'
    elif change == 'span':
        value['span_id'] = 'foreign'
    elif change == 'start':
        value['start'] += 1
    elif change == 'end':
        value['end'] = value['start']
    elif change == 'overflow':
        value['end'] = 10000
    elif change == 'boolean':
        value['start'] = True
    elif change == 'string':
        value['start'] = str(value['start'])
    elif change == 'text':
        value['text'] = '我不记得。'
    elif change == 'mode':
        value['mode'] = 'REWRITE'
    elif change == 'extra':
        value['speaker_id'] = 'other'
    elif change == 'blank':
        value['reason'] = ' ' * 20
    else:
        expected = '0' * 64
    before = run.checkpoint()
    with pytest.raises(ValueError):
        run.review_dialogue_source_text(decision=value, expected_fingerprint=expected)
    assert before == run.checkpoint()


@pytest.mark.asyncio
async def test_no_change_and_repeated_decision_rejected():
    run = session()
    await run.analyze_next(ChapterProvider())
    with pytest.raises(ValueError, match='ALREADY_EXACT'):
        run.review_dialogue_source_text(decision=decision(run), expected_fingerprint=run.snapshot()['fingerprint'])
    run = session()
    await run.analyze_next(PunctuationProvider())
    value = decision(run)
    run.review_dialogue_source_text(decision=value, expected_fingerprint=run.snapshot()['fingerprint'])
    with pytest.raises(ValueError, match='ALREADY_APPLIED'):
        run.review_dialogue_source_text(decision=value, expected_fingerprint=run.snapshot()['fingerprint'])


@pytest.mark.asyncio
async def test_checkpoint_rejects_unrecorded_or_forged_correction():
    run = session()
    await run.analyze_next(PunctuationProvider())
    run.review_dialogue_source_text(decision=decision(run), expected_fingerprint=run.snapshot()['fingerprint'])
    checkpoint = run.checkpoint()
    forged = deepcopy(checkpoint)
    forged['payload']['snapshot']['review_receipts'][-1]['decision']['text'] = '我忘了。'
    forged['sha256'] = fingerprint(forged['payload'])
    with pytest.raises(ValueError):
        ChapterAnalysisSession.from_checkpoint(forged)
    forged = deepcopy(checkpoint)
    forged['payload']['snapshot']['review_receipts'].pop()
    forged['sha256'] = fingerprint(forged['payload'])
    with pytest.raises(ValueError):
        ChapterAnalysisSession.from_checkpoint(forged)


@pytest.mark.asyncio
@pytest.mark.parametrize('original', ['我忘了。', '我 记住了！', '我记住了＋'])
async def test_not_a_general_text_or_whitespace_rewrite(original):
    from packages.agent.dialogue_source_text_review import (
        DialogueSourceTextDecision,
        restore_source_punctuation,
    )
    run = session()
    await run.analyze_next(PunctuationProvider())
    line = run._candidate.story_structure.dialogues[0].model_copy(deep=True)
    line.text = original
    value = decision(run)
    value['expected_line_sha256'] = fingerprint(line.model_dump(mode='json'))
    with pytest.raises(ValueError, match='PUNCTUATION_ONLY'):
        restore_source_punctuation(line, run._current_source()[0], DialogueSourceTextDecision.model_validate(value))


@pytest.mark.asyncio
async def test_text_and_form_are_independent_replayable_decisions():
    from tests.agent.test_dialogue_form_review import decision as form_decision
    run = session()
    await run.analyze_next(PunctuationProvider(low_dialogue=True))
    raw = deepcopy(run._candidate.dialogue_results)
    old_form = form_decision(run)
    run.review_dialogue_source_text(decision=decision(run), expected_fingerprint=run.snapshot()['fingerprint'])
    assert run._candidate.pending_review_ids
    with pytest.raises(ValueError, match='FORM_REVIEW_LINE_CHANGED'):
        run.review_dialogue_form(decision=old_form, expected_fingerprint=run.snapshot()['fingerprint'])
    run.review_dialogue_form(decision=form_decision(run), expected_fingerprint=run.snapshot()['fingerprint'])
    assert not run._candidate.pending_review_ids
    assert run._candidate.story_structure.dialogues[0].speaker_type.value == 'NARRATOR'
    assert run._candidate.dialogue_results == raw
    restored = ChapterAnalysisSession.from_checkpoint(run.checkpoint())
    assert restored.checkpoint() == run.checkpoint()


@pytest.mark.asyncio
@pytest.mark.parametrize('gate', ['error', 'generation', 'profile'])
async def test_finalized_or_failed_candidate_cannot_be_edited(gate):
    run = session()
    await run.analyze_next(PunctuationProvider())
    value = decision(run)
    if gate == 'error':
        run._error = 'FAILED'
    elif gate == 'generation':
        run._generation_attempted = True
    else:
        run._character_profile_reviews.append({'unit_index': 0, 'receipt': {'reviewed': True}})
    before = deepcopy(run.snapshot())
    with pytest.raises(ValueError):
        run.review_dialogue_source_text(decision=value, expected_fingerprint=run.snapshot()['fingerprint'])
    assert run.snapshot() == before
