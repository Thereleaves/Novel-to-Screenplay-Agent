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

from packages.agent.chapter_analysis import ChapterAnalysisSession
from packages.agent.chapter_quality import read_candidate_quality
from packages.agent.chapter_runtime import ChapterRuntime
from packages.agent.proposal_assessment import read_proposal_assessment
from packages.agent.state import AgentState
from packages.domain import ReassignSpeakerCorrectionRule, SourceSpan
from packages.infra.llm import LLMProvider
from packages.infra.parsing import parse_text
from packages.storage.chapter_checkpoints import ChapterCheckpointStore


class StrictBody(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Initialize(StrictBody):
    request_id: str = Field(min_length=1, max_length=200, pattern=r"\S")
    source_artifact_id: str = Field(min_length=1, max_length=200)
    spans: list[SourceSpan] = Field(min_length=1, max_length=2000)
    max_chapter_chars: StrictInt = Field(default=6000, ge=1, le=12000)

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


class StructureArgs(StrictBody):
    review_id: str | None = None
    alias: str | None = None
    target_character_id: str | None = None

    @model_validator(mode="after")
    def one_decision(self):
        if not ((self.review_id is not None and self.alias is None and self.target_character_id is None)
                or (self.review_id is None and self.alias is not None and self.target_character_id is not None)):
            raise ValueError("ONE_STRUCTURE_DECISION_REQUIRED")
        return self


class DialogueArgs(StrictBody):
    review_id: str
    decision_id: str
    expected_speaker_id: str | None
    correction: ReassignSpeakerCorrectionRule | None = None


class AcceptArgs(StrictBody):
    decisions: dict[str, str | None]


class GenerateArgs(RetryArgs):
    target_format: str = Field(min_length=1, max_length=100, pattern=r"\S")


class Command(StrictBody):
    request_id: str = Field(min_length=1, max_length=200, pattern=r"\S")
    source_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    expected_revision: StrictInt = Field(ge=1)
    action: Literal["analyze", "continue", "review_structure", "review_dialogue", "accept", "generate"]
    arguments: dict[str, JsonValue] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_arguments(self):
        schema = {"analyze": RetryArgs, "continue": RetryArgs, "review_structure": StructureArgs,
                  "review_dialogue": DialogueArgs, "accept": AcceptArgs, "generate": GenerateArgs}[self.action]
        self.arguments = schema.model_validate(self.arguments).model_dump(mode="json")
        return self


def _safe_error(exc: Exception) -> HTTPException:
    if isinstance(exc, sqlite3.Error):
        return HTTPException(503, detail="EXPERIMENT_STORE_UNAVAILABLE")
    code = str(exc)
    if code == "CHECKPOINT_NOT_FOUND":
        return HTTPException(404, detail=code)
    if code in {"CHECKPOINT_REVISION_CONFLICT", "CHECKPOINT_SOURCE_MISMATCH",
                "CHAPTER_EXECUTION_BUSY", "COMMAND_IDEMPOTENCY_CONFLICT", "IDEMPOTENCY_CONFLICT"}:
        return HTTPException(409, detail=code)
    # Parsing errors can contain source text; never pass exception details through.
    return HTTPException(422, detail="INVALID_EXPERIMENT_STATE")


def create_chapter_experiment_app(*, enabled: bool = False,
                                  store: ChapterCheckpointStore | None = None,
                                  provider: LLMProvider | None = None,
                                  access_token: str | None = None,
                                  quality_bundle: dict | None = None,
                                  proposal_bundle: dict | None = None,
                                  proposal_assessment_bundle: dict | None = None) -> FastAPI:
    app = FastAPI(title="Experimental chapter API", docs_url=None, redoc_url=None, openapi_url=None)
    if not enabled:
        return app
    if store is None or access_token is None or len(access_token) < 32 or not access_token.isascii():
        raise ValueError("EXPLICIT_STORE_AND_STRONG_TOKEN_REQUIRED")
    runtime = ChapterRuntime(store)
    saved_quality = deepcopy(quality_bundle)
    saved_proposal = deepcopy(proposal_bundle)
    saved_proposal_assessment = deepcopy(proposal_assessment_bundle)
    quality_rubric = json.loads((Path(__file__).resolve().parents[2]
        / "notes/fixtures/dialogue_quality_rubric_v0.1.json").read_text(encoding="utf-8"))

    def authenticate(x_chapter_token: str | None = Header(default=None)):
        if x_chapter_token is None or not secrets.compare_digest(x_chapter_token.encode(), access_token.encode()):
            raise HTTPException(401, detail="EXPERIMENT_AUTH_REQUIRED")

    dependencies = [Depends(authenticate)]
    prefix = "/experimental/chapters/{project_id}/{run_id}"

    @app.put(prefix, dependencies=dependencies)
    def initialize(project_id: str, run_id: str, body: Initialize):
        try:
            session = ChapterAnalysisSession(body.spans, state=AgentState(
                project_id=project_id, run_id=run_id, source_artifact_id=body.source_artifact_id),
                max_chapter_chars=body.max_chapter_chars)
            revision = store.save(session, expected_revision=0, request_id=body.request_id)
            return {"revision": revision, "snapshot": session.snapshot()}
        except (ValueError, sqlite3.Error) as exc:
            raise _safe_error(exc) from None

    @app.get(prefix, dependencies=dependencies)
    def read(project_id: str, run_id: str, source_sha256: str):
        try:
            session, revision = store.load(project_id=project_id, run_id=run_id,
                                           expected_source_sha256=source_sha256)
            return {"revision": revision, "snapshot": session.snapshot(),
                    "generation_result": session.generation_result(),
                    "source_spans": session.checkpoint()["payload"]["spans"]}
        except (ValueError, KeyError, TypeError, sqlite3.Error) as exc:
            raise _safe_error(exc) from None

    @app.get(prefix + "/quality", dependencies=dependencies)
    async def read_quality(project_id: str, run_id: str, source_sha256: str):
        try:
            session, revision = store.load(project_id=project_id, run_id=run_id,
                                           expected_source_sha256=source_sha256)
            return await read_candidate_quality(session, revision, saved_quality, rubric=quality_rubric)
        except (ValueError, KeyError, TypeError, sqlite3.Error) as exc:
            raise _safe_error(exc) from None

    @app.get(prefix + "/proposal", dependencies=dependencies)
    async def read_proposal(project_id: str, run_id: str, source_sha256: str):
        try:
            session, revision = store.load(project_id=project_id, run_id=run_id,
                                           expected_source_sha256=source_sha256)
            return await read_proposal_assessment(session, revision, saved_proposal,
                saved_proposal_assessment, rubric=quality_rubric)
        except (ValueError, KeyError, TypeError, sqlite3.Error) as exc:
            raise _safe_error(exc) from None

    @app.put(prefix + "/source-text", dependencies=dependencies)
    def import_text(project_id: str, run_id: str, body: ImportText):
        # Reuse canonical parsing; clients never manufacture SourceSpan identities.
        # Saving is atomic and idempotent; an existing run cannot be overwritten.
        try:
            document = parse_text(body.text, filename="chapter-experiment.txt")
            initial = Initialize(request_id=body.request_id,
                source_artifact_id=f"experimental-source:{document.source_hash}",
                spans=document.spans, max_chapter_chars=body.max_chapter_chars)
            return initialize(project_id, run_id, initial)
        except ValueError as exc:
            raise _safe_error(exc) from None

    @app.get(prefix + "/diagnostic", dependencies=dependencies)
    def diagnose(project_id: str, run_id: str, source_sha256: str):
        try:
            return store.diagnose(project_id=project_id, run_id=run_id,
                                  expected_source_sha256=source_sha256)
        except (ValueError, KeyError, TypeError, sqlite3.Error) as exc:
            raise _safe_error(exc) from None

    @app.post(prefix + "/commands", dependencies=dependencies)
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
