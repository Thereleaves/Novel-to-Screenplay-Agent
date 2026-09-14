"""A5.1a -> A5.1b -> A4 deterministic review/correction bridge."""

from __future__ import annotations

from packages.agent import (
    AgentState,
    RawCharacter,
    RawScene,
    RawStoryStructure,
    RunLifecycleStatus,
    apply_correction,
    assemble_story_structure,
    next_phase,
    normalize_dialogue_set,
    normalize_structure_core,
    record_correction_resolution,
)
from packages.agent.dialogue_normalization import (
    AlternativeSpeaker,
    RawDialogueLine,
    RawDialogueSet,
)
from packages.domain import (
    CorrectionScope,
    CorrectionType,
    Phase,
    ReassignSpeakerCorrectionRule,
    ReassignSpeakerPayload,
    SourceSpan,
    Task,
    make_correction_rule_id,
)

PROJECT_ID = "proj_bridge"
CHAPTER_ID = "chapter:proj_bridge:0001"


def _spans() -> list[SourceSpan]:
    return [
        SourceSpan(
            id=f"src:doc_bridge:0:{index}",
            document_id="doc_bridge",
            chapter_index=0,
            paragraph_index=index,
            original_text=f"Original paragraph {index}",
            normalized_text=f"Normalized paragraph {index}",
        )
        for index in range(2)
    ]


def test_unresolved_dialogue_flows_through_a4_correction_to_adapt() -> None:
    spans = _spans()
    structure_core = normalize_structure_core(
        RawStoryStructure(
            characters=[
                RawCharacter(
                    mention="Alice",
                    confidence=0.95,
                    evidence_span_ids=[spans[0].id],
                ),
                RawCharacter(
                    mention="Bob",
                    confidence=0.95,
                    evidence_span_ids=[spans[1].id],
                ),
            ],
            scenes=[
                RawScene(
                    start_span_id=spans[0].id,
                    end_span_id=spans[1].id,
                    summary="Alice and Bob speak.",
                    cast_mentions=["Alice", "Bob"],
                    confidence=0.95,
                    evidence_span_ids=[spans[0].id],
                )
            ],
        ),
        spans,
        project_id=PROJECT_ID,
        chapter_id=CHAPTER_ID,
    )
    scene = structure_core.structure.scenes[0]
    alice_id, bob_id = [item.id for item in structure_core.structure.characters]
    dialogue_result = normalize_dialogue_set(
        RawDialogueSet(
            lines=[
                RawDialogueLine(
                    text="Who is there?",
                    span_ids=[spans[0].id],
                    speaker_type="UNKNOWN",
                    evidence_level="E3",
                    confidence=0.40,
                    reasoning="Two cast members are plausible.",
                    alternative_speakers=[
                        AlternativeSpeaker(character_id=alice_id, probability=0.45),
                        AlternativeSpeaker(character_id=bob_id, probability=0.55),
                    ],
                    review_reason="Speaker needs confirmation.",
                ),
                RawDialogueLine(
                    text="It is me.",
                    span_ids=[spans[1].id],
                    speaker_id=alice_id,
                    speaker_type="CHARACTER",
                    evidence_level="E1",
                    confidence=0.95,
                    reasoning="The source explicitly attributes Alice.",
                ),
            ]
        ),
        scene,
        structure_core.structure.characters,
        spans,
    )
    structure = assemble_story_structure(structure_core, [dialogue_result])
    pending_id = dialogue_result.pending_review_ids[0]
    before_pending = next(line for line in structure.dialogues if line.id == pending_id)
    untouched_before = structure.dialogues[1].model_copy(deep=True)

    state = AgentState(
        run_id="run:bridge:0001",
        project_id=PROJECT_ID,
        phase=Phase.REVIEW,
        task=Task.ATTRIBUTE_DIALOGUE,
        lifecycle_status=RunLifecycleStatus.RUNNING,
        source_artifact_id="source:proj_bridge:v1",
        structure_artifact_id="structure:proj_bridge:v1",
        pending_review_ids=[pending_id],
    )
    rule = ReassignSpeakerCorrectionRule(
        id=make_correction_rule_id(PROJECT_ID, 1),
        project_id=PROJECT_ID,
        type=CorrectionType.REASSIGN_SPEAKER,
        scope=CorrectionScope.DIALOGUE,
        payload=ReassignSpeakerPayload(
            dialogue_line_id=pending_id,
            from_character_id=None,
            to_character_id=bob_id,
        ),
        affected_ids=[pending_id],
        created_by="reviewer:bridge",
        version=1,
    )

    corrected = apply_correction(structure, rule)
    resolved_state = record_correction_resolution(
        state,
        review_id=pending_id,
        correction_rule_id=rule.id,
    )
    after_pending = next(line for line in corrected.dialogues if line.id == pending_id)

    assert after_pending.speaker_id == bob_id
    assert after_pending.id == before_pending.id
    assert after_pending.text == before_pending.text
    assert after_pending.source_span_ids == before_pending.source_span_ids
    assert corrected.dialogues[1] == untouched_before
    assert state.pending_review_ids == [pending_id]
    assert resolved_state.pending_review_ids == []
    assert next_phase(resolved_state) is Phase.ADAPT
