"""Bind saved capacity candidates to score-only inputs. No Provider, writes or scores."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from packages.agent.dialogue_quality import prepare_scene_quality_input, serialized
from packages.domain import CanonicalScreenplay, StoryStructure
from packages.infra.parsing import parse_text
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.check_capacity_ladder import TIERS, inspect_tier, source_for

RULES = "只评分，不改写。保留原文事实、人物意图、台词归属和关键对白；不得新增无依据的信息。"


def inspect(directory: Path, tier: str) -> dict:
    source = source_for(tier)
    source_hash = inspect_tier(tier)["source_sha256"]
    run_id = f"run:capacity-{tier}"
    run, revision = ChapterCheckpointStore(directory / f"{tier}.sqlite", read_only=True).load(
        project_id=f"capacity-{tier}", run_id=run_id, expected_source_sha256=source_hash)
    result = run.generation_result()
    if not result or result["outcome"] != "READY_CANDIDATE" or not result["candidate"]:
        raise ValueError("COMPLETE_SAVED_CANDIDATE_REQUIRED")
    candidate = result["candidate"]
    screenplay = CanonicalScreenplay.model_validate(candidate["screenplay"])
    structure = StoryStructure.model_validate(run.snapshot()["accepted_structure"])
    spans = parse_text(source, filename=f"capacity-{tier}.txt").spans
    requests = [prepare_scene_quality_input(screenplay, structure, spans,
        scene_id=scene.source_scene_id, run_id=run_id, artifact_id=screenplay.id,
        adaptation_rules=RULES) for scene in screenplay.scenes]
    return {
        "status": "INPUTS_BOUND_NOT_SCORED", "revision": revision,
        "source_sha256": source_hash, "model_calls": 0, "published": False,
        "candidate_sha256": hashlib.sha256(serialized(candidate).encode()).hexdigest(),
        "scenes": [{"scene_id": request.scene_id, "artifact_id": request.artifact_id,
            "line_ids": [line.line_id for line in request.lines],
            "line_count": len(request.lines),
            "input_sha256": hashlib.sha256(serialized(request.model_dump()).encode()).hexdigest(),
            "payload_chars": len(serialized(request.model_dump()))} for request in requests],
        "scope": "Bound input availability only; no calibrated scores or human preferences",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--tier", choices=list(TIERS), default="medium")
    args = parser.parse_args()
    print(json.dumps(inspect(args.directory, args.tier), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
