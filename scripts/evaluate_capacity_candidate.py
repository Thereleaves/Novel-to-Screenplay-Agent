"""Offline synthetic-fixture checks; never equate marker coverage with semantics."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.check_capacity_ladder import TIERS, inspect_tier, source_for


def evaluate(source: str, result: dict | None, characters: list[dict]) -> dict:
    if result is None or result["outcome"] != "READY_CANDIDATE" or result["candidate"] is None:
        return {"status": "NO_COMPLETE_CANDIDATE", "published": False}
    candidate = result["candidate"]
    names = {item["id"]: item["canonical_name"] for item in characters}
    expected = [("林澈" if line.startswith("林澈") else "苏晚", re.search(r"“([^”]+)”", line).group(1))
                for line in source.splitlines() if "“" in line]
    blocks = [block for scene in candidate["screenplay"]["scenes"] for block in scene["blocks"]]
    actual = [(names.get(b["speaker_id"]), b["text"]) for b in blocks if b["block_type"] == "DIALOGUE"]
    text = "\n".join(b["text"] for b in blocks)
    markers = re.findall(r"第\d+室第\d+项登记", source)
    missing = [marker for marker in markers if marker not in text]
    narrative = [line for line in source.splitlines() if line and "“" not in line
                 and not re.match(r"第\d+章", line)]
    unmatched = [line for line in narrative if line not in text]
    compressed = [{"block_id": block["id"], "text": block["text"],
                   "source_span_ids": block["source_span_ids"], "rationale": block.get("rationale")}
                  for block in blocks if block.get("transformation_type") == "COMPRESS"]
    passed = candidate["validation"]["passed"] and actual == expected and not missing
    return {"status": "PASS_SYNTHETIC_CHECKS" if passed else "REVIEW_REQUIRED", "published": False,
            "dialogue_order_text_speakers_match": actual == expected,
            "expected_dialogue_count": len(expected), "actual_dialogue_count": len(actual),
            "expected_registration_markers": len(markers), "missing_registration_markers": missing,
            "compression_blocks_for_review": compressed,
            "marker_note": "Missing exact markers can be represented by valid compression; inspect evidence before calling omission",
            "narrative_paragraph_count": len(narrative), "non_exact_narrative_paragraphs": unmatched,
            "non_exact_note": "Paraphrases can be valid; unmatched paragraphs require inspection, not automatic deletion",
            "scenes": len(candidate["screenplay"]["scenes"]), "rolebooks": len(candidate["rolebooks"]),
            "validation_passed": candidate["validation"]["passed"], "issues": candidate["validation"]["issues"],
            "scope": "Fixed fixture dialogue and marker checks only, not full semantic fidelity certification"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--tier", choices=list(TIERS), default="small")
    args = parser.parse_args()
    from packages.storage.chapter_checkpoints import ChapterCheckpointStore
    source = source_for(args.tier)
    plan = inspect_tier(args.tier)
    store = ChapterCheckpointStore(args.directory / f"{args.tier}.sqlite", read_only=True)
    run, revision = store.load(project_id=f"capacity-{args.tier}", run_id=f"run:capacity-{args.tier}",
                               expected_source_sha256=plan["source_sha256"])
    result = evaluate(source, run.generation_result(), run.snapshot()["accepted_structure"]["characters"])
    result.update(checkpoint_revision=revision, source_sha256=plan["source_sha256"])
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["status"] == "PASS_SYNTHETIC_CHECKS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
