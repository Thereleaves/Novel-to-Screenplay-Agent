"""Offline same-source inputs, not a diagnostic, authenticity check or release gate."""
from __future__ import annotations

from packages.agent.chapter_quality import RULES
from packages.agent.dialogue_quality import prepare_scene_quality_input
from packages.agent.human_dialogue_review import digest
from packages.domain import CanonicalScreenplay, SourceSpan, StoryStructure


def prepare_obligation_inputs(session, revision: int):
    if type(revision) is not int or revision < 1:
        raise ValueError("POSITIVE_CHECKPOINT_REVISION_REQUIRED")
    result = session.generation_result()
    if not result or result["outcome"] != "READY_CANDIDATE" or not result["candidate"]:
        raise ValueError("COMPLETE_SAVED_CANDIDATE_REQUIRED")
    candidate = result["candidate"]
    snapshot = session.snapshot()
    payload = session.checkpoint()["payload"]
    model = CanonicalScreenplay.model_validate(candidate["screenplay"])
    structure = StoryStructure.model_validate(snapshot["accepted_structure"])
    spans = [SourceSpan.model_validate(s) for s in payload["spans"]]
    screenplay = candidate["screenplay"]
    if (screenplay["project_id"] != snapshot["project_id"]
            or screenplay["id"] != f"screenplay:{snapshot['project_id']}:{snapshot['run_id']}"):
        raise ValueError("CANDIDATE_OWNER_MISMATCH")
    scenes = screenplay["scenes"]
    if len({s["id"] for s in scenes}) != len(scenes):
        raise ValueError("DUPLICATE_SCREENPLAY_SCENE")
    if (len({s["source_scene_id"] for s in scenes}) != len(scenes)
            or any(sum(s.id == row["source_scene_id"] for s in structure.scenes) != 1 for row in scenes)):
        raise ValueError("ONE_TO_ONE_SOURCE_SCENE_REQUIRED")
    rows = []
    for scene in scenes:
        if not any(block["block_type"] == "DIALOGUE" for block in scene["blocks"]):
            rows.append({"screenplay_scene_id": scene["id"], "source_scene_id": scene["source_scene_id"],
                         "status": "NOT_APPLICABLE_NO_DIALOGUE", "input": None, "input_sha256": None})
            continue
        request = prepare_scene_quality_input(model, structure, spans, scene_id=scene["source_scene_id"],
            run_id=snapshot["run_id"], artifact_id=model.id, adaptation_rules=RULES).model_dump()
        rows.append({"screenplay_scene_id": scene["id"], "source_scene_id": scene["source_scene_id"],
                     "status": "INPUT_PREPARED_NOT_ASSESSED", "input_sha256": digest(request), "input": request})
    content = {
        "kind": "SAVED_CHAPTER_OBLIGATION_INPUTS_V1",
        "binding": {"project_id": snapshot["project_id"], "run_id": snapshot["run_id"],
                    "source_sha256": snapshot["source_sha256"], "revision": revision,
                    "candidate_sha256": digest(candidate),
                    "structure_sha256": digest(snapshot["accepted_structure"]),
                    "source_spans_sha256": digest(payload["spans"])},
        "scenes": rows,
        "status": "INPUTS_PREPARED_NOT_ASSESSED", "model_calls": 0,
        "published": False, "applied": False, "automatic_publication_allowed": False,
        "semantic_fidelity_certified": False,
    }
    return {**content, "manifest_sha256": digest(content)}


def verify_obligation_inputs(session, revision: int, manifest):
    """Rebuild from the current saved candidate; a recomputed external hash is insufficient."""
    expected = prepare_obligation_inputs(session, revision)
    if manifest != expected or digest(manifest) != digest(expected):
        raise ValueError("SAVED_OBLIGATION_INPUT_BINDING_MISMATCH")
    return {"status": "SAME_SOURCE_INPUTS_VERIFIED_NOT_ASSESSED",
            "binding": expected["binding"], "manifest_sha256": expected["manifest_sha256"],
            "scene_count": len(expected["scenes"]), "model_calls": 0,
            "prepared_scene_count": sum(row["input"] is not None for row in expected["scenes"]),
            "no_dialogue_scene_count": sum(row["input"] is None for row in expected["scenes"]),
            "published": False, "applied": False, "automatic_publication_allowed": False}
