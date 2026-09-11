"""Domain Schema v0.1.3 shared by all P0 application components."""

from __future__ import annotations

from enum import Enum
from typing import Annotated, Literal, TypeAlias

from pydantic import BaseModel, ConfigDict, Field, model_validator

NonEmptyStr = Annotated[str, Field(min_length=1)]
Confidence = Annotated[float, Field(ge=0.0, le=1.0)]
NonNegativeInt = Annotated[int, Field(ge=0)]


class DomainModel(BaseModel):
    """Strict base model used to prevent silent shared-contract drift."""

    model_config = ConfigDict(extra="forbid")


class Phase(str, Enum):
    INGEST = "INGEST"
    ANALYZE = "ANALYZE"
    REVIEW = "REVIEW"
    ADAPT = "ADAPT"
    DERIVE = "DERIVE"
    VERIFY = "VERIFY"
    REPAIR = "REPAIR"
    EXPORT = "EXPORT"


class Task(str, Enum):
    PARSE_SOURCE = "PARSE_SOURCE"
    INDEX_SOURCE_SPANS = "INDEX_SOURCE_SPANS"
    EXTRACT_STRUCTURE = "EXTRACT_STRUCTURE"
    RESOLVE_CHARACTERS = "RESOLVE_CHARACTERS"
    SPLIT_SCENES = "SPLIT_SCENES"
    ATTRIBUTE_DIALOGUE = "ATTRIBUTE_DIALOGUE"
    ADAPT_SCENE = "ADAPT_SCENE"
    DERIVE_ROLEBOOK = "DERIVE_ROLEBOOK"
    VALIDATE_REFERENCES = "VALIDATE_REFERENCES"
    VALIDATE_EVIDENCE = "VALIDATE_EVIDENCE"
    VALIDATE_ROLEBOOK = "VALIDATE_ROLEBOOK"
    REPAIR_SCENE = "REPAIR_SCENE"
    EXPORT_MARKDOWN = "EXPORT_MARKDOWN"
    EXPORT_DOCX = "EXPORT_DOCX"


class TimeOfDay(str, Enum):
    DAWN = "DAWN"
    DAY = "DAY"
    DUSK = "DUSK"
    NIGHT = "NIGHT"
    UNKNOWN = "UNKNOWN"


class SpeakerType(str, Enum):
    CHARACTER = "CHARACTER"
    NARRATOR = "NARRATOR"
    INNER_VOICE = "INNER_VOICE"
    UNKNOWN = "UNKNOWN"


class EvidenceLevel(str, Enum):
    E1 = "E1"
    E2 = "E2"
    E3 = "E3"
    E4 = "E4"
    E5 = "E5"


class ReviewStatus(str, Enum):
    NOT_REQUIRED = "NOT_REQUIRED"
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    CORRECTED = "CORRECTED"


class ScreenplayBlockType(str, Enum):
    SCENE_HEADING = "SCENE_HEADING"
    ACTION = "ACTION"
    DIALOGUE = "DIALOGUE"
    PARENTHETICAL = "PARENTHETICAL"
    TRANSITION = "TRANSITION"


class TransformationType(str, Enum):
    QUOTE = "QUOTE"
    PARAPHRASE = "PARAPHRASE"
    VISUALIZE = "VISUALIZE"
    COMPRESS = "COMPRESS"
    ADDITION = "ADDITION"


class CorrectionType(str, Enum):
    ALIAS_REMAP = "ALIAS_REMAP"
    REASSIGN_SPEAKER = "REASSIGN_SPEAKER"


class CorrectionScope(str, Enum):
    PROJECT = "PROJECT"
    CHAPTER = "CHAPTER"
    SCENE = "SCENE"
    DIALOGUE = "DIALOGUE"


class ValidationSeverity(str, Enum):
    ERROR = "ERROR"
    WARNING = "WARNING"
    INFO = "INFO"


class SourceSpan(DomainModel):
    id: NonEmptyStr
    document_id: NonEmptyStr
    chapter_index: NonNegativeInt
    paragraph_index: NonNegativeInt
    original_text: str
    normalized_text: str

    @model_validator(mode="after")
    def validate_id(self) -> SourceSpan:
        expected = f"src:{self.document_id}:{self.chapter_index}:{self.paragraph_index}"
        if self.id != expected:
            raise ValueError(f"id must equal {expected!r}")
        return self


class Character(DomainModel):
    id: NonEmptyStr
    canonical_name: NonEmptyStr
    aliases: list[str] = Field(default_factory=list)
    role_type: str | None = None
    traits: list[str] = Field(default_factory=list)


class Scene(DomainModel):
    id: NonEmptyStr
    chapter_id: NonEmptyStr
    source_span_ids: list[str] = Field(default_factory=list)
    location: str | None = None
    time_of_day: TimeOfDay | None = None
    cast_ids: list[str] = Field(default_factory=list)
    summary: str
    beats: list[str] = Field(default_factory=list)
    boundary_reason: str | None = None
    confidence: Confidence


class DialogueLine(DomainModel):
    id: NonEmptyStr
    scene_id: NonEmptyStr
    speaker_id: str | None = None
    speaker_type: SpeakerType
    text: str
    emotion: str | None = None
    cue_before: str | None = None
    source_span_ids: list[str] = Field(default_factory=list)
    evidence_level: EvidenceLevel
    confidence: Confidence
    review_status: ReviewStatus

    @model_validator(mode="after")
    def validate_character_speaker(self) -> DialogueLine:
        if self.speaker_type is SpeakerType.CHARACTER and (
            self.speaker_id is None or not self.speaker_id.strip()
        ):
            raise ValueError("speaker_id is required when speaker_type is CHARACTER")
        return self


