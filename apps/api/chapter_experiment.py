"""Opt-in, separately hosted chapter experiment. Not mounted in production main.

The factory requires an explicit store, Provider (for model commands), and access
token. No environment-driven auto-enablement, upload limit changes, or recovery
HTTP endpoint. Host on loopback; token auth is not multi-user authorization.
"""
from __future__ import annotations

import json
import secrets
import sqlite3
from copy import deepcopy
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field, JsonValue, StrictBool, StrictInt, model_validator

from apps.api.chapter_quality_view import read_quality_view
from packages.agent.chapter_analysis import ChapterAnalysisSession
from packages.agent.chapter_runtime import ChapterRuntime
from packages.agent.character_profile_review import CharacterProfileReview
from packages.agent.dialogue_form_review import DialogueFormDecision
from packages.agent.dialogue_source_text_review import (
    DialogueSourceTextDecision,
    MissingExcerptDecision,
)
from packages.agent.entity_identity_review import EntityIdentityDecision
from packages.agent.entity_separation_review import EntitySeparationDecision
from packages.agent.proposal_assessment import read_proposal_assessment
from packages.agent.proposal_decision import ProposalDecision, build_decision, review_context
from packages.agent.scene_beat_review import SceneBeatDecision
from packages.agent.scene_metadata_review import SceneCastDecision, SceneMetadataDecision
from packages.agent.scene_partition_review import (
    ScenePartitionDecision,
    SceneRepartitionDecision,
    SceneRepartitionWithEntitiesDecision,
    SceneRestatementDecision,
)
from packages.agent.state import AgentState
from packages.agent.structure_correction_review import StructureCorrectionDecision
from packages.agent.structure_review import MentionDecision
from packages.agent.structure_source_review import SourceRiskReview
from packages.domain import ReassignSpeakerCorrectionRule, SourceSpan
from packages.infra.llm import LLMProvider, scene_resume_profile
from packages.infra.parsing import parse_text
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from packages.storage.proposal_decisions import ProposalDecisionStore


