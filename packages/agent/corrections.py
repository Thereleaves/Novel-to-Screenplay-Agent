"""Pure deterministic P0 correction and review bookkeeping helpers."""

from __future__ import annotations

from packages.agent.state import AgentState
from packages.domain import (
    AliasRemapCorrectionRule,
    CorrectionRule,
    ReassignSpeakerCorrectionRule,
    SpeakerType,
    StoryStructure,
)

SupportedCorrectionRule = AliasRemapCorrectionRule | ReassignSpeakerCorrectionRule


def _require_supported_rule(rule: CorrectionRule) -> SupportedCorrectionRule:
    if isinstance(rule, (AliasRemapCorrectionRule, ReassignSpeakerCorrectionRule)):
        return rule
    raise ValueError(f"unsupported correction rule: {type(rule).__name__}")


def _require_character(structure: StoryStructure, character_id: str, *, role: str):
    matches = [character for character in structure.characters if character.id == character_id]
    if not matches:
        raise ValueError(f"unknown {role} character: {character_id}")
    if len(matches) > 1:
        raise ValueError(f"ambiguous {role} character: {character_id}")
    return matches[0]


def _apply_alias_remap(
    structure: StoryStructure, rule: AliasRemapCorrectionRule
) -> StoryStructure:
    payload = rule.payload
    target = _require_character(
        structure, payload.to_character_id, role="target"
    )
    source = None
    if payload.from_character_id is not None:
        source = _require_character(
            structure, payload.from_character_id, role="source"
        )
        if payload.alias not in source.aliases:
            if source.id != target.id and payload.alias in target.aliases:
                return structure.model_copy(deep=True)
            raise ValueError(
                f"alias {payload.alias!r} does not belong to source character {source.id}"
            )

    corrected = structure.model_copy(deep=True)
    characters = {character.id: character for character in corrected.characters}
    corrected_target = characters[target.id]
    if source is not None and source.id != target.id:
        corrected_source = characters[source.id]
        corrected_source.aliases = [
            alias for alias in corrected_source.aliases if alias != payload.alias
        ]
    if payload.alias not in corrected_target.aliases:
        corrected_target.aliases.append(payload.alias)
    return corrected


def _apply_reassign_speaker(
    structure: StoryStructure, rule: ReassignSpeakerCorrectionRule
) -> StoryStructure:
    payload = rule.payload
    _require_character(structure, payload.to_character_id, role="target")
    if payload.from_character_id is not None:
        _require_character(structure, payload.from_character_id, role="source")

    matches = [
        line for line in structure.dialogues if line.id == payload.dialogue_line_id
    ]
    if not matches:
        raise ValueError(f"unknown dialogue line: {payload.dialogue_line_id}")
    if len(matches) > 1:
        raise ValueError(f"ambiguous dialogue line: {payload.dialogue_line_id}")
    line = matches[0]

    if (
        payload.from_character_id is not None
        and line.speaker_id not in {payload.from_character_id, payload.to_character_id}
    ):
        raise ValueError(
            "dialogue speaker does not match correction source: "
            f"expected {payload.from_character_id}, got {line.speaker_id}"
        )

    corrected = structure.model_copy(deep=True)
    corrected_line = next(
        line for line in corrected.dialogues if line.id == payload.dialogue_line_id
    )
    corrected_line.speaker_id = payload.to_character_id
    corrected_line.speaker_type = SpeakerType.CHARACTER
    return corrected


def apply_correction(
    structure: StoryStructure, rule: CorrectionRule
) -> StoryStructure:
    """Apply one supported P0 correction without mutating the input structure."""

    supported = _require_supported_rule(rule)
    if isinstance(supported, AliasRemapCorrectionRule):
        return _apply_alias_remap(structure, supported)
    return _apply_reassign_speaker(structure, supported)


def get_affected_artifacts(
    state: AgentState, rule: CorrectionRule
) -> list[str]:
    """Return materialized downstream artifacts made stale by a P0 correction."""

    _require_supported_rule(rule)
    candidates = [
        *([state.screenplay_artifact_id] if state.screenplay_artifact_id else []),
        *state.rolebook_artifact_ids,
    ]
    return list(dict.fromkeys(candidates))


def record_correction_resolution(
    state: AgentState,
    *,
    review_id: str,
    correction_rule_id: str,
) -> AgentState:
    """Resolve one review and record its correction without changing phase/lifecycle."""

    if review_id not in state.pending_review_ids:
        raise ValueError(f"pending review not found: {review_id}")
    normalized_rule_id = correction_rule_id.strip()
    if not normalized_rule_id:
        raise ValueError("correction_rule_id must be non-empty")

    correction_rule_ids = list(state.correction_rule_ids)
    if normalized_rule_id not in correction_rule_ids:
        correction_rule_ids.append(normalized_rule_id)
    return state.model_copy(
        deep=True,
        update={
            "pending_review_ids": [
                pending_id
                for pending_id in state.pending_review_ids
                if pending_id != review_id
            ],
            "correction_rule_ids": correction_rule_ids,
        },
    )
