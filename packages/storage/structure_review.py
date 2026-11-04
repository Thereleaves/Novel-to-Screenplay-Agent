"""Read a private review snapshot through the run's exact structure binding."""
from __future__ import annotations

import json
from pathlib import Path

from sqlalchemy import select

from packages.agent.structure_review import StructureReviewSnapshot
from packages.storage.models import Artifact, ArtifactDependency


def load_structure_review(session, state) -> StructureReviewSnapshot | None:
    if not state.structure_artifact_id:
        return None
    links = session.scalars(select(ArtifactDependency).where(
        ArtifactDependency.upstream_id == state.structure_artifact_id,
        ArtifactDependency.relation == "review_snapshot",
    )).all()
    if not links:
        return None
    if len(links) != 1:
        raise ValueError("review snapshot binding is ambiguous")
    artifact = session.get(Artifact, links[0].downstream_id)
    if artifact is None or artifact.project_id != state.project_id or artifact.type != "structure_review":
        raise ValueError("review snapshot ownership invalid")
    payload = json.loads(Path(artifact.path).read_text("utf-8"))
    if payload["run_id"] != state.run_id or payload["source_id"] != state.source_artifact_id:
        raise ValueError("review snapshot run/source binding invalid")
    snapshot = StructureReviewSnapshot.model_validate(payload["snapshot"])
    structure = session.get(Artifact, state.structure_artifact_id)
    if (structure is None or structure.project_id != state.project_id or structure.type != "structure"
            or snapshot.project_id != state.project_id
            or snapshot.normalized().structure.model_dump(mode="json") != json.loads(
                Path(structure.path).read_text("utf-8"))):
        raise ValueError("review snapshot differs from bound structure")
    return snapshot
