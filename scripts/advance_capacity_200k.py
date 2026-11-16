"""Explicit bounded fixed-fixture acceptance batch; never a human signoff.

Only the declared synthetic oracle can accept a chapter. Unknown content, review
items, provider failure or budget exhaustion stop the whole batch without retry.
"""
import argparse
import asyncio
import json
import sys
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.check_capacity_200k import PROJECT, RUN, fresh_session, manifest
from scripts.check_capacity_200k_oracle import review
from scripts.run_capacity_200k import ChapterCheckpointStore, step


async def advance(directory: Path):
    try:
        for _ in range(40):
            current = await step(directory, "inspect", "", {})
            snapshot = current["snapshot"]
            if snapshot["status"] == "COMPLETE_ANALYSIS":
                break
            index = snapshot["analysis_units"]["current_unit_index"] + 1
            if snapshot["status"] != "WAITING_REVIEW":
                result = await step(directory, "analyze", f"analyze-{index:02d}", {})
                if result["status"] != "SUCCEEDED":
                    raise ValueError("ANALYSIS_FAILED")
                snapshot = (await step(directory, "inspect", "", {}))["snapshot"]
            accepted = review(snapshot)
            with (directory / f"review-{index:02d}.json").open("x", encoding="utf-8") as handle:
                json.dump(accepted, handle, ensure_ascii=False, indent=2)
            result = await step(directory, "accept", f"accept-{index:02d}",
                                {"decisions": accepted["decisions"]})
            if result["status"] != "SUCCEEDED":
                raise ValueError("ACCEPT_FAILED")
            print(json.dumps({"accepted_unit": index, "budget": result["budget"]}), flush=True)
        result = await step(directory, "generate", "generate-all", {"target_format": "short_drama"})
        print(json.dumps(result), flush=True)
        if result["status"] != "SUCCEEDED":
            raise ValueError("GENERATION_FAILED")
        saved, revision = ChapterCheckpointStore(directory / "chapters.sqlite", read_only=True).load(
            project_id=PROJECT, run_id=RUN, expected_source_sha256=manifest()["source_sha256"])
        candidate = saved.generation_result()["candidate"]
        scenes = candidate["screenplay"]["scenes"]
        initial = fresh_session().checkpoint()["payload"]["spans"]
        expected = [s["id"] for s in initial if '苏晚说：“我记住了。”' in s["normalized_text"]]
        actual = [b for scene in scenes for b in scene["blocks"] if b["block_type"] == "DIALOGUE"]
        if (len(scenes) != 40 or len(actual) != 40
                or [b["source_span_ids"] for b in actual] != [[sid] for sid in expected]
                or any(b["text"] != "我记住了。" or b["speaker_id"] != "char:capacity-200k:0001" for b in actual)
                or any(not scene["blocks"][0]["text"].startswith("场景") for scene in scenes)):
            raise ValueError("GENERATED_FIXED_ORACLE_MISMATCH")
        receipt = {"status": "PASS_SYNTHETIC_200K_FIXED_ORACLE_NOT_SEMANTIC_SIGNOFF",
                   "revision": revision, "scenes": len(scenes), "dialogues": len(actual),
                   "budget": result["budget"], "published": False, "human_signoff": False}
        with (directory / "completion.json").open("x") as handle:
            json.dump(receipt, handle, indent=2)
    except Exception as exc:
        stop = {"status": "STOPPED_NOT_FULL_ACCEPTANCE", "error": type(exc).__name__, "reason": str(exc)}
        with (directory / "STOP.json").open("x") as handle:
            json.dump(stop, handle, indent=2)
        print(json.dumps(stop), flush=True)
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    if args.execute:
        asyncio.run(advance(args.directory))
    else:
        print("DRY_RUN_NO_CALLS_NO_WRITES")