class StrictBody(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Initialize(StrictBody):
    request_id: str = Field(min_length=1, max_length=200, pattern=r"\S")
    source_artifact_id: str = Field(min_length=1, max_length=200)
    spans: list[SourceSpan] = Field(min_length=1, max_length=2000)
    max_chapter_chars: StrictInt = Field(default=6000, ge=1, le=12000)
    split_long_chapters: StrictBool = False

    @model_validator(mode="after")
    def bound_source(self):
        if sum(len(s.original_text) + len(s.normalized_text) for s in self.spans) > 400000:
            raise ValueError("EXPERIMENT_SOURCE_BUDGET_EXCEEDED")
        return self


class RetryArgs(StrictBody):
    retry: StrictBool = False


class ImportText(StrictBody):
    request_id: str = Field(min_length=1, max_length=200, pattern=r"\S")
    text: str = Field(min_length=1, max_length=200000)
    max_chapter_chars: StrictInt = Field(default=6000, ge=1, le=12000)
    split_long_chapters: StrictBool = False


class StructureArgs(StrictBody):
    mention_decision: MentionDecision | None = None
    review_id: str | None = None
    alias: str | None = None
    target_character_id: str | None = None

    @model_validator(mode="after")
    def one_decision(self):
        if self.mention_decision is not None:
            if any(v is not None for v in (self.review_id, self.alias, self.target_character_id)):
                raise ValueError("ONE_STRUCTURE_DECISION_REQUIRED")
            return self
        if not ((self.review_id is not None and self.alias is None and self.target_character_id is None)
                or (self.review_id is None and self.alias is not None and self.target_character_id is not None)):
            raise ValueError("ONE_STRUCTURE_DECISION_REQUIRED")
        return self


class DialogueArgs(StrictBody):
    review_id: str
    decision_id: str
    expected_speaker_id: str | None
    correction: ReassignSpeakerCorrectionRule | None = None


class FormArgs(StrictBody):
    decision: DialogueFormDecision


class TextArgs(StrictBody):
    decision: DialogueSourceTextDecision


class ExcerptArgs(StrictBody):
    decision: MissingExcerptDecision


class ProfileArgs(StrictBody):
    review: CharacterProfileReview


class AcceptArgs(StrictBody):
    decisions: dict[str, str | None]


class MetadataArgs(StrictBody):
    decision: SceneMetadataDecision | SceneCastDecision


class EntityArgs(StrictBody):
    decision: EntityIdentityDecision


class SeparationArgs(StrictBody):
    decision: EntitySeparationDecision


class PartitionArgs(StrictBody):
    decision: ScenePartitionDecision | SceneRepartitionDecision | SceneRepartitionWithEntitiesDecision | SceneRestatementDecision | StructureCorrectionDecision


class BeatArgs(StrictBody):
    decision: SceneBeatDecision


class SourceReviewArgs(StrictBody):
    review: SourceRiskReview


class GenerateArgs(RetryArgs):
    target_format: str = Field(min_length=1, max_length=100, pattern=r"\S")
    narrative_reviews: dict[str, dict] | None = None


class Command(StrictBody):
    request_id: str = Field(min_length=1, max_length=200, pattern=r"\S")
    source_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    expected_revision: StrictInt = Field(ge=1)
    action: Literal["analyze", "continue", "review_structure", "review_dialogue", "review_dialogue_form", "review_dialogue_source_text", "review_missing_excerpt", "review_character_profiles", "review_scene_metadata", "review_entity_identity", "review_entity_separation", "review_scene_partition", "review_scene_beat", "enable_source_checks", "review_source_checks", "accept", "generate"]
    arguments: dict[str, JsonValue] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_arguments(self):
        schema = {"analyze": RetryArgs, "continue": RetryArgs, "review_structure": StructureArgs,
                  "review_dialogue": DialogueArgs, "review_scene_metadata": MetadataArgs,
                  "review_dialogue_form": FormArgs, "review_dialogue_source_text": TextArgs,
                  "review_missing_excerpt": ExcerptArgs, "review_character_profiles": ProfileArgs,
                  "review_entity_identity": EntityArgs,
                  "review_entity_separation": SeparationArgs,
                  "review_scene_partition": PartitionArgs,
                  "review_scene_beat": BeatArgs,
                  "enable_source_checks": StrictBody,
                  "review_source_checks": SourceReviewArgs,
                  "accept": AcceptArgs, "generate": GenerateArgs}[self.action]
        self.arguments = schema.model_validate(self.arguments).model_dump(mode="json")
        if self.action == "review_structure" and self.arguments.get("mention_decision") is None:
            self.arguments.pop("mention_decision", None)
        return self


def _safe_error(exc: Exception) -> HTTPException:
    if isinstance(exc, sqlite3.Error):
        return HTTPException(503, detail="EXPERIMENT_STORE_UNAVAILABLE")
    code = str(exc)
    if code == "CHECKPOINT_NOT_FOUND":
        return HTTPException(404, detail=code)
    if code in {"CHAPTER_TOO_LARGE_FOR_EXPERIMENT", "CHAPTER_ATOMIC_GROUP_TOO_LARGE",
                "CHAPTER_QUOTE_BOUNDARY_AMBIGUOUS"}:
        return HTTPException(422, detail=code)
    if code in {"CHECKPOINT_REVISION_CONFLICT", "CHECKPOINT_SOURCE_MISMATCH",
                "CHAPTER_EXECUTION_BUSY", "COMMAND_IDEMPOTENCY_CONFLICT", "IDEMPOTENCY_CONFLICT",
                "PROPOSAL_ALREADY_DECIDED", "PROPOSAL_REVIEW_CONTEXT_CONFLICT"}:
        return HTTPException(409, detail=code)
    # Parsing errors can contain source text; never pass exception details through.
    return HTTPException(422, detail="INVALID_EXPERIMENT_STATE")


def create_chapter_experiment_app(*, enabled: bool = False,
                                  store: ChapterCheckpointStore | None = None,
                                  provider: LLMProvider | None = None,
                                  access_token: str | None = None,
                                  quality_bundle: dict | None = None,
                                  quality_review_findings: list | None = None,
                                  proposal_bundle: dict | None = None,
                                  proposal_assessment_bundle: dict | None = None,
                                  enable_proposal_decisions: bool = False,
                                  proposal_review_findings: list | None = None) -> FastAPI:
    app = FastAPI(title="Experimental chapter API", docs_url=None, redoc_url=None, openapi_url=None)
    if not enabled:
        return app
    if store is None or access_token is None or len(access_token) < 32 or not access_token.isascii():
        raise ValueError("EXPLICIT_STORE_AND_STRONG_TOKEN_REQUIRED")
    runtime = ChapterRuntime(store)
    saved_quality = deepcopy(quality_bundle)
    saved_quality_findings = deepcopy(quality_review_findings or [])
    saved_proposal = deepcopy(proposal_bundle)
    saved_proposal_assessment = deepcopy(proposal_assessment_bundle)
    saved_findings = deepcopy(proposal_review_findings or [])
    decisions = ProposalDecisionStore(store) if enable_proposal_decisions else None
    quality_rubrics = {f"dialogue-quality-{version}": json.loads((Path(__file__).resolve().parents[2]
        / f"notes/fixtures/dialogue_quality_rubric_v{version}.json").read_text(encoding="utf-8"))
        for version in ("0.1", "0.2")}

    def rubric_for_reports(reports):
        if not isinstance(reports, list) or any(not isinstance(r, dict) for r in reports):
            raise ValueError("INVALID_QUALITY_REPORTS")
        versions = {r.get("rubric_version") for r in reports} or {"dialogue-quality-0.1"}
        if len(versions) != 1 or not versions <= quality_rubrics.keys():
            raise ValueError("QUALITY_RUBRIC_VERSION_MISMATCH")
        return quality_rubrics[next(iter(versions))]

    def authenticate(x_chapter_token: str | None = Header(default=None)):
        if x_chapter_token is None or not secrets.compare_digest(x_chapter_token.encode(), access_token.encode()):
            raise HTTPException(401, detail="EXPERIMENT_AUTH_REQUIRED")

    dependencies = [Depends(authenticate)]
    def require_writable():
        if store.read_only:
            raise HTTPException(403, detail="EXPERIMENT_READ_ONLY")

    write_dependencies = [*dependencies, Depends(require_writable)]
    prefix = "/experimental/chapters/{project_id}/{run_id}"

    @app.put(prefix, dependencies=write_dependencies)
    def initialize(project_id: str, run_id: str, body: Initialize):
        try:
            session = ChapterAnalysisSession(body.spans, state=AgentState(
                project_id=project_id, run_id=run_id, source_artifact_id=body.source_artifact_id),
                max_chapter_chars=body.max_chapter_chars, split_long_chapters=body.split_long_chapters)
            revision = store.save(session, expected_revision=0, request_id=body.request_id)
            return {"revision": revision, "snapshot": session.snapshot()}
        except (ValueError, sqlite3.Error) as exc:
            raise _safe_error(exc) from None

    @app.get(prefix, dependencies=dependencies)
    def read(project_id: str, run_id: str, source_sha256: str):
        try:
            session, revision = store.load(project_id=project_id, run_id=run_id,
                                           expected_source_sha256=source_sha256)
            bindings = {}
            required = session.required_generation_reviews()
            if required:
                bindings["required_generation_reviews"] = required
            local = session.local_review_bindings()
            if local:
                bindings["local_review"] = local
            return {"revision": revision, "snapshot": session.snapshot(), **bindings,
                    "proposal_decisions_enabled": decisions is not None and not store.read_only,
                    "generation_result": session.generation_result(),
                    "narrative_output_review": session.narrative_output_review(),
                    "generation_progress": store.scene_progress(session, expected_revision=revision,
                                                                 profile=scene_resume_profile(provider)),
                    "source_spans": session.checkpoint()["payload"]["spans"]}
        except (ValueError, KeyError, TypeError, sqlite3.Error) as exc:
            raise _safe_error(exc) from None

    @app.get(prefix + "/quality", dependencies=dependencies)
    async def read_quality(project_id: str, run_id: str, source_sha256: str):
        try:
            session, revision = store.load(project_id=project_id, run_id=run_id,
                                           expected_source_sha256=source_sha256)
            rubric = rubric_for_reports(saved_quality["reports"] if saved_quality is not None else [])
            return await read_quality_view(session, revision, saved_quality, rubric=rubric,
                                           findings=saved_quality_findings)
        except (ValueError, KeyError, TypeError, sqlite3.Error) as exc:
            raise _safe_error(exc) from None

    @app.get(prefix + "/proposal", dependencies=dependencies)
    async def read_proposal(project_id: str, run_id: str, source_sha256: str):
        try:
            session, revision = store.load(project_id=project_id, run_id=run_id,
                                           expected_source_sha256=source_sha256)
            rubric = rubric_for_reports([saved_proposal_assessment[key] for key in (
                "original_report", "proposed_report")] if saved_proposal_assessment is not None else [])
            return await read_proposal_assessment(session, revision, saved_proposal,
                saved_proposal_assessment, rubric=rubric)
        except (ValueError, KeyError, TypeError, sqlite3.Error) as exc:
            raise _safe_error(exc) from None

    @app.put(prefix + "/source-text", dependencies=write_dependencies)
    def import_text(project_id: str, run_id: str, body: ImportText):
        # Reuse canonical parsing; clients never manufacture SourceSpan identities.
        # Saving is atomic and idempotent; an existing run cannot be overwritten.
        try:
            document = parse_text(body.text, filename="chapter-experiment.txt")
            initial = Initialize(request_id=body.request_id,
                source_artifact_id=f"experimental-source:{document.source_hash}",
                spans=document.spans, max_chapter_chars=body.max_chapter_chars,
                split_long_chapters=body.split_long_chapters)
            return initialize(project_id, run_id, initial)
        except ValueError as exc:
            raise _safe_error(exc) from None

    def decision_evidence():
        rubric = rubric_for_reports([saved_proposal_assessment[key] for key in (
            "original_report", "proposed_report")] if saved_proposal_assessment is not None else [])
        return deepcopy({"proposal": saved_proposal, "assessment": saved_proposal_assessment,
                         "rubric": rubric, "findings": saved_findings})

    @app.get(prefix + "/proposal/review-context", dependencies=dependencies)
    async def read_review_context(project_id: str, run_id: str, source_sha256: str):
        if decisions is None:
            raise HTTPException(404, detail="PROPOSAL_DECISIONS_DISABLED")
        try:
            session, revision = store.load(project_id=project_id, run_id=run_id,
                                           expected_source_sha256=source_sha256)
            context = await review_context(session, revision, decision_evidence())
            existing = await decisions.existing(binding=context["binding"], proposal_sha256=context["proposal_sha256"])
            if existing and existing["context_sha256"] != context["context_sha256"]:
                raise ValueError("PROPOSAL_REVIEW_CONTEXT_CONFLICT")
            return {**context, "existing": existing}
        except (ValueError, KeyError, TypeError, sqlite3.Error) as exc:
            raise _safe_error(exc) from None

    @app.post(prefix + "/proposal/decisions", dependencies=write_dependencies)
    async def decide_proposal(project_id: str, run_id: str, body: ProposalDecision):
        if decisions is None:
            raise HTTPException(404, detail="PROPOSAL_DECISIONS_DISABLED")
        try:
            session, revision = store.load(project_id=project_id, run_id=run_id,
                                           expected_source_sha256=body.source_sha256)
            if revision != body.expected_revision:
                raise ValueError("CHECKPOINT_REVISION_CONFLICT")
            record = await build_decision(session, revision, decision_evidence(), body)
            return decisions.save(record)
        except (ValueError, KeyError, TypeError, sqlite3.Error) as exc:
            raise _safe_error(exc) from None

    @app.get(prefix + "/diagnostic", dependencies=dependencies)
    def diagnose(project_id: str, run_id: str, source_sha256: str):
        try:
            return store.diagnose(project_id=project_id, run_id=run_id,
                                  expected_source_sha256=source_sha256)
        except (ValueError, KeyError, TypeError, sqlite3.Error) as exc:
            raise _safe_error(exc) from None

    @app.post(prefix + "/commands", dependencies=write_dependencies)
    async def execute(project_id: str, run_id: str, body: Command):
        if body.action in {"analyze", "continue", "generate"} and provider is None:
            raise HTTPException(503, detail="EXPERIMENT_PROVIDER_NOT_CONFIGURED")
        try:
            return await runtime.execute(project_id=project_id, run_id=run_id,
                source_sha256=body.source_sha256, expected_revision=body.expected_revision,
                request_id=body.request_id, action=body.action, arguments=body.arguments, provider=provider)
        except (ValueError, KeyError, TypeError, sqlite3.Error) as exc:
            raise _safe_error(exc) from None

    return app