class StoryStructure(DomainModel):
    characters: list[Character] = Field(default_factory=list)
    scenes: list[Scene] = Field(default_factory=list)
    dialogues: list[DialogueLine] = Field(default_factory=list)
    schema_version: Literal["0.1"] = "0.1"


class ScreenplayBlock(DomainModel):
    id: NonEmptyStr
    scene_id: NonEmptyStr
    block_type: ScreenplayBlockType
    line_id: str | None = None
    speaker_id: str | None = None
    text: str
    source_span_ids: list[str] = Field(default_factory=list)
    transformation_type: TransformationType
    confidence: Confidence | None = None
    rationale: str | None = None

    @model_validator(mode="after")
    def validate_dialogue_speaker(self) -> ScreenplayBlock:
        if self.block_type is ScreenplayBlockType.DIALOGUE and (
            self.speaker_id is None or not self.speaker_id.strip()
        ):
            raise ValueError("speaker_id is required when block_type is DIALOGUE")
        return self

    @model_validator(mode="after")
    def validate_evidence(self) -> ScreenplayBlock:
        if self.source_span_ids:
            return self
        if self.transformation_type is not TransformationType.ADDITION:
            raise ValueError("a block without source_span_ids must be an ADDITION")
        if self.rationale is None or not self.rationale.strip():
            raise ValueError("an ADDITION without source_span_ids requires a rationale")
        return self


class ScreenplayScene(DomainModel):
    id: NonEmptyStr
    source_scene_id: NonEmptyStr
    cast_ids: list[str] = Field(default_factory=list)
    blocks: list[ScreenplayBlock] = Field(default_factory=list)


class CanonicalScreenplay(DomainModel):
    id: NonEmptyStr
    project_id: NonEmptyStr
    scenes: list[ScreenplayScene] = Field(default_factory=list)
    schema_version: Literal["0.1"] = "0.1"


class CueAnchor(DomainModel):
    line_id: str | None = None
    text: NonEmptyStr


class RolebookLineReference(DomainModel):
    line_id: NonEmptyStr
    text: str
    cue_anchor: CueAnchor | None = None


class RolebookSceneCore(DomainModel):
    character_id: NonEmptyStr
    scene_id: NonEmptyStr
    scene_order: NonNegativeInt
    line_ids: list[str] = Field(default_factory=list)
    lines: list[RolebookLineReference] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_line_ids(self) -> RolebookSceneCore:
        referenced_ids = [line.line_id for line in self.lines]
        if self.line_ids != referenced_ids:
            raise ValueError("line_ids must match lines in the same order")
        return self


class RolebookSceneEnrichment(DomainModel):
    scene_summary: str | None = None
    objective: str | None = None
    emotion: str | None = None
    opponent_cues: list[CueAnchor] = Field(default_factory=list)


class RolebookScene(DomainModel):
    core: RolebookSceneCore
    enrichment: RolebookSceneEnrichment = Field(default_factory=RolebookSceneEnrichment)


class Rolebook(DomainModel):
    id: NonEmptyStr
    project_id: NonEmptyStr
    character_id: NonEmptyStr
    scenes: list[RolebookScene] = Field(default_factory=list)
    schema_version: Literal["0.1"] = "0.1"

    @model_validator(mode="after")
    def validate_internal_consistency(self) -> Rolebook:
        line_text_by_id: dict[str, str] = {}
        for scene in self.scenes:
            if scene.core.character_id != self.character_id:
                raise ValueError("every rolebook scene must use the rolebook character_id")
            for line in scene.core.lines:
                existing_text = line_text_by_id.setdefault(line.line_id, line.text)
                if existing_text != line.text:
                    raise ValueError("the same line_id must always have the same text")
        return self


class AliasRemapPayload(DomainModel):
    alias: NonEmptyStr
    from_character_id: NonEmptyStr | None = None
    to_character_id: NonEmptyStr


class ReassignSpeakerPayload(DomainModel):
    dialogue_line_id: NonEmptyStr
    from_character_id: NonEmptyStr | None = None
    to_character_id: NonEmptyStr


class _CorrectionRuleBase(DomainModel):
    id: NonEmptyStr
    project_id: NonEmptyStr
    scope: CorrectionScope
    affected_ids: list[str] = Field(default_factory=list)
    created_by: NonEmptyStr
    version: Annotated[int, Field(ge=1)]


class AliasRemapCorrectionRule(_CorrectionRuleBase):
    type: Literal[CorrectionType.ALIAS_REMAP]
    payload: AliasRemapPayload


class ReassignSpeakerCorrectionRule(_CorrectionRuleBase):
    type: Literal[CorrectionType.REASSIGN_SPEAKER]
    payload: ReassignSpeakerPayload


CorrectionRule: TypeAlias = Annotated[
    AliasRemapCorrectionRule | ReassignSpeakerCorrectionRule,
    Field(discriminator="type"),
]


class ValidationIssue(DomainModel):
    issue_code: NonEmptyStr
    severity: ValidationSeverity
    message: NonEmptyStr
    affected_ids: list[str] = Field(default_factory=list)
    repairable: bool


class ValidationReport(DomainModel):
    issues: list[ValidationIssue] = Field(default_factory=list)
    passed: bool = True
    schema_version: Literal["0.1"] = "0.1"

    @model_validator(mode="after")
    def derive_passed(self) -> ValidationReport:
        object.__setattr__(
            self,
            "passed",
            not any(issue.severity is ValidationSeverity.ERROR for issue in self.issues),
        )
        return self
