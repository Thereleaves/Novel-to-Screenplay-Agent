from copy import deepcopy

import pytest

from packages.agent.chapter_analysis import ChapterAnalysisSession
from packages.domain import ReassignSpeakerCorrectionRule
from tests.agent.test_chapter_analysis import ChapterProvider, session


class TwoSpeakers(ChapterProvider):
    async def generate_json(self, **kwargs):
        raw = await super().generate_json(**kwargs)
        if kwargs['stage'] == 'EXTRACT_STRUCTURE':
            raw.characters.append(raw.characters[0].model_copy(update={'mention': '林澈'}))
            raw.scenes[0].cast_mentions.append('林澈')
        return raw


def correction(line, **changes):
    value = {'id': 'review:explicit', 'project_id': 'book', 'type': 'REASSIGN_SPEAKER', 'scope': 'DIALOGUE',
        'affected_ids': [line.id], 'created_by': 'AGENT source review', 'version': 1,
        'payload': {'dialogue_line_id': line.id, 'from_character_id': line.speaker_id,
                    'to_character_id': 'char:book:0002'}}
    value.update(changes)
    return ReassignSpeakerCorrectionRule.model_validate(value)


@pytest.mark.asyncio
async def test_high_confidence_can_be_corrected_and_replayed_without_rewriting_source():
    run = session()
    await run.analyze_next(TwoSpeakers())
    original = deepcopy(run._candidate.story_structure.dialogues[0])
    assert not run._candidate.pending_review_ids
    run.review_dialogue(expected_fingerprint=run.snapshot()['fingerprint'], review_id=original.id,
        decision_id='review:explicit', expected_speaker_id=original.speaker_id, correction=correction(original))
    run = ChapterAnalysisSession.from_checkpoint(run.checkpoint())
    after = run._candidate.story_structure.dialogues[0]
    assert after.speaker_id == 'char:book:0002'
    assert (after.text, after.source_span_ids, after.confidence) == (
        original.text, original.source_span_ids, original.confidence)
    run.accept_current({c.id: None for c in run._candidate.story_structure.characters},
                       expected_fingerprint=run.snapshot()['fingerprint'])
    assert ChapterAnalysisSession.from_checkpoint(run.checkpoint()).snapshot() == run.snapshot()
    checkpoint = run.checkpoint()
    assert checkpoint['payload']['candidate_base'] is None
    assert checkpoint['payload']['candidate_review_offset'] == 1
    assert ChapterAnalysisSession.from_checkpoint(checkpoint).checkpoint() == checkpoint


@pytest.mark.asyncio
@pytest.mark.parametrize('offset', [-1, True, 2, '1'])
async def test_accepted_boundary_rejects_invalid_review_offset(offset):
    from packages.agent.chapter_analysis import fingerprint

    run = session()
    await run.analyze_next(TwoSpeakers())
    line = run._candidate.story_structure.dialogues[0]
    run.review_dialogue(expected_fingerprint=run.snapshot()['fingerprint'], review_id=line.id,
        decision_id='review:explicit', expected_speaker_id=line.speaker_id, correction=correction(line))
    run.accept_current({c.id: None for c in run._candidate.story_structure.characters},
                       expected_fingerprint=run.snapshot()['fingerprint'])
    checkpoint = run.checkpoint()
    checkpoint['payload']['candidate_review_offset'] = offset
    checkpoint['sha256'] = fingerprint(checkpoint['payload'])
    with pytest.raises(ValueError, match='INVALID_REVIEW_OFFSET'):
        ChapterAnalysisSession.from_checkpoint(checkpoint)


@pytest.mark.asyncio
async def test_no_blanket_confirmation_and_invalid_correction_is_atomic():
    run = session()
    await run.analyze_next(TwoSpeakers())
    line = run._candidate.story_structure.dialogues[0]
    before = run.checkpoint()
    for rule in (None, correction(line, project_id='foreign')):
        with pytest.raises(ValueError):
            run.review_dialogue(expected_fingerprint=run.snapshot()['fingerprint'], review_id=line.id,
                decision_id='review:explicit', expected_speaker_id=line.speaker_id, correction=rule)
        assert run.checkpoint() == before
