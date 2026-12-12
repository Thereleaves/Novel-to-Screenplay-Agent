"""Explicit source-bound reclassification as non-spoken reference, not deletion."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from packages.agent.scene_metadata_review import MetadataCitation
from packages.domain import DialogueLine, ReviewStatus, SourceSpan, SpeakerType


class DialogueFormDecision(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    review_id: str = Field(min_length=1)
    decision_id: str = Field(min_length=1)
    expected_line_sha256: str = Field(pattern=r'^[0-9a-f]{64}$')
    target_form: Literal['NON_SPOKEN_REFERENCE', 'INNER_VOICE']
    reviewer: Literal['AGENT', 'HUMAN']
    reason: str = Field(min_length=8, max_length=2000)
    citations: list[MetadataCitation] = Field(min_length=1, max_length=200)


def apply_non_spoken_reference(line: DialogueLine, spans: list[SourceSpan],
                              decision: DialogueFormDecision) -> DialogueLine:
    """Preview or apply an explicit judgment without mutating its source line.

    NARRATOR is the existing domain representation, not a voiceover instruction.
    This validates provenance, not the reviewer's literary interpretation. Session
    lifecycle, duplicate decisions and checkpoint receipts remain caller-owned.
    """
    from packages.agent.chapter_analysis import fingerprint

    decision = DialogueFormDecision.model_validate(decision.model_dump(mode='json'))
    if line.id != decision.review_id or fingerprint(line.model_dump(mode='json')) != decision.expected_line_sha256:
        raise ValueError('FORM_REVIEW_LINE_CHANGED')
    source = {s.id: s.normalized_text for s in spans}
    if (len(source) != len(spans) or not line.source_span_ids
            or not set(line.source_span_ids) <= source.keys()
            or [(c.span_id, c.quote) for c in decision.citations] != [
                (sid, source[sid]) for sid in line.source_span_ids]):
        raise ValueError('FORM_REVIEW_EXACT_SOURCE_REQUIRED')
    result = line.model_copy(deep=True)
    if len(decision.reason.strip()) < 8:
        raise ValueError('FORM_REASON_REQUIRED')
    if decision.target_form == 'INNER_VOICE':
        if not any(line.text in source[sid] for sid in line.source_span_ids):
            raise ValueError('INNER_VOICE_EXACT_SOURCE_REQUIRED')
        result.speaker_type = SpeakerType.INNER_VOICE
    else:
        result.speaker_type = SpeakerType.NARRATOR
    result.speaker_id = None
    result.review_status = ReviewStatus.APPROVED
    return DialogueLine.model_validate(result.model_dump(mode='json'))
