"""Publish an analysis snapshot and its checkpoint in one DB transaction."""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from packages.agent import AgentState
from packages.agent.structure_review import StructureReviewSnapshot
from packages.domain import StoryStructure
from packages.storage.models import Artifact, ArtifactDependency, ReviewDecisionReceipt
from packages.storage.single_scene_runtime import conditional_write_checkpoint


def publish_analysis(
    session: Session, *, original: AgentState, result: AgentState,
    structure: StoryStructure, data_dir: str,
    review_snapshot: StructureReviewSnapshot | None = None,
    receipt: dict | None = None,
) -> AgentState:
    """No overwrite, no half-visible snapshot; rollback only files owned here.

    SQLite's conditional UPDATE acquires the write lock before version allocation.
    A process crash can still leave an unindexed file, as with result publication.
    """
    created: Path | None = None
    temporary: Path | None = None
    review_path: Path | None = None
    try:
        if (result.run_id != original.run_id or result.project_id != original.project_id
                or result.source_artifact_id != original.source_artifact_id):
            raise ValueError("analysis publication binding mismatch")
        expected = original.model_dump_json()
        conditional_write_checkpoint(
            session, run_id=original.run_id, expected_checkpoint=expected, state=original,
        )
        version = (session.scalar(select(func.max(Artifact.version)).where(
            Artifact.project_id == original.project_id, Artifact.type == "structure",
        )) or 0) + 1
        artifact_id = f"structure:{original.project_id}:v{version}"
        directory = Path(data_dir) / original.project_id / "artifacts" / "structure"
        directory.mkdir(parents=True, exist_ok=True)
        destination = directory / f"v{version}.json"
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=directory, suffix=".tmp", delete=False,
        ) as stream:
            temporary = Path(stream.name)
            json.dump(structure.model_dump(mode="json"), stream, ensure_ascii=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, destination)
        created = destination
        session.add(Artifact(
            id=artifact_id, project_id=original.project_id, type="structure", version=version,
            path=str(destination), schema_version="0.1", status="created",
        ))
        final = result.model_copy(deep=True, update={"structure_artifact_id": artifact_id})
        if review_snapshot is not None:
            if (review_snapshot.project_id != original.project_id
                    or review_snapshot.normalized().structure != structure):
                raise ValueError("review snapshot does not match canonical structure")
            review_destination = directory / f"v{version}.review.json"
            # Exclusive create: never replace a previous review snapshot.
            with review_destination.open("x", encoding="utf-8") as stream:
                review_path = review_destination
                json.dump({"run_id": original.run_id, "source_id": original.source_artifact_id,
                           "snapshot": review_snapshot.model_dump(mode="json")}, stream,
                          ensure_ascii=False)
                stream.flush()
                os.fsync(stream.fileno())
            review_id = f"structure-review:{original.project_id}:v{version}"
            session.add(Artifact(id=review_id, project_id=original.project_id,
                                 type="structure_review", version=version, path=str(review_path),
                                 schema_version="0.1", status="created"))
            session.add(ArtifactDependency(upstream_id=artifact_id, downstream_id=review_id,
                                           relation="review_snapshot"))
        if receipt is not None:
            session.add(ReviewDecisionReceipt(
                **receipt, run_id=original.run_id, structure_artifact_id=artifact_id,
                stale_artifact_ids="[]", response=final.model_dump_json(),
            ))
        conditional_write_checkpoint(
            session, run_id=original.run_id, expected_checkpoint=expected, state=final,
        )
        session.commit()
        return final
    except BaseException:
        session.rollback()
        if created is not None:
            created.unlink(missing_ok=True)
        if review_path is not None:
            review_path.unlink(missing_ok=True)
        raise
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
