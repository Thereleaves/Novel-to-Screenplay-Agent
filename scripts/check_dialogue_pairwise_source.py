"""Bounded source-ID diagnostic; default zero-call/zero-write preflight.

Frozen v0.1/v0.2 code and evidence remain untouched. No automatic continuation,
publication, brace fixing or retry on semantic disagreements.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from dataclasses import asdict
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from packages.agent import dialogue_pairwise_flat as semantic
from packages.agent import dialogue_pairwise_source as judge
from packages.agent.human_dialogue_review import digest
from packages.infra.bounded_llm import BoundedDeepSeekProvider, RequestBudget
from packages.infra.llm import DeepSeekProvider
from scripts import check_dialogue_pairwise_flat as previous
from scripts.check_dialogue_pairwise import initial_record, judge_configuration
from scripts.dialogue_human_review import read_json, write_json
from scripts.inspect_dialogue_changes import _inside
from scripts.prepare_dialogue_v2_review import file_sha256

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "notes/reviews/A_DIALOGUE_PAIRWISE_SOURCE_PLAN_2026-11-13.json"
PREVIOUS_RESULT = ROOT / "notes/reviews/A_DIALOGUE_PAIRWISE_FLAT_RESULT_2026-11-12.json"


def manifest(*, include_saved=False, judge_source="separate"):
    plan = read_json(PLAN)
    if plan["prompt_version"] != judge.PROMPT_VERSION:
        raise ValueError("FROZEN_PROMPT_MISMATCH")
    frozen = previous.manifest(include_saved=include_saved, judge_source=judge_source)
    if (frozen["design"]["fixture_sha256"] != plan["fixture_sha256"]
            or frozen["design"]["rubric_sha256"] != plan["rubric_sha256"]):
        raise ValueError("FROZEN_INPUT_DESIGN_MISMATCH")
    frozen.update(protocol="dialogue-pairwise-source-benchmark-1", prompt_version=judge.PROMPT_VERSION,
        design=plan, design_plan_file_sha256=file_sha256(PLAN))
    frozen["implementation_sha256"].update({name: file_sha256(ROOT / name) for name in (
        "packages/agent/dialogue_pairwise_source.py", "scripts/check_dialogue_pairwise_source.py")})
    if include_saved:
        if file_sha256(PREVIOUS_RESULT) != plan["previous_result_sha256"]:
            raise ValueError("PREVIOUS_RESULT_CHANGED")
        old = read_json(PREVIOUS_RESULT)
        for name, expected in old["frozen_sha256"].items():
            if file_sha256(_inside(ROOT / old["evidence_directory"], name)) != expected:
                raise ValueError("PREVIOUS_FAILED_RUN_CHANGED")
        previous.verify_saved(ROOT / old["evidence_directory"])
        frozen["previous_attempt"] = {"report_sha256": file_sha256(PREVIOUS_RESULT),
                                      "frozen_sha256": old["frozen_sha256"]}
    else:
        frozen["previous_attempt"] = None
    # Include the actual schema injected by the provider, not just user text.
    schema = json.dumps(judge.RawSourceOpinion.model_json_schema(), ensure_ascii=False)
    sizes = []
    for p in frozen["pairs"]:
        for first in ("original", "proposed"):
            messages = DeepSeekProvider._with_schema(judge.messages_for(
                p["original"], p["proposed"], rubric=frozen["rubric"], first=first), schema)
            sizes.append(sum(len(v) for message in messages for v in message.values()))
    frozen["preflight_max_input_chars"] = max(sizes)
    if max(sizes) > frozen["budget"]["max_input_chars"] or frozen["budget"]["max_requests"] > 24:
        raise ValueError("FROZEN_BUDGET_EXCEEDED")
    summarize_benchmark(frozen, [])
    return frozen


def summarize_benchmark(frozen, results):
    pairs = {p["case_id"]: p for p in frozen["pairs"]}
    projected = []
    for row in results:
        p = pairs[row["case_id"]]
        report = row["report"]
        if report != judge.build_pairwise_report(report["wire_response"], p["original"], p["proposed"],
                                                 rubric=frozen["rubric"], first=report["first"]):
            raise ValueError("SOURCE_REPORT_BINDING_MISMATCH")
        resolved = judge.resolve_opinion(report["wire_response"], p["original"]["source_context"])
        projected.append({"case_id": row["case_id"], "report": semantic.build_pairwise_report(resolved,
            p["original"], p["proposed"], rubric=frozen["rubric"], first=report["first"])})
    summary = previous.summarize_benchmark(frozen, projected)
    return {**summary, "wire_protocol": judge.PROTOCOL,
            "validated_source_responses": len(results), "normalization": "PROGRAM_SOURCE_IDS_NOT_SEMANTIC_CERTIFICATION"}


async def run_benchmark(provider, frozen, record, persist=None):
    summarize_benchmark(frozen, [])
    if record != initial_record(frozen):
        raise ValueError("FRESH_RECORD_REQUIRED")
    pairs = {p["case_id"]: p for p in frozen["pairs"]}

    class Recorder:
        def __init__(self, number, task):
            self.number, self.task = number, task

        async def generate_json(self, **kwargs):
            raw = await provider.generate_json(**kwargs)
            if persist:
                persist(self.number, {"task": self.task, "response": raw.model_dump(mode="json")})
            return raw

    for number, task in enumerate(frozen["tasks"], 1):
        p = pairs[task["case_id"]]
        record["active_task"] = task
        report = await judge.assess_pair(Recorder(number, task), p["original"], p["proposed"],
                                         rubric=frozen["rubric"], first=task["first"])
        record["results"].append({"case_id": p["case_id"], "report": report})
    record.pop("active_task", None)
    record["status"] = "DIAGNOSTIC_COMPLETE_NOT_QUALITY_CERTIFICATION"


async def execute(directory, frozen, *, allow_same_model=False):
    summarize_benchmark(frozen, [])
    if directory.resolve().parent != (ROOT / "data/real_acceptance").resolve():
        raise ValueError("FRESH_ISOLATED_DIRECTORY_REQUIRED")
    if frozen != manifest(include_saved=frozen["source_binding"] is not None, judge_source=frozen["judge"]["source"]):
        raise ValueError("FROZEN_INPUTS_CHANGED")
    profile, connection = judge_configuration(frozen["judge"]["source"])
    if not profile["credentials_ready"]:
        raise ValueError("FROZEN_JUDGE_CONFIGURATION_REQUIRED")
    if (profile["source"] == "existing" or profile["model"] == "deepseek-chat") and not allow_same_model:
        raise ValueError("EXPLICIT_SAME_MODEL_DIAGNOSTIC_REQUIRED")
    directory.mkdir(mode=0o700, exist_ok=False)
    write_json(directory / "manifest.json", frozen)
    budget = RequestBudget(directory / "budget.sqlite", **frozen["budget"])
    record, provider = initial_record(frozen), None

    class CapturingProvider(BoundedDeepSeekProvider):
        raw_count = 0

        async def _generate_text(self, **kwargs):
            value = await super()._generate_text(**kwargs)
            self.raw_count += 1
            write_json(directory / f"raw-{self.raw_count:02d}.json", {
                "stage": kwargs["stage"], "prompt_version": kwargs["prompt_version"], "content": value})
            return value

    def persist(number, value):
        write_json(directory / f"structured-{number:02d}.json", value)
        print(json.dumps({"structured_responses": number, "logical_calls_max": len(frozen["tasks"])}), flush=True)

    try:
        provider = CapturingProvider(budget=budget, **connection, timeout_seconds=90)
        await run_benchmark(provider, frozen, record, persist)
    except Exception as exc:  # noqa: BLE001 - no provider exception text or raw input in logs.
        record.update(status="FAILED_STOPPED", error_type=type(exc).__name__)
    finally:
        if provider is not None:
            try:
                await provider.close()
            except Exception as exc:  # noqa: BLE001 - keep partial evidence.
                record.update(status="FAILED_STOPPED", close_error_type=type(exc).__name__)
        record["budget"] = budget.status()
        record["provider_calls"] = ([] if provider is None else
            [{k: v for k, v in asdict(c).items() if k != "cost"} for c in provider.logger.records])
        record["summary"] = summarize_benchmark(frozen, record["results"])
        record["artifacts_sha256"] = {p.name: file_sha256(p) for p in sorted(directory.iterdir()) if p.is_file()}
        write_json(directory / "result.json", record)
        for p in directory.iterdir():
            if p.is_file():
                p.chmod(0o600)
    return record


def verify_saved(directory):
    frozen, record = (read_json(directory / name) for name in ("manifest.json", "result.json"))
    if record["manifest_sha256"] != digest(frozen):
        raise ValueError("MANIFEST_BINDING_MISMATCH")
    for name, expected in record["artifacts_sha256"].items():
        if file_sha256(_inside(directory, name)) != expected:
            raise ValueError("RAW_OR_STRUCTURED_ARTIFACT_CHANGED")
    if set(record["artifacts_sha256"]) != {p.name for p in directory.iterdir() if p.is_file() and p.name != "result.json"}:
        raise ValueError("ARTIFACT_INVENTORY_CHANGED")
    summary = summarize_benchmark(frozen, record["results"])
    if summary != record["summary"]:
        raise ValueError("SUMMARY_BINDING_MISMATCH")
    if (record["decision"] != "KEEP_ORIGINAL" or record["published"] is not False or record["applied"] is not False
            or record["human_responses"] != 0 or record["quality_improvement_established"] is not False):
        raise ValueError("READ_ONLY_BOUNDARY_VIOLATION")
    if (record["status"] not in {"DIAGNOSTIC_COMPLETE_NOT_QUALITY_CERTIFICATION", "FAILED_STOPPED"}
            or (record["status"] == "DIAGNOSTIC_COMPLETE_NOT_QUALITY_CERTIFICATION" and not summary["complete"])):
        raise ValueError("COMPLETION_STATUS_INVALID")
    for number, row in enumerate(record["results"], 1):
        if read_json(directory / f"structured-{number:02d}.json") != {
                "task": frozen["tasks"][number - 1], "response": row["report"]["wire_response"]}:
            raise ValueError("STRUCTURED_RESPONSE_BINDING_MISMATCH")
    return {"status": "SAVED_BINDING_VERIFIED", "writes": False, "model_calls": 0,
            "source_status": record["status"], "summary": summary}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--include-saved", action="store_true")
    parser.add_argument("--judge-source", choices=("separate", "existing"), default="separate")
    parser.add_argument("--allow-same-model", action="store_true")
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--workdir", type=Path)
    parser.add_argument("--verify-dir", type=Path)
    args = parser.parse_args()
    if args.verify_dir and (args.execute or args.workdir or args.include_saved or args.allow_same_model):
        parser.error("--verify-dir is a separate read-only mode")
    if args.execute != (args.workdir is not None):
        parser.error("Use both --execute and fresh --workdir, or neither")
    try:
        if args.verify_dir:
            check = verify_saved(args.verify_dir)
            print(json.dumps({k: v for k, v in check.items() if k != "summary"}))
            return 0
        frozen = manifest(include_saved=args.include_saved, judge_source=args.judge_source)
        if not args.execute:
            print(json.dumps({"status": "DRY_RUN", "writes": False, "model_calls": 0,
                "pairs": len(frozen["pairs"]), "logical_calls": len(frozen["tasks"]), "budget": frozen["budget"],
                "preflight_max_input_chars": frozen["preflight_max_input_chars"], "judge": frozen["judge"]}))
            return 0
        record = asyncio.run(execute(args.workdir, frozen, allow_same_model=args.allow_same_model))
    except (ValueError, OSError, KeyError, TypeError):
        parser.exit(2, "SOURCE_JUDGE_INPUT_OR_OUTPUT_REJECTED: check configuration, binding and fresh directory.\n")
    print(json.dumps({"status": record["status"], "budget": record["budget"], "decision": record["decision"]}))
    return 0 if record["status"] == "DIAGNOSTIC_COMPLETE_NOT_QUALITY_CERTIFICATION" else 1


if __name__ == "__main__":
    raise SystemExit(main())

