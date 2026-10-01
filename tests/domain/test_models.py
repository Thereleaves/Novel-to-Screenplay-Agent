import pytest
from pydantic import TypeAdapter, ValidationError

from packages.domain import (
    AliasRemapCorrectionRule,
    AliasRemapPayload,
    CanonicalScreenplay,
    CorrectionRule,
    DialogueLine,
    ReassignSpeakerCorrectionRule,
    ReassignSpeakerPayload,
    Rolebook,
    Scene,
    ScreenplayBlock,
    SourceSpan,
    Task,
    ValidationReport,
)

correction_rule_adapter = TypeAdapter(CorrectionRule)


def test_extract_structure_task_additive_contract() -> None:
    previous_values = {
        "PARSE_SOURCE",
        "INDEX_SOURCE_SPANS",
        "RESOLVE_CHARACTERS",
        "SPLIT_SCENES",
        "ATTRIBUTE_DIALOGUE",
        "ADAPT_SCENE",
        "DERIVE_ROLEBOOK",
        "VALIDATE_REFERENCES",
        "VALIDATE_EVIDENCE",
        "VALIDATE_ROLEBOOK",
        "REPAIR_SCENE",
        "EXPORT_MARKDOWN",
        "EXPORT_DOCX",
    }
    adapter = TypeAdapter(Task)

    assert Task.EXTRACT_STRUCTURE.value == "EXTRACT_STRUCTURE"
    assert adapter.dump_json(Task.EXTRACT_STRUCTURE) == b'"EXTRACT_STRUCTURE"'
    assert adapter.validate_python("EXTRACT_STRUCTURE") is Task.EXTRACT_STRUCTURE
    assert {task.value for task in Task if task is not Task.EXTRACT_STRUCTURE} == previous_values


def make_block(**overrides: object) -> ScreenplayBlock:
    data = {
        "id": "block:1",
        "scene_id": "screenplay-scene:1",
        "block_type": "ACTION",
        "text": "雨落在窗上。",
        "source_span_ids": ["src:demo:0:0"],
        "transformation_type": "VISUALIZE",
        "confidence": 0.8,
    }
    data.update(overrides)
    return ScreenplayBlock.model_validate(data)


def test_source_span_id_example_is_valid() -> None:
    span = SourceSpan(
        id="src:demo:0:0",
        document_id="demo",
        chapter_index=0,
        paragraph_index=0,
        original_text=" 夜雨。 ",
        normalized_text="夜雨。",
    )
    assert span.id == "src:demo:0:0"


@pytest.mark.parametrize("confidence", [-0.01, 1.01])
@pytest.mark.parametrize("model", ["scene", "dialogue"])
def test_confidence_outside_unit_interval_fails(model: str, confidence: float) -> None:
    if model == "scene":
        payload = {
            "id": "scene:1",
            "chapter_id": "chapter:0",
            "summary": "A meeting.",
            "confidence": confidence,
        }
        model_type = Scene
    else:
        payload = {
            "id": "line:1",
            "scene_id": "scene:1",
            "speaker_id": "character:lin",
            "speaker_type": "CHARACTER",
            "text": "你好。",
            "evidence_level": "E1",
            "confidence": confidence,
            "review_status": "APPROVED",
        }
        model_type = DialogueLine

    with pytest.raises(ValidationError):
        model_type.model_validate(payload)


def test_scene_cast_and_source_span_structure() -> None:
    scene = Scene(
        id="scene:1",
        chapter_id="chapter:0",
        source_span_ids=["src:demo:0:0"],
        cast_ids=["character:lin"],
        summary="Lin listens to the rain.",
        beats=["Lin approaches the window."],
        confidence=1,
    )
    assert scene.cast_ids == ["character:lin"]
    assert scene.source_span_ids == ["src:demo:0:0"]


