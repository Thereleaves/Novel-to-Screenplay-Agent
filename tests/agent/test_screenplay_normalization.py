"""A-owned VS1B pre-Provider and raw-to-canonical contract tests."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from packages.agent import (
    AgentState,
    RawBlock,
    RawScreenplayScene,
    RunLifecycleStatus,
    normalize_screenplay_scene,
    prepare_adapt_scene,
    validate_evidence_integrity,
    validate_references,
)
from packages.domain import (
    CanonicalScreenplay,
    Character,
    DialogueLine,
    EvidenceLevel,
    Phase,
    ReviewStatus,
    Scene,
    SourceSpan,
    SpeakerType,
    StoryStructure,
)

SCENE_ID = "scene:demo:0001"
CHAR_ID = "char:demo:0001"
CHAR_LINE_ID = f"line:{SCENE_ID}:0001"
NARRATOR_LINE_ID = f"line:{SCENE_ID}:0002"


def _span(index: int) -> SourceSpan:
    return SourceSpan(
        id=f"src:doc_demo:0:{index}",
        document_id="doc_demo",
        chapter_index=0,
        paragraph_index=index,
        original_text=f"source {index}",
        normalized_text=f"source {index}",
    )


def _context() -> tuple[AgentState, Scene, StoryStructure, list[SourceSpan]]:
    spans = [_span(0), _span(1), _span(2)]
    scene = Scene(
        id=SCENE_ID,
        chapter_id="chapter:demo:0001",
        source_span_ids=[spans[0].id, spans[1].id],
        cast_ids=[CHAR_ID],
        summary="A short scene",
        location="ROOM", time_of_day="DAY",
        confidence=0.9,
    )
    structure = StoryStructure(
        characters=[Character(id=CHAR_ID, canonical_name="A")],
        scenes=[scene],
        dialogues=[
            DialogueLine(
                id=CHAR_LINE_ID,
                scene_id=SCENE_ID,
                speaker_id=CHAR_ID,
                speaker_type=SpeakerType.CHARACTER,
                text="Hello",
                source_span_ids=[spans[0].id],
                evidence_level=EvidenceLevel.E1,
                confidence=0.9,
                review_status=ReviewStatus.APPROVED,
            ),
            DialogueLine(
                id=NARRATOR_LINE_ID,
                scene_id=SCENE_ID,
                speaker_type=SpeakerType.NARRATOR,
                text="The rain stops",
                source_span_ids=[spans[1].id],
                evidence_level=EvidenceLevel.E1,
                confidence=0.8,
                review_status=ReviewStatus.NOT_REQUIRED,
            ),
        ],
    )
    state = AgentState(
        run_id="run:demo:0001",
        project_id="demo",
        source_artifact_id="source:demo:0001",
        phase=Phase.ADAPT,
        lifecycle_status=RunLifecycleStatus.RUNNING,
    )
    return state, scene, structure, spans


def _raw() -> RawScreenplayScene:
    return RawScreenplayScene(
        source_scene_id=SCENE_ID,
        blocks=[
            RawBlock(
                block_type="SCENE_HEADING",
                text="INT. ROOM - DAY",
                source_span_ids=[_span(0).id],
                transformation_type="PARAPHRASE",
            ),
            RawBlock(
                block_type="DIALOGUE",
                line_id=CHAR_LINE_ID,
                speaker_id=CHAR_ID,
                text="Hello",
                source_span_ids=[_span(0).id],
                transformation_type="QUOTE",
                confidence=0.9,
                reasoning="raw-only private thought",
            ),
            RawBlock(
                block_type="ACTION",
                line_id=NARRATOR_LINE_ID,
                text="The rain stops",
                source_span_ids=[_span(1).id],
                transformation_type="VISUALIZE",
            ),
            RawBlock(
                block_type="ACTION",
                text="A beat of silence",
                transformation_type="ADDITION",
                rationale="Connect the two beats",
            ),
        ],
    )


def _normalize(
    raw: RawScreenplayScene,
    scene: Scene,
    structure: StoryStructure,
    spans: list[SourceSpan],
):
    return normalize_screenplay_scene(
        raw,
        scene=scene,
        structure=structure,
        source_spans=spans,
        project_id="demo",
        target_format="short_drama",
    )


def test_valid_scene_is_deterministic_domain_valid_and_strips_reasoning() -> None:
    _, scene, structure, spans = _context()
    raw = _raw()
    before = raw.model_dump(mode="json")
    before_structure = structure.model_dump(mode="json")
    before_spans = [span.model_dump(mode="json") for span in spans]
    first = _normalize(raw, scene, structure, spans)
    assert first == _normalize(raw, scene, structure, spans)
    assert raw.model_dump(mode="json") == before
    assert structure.model_dump(mode="json") == before_structure
    assert [span.model_dump(mode="json") for span in spans] == before_spans
    assert first.id == "screenplay-scene:demo:0001"
    assert [block.id for block in first.blocks] == [
        f"block:{first.id}:{ordinal:04d}" for ordinal in range(1, 5)
    ]
    assert "reasoning" not in first.model_dump_json()
    screenplay = CanonicalScreenplay(
        id="screenplay:demo:test", project_id="demo", scenes=[first]
    )
    assert validate_references(
        source_spans=spans, structure=structure, screenplay=screenplay
    ).passed
    assert validate_evidence_integrity(
        source_spans=spans, structure=structure, screenplay=screenplay
    ).passed


@pytest.mark.parametrize(
    ("omit_line_id", "include_cue", "error"),
    [
        (True, True, "Raw screenplay omitted input line_ids"),
        (False, True, "QUOTE block text does not match the input line"),
        (False, False, None),
    ],
)
def test_real_inner_voice_failure_regression(omit_line_id, include_cue, error) -> None:
    """Minimal reproduction of 2026-10-29 diagnostic output, not a new model call.

    Fixing only the missing ID must not bypass the independent QUOTE guard.
    """
    _, scene, structure, spans = _context()
    line = structure.dialogues[1]
    line.speaker_type = SpeakerType.INNER_VOICE
    line.text = "只要信纸还没有湿透，就还来得及。"
    line.cue_before = "陈砚心想，"
    # Supply the actual excerpt rather than the helper's placeholder "source 1".
    spans[1].normalized_text = line.cue_before + line.text
    spans[1].original_text = spans[1].normalized_text
    raw = _raw()
    block = raw.blocks[2]
    block.line_id = None if omit_line_id else line.id
    block.text = (line.cue_before if include_cue else "") + line.text
    block.transformation_type = "QUOTE"
    before = raw.model_dump(mode="json")
    if error:
        with pytest.raises(ValueError, match=error):
            _normalize(raw, scene, structure, spans)
    else:
        normalized = _normalize(raw, scene, structure, spans)
        inner = normalized.blocks[2]
        assert inner.block_type.value == "ACTION"
        assert inner.line_id == line.id
        assert inner.speaker_id is None
        assert inner.text == line.text
        assert sum(b.line_id == line.id for b in normalized.blocks) == 1
    assert raw.model_dump(mode="json") == before


@pytest.mark.parametrize(
    ("text", "cited", "accepted"),
    [
        ("他压低声音。", [0], True),
        ("他 压低\n声音。", [0], True),
        ("雨敲着窗。", [0, 1], True),
        ("陈砚压低声音。", [0], False),
        ("他压低声音", [0], True),  # A contiguous excerpt, not a full-line quote.
        ("他压低声音！", [0], False),
        ("他压低声音。门关着。", [0], False),  # Omitted middle sentence.
        ("门关着。雨敲着窗。", [0, 1], False),  # Cross-paragraph concatenation.
        ("雨敲着窗。", [0], False),  # Exists in scene, but not cited.
        ("他压低声音。", [1], False),
        (" \n　", [0], False),
    ],
)
def test_unbound_quote_must_be_one_contiguous_cited_excerpt(text, cited, accepted):
    _, scene, structure, spans = _context()
    spans[0].normalized_text = "他压低声音。窗外一片漆黑。门关着。"
    spans[1].normalized_text = "雨敲着窗。"
    raw = _raw()
    block = raw.blocks[3]
    block.text = text
    block.transformation_type = "QUOTE"
    block.source_span_ids = [spans[i].id for i in cited]
    before = raw.model_dump(mode="json")
    if accepted:
        assert _normalize(raw, scene, structure, spans).blocks[3].text == text
    else:
        with pytest.raises(ValueError, match="Unbound QUOTE is not a contiguous cited"):
            _normalize(raw, scene, structure, spans)
    assert raw.model_dump(mode="json") == before


@pytest.mark.parametrize("kind", ["SCENE_HEADING", "ACTION", "PARENTHETICAL", "TRANSITION"])
def test_unbound_quote_guard_covers_all_non_dialogue_types(kind):
    _, scene, structure, spans = _context()
    raw = _raw()
    block = raw.blocks[0] if kind == "SCENE_HEADING" else raw.blocks[3]
    block.block_type = kind
    block.transformation_type = "QUOTE"
    block.source_span_ids = [spans[0].id]
    block.text = "INT. ROOM - DAY" if kind == "SCENE_HEADING" else "Not present in source"
    with pytest.raises(ValueError, match="Unbound QUOTE"):
        _normalize(raw, scene, structure, spans)
    block.transformation_type = "PARAPHRASE"
    assert _normalize(raw, scene, structure, spans)


def test_one_scene_normalizes_with_other_scenes_in_structure() -> None:
    _, scene, structure, spans = _context()
    other_span = _span(3)
    other_scene_id = "scene:demo:0002"
    structure.scenes.append(
        Scene(
            id=other_scene_id,
            chapter_id="chapter:demo:0001",
            source_span_ids=[other_span.id],
            summary="Another scene",
            confidence=0.9,
        )
    )
    structure.dialogues.append(
        DialogueLine(
            id=f"line:{other_scene_id}:0001",
            scene_id=other_scene_id,
            speaker_type=SpeakerType.NARRATOR,
            text="Elsewhere",
            source_span_ids=[other_span.id],
            evidence_level=EvidenceLevel.E1,
            confidence=0.9,
            review_status=ReviewStatus.NOT_REQUIRED,
        )
    )

    result = _normalize(_raw(), scene, structure, spans[:2])
    assert result.source_scene_id == scene.id


@pytest.mark.parametrize("field,value", [
    ("block_type", "INVALID"),
    ("transformation_type", "UNKNOWN"),
])
def test_raw_model_rejects_unrecognized_enums(field: str, value: str) -> None:
    data = _raw().blocks[0].model_dump()
    data[field] = value
    with pytest.raises(ValidationError):
        RawBlock.model_validate(data)


def test_raw_model_rejects_model_supplied_ids() -> None:
    data = _raw().blocks[0].model_dump()
    data["id"] = "block:invented"
    with pytest.raises(ValidationError):
        RawBlock.model_validate(data)


@pytest.mark.parametrize("change,match", [
    ("empty", "at least one block"),
    ("wrong_scene", "source_scene_id"),
    ("wrong_first", "SCENE_HEADING"),
    ("unknown_line", "Unknown input line_id"),
    ("duplicate_line", "Duplicate input line_id"),
    ("quote_not_verbatim", "QUOTE block text"),
    ("missing_line", "omitted input line_ids"),
    ("speaker_drift", "Speaker drift"),
    ("confidence_drift", "Confidence drift"),
    ("dialogue_without_line", "requires line_id"),
    ("character_as_action", "Character line must be DIALOGUE"),
    ("narrator_as_dialogue", "Narrator/inner-voice line must be ACTION"),
    ("unknown_evidence", "Invalid evidence"),
    ("outside_evidence", "Invalid evidence"),
    ("duplicate_evidence", "Duplicate evidence"),
    ("missing_evidence", "justified ADDITION"),
    ("addition_without_reason", "justified ADDITION"),
    ("cast_drift", "outside Scene cast"),
])
def test_invalid_raw_scene_hard_fails(change: str, match: str) -> None:
    _, scene, structure, spans = _context()
    raw = _raw()
    if change == "empty":
        raw.blocks = []
    elif change == "wrong_scene":
        raw.source_scene_id = "scene:demo:9999"
    elif change == "wrong_first":
        raw.blocks[0].block_type = "ACTION"
    elif change == "unknown_line":
        raw.blocks[1].line_id = "line:scene:demo:0001:9999"
    elif change == "duplicate_line":
        raw.blocks[2].line_id = CHAR_LINE_ID
    elif change == "quote_not_verbatim":
        raw.blocks[1].text = "Hi there"
    elif change == "missing_line":
        raw.blocks.pop(2)
    elif change == "speaker_drift":
        raw.blocks[1].speaker_id = None
    elif change == "confidence_drift":
        raw.blocks[1].confidence = 0.5
    elif change == "dialogue_without_line":
        raw.blocks[1].line_id = None
    elif change == "character_as_action":
        raw.blocks[1].block_type = "ACTION"
    elif change == "narrator_as_dialogue":
        raw.blocks[2].block_type = "DIALOGUE"
    elif change == "unknown_evidence":
        raw.blocks[0].source_span_ids = ["src:missing:0:0"]
    elif change == "outside_evidence":
        raw.blocks[0].source_span_ids = [spans[2].id]
    elif change == "duplicate_evidence":
        raw.blocks[0].source_span_ids = [spans[0].id, spans[0].id]
    elif change == "missing_evidence":
        raw.blocks[0].source_span_ids = []
    elif change == "addition_without_reason":
        raw.blocks[3].rationale = " "
    elif change == "cast_drift":
        raw.blocks[0].speaker_id = "char:demo:9999"
    with pytest.raises(ValueError, match=match):
        _normalize(raw, scene, structure, spans)


def test_quote_fidelity_ignores_invisible_whitespace_only() -> None:
    """QUOTE 比对容差：只忽略不可见空白，标点差异仍判失败。"""
    _, scene, structure, spans = _context()
    whitespace_only = _raw()
    whitespace_only.blocks[1].text = "  Hello　"  # 含全角空格
    assert _normalize(whitespace_only, scene, structure, spans)

    punctuation = _raw()
    punctuation.blocks[1].text = "Hello。"
    with pytest.raises(ValueError, match="QUOTE block text"):
        _normalize(punctuation, scene, structure, spans)


def test_quote_fidelity_applies_to_any_block_referencing_a_line() -> None:
    """规则不限于 DIALOGUE：承载旁白的 ACTION 块标 QUOTE 时同样逐字比对。"""
    _, scene, structure, spans = _context()
    narrator_quote = _raw()
    narrator_quote.blocks[2].transformation_type = "QUOTE"
    assert _normalize(narrator_quote, scene, structure, spans)

    narrator_rewritten = _raw()
    narrator_rewritten.blocks[2].transformation_type = "QUOTE"
    narrator_rewritten.blocks[2].text = "The rain stopped"
    with pytest.raises(ValueError, match="QUOTE block text"):
        _normalize(narrator_rewritten, scene, structure, spans)


def test_paraphrase_blocks_are_not_subject_to_quote_fidelity() -> None:
    """改写仍可自由标注 PARAPHRASE——本规则只约束 QUOTE 一个方向。"""
    _, scene, structure, spans = _context()
    paraphrased = _raw()
    paraphrased.blocks[1].transformation_type = "PARAPHRASE"
    paraphrased.blocks[1].text = "He said hello, more or less"
    assert _normalize(paraphrased, scene, structure, spans)


@pytest.mark.parametrize(
    ("transformation", "output_text"),
    [("QUOTE", "Will the door hold?"), ("VISUALIZE", "She checks the door latch.")],
)
def test_legacy_inner_voice_covers_line_without_forcing_copied_text(
    transformation: str, output_text: str,
) -> None:
    """ADR-015: legacy carrier and line coverage are independent of QUOTE fidelity.

    This checks the deterministic contract, not semantic equivalence of generated text.
    """
    _, scene, structure, spans = _context()
    structure.dialogues[1].speaker_type = SpeakerType.INNER_VOICE
    structure.dialogues[1].text = "Will the door hold?"
    spans[1].original_text = 'She checks the door latch and thinks: "Will the door hold?"'
    spans[1].normalized_text = spans[1].original_text
    raw = _raw()
    raw.blocks[2].text = output_text
    raw.blocks[2].transformation_type = transformation
    before = structure.model_dump(mode="json")

    result = _normalize(raw, scene, structure, spans)

    linked = [block for block in result.blocks if block.line_id == NARRATOR_LINE_ID]
    assert len(linked) == 1
    assert linked[0].block_type.value == "ACTION"
    assert linked[0].speaker_id is None
    assert linked[0].text == output_text
    assert structure.model_dump(mode="json") == before
    if transformation == "QUOTE":
        raw.blocks[2].text = "She checks the door latch."
        with pytest.raises(ValueError, match="QUOTE block text"):
            _normalize(raw, scene, structure, spans)


def test_legacy_raw_contract_does_not_accept_future_voice_over() -> None:
    """A future contract decision must not silently activate on the v0.1 path."""
    candidate = _raw().model_dump(mode="json")
    candidate["blocks"][2]["block_type"] = "VOICE_OVER"
    with pytest.raises(ValidationError):
        RawScreenplayScene.model_validate(candidate)


def test_review_gate_pauses_before_messages_and_provider() -> None:
    state, scene, structure, spans = _context()
    pending = structure.model_copy(deep=True)
    pending.dialogues[0].review_status = ReviewStatus.PENDING
    calls: list[object] = []

    def fake_provider(messages: object) -> None:
        calls.append(messages)

    plan = prepare_adapt_scene(
        state, scene=scene, structure=pending, source_spans=spans,
        target_format="short_drama",
    )
    if plan.messages is not None:
        fake_provider(plan.messages)
    assert plan.task_status == "NOT_RUN"
    assert plan.messages is None
    assert plan.state.phase is Phase.REVIEW
    assert plan.state.lifecycle_status is RunLifecycleStatus.WAITING_REVIEW
    assert plan.state.pending_review_ids == [CHAR_LINE_ID]
    assert calls == []
    assert state.pending_review_ids == []


def test_review_gate_honors_existing_pending_state() -> None:
    state, scene, structure, spans = _context()
    state.pending_review_ids = [CHAR_ID]
    plan = prepare_adapt_scene(
        state, scene=scene, structure=structure, source_spans=spans,
        target_format="short_drama",
    )
    assert plan.task_status == "NOT_RUN"
    assert plan.messages is None
    assert plan.state.pending_review_ids == [CHAR_ID]


def test_review_gate_pauses_before_resolving_missing_scene_inputs() -> None:
    state, scene, structure, _ = _context()
    pending = structure.model_copy(deep=True)
    pending.dialogues[0].review_status = ReviewStatus.PENDING
    plan = prepare_adapt_scene(
        state, scene=scene, structure=pending, source_spans=[],
        target_format="short_drama",
    )
    assert plan.task_status == "NOT_RUN"
    assert plan.messages is None
    assert plan.state.pending_review_ids == [CHAR_LINE_ID]


def test_review_gate_prepares_one_offline_prompt_when_clear() -> None:
    state, scene, structure, spans = _context()
    plan = prepare_adapt_scene(
        state, scene=scene, structure=structure, source_spans=spans,
        target_format="short_drama",
    )
    assert plan.task_status == "READY"
    assert plan.messages is not None
    assert [item["role"] for item in plan.messages] == ["system", "user"]
    assert plan.state.phase is Phase.ADAPT
    assert plan.state.prompt_versions["screenplay_generate"] == "v0.1.17"


def test_a3_validation_rejects_invalid_input_evidence() -> None:
    _, scene, structure, spans = _context()
    broken = structure.model_copy(deep=True)
    broken.dialogues[0].source_span_ids = [spans[0].id, spans[0].id]
    with pytest.raises(ValueError, match="DUPLICATE_DIALOGUE_EVIDENCE_SPAN"):
        _normalize(_raw(), scene, broken, spans)
