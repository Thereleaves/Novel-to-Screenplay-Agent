"""Read-only fixture review aid; never approves identities or calls a model."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from packages.infra.parsing import parse_text
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.check_capacity_ladder import TIERS, inspect_tier, source_for


def inspect(directory: Path, tier: str) -> dict:
    plan = inspect_tier(tier)
    session, revision = ChapterCheckpointStore(directory / f"{tier}.sqlite", read_only=True).load(
        project_id=f"capacity-{tier}", run_id=f"run:capacity-{tier}", expected_source_sha256=plan["source_sha256"])
    snapshot = session.snapshot()
    candidate = snapshot["candidate"]
    if not candidate or not candidate["story_structure"]:
        return {"revision": revision, "status": "NO_REVIEWABLE_STORY", "snapshot_status": snapshot["status"]}
    chapter = snapshot["current_chapter_index"]
    spans = [s for s in parse_text(source_for(tier), filename=f"capacity-{tier}.txt").spans
             if s.chapter_index == chapter]
    expected = [("林澈" if s.normalized_text.startswith("林澈") else "苏晚",
                 re.search(r"“([^”]+)”", s.normalized_text).group(1)) for s in spans if "“" in s.normalized_text]
    story = candidate["story_structure"]
    names = {c["id"]: c["canonical_name"] for c in story["characters"]}
    actual = [(names.get(line["speaker_id"]), line["text"]) for line in story["dialogues"]]
    return {"revision": revision, "chapter_number": chapter + 1, "characters": names,
            "pending": candidate["pending_review_ids"], "structure_paused": bool(candidate["structure_review_snapshot"]),
            "unresolved": candidate["structure_core"]["unresolved"], "dialogues": actual,
            "exact_dialogue_oracle": actual == expected,
            "exact_span_coverage": [sid for scene in story["scenes"] for sid in scene["source_span_ids"]] == [s.id for s in spans],
            "scene_summaries": [s["summary"] for s in story["scenes"]], "automatic_approval": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--tier", choices=list(TIERS), required=True)
    args = parser.parse_args()
    print(json.dumps(inspect(args.directory, args.tier), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
