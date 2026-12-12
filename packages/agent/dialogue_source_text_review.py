"""Explicit punctuation restoration to a cited source excerpt, never rewriting.

The selected excerpt and its interpretation remain a reviewer's decision. This
checks literal coordinates and change scope, not semantic fidelity or coverage.
Raw model output, attribution, confidence and pending gates remain untouched.
"""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from packages.agent.dialogue_change_audit import text_difference
from packages.agent.scene_metadata_review import MetadataCitation
from packages.domain import DialogueLine, SourceSpan


class DialogueSourceTextDecision(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    review_id: str = Field(min_length=1)
    decision_id: str = Field(min_length=1)
    expected_line_sha256: str = Field(pattern=r'^[0-9a-f]{64}$')
    mode: Literal['RESTORE_SOURCE_PUNCTUATION']
    reviewer: Literal['AGENT', 'HUMAN']
    reason: str = Field(min_length=8, max_length=2000, pattern=r'\S')
    citations: list[MetadataCitation] = Field(min_length=1, max_length=200)
    span_id: str = Field(min_length=1)
    start: int = Field(ge=0)
    end: int = Field(gt=0)
    text: str = Field(min_length=1, max_length=20000, pattern=r'\S')


def restore_source_punctuation(line: DialogueLine, spans: list[SourceSpan],
                               decision: DialogueSourceTextDecision) -> DialogueLine:
    from packages.agent.chapter_analysis import fingerprint

    decision = DialogueSourceTextDecision.model_validate(decision.model_dump(mode='json'))
    if line.id != decision.review_id or fingerprint(line.model_dump(mode='json')) != decision.expected_line_sha256:
        raise ValueError('SOURCE_TEXT_LINE_CHANGED')
    source = {s.id: s.normalized_text for s in spans}
    if (len(source) != len(spans) or not set(line.source_span_ids) <= source.keys()
            or [(c.span_id, c.quote) for c in decision.citations] != [
                (sid, source[sid]) for sid in line.source_span_ids]):
        raise ValueError('SOURCE_TEXT_EXACT_CITATIONS_REQUIRED')
    if (decision.span_id not in line.source_span_ids or decision.end <= decision.start
            or decision.end > len(source[decision.span_id])
            or source[decision.span_id][decision.start:decision.end] != decision.text):
        raise ValueError('SOURCE_TEXT_EXACT_EXCERPT_REQUIRED')
    if any(line.text in source[sid] for sid in line.source_span_ids):
        raise ValueError('SOURCE_TEXT_ALREADY_EXACT')
    if text_difference(line.text, decision.text)['kind'] != 'PUNCTUATION_ONLY':
        raise ValueError('SOURCE_TEXT_PUNCTUATION_ONLY_REQUIRED')
    result = line.model_copy(deep=True)
    result.text = decision.text
    return DialogueLine.model_validate(result.model_dump(mode='json'))


class MissingExcerptDecision(BaseModel):
    """Insert an omitted source excerpt without rewriting the model capture."""
    model_config = ConfigDict(extra='forbid', strict=True)
    decision_id: str = Field(min_length=1, pattern=r'\S')
    scene_id: str = Field(min_length=1)
    span_id: str = Field(min_length=1)
    start: int = Field(ge=0)
    end: int = Field(gt=0)
    text: str = Field(min_length=1, max_length=2000, pattern=r'\S')
    speaker_type: Literal['NARRATOR', 'INNER_VOICE', 'CHARACTER']
    speaker_id: str | None
    reviewer: Literal['AGENT', 'HUMAN']
    reason: str = Field(min_length=8, max_length=2000, pattern=r'\S')


def insert_excerpt(story, spans: list[SourceSpan], decision: MissingExcerptDecision):
    from packages.domain import EvidenceLevel, ReviewStatus, make_dialogue_line_id

    result = story.model_copy(deep=True)
    source = {s.id: s.normalized_text for s in spans}
    scene = next((s for s in result.scenes if s.id == decision.scene_id), None)
    sid = decision.span_id
    if (scene is None or sid not in scene.source_span_ids or sid not in source
            or source[sid][decision.start:decision.end] != decision.text
            or decision.end > len(source[sid]) or len(decision.reason.strip()) < 8):
        raise ValueError('EXCERPT_EXACT_SOURCE_REQUIRED')
    if (decision.speaker_id not in scene.cast_ids if decision.speaker_type == 'CHARACTER'
            else decision.speaker_id is not None):
        raise ValueError('EXCERPT_SPEAKER_MISMATCH')
    order = {s.id: i for i, s in enumerate(spans)}
    position = len(result.dialogues)
    for i, line in enumerate(result.dialogues):
        if sid in line.source_span_ids:
            # A repeated/rewritten quote cannot be ordered safely by substring search.
            if len(line.source_span_ids) != 1 or source[sid].count(line.text) != 1:
                raise ValueError('EXCERPT_AMBIGUOUS_NEIGHBOUR')
            start = source[sid].index(line.text)
            if start < decision.end and decision.start < start + len(line.text):
                raise ValueError('EXCERPT_ALREADY_COVERED')
            if start >= decision.end:
                position = min(position, i)
        elif min(order[x] for x in line.source_span_ids) > order[sid]:
            position = min(position, i)
        elif max(order[x] for x in line.source_span_ids) >= order[sid]:
            raise ValueError('EXCERPT_AMBIGUOUS_NEIGHBOUR')
    ordinal = 1 + sum(d.scene_id == scene.id for d in result.dialogues)
    # Keep existing local IDs stable. Acceptance assigns project IDs in source order.
    result.dialogues.insert(position, DialogueLine(
        id=make_dialogue_line_id(scene.id, ordinal), scene_id=scene.id,
        speaker_type=decision.speaker_type, speaker_id=decision.speaker_id,
        text=decision.text, source_span_ids=[sid], evidence_level=EvidenceLevel.E5,
        confidence=0.0, review_status=ReviewStatus.APPROVED))
    return result
