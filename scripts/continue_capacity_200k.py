"""Explicit exploratory capacity continuation; preserve the original scene-count failure.

Allow contiguous same-room partitions, not lost/duplicated source or changed facts.
The original stopped trial stays failed; this is a different, versioned endpoint.
"""
import argparse
import asyncio
import hashlib
import json
import os
import shutil
import sys
from dataclasses import asdict
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from packages.agent.chapter_runtime import ChapterRuntime
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.check_capacity_200k import PROJECT, RUN, fresh_session, manifest
from scripts.check_capacity_200k_oracle import review
from scripts.run_capacity_200k import CapacityProvider, RecordedProvider, SettledBudget, step


def review_partition(snapshot):
    # Use the original oracle for character/dialogue/metadata validation, but
    # validate each scene and the complete source partition before combining a
    # temporary view. Never modify the actual candidate or persisted scene list.
    value = json.loads(json.dumps(snapshot))
    candidate = value.get("candidate")
    if not candidate or not candidate.get("story_structure"):
        raise ValueError("CANDIDATE_REQUIRED")
    scenes = candidate["story_structure"]["scenes"]
    index = value["analysis_units"]["current_unit_index"]
    expected = fresh_session().snapshot()["analysis_units"]["units"][index]["source_span_ids"]
    if not 1 <= len(scenes) <= 10:
        raise ValueError("PARTITION_SCENE_LIMIT")
    flattened = [sid for scene in scenes for sid in scene["source_span_ids"]]
    if flattened != expected or any(not scene["source_span_ids"] for scene in scenes):
        raise ValueError("PARTITION_SOURCE_MISMATCH")
    if any(scene["location"] != f"第{index + 1}号登记室" or scene["time_of_day"] != "DAY"
           or scene["cast_ids"] != ["char:capacity-200k:0001"] for scene in scenes):
        raise ValueError("PARTITION_METADATA_MISMATCH")
    candidate["story_structure"]["scenes"] = [{**scenes[0], "source_span_ids": flattened}]
    result = review(value)
    result.update(status="PASS_PARTITION_CAPACITY_ORACLE_NOT_SCENE_QUALITY", scene_count=len(scenes),
                  original_scene_count_rule_passed=len(scenes) == 1,
                  fingerprint=snapshot["fingerprint"])
    return result


async def execute(directory, action, request, arguments):
    current = await step(directory, "inspect", "", {})  # Validates original immutable bindings.
    budget = SettledBudget(directory / "currency-v2.sqlite")
    provider = None
    output = directory / f"continuation-{request}.json"
    receipt = {"status": "INCOMPLETE", "action": action, "arguments": arguments}
    with output.open("x") as handle:
        json.dump(receipt, handle)
    try:
        if action in {"analyze", "generate"}:
            provider = RecordedProvider(CapacityProvider(budget, os.environ["DEEPSEEK_API_KEY"]),
                                        directory, f"capacity-{request}")
        result = await ChapterRuntime(ChapterCheckpointStore(directory / "chapters.sqlite")).execute(
            project_id=PROJECT, run_id=RUN, source_sha256=manifest()["source_sha256"],
            expected_revision=current["revision"], request_id=f"capacity-v2-{request}",
            action=action, arguments=arguments, provider=provider)
        receipt.update(status=result["status"], result=result)
        if result["status"] != "SUCCEEDED":
            raise ValueError(f"CONTINUATION_{action.upper()}_FAILED")
    finally:
        receipt["provider_calls"] = []
        if provider:
            await provider.close()
            for record in provider.logger.records:
                entry = asdict(record)
                entry.pop("cost", None)
                receipt["provider_calls"].append(entry)
        receipt["budget"] = budget.status()
        output.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    return receipt