def test_dialogue_line_enums_accept_contract_values_and_reject_unknown_values() -> None:
    valid = DialogueLine(
        id="line:1",
        scene_id="scene:1",
        speaker_type="INNER_VOICE",
        text="我必须离开。",
        evidence_level="E3",
        confidence=0.5,
        review_status="PENDING",
    )
    assert valid.speaker_type.value == "INNER_VOICE"

    with pytest.raises(ValidationError):
        DialogueLine.model_validate(
            {
                **valid.model_dump(mode="json"),
                "speaker_type": "VOICE_OVER",
            }
        )


def test_addition_without_source_span_passes_with_rationale() -> None:
    block = make_block(
        source_span_ids=[],
        transformation_type="ADDITION",
        rationale="Adds a visual transition.",
    )
    assert block.source_span_ids == []


def test_non_addition_without_source_span_fails() -> None:
    with pytest.raises(ValidationError):
        make_block(source_span_ids=[], transformation_type="QUOTE")


@pytest.mark.parametrize("speaker_id", [None, "", "   "])
def test_dialogue_block_requires_non_empty_speaker_id(
    speaker_id: str | None,
) -> None:
    with pytest.raises(ValidationError):
        make_block(block_type="DIALOGUE", speaker_id=speaker_id)


def test_dialogue_block_accepts_non_empty_speaker_id() -> None:
    block = make_block(block_type="DIALOGUE", speaker_id="char:demo:0001")

    assert block.speaker_id == "char:demo:0001"


def test_canonical_screenplay_round_trip() -> None:
    screenplay = CanonicalScreenplay.model_validate(
        {
            "id": "screenplay:demo",
            "project_id": "project:demo",
            "scenes": [
                {
                    "id": "screenplay-scene:1",
                    "source_scene_id": "scene:1",
                    "cast_ids": ["character:lin"],
                    "blocks": [make_block().model_dump(mode="json")],
                }
            ],
        }
    )
    restored = CanonicalScreenplay.model_validate_json(screenplay.model_dump_json())
    assert restored == screenplay


def test_rolebook_separates_core_and_enrichment() -> None:
    rolebook = Rolebook.model_validate(
        {
            "id": "rolebook:lin",
            "project_id": "project:demo",
            "character_id": "character:lin",
            "scenes": [
                {
                    "core": {
                        "character_id": "character:lin",
                        "scene_id": "screenplay-scene:1",
                        "scene_order": 0,
                        "line_ids": ["line:1"],
                        "lines": [
                            {
                                "line_id": "line:1",
                                "text": "你好。",
                                "cue_anchor": {"line_id": "line:cue", "text": "门响了。"},
                            }
                        ],
                    },
                    "enrichment": {
                        "scene_summary": "Lin arrives.",
                        "objective": "Get an answer.",
                        "emotion": "anxious",
                        "opponent_cues": [],
                    },
                }
            ],
        }
    )
    assert rolebook.scenes[0].core.line_ids == ["line:1"]
    assert rolebook.scenes[0].enrichment.objective == "Get an answer."


def test_alias_remap_payload_is_typed() -> None:
    rule = correction_rule_adapter.validate_python(
        {
            "id": "rule:project:demo:0001",
            "project_id": "project:demo",
            "type": "ALIAS_REMAP",
            "scope": "PROJECT",
            "payload": {
                "alias": "小林",
                "from_character_id": None,
                "to_character_id": "char:project:demo:0001",
            },
            "affected_ids": ["char:project:demo:0001"],
            "created_by": "reviewer:demo",
            "version": 1,
        }
    )
    assert isinstance(rule, AliasRemapCorrectionRule)
    assert isinstance(rule.payload, AliasRemapPayload)


