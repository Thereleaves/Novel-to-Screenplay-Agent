"""Strict multi-scene publication boundary; production HTTP remains single-scene."""
from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from packages.agent.multi_scene_execution import MultiSceneCandidate
from packages.agent.multi_scene_plan import build_multi_scene_plan
from packages.agent.screenplay_normalization import RawScreenplayScene, normalize_screenplay_scene
from packages.agent.single_scene_execution import _validate
from packages.agent.state import AgentState, RunLifecycleStatus
from packages.agent.validation import derive_rolebook
from packages.domain import (
    CanonicalScreenplay,
    Phase,
    Rolebook,
    SourceSpan,
    StoryStructure,
    ValidationReport,
)
from packages.storage.artifacts import read_artifact
from packages.storage.models import AgentRun, Project, SourceDocument
from packages.storage.single_scene_runtime import ClaimStaleError, _publish_verified_bundle


class MultiScenePublicationError(ValueError):
    """Redacted input rejection; no raw source or validation details."""


class _Bundle(BaseModel):
    model_config = ConfigDict(extra="forbid")
    structure_artifact_id: str
    screenplay: CanonicalScreenplay
    rolebooks: list[Rolebook]
    validation: ValidationReport


def publish_multi_scene_candidate(
    session: Session, *, candidate: MultiSceneCandidate,
    claimed_checkpoint: str, data_dir: str | Path,
) -> list[str]:
    """Re-read persisted input, revalidate entire bundle, then atomically publish.

    No arbitrary offline state is trusted. A caller must already hold an ADAPT
    RUNNING checkpoint claim. This function does not claim or dispatch execution.
    """
    invalid = False
    try:
        state = AgentState.model_validate_json(claimed_checkpoint)
        row = session.get(AgentRun, state.run_id)
        if row is None or row.checkpoint != claimed_checkpoint:
            raise ClaimStaleError("Multi-scene claim expired")
        if (state.phase is not Phase.ADAPT or state.lifecycle_status is not RunLifecycleStatus.RUNNING
                or state.task or state.pending_review_ids or state.screenplay_artifact_id
                or state.rolebook_artifact_ids):
            raise ValueError
        project = session.get(Project, state.project_id)
        source = session.get(SourceDocument, state.source_artifact_id)
        if (project is None or source is None or source.project_id != state.project_id
                or candidate.source_artifact_id != source.id
                or candidate.target_format != project.target_format):
            raise ValueError
        artifact, payload = read_artifact(session, artifact_id=state.structure_artifact_id)
        if artifact.project_id != state.project_id or artifact.type != "structure":
            raise ValueError
        story = StoryStructure.model_validate(payload)
        spans = [SourceSpan.model_validate(value) for value in json.loads(
            Path(source.text_path).with_name("spans.json").read_text(encoding="utf-8"),
        )]
        preclaim = state.model_copy(update={"lifecycle_status": RunLifecycleStatus.PENDING})
        plan = build_multi_scene_plan(
            story, spans, state=preclaim, structure_artifact_id=artifact.id,
        )
        if plan.status != "READY" or plan != candidate.plan:
            raise ValueError
        bundle = _Bundle.model_validate({
            "structure_artifact_id": artifact.id,
            "screenplay": candidate.screenplay.model_dump(mode="python", warnings=False),
            "rolebooks": [book.model_dump(mode="python", warnings=False) for book in candidate.rolebooks],
            "validation": candidate.validation.model_dump(mode="python", warnings=False),
        })
        if (bundle.screenplay.project_id != state.project_id
                or bundle.screenplay.id != f"screenplay:{state.project_id}:{state.run_id}"
                or [s.source_scene_id for s in bundle.screenplay.scenes]
                != [s.scene_id for s in plan.scenes]):
            raise ValueError
        # Exact coverage across the whole plan, not just a superficially passed report.
        for scene, item in zip(bundle.screenplay.scenes, plan.scenes, strict=True):
            source_scene = next(s for s in story.scenes if s.id == item.scene_id)
            raw = RawScreenplayScene.model_validate({
                "source_scene_id": scene.source_scene_id,
                "blocks": [b.model_dump(mode="json", exclude={"id", "scene_id"})
                           for b in scene.blocks],
            })
            normalized = normalize_screenplay_scene(
                raw, scene=source_scene, structure=story, source_spans=spans,
                project_id=state.project_id, target_format=candidate.target_format,
            )
            if normalized != scene:
                raise ValueError
            actual = [b.line_id for b in scene.blocks if b.line_id is not None]
            if len(actual) != len(set(actual)) or set(actual) != set(item.line_ids):
                raise ValueError
        speakers = list(dict.fromkeys(
            block.speaker_id for scene in bundle.screenplay.scenes for block in scene.blocks
            if block.block_type.value == "DIALOGUE"
        ))
        if bundle.rolebooks != [derive_rolebook(bundle.screenplay, speaker) for speaker in speakers]:
            raise ValueError
        report = _validate(story, spans, bundle.screenplay, bundle.rolebooks)
        if not report.passed or report != bundle.validation:
            raise ValueError
    except ClaimStaleError:
        session.rollback()
        raise
    except Exception:  # noqa: BLE001 -- never expose persisted input or nested payload.
        session.rollback()
        invalid = True
    if invalid:
        raise MultiScenePublicationError("MULTI_SCENE_PUBLICATION_REJECTED")
    verified_state = AgentState.model_validate({
        **state.model_dump(mode="python"), "phase": Phase.VERIFY, "task": None,
        "validation_issues": report.issues,
    })
    return _publish_verified_bundle(
        session, candidate=bundle, state=verified_state,
        claimed_checkpoint=claimed_checkpoint, data_dir=data_dir,
    )