async def advance(directory):
    original_stop = directory / "STOP.json"
    if json.loads(original_stop.read_text()).get("reason") != "FIXED_ROOM_SCENE_COUNT_MISMATCH":
        raise ValueError("ONLY_PARTITION_ORACLE_STOP_CAN_CONTINUE")
    current = await step(directory, "inspect", "", {})
    # Preserve the exact stopped database/ledger bytes before continuation adds
    # new revisions. The source and old receipts are never overwritten.
    archive = directory / "original-stop-snapshot"
    archive.mkdir(mode=0o700, exist_ok=False)
    for path in sorted(directory.iterdir()):
        if path.is_file():
            shutil.copy2(path, archive / path.name)
    protocol = {"version": "capacity-partition-v2-exploratory",
        "original_stop_sha256": hashlib.sha256(original_stop.read_bytes()).hexdigest(),
        "starting_revision": current["revision"], "source_sha256": manifest()["source_sha256"],
        "starting_budget": current["budget"], "cumulative_limit_cny": 10,
        "scope": "Capacity/source/metadata/dialogue invariants; over-segmentation remains a separate failed quality rule",
        "implementation_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "no_retry": True, "no_publication": True}
    # A second invocation cannot silently restart, respend, or overwrite evidence.
    with (directory / "continuation-plan.json").open("x", encoding="utf-8") as handle:
        json.dump(protocol, handle, indent=2)
    try:
        for _ in range(40):
            current = await step(directory, "inspect", "", {})
            snapshot = current["snapshot"]
            if snapshot["status"] == "COMPLETE_ANALYSIS":
                break
            index = snapshot["analysis_units"]["current_unit_index"] + 1
            if snapshot["status"] != "WAITING_REVIEW":
                await execute(directory, "analyze", f"analyze-{index:02d}", {})
                snapshot = (await step(directory, "inspect", "", {}))["snapshot"]
            accepted = review_partition(snapshot)
            with (directory / f"partition-review-{index:02d}.json").open("x", encoding="utf-8") as handle:
                json.dump(accepted, handle, ensure_ascii=False, indent=2)
            result = await execute(directory, "accept", f"accept-{index:02d}", {"decisions": accepted["decisions"]})
            print(json.dumps({"accepted_unit": index, "scenes": accepted["scene_count"],
                              "budget": result["budget"]}), flush=True)
        receipt = await execute(directory, "generate", "generate-all", {"target_format": "short_drama"})
        saved, revision = ChapterCheckpointStore(directory / "chapters.sqlite", read_only=True).load(
            project_id=PROJECT, run_id=RUN, expected_source_sha256=manifest()["source_sha256"])
        candidate = saved.generation_result()["candidate"]
        scenes = candidate["screenplay"]["scenes"]
        source = fresh_session().checkpoint()["payload"]["spans"]
        expected = [s["id"] for s in source if '苏晚说：“我记住了。”' in s["normalized_text"]]
        lines = [b for scene in scenes for b in scene["blocks"] if b["block_type"] == "DIALOGUE"]
        if (len(scenes) != len(saved.snapshot()["accepted_structure"]["scenes"])
                or len(lines) != 40 or [b["source_span_ids"] for b in lines] != [[sid] for sid in expected]
                or any(b["text"] != "我记住了。" or b["speaker_id"] != "char:capacity-200k:0001" for b in lines)
                or any(not scene["blocks"][0]["text"].startswith("场景") for scene in scenes)):
            raise ValueError("GENERATED_FIXED_ORACLE_MISMATCH")
        result = {"status": "PASS_EXPLORATORY_SYNTHETIC_CAPACITY_NOT_SEMANTIC_APPROVAL", "revision": revision,
                  "scenes": len(scenes), "dialogues": len(lines), "budget": receipt["budget"],
                  "original_scene_count_trial_passed": False, "published": False, "human_signoff": False}
        with (directory / "continuation-completion.json").open("x") as handle:
            json.dump(result, handle, indent=2)
        print(json.dumps(result), flush=True)
    except Exception as exc:
        stopped = {"status": "STOPPED_CONTINUATION", "error": type(exc).__name__, "reason": str(exc)}
        with (directory / "CONTINUATION-STOP.json").open("x") as handle:
            json.dump(stopped, handle, indent=2)
        print(json.dumps(stopped), flush=True)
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