def test_reassign_speaker_payload_is_typed() -> None:
    rule = correction_rule_adapter.validate_python(
        {
            "id": "rule:project:demo:0002",
            "project_id": "project:demo",
            "type": "REASSIGN_SPEAKER",
            "scope": "DIALOGUE",
            "payload": {
                "dialogue_line_id": "line:scene:project:demo:0001:0001",
                "from_character_id": "char:project:demo:0001",
                "to_character_id": "char:project:demo:0002",
            },
            "affected_ids": ["line:scene:project:demo:0001:0001"],
            "created_by": "reviewer:demo",
            "version": 1,
        }
    )
    assert isinstance(rule, ReassignSpeakerCorrectionRule)
    assert isinstance(rule.payload, ReassignSpeakerPayload)


def test_alias_remap_rejects_reassign_speaker_payload() -> None:
    with pytest.raises(ValidationError):
        correction_rule_adapter.validate_python(
            {
                "id": "rule:project:demo:0001",
                "project_id": "project:demo",
                "type": "ALIAS_REMAP",
                "scope": "PROJECT",
                "payload": {
                    "dialogue_line_id": "line:scene:project:demo:0001:0001",
                    "from_character_id": None,
                    "to_character_id": "char:project:demo:0001",
                },
                "created_by": "reviewer:demo",
                "version": 1,
            }
        )


def test_reassign_speaker_rejects_alias_remap_payload() -> None:
    with pytest.raises(ValidationError):
        correction_rule_adapter.validate_python(
            {
                "id": "rule:project:demo:0002",
                "project_id": "project:demo",
                "type": "REASSIGN_SPEAKER",
                "scope": "DIALOGUE",
                "payload": {
                    "alias": "小林",
                    "from_character_id": None,
                    "to_character_id": "char:project:demo:0001",
                },
                "created_by": "reviewer:demo",
                "version": 1,
            }
        )


def test_correction_rule_json_schema_has_discriminator() -> None:
    schema = correction_rule_adapter.json_schema()

    assert schema["discriminator"]["propertyName"] == "type"
    assert len(schema["oneOf"]) == 2


def test_story_structure_defaults_schema_version() -> None:
    from packages.domain import StoryStructure

    assert StoryStructure().schema_version == "0.1"


def test_canonical_screenplay_rejects_other_schema_version() -> None:
    with pytest.raises(ValidationError):
        CanonicalScreenplay.model_validate(
            {
                "id": "screenplay:demo",
                "project_id": "project:demo",
                "schema_version": "0.2",
            }
        )


def test_character_speaker_requires_speaker_id() -> None:
    with pytest.raises(ValidationError):
        DialogueLine.model_validate(
            {
                "id": "line:scene:demo:0001",
                "scene_id": "scene:demo",
                "speaker_type": "CHARACTER",
                "text": "你好。",
                "evidence_level": "E1",
                "confidence": 0.9,
                "review_status": "APPROVED",
            }
        )


def test_character_speaker_accepts_non_empty_speaker_id() -> None:
    line = DialogueLine.model_validate(
        {
            "id": "line:scene:demo:0001",
            "scene_id": "scene:demo",
            "speaker_id": "char:demo:0001",
            "speaker_type": "CHARACTER",
            "text": "你好。",
            "evidence_level": "E1",
            "confidence": 0.9,
            "review_status": "APPROVED",
        }
    )
    assert line.speaker_id == "char:demo:0001"


def test_validation_report_fails_only_for_error_issues() -> None:
    warning_report = ValidationReport.model_validate(
        {
            "issues": [
                {
                    "issue_code": "LOW_CONFIDENCE",
                    "severity": "WARNING",
                    "message": "Review recommended.",
                    "affected_ids": ["line:1"],
                    "repairable": False,
                }
            ]
        }
    )
    error_report = ValidationReport.model_validate(
        {
            "issues": [
                {
                    "issue_code": "INVALID_REFERENCE",
                    "severity": "ERROR",
                    "message": "Source span does not exist.",
                    "affected_ids": ["src:missing"],
                    "repairable": True,
                }
            ]
        }
    )
    assert warning_report.passed is True
    assert error_report.passed is False
    assert warning_report.schema_version == "0.1"
