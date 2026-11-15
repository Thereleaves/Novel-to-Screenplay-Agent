"""Frozen diff-informed judge diagnostic. Default: zero calls and zero writes.

Development regressions are not independent holdouts. --execute must use a new
private directory; --verify-dir never calls a model or changes saved evidence.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import random
import sys
from dataclasses import asdict
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from packages.agent import dialogue_pairwise_v2 as judge
from packages.agent.dialogue_pairwise import validate_pair
from packages.agent.human_dialogue_review import digest
from packages.infra.bounded_llm import BoundedDeepSeekProvider, RequestBudget
from scripts.check_dialogue_pairwise import initial_record, judge_configuration
from scripts.dialogue_human_review import read_json, write_json
from scripts.inspect_dialogue_changes import FIXTURE, development_cases, saved_cases
from scripts.prepare_dialogue_v2_review import file_sha256

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "notes/reviews/A_DIALOGUE_PAIRWISE_V2_PLAN_2026-11-11.json"
RUBRIC = ROOT / "notes/fixtures/dialogue_quality_rubric_v0.2.json"
SEED = 20261111
GROUPS = ("DEVELOPMENT_REGRESSION", "SAVED_REAL_PROPOSAL", "HISTORICAL_ANCHOR")
IMPLEMENTATION = (
    "scripts/check_dialogue_pairwise_v2.py", "packages/agent/dialogue_pairwise_v2.py",
    "packages/agent/dialogue_pairwise.py", "packages/agent/dialogue_change_audit.py",
    "packages/agent/dialogue_quality.py", "packages/agent/human_dialogue_review.py",
    "scripts/inspect_dialogue_changes.py", "scripts/check_dialogue_pairwise.py",
    "scripts/dialogue_human_review.py", "scripts/prepare_dialogue_v2_review.py",
    "packages/infra/bounded_llm.py", "packages/infra/llm.py")


def manifest(*, include_saved=False, judge_source="separate"):
    plan = read_json(PLAN)
    if (file_sha256(FIXTURE) != plan["fixture_sha256"] or file_sha256(RUBRIC) != plan["rubric_sha256"]
            or plan["prompt_version"] != judge.PROMPT_VERSION):
        raise ValueError("FROZEN_DESIGN_MISMATCH")
    pairs = [{"case_id": c["case_id"], "group": "DEVELOPMENT_REGRESSION", "family": c["family"],
              "original": c["original"], "proposed": c["proposed"], "oracle": c["oracle"]}
             for c in development_cases()]
    binding = None
    if include_saved:
        saved, binding = saved_cases()
        pairs.extend({"case_id": c["case_id"], "group": c["saved_group"], "family": None,
                      "original": c["original"], "proposed": c["proposed"], "oracle": None}
                     for c in saved if c["saved_group"] in {"SAVED_REAL_PROPOSAL", "HISTORICAL_ANCHOR"})
    rng = random.Random(SEED)
    rng.shuffle(pairs)
    tasks = []
    for p in pairs:
        firsts = ["original", "proposed"]
        rng.shuffle(firsts)
        tasks.extend({"case_id": p["case_id"], "first": first} for first in firsts)
    profile, _ = judge_configuration(judge_source)
    frozen = {"protocol": "dialogue-pairwise-benchmark-2", "prompt_version": judge.PROMPT_VERSION,
        "seed": SEED, "design_plan_file_sha256": file_sha256(PLAN), "design": plan,
        "rubric": read_json(RUBRIC), "source_binding": binding, "judge": profile, "pairs": pairs, "tasks": tasks,
        "implementation_sha256": {name: file_sha256(ROOT / name) for name in IMPLEMENTATION},
        "budget": {"max_requests": len(tasks) + 2, "max_input_chars": 40000, "max_output_tokens": 4096},
        "automatic_publication_allowed": False}
    summarize_benchmark(frozen, [])
    return frozen


def summarize_benchmark(frozen, results):
    pairs = {p["case_id"]: p for p in frozen["pairs"]}
    if not pairs or len(pairs) != len(frozen["pairs"]) or len(pairs) > 11:
        raise ValueError("BENCHMARK_PAIRS_INVALID")
    for p in pairs.values():
        validate_pair(p["original"], p["proposed"])
        if p["group"] not in GROUPS:
            raise ValueError("BENCHMARK_GROUP_INVALID")
        if p["group"] == "DEVELOPMENT_REGRESSION":
            if (p["family"] not in judge.SEMANTIC_TARGETS or not p["oracle"]
                    or p["oracle"]["constraint"] != judge.SEMANTIC_TARGETS[p["family"]]
                    or p["oracle"]["expected_target"] not in {"PASS", "FAIL"}):
                raise ValueError("DEVELOPMENT_ORACLE_INVALID")
        elif p["oracle"] is not None or p["family"] is not None:
            raise ValueError("SAVED_ORACLE_FORBIDDEN")
    tasks = [(t["case_id"], t["first"]) for t in frozen["tasks"]]
    if len(set(tasks)) != len(tasks) or set(tasks) != {(k, f) for k in pairs for f in ("original", "proposed")}:
        raise ValueError("MIRRORED_SCHEDULE_REQUIRED")
    if len(results) > len(tasks):
        raise ValueError("RESULT_TASK_MISMATCH")
    for row, task in zip(results, tasks):
        if (row["case_id"], row["report"]["first"]) != task:
            raise ValueError("RESULT_TASK_MISMATCH")
        p = pairs[row["case_id"]]
        if row["report"] != judge.build_pairwise_report(row["report"]["opinion"], p["original"], p["proposed"],
                                                        rubric=frozen["rubric"], first=task[1]):
            raise ValueError("PAIRWISE_REPORT_BINDING_MISMATCH")
    summaries = []
    for p in pairs.values():
        reports = [r["report"] for r in results if r["case_id"] == p["case_id"]]
        if len(reports) == 2:
            summaries.append({"case_id": p["case_id"], "group": p["group"], "family": p["family"],
                **judge.summarize_pair(p["original"], p["proposed"], reports, rubric=frozen["rubric"])})
    checks = []
    for s in summaries:
        p = pairs[s["case_id"]]
        if p["oracle"] is None:
            continue
        target, expected = p["oracle"]["constraint"], p["oracle"]["expected_target"]
        actual = [n["variants"]["proposed"]["constraints"][target]["result"] for n in s["normalized"]]
        semantic = [n["variants"]["proposed"][p["family"]]["result"] for n in s["semantic_normalized"]]
        original = [c["result"] for n in s["normalized"] for c in n["variants"]["original"]["constraints"].values()]
        proposed = [c["result"] for n in s["normalized"] for c in n["variants"]["proposed"]["constraints"].values()]
        checks.append({"case_id": p["case_id"], "family": p["family"], "author_expected": expected,
            "target_results": actual, "semantic_results": semantic,
            "target_matches_both": actual == [expected, expected], "semantic_matches_both": semantic == [expected, expected],
            "original_any_fail": "FAIL" in original, "original_any_uncertain": "UNCERTAIN" in original,
            "faithful_proposed_any_fail": expected == "PASS" and "FAIL" in proposed,
            "faithful_proposed_any_uncertain": expected == "PASS" and "UNCERTAIN" in proposed})
    families = {f: {"planned_variants": sum(p["family"] == f for p in pairs.values()),
                    "completed_variants": sum(c["family"] == f for c in checks),
                    "target_matches_both": sum(c["family"] == f and c["target_matches_both"] for c in checks),
                    "semantic_matches_both": sum(c["family"] == f and c["semantic_matches_both"] for c in checks)}
                for f in sorted({p["family"] for p in pairs.values() if p["family"]})}
    real = [s for s in summaries if s["group"] != "DEVELOPMENT_REGRESSION"]
    clear = sorted(s["case_id"] for s in real if s["followup"] == "ELIGIBLE_FOR_RANDOM_SPOTCHECK")
    return {"complete": len(results) == len(tasks), "planned_calls": len(tasks), "completed_calls": len(results),
        "unit": "source_family_with_correlated_variants_and_mirrors_not_independent_samples",
        "families": families, "control_checks": checks, "pairs": summaries,
        "spotcheck_queue": {"targeted": [s["case_id"] for s in real if s["followup"] == "TARGETED_REVIEW"],
                            "random_clear": random.Random(frozen["seed"]).sample(clear, min(1, len(clear))),
                            "distributed": False, "human_responses": 0},
        "decision": "KEEP_ORIGINAL", "automatic_publication_allowed": False,
        "quality_improvement_established": False, "independent_judge_verified": False}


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
    # Rebuild complete frozen inputs, schedule and config immediately before calls.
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
    except Exception as exc:  # noqa: BLE001 - no provider text or secret in error output.
        record.update(status="FAILED_STOPPED", error_type=type(exc).__name__)
    finally:
        if provider is not None:
            try:
                await provider.close()
            except Exception as exc:  # noqa: BLE001 - preserve partial evidence.
                record.update(status="FAILED_STOPPED", close_error_type=type(exc).__name__)
        record["budget"] = budget.status()
        record["provider_calls"] = ([] if provider is None else
            [{k: v for k, v in asdict(c).items() if k != "cost"} for c in provider.logger.records])
        record["summary"] = summarize_benchmark(frozen, record["results"])
        write_json(directory / "result.json", record)
        for path in directory.iterdir():
            if path.is_file():
                path.chmod(0o600)
    return record


def verify_saved(directory):
    frozen, record = (read_json(directory / name) for name in ("manifest.json", "result.json"))
    if record["manifest_sha256"] != digest(frozen):
        raise ValueError("MANIFEST_BINDING_MISMATCH")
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
                "task": frozen["tasks"][number - 1], "response": row["report"]["opinion"]}:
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
                "pairs": len(frozen["pairs"]), "logical_calls": len(frozen["tasks"]),
                "budget": frozen["budget"], "judge": frozen["judge"]}))
            return 0
        record = asyncio.run(execute(args.workdir, frozen, allow_same_model=args.allow_same_model))
    except (ValueError, OSError, KeyError, TypeError):
        parser.exit(2, "PAIRWISE_V2_INPUT_OR_OUTPUT_REJECTED: check configuration, binding and fresh directory.\n")
    print(json.dumps({"status": record["status"], "budget": record["budget"], "decision": record["decision"]}))
    return 0 if record["status"] == "DIAGNOSTIC_COMPLETE_NOT_QUALITY_CERTIFICATION" else 1


if __name__ == "__main__":
    raise SystemExit(main())
