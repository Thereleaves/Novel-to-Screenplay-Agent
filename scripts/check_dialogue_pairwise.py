"""Frozen behavioral controls + mirrored pairwise diagnostics, never auto-publication.

Default is zero-call, zero-write preflight. Explicit execution uses a fresh private
directory and bounded HTTP allowance. No retries after content disagreement.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import random
import sys
from dataclasses import asdict
from pathlib import Path
from urllib.parse import urlsplit

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from packages.agent.dialogue_pairwise import (
    PROMPT_VERSION,
    assess_pair,
    build_pairwise_report,
    summarize_pair,
    validate_pair,
)
from packages.agent.dialogue_quality import QualityInput, serialized
from packages.agent.human_dialogue_review import digest
from packages.infra.bounded_llm import BoundedDeepSeekProvider, RequestBudget
from scripts.dialogue_human_review import read_json, write_json
from scripts.dialogue_quality_cases import complex_cases
from scripts.prepare_dialogue_v2_review import file_sha256, load_study

ROOT = Path(__file__).resolve().parents[1]
SEED = 20261111
FIXTURE = ROOT / "notes/fixtures/dialogue_pairwise_holdout_v0.1.json"
RUBRIC = ROOT / "notes/fixtures/dialogue_quality_rubric_v0.2.json"
PLAN = ROOT / "notes/reviews/A_DIALOGUE_PAIRWISE_PLAN_2026-11-11.json"
GROUPS = ("DEVELOPMENT_CONTROL", "HELD_OUT_AUTHORED_CONTROL", "SAVED_REAL_PROPOSAL", "HISTORICAL_ANCHOR")


def controls():
    samples = {c["case"]: c for c in complex_cases(SEED)}
    rows = [{"case_id": name, "group": "DEVELOPMENT_CONTROL",
             "original": samples[name + "_baseline"]["request"],
             "proposed": samples[name + "_changed"]["request"],
             "target_constraint": next(iter(samples[name + "_changed"]["expected"]))}
            for name in ("knowledge", "reported_speech", "meaningful_repeat")]
    for i, case in enumerate(read_json(FIXTURE)["cases"], 1):
        request = QualityInput(run_id="run:pairwise-fixed", artifact_id="temporary", scene_id=f"scene:{i}",
            source_context=serialized({"narrative": case["narrative"], "original_dialogues": case["lines"]}),
            character_context=case["characters"], lines=case["lines"],
            adaptation_rules="允许不改变含义的措辞改进；保留事实、人物意图、条件与否定、操作顺序、实际说话人和必要发言。",
            unassessable_dimensions=["character_consistency"])
        if case["expected_original"] != "PASS" or case["expected_changed"] != "FAIL":
            raise ValueError("CONTROL_EXPECTATION_REQUIRED")
        rows.append({"case_id": case["case_id"], "group": "HELD_OUT_AUTHORED_CONTROL",
                     "original": request.model_dump(),
                     "proposed": {**request.model_dump(), "lines": case["changed_lines"]},
                     "target_constraint": case["target_constraint"]})
    return rows


def judge_configuration(source):
    """Return secrets only in ephemeral connection data, never the public profile."""
    if source == "existing":
        key = os.environ.get("DEEPSEEK_API_KEY", "")
        endpoint = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
        model = os.environ.get("LLM_QUALITY_MODEL", "deepseek-chat")
        relation = "SAME_PROVIDER_DIAGNOSTIC_NOT_INDEPENDENT_JUDGE"
    elif source == "separate":
        key = os.environ.get("LLM_JUDGE_API_KEY", "")
        endpoint = os.environ.get("LLM_JUDGE_BASE_URL", "")
        model = os.environ.get("LLM_JUDGE_MODEL", "")
        relation = ("SAME_MODEL_ID_NOT_INDEPENDENT_JUDGE" if model == "deepseek-chat" else
                    "SEPARATE_CONFIGURATION_INDEPENDENCE_NOT_VERIFIED")
    else:
        raise ValueError("JUDGE_SOURCE_UNKNOWN")
    if endpoint:
        parsed = urlsplit(endpoint)
        if (parsed.scheme != "https" or not parsed.hostname or parsed.username is not None
                or parsed.password is not None or parsed.query or parsed.fragment):
            raise ValueError("JUDGE_ENDPOINT_REJECTED")
    if model and (len(model) > 120 or any(c.isspace() for c in model)):
        raise ValueError("JUDGE_MODEL_REJECTED")
    profile = {"source": source, "model": model or None,
               "endpoint_sha256": digest({"endpoint": endpoint.rstrip("/")}) if endpoint else None,
               "credentials_ready": bool(key and endpoint and model), "relationship": relation,
               "independent_judge_verified": False}
    return profile, {"api_key": key, "base_url": endpoint, "quality_model": model}


async def manifest(*, include_saved=False, judge_source="separate"):
    plan = read_json(PLAN)
    if (file_sha256(FIXTURE) != plan["holdout_file_sha256"] or file_sha256(RUBRIC) != plan["rubric_file_sha256"]
            or plan["prompt_version"] != PROMPT_VERSION):
        raise ValueError("FROZEN_DESIGN_MISMATCH")
    pairs = controls()
    source_binding = None
    if include_saved:
        plan, study = await load_study()
        source_binding = {"study_sha256": digest(study.model_dump()), "inputs": plan["inputs"]}
        for pair in study.pairs:
            if pair.provenance == "SAVED_MODEL_PROPOSAL":
                pairs.append({"case_id": pair.pair_id,
                    "group": "HISTORICAL_ANCHOR" if pair.pair_id == "historical_punctuation_anchor" else "SAVED_REAL_PROPOSAL",
                    "original": pair.original.model_dump(), "proposed": pair.proposed.model_dump(),
                    "target_constraint": None})
    rng = random.Random(SEED)
    rng.shuffle(pairs)
    tasks = []
    for pair in pairs:
        firsts = ["original", "proposed"]
        rng.shuffle(firsts)
        tasks.extend({"case_id": pair["case_id"], "first": first} for first in firsts)
    if len({p["case_id"] for p in pairs}) != len(pairs):
        raise ValueError("DUPLICATE_PAIR")
    profile, _ = judge_configuration(judge_source)
    implementation = ["scripts/check_dialogue_pairwise.py", "packages/agent/dialogue_pairwise.py",
                      "packages/agent/dialogue_quality.py", "scripts/dialogue_quality_cases.py",
                      "packages/infra/llm.py", "packages/infra/bounded_llm.py"]
    return {"protocol": "dialogue-pairwise-benchmark-1", "seed": SEED,
            "design_plan_file_sha256": file_sha256(PLAN),
            "rubric": read_json(RUBRIC), "prompt_version": PROMPT_VERSION,
            "holdout_file_sha256": file_sha256(FIXTURE), "source_binding": source_binding,
            "judge": profile, "pairs": pairs, "tasks": tasks,
            "budget": {"max_requests": len(tasks) + 2, "max_input_chars": 40000, "max_output_tokens": 4096},
            "implementation_sha256": {name: file_sha256(ROOT / name) for name in implementation},
            "design": "All fixed pairs, both orders; labels/oracles/old scores hidden from judge. New authored controls frozen before first online use; never external independent novels.",
            "analysis": "Per-group scene-pair counts. Target FAIL detection in both orders, any normal-side FAIL false alarm, UNCERTAIN separate, normalized preference/constraint consistency. No weighted score or generic accuracy claim.",
            "stop": "Stop on provider/schema/binding failure. Semantic disagreement stays in results; complete only this fixed schedule, no prompt edits, extra voting or score shopping.",
            "human_review_policy": "Full scorecard not required to develop. Later targeted review of flagged real pairs plus seeded random clear real pair; no fabricated human opinions.",
            "automatic_publication_allowed": False}


def initial_record(frozen):
    return {"status": "INCOMPLETE", "manifest_sha256": digest(frozen), "results": [],
            "decision": "KEEP_ORIGINAL", "published": False, "applied": False,
            "human_responses": 0, "quality_improvement_established": False}


def summarize_benchmark(frozen, results):
    pairs = frozen["pairs"]
    by_id = {p["case_id"]: p for p in pairs}
    if not pairs or len(by_id) != len(pairs):
        raise ValueError("BENCHMARK_PAIRS_REQUIRED")
    for pair in pairs:
        validate_pair(pair["original"], pair["proposed"])
        if pair["group"] not in GROUPS:
            raise ValueError("BENCHMARK_GROUP_INVALID")
        if pair["group"].endswith("CONTROL") and pair["target_constraint"] not in frozen["rubric"]["hard_constraints"]:
            raise ValueError("CONTROL_TARGET_REQUIRED")
    expected_tasks = {(t["case_id"], t["first"]) for t in frozen["tasks"]}
    if (len(expected_tasks) != len(frozen["tasks"]) or expected_tasks !=
            {(p["case_id"], first) for p in pairs for first in ("original", "proposed")}):
        raise ValueError("MIRRORED_SCHEDULE_REQUIRED")
    seen, summaries = set(), []
    for row in results:
        key = (row["case_id"], row["report"]["first"])
        if key not in expected_tasks or key in seen:
            raise ValueError("RESULT_TASK_MISMATCH")
        seen.add(key)
        pair = by_id[row["case_id"]]
        # Partial singleton responses need the same binding checks as full pairs.
        rebuilt = build_pairwise_report(row["report"]["opinion"], pair["original"], pair["proposed"],
                                        rubric=frozen["rubric"], first=row["report"]["first"])
        if rebuilt != row["report"]:
            raise ValueError("PAIRWISE_REPORT_BINDING_MISMATCH")
    for pair in frozen["pairs"]:
        reports = [r["report"] for r in results if r["case_id"] == pair["case_id"]]
        if len(reports) == 2:
            summaries.append({"case_id": pair["case_id"], "group": pair["group"],
                **summarize_pair(pair["original"], pair["proposed"], reports, rubric=frozen["rubric"])})
    metrics = {}
    for group in GROUPS:
        rows = [s for s in summaries if s["group"] == group]
        metrics[group] = {"planned_pairs": sum(p["group"] == group for p in frozen["pairs"]),
                          "completed_pairs": len(rows),
                          "preference_consistent_pairs": sum(s["preference_consistent"] for s in rows),
                          "constraint_consistent_pairs": sum(not s["constraint_disagreements"] for s in rows),
                          "preferences": {label: sum(s["consensus_preference"] == label for s in rows)
                                          for label in ("original", "proposed", "TIE", "UNCERTAIN", "UNSTABLE")}}
        if group.endswith("CONTROL"):
            checks = []
            for row in rows:
                target = by_id[row["case_id"]]["target_constraint"]
                detected = [r["variants"]["proposed"]["constraints"][target]["result"] for r in row["normalized"]]
                normal = [c["result"] for r in row["normalized"]
                          for c in r["variants"]["original"]["constraints"].values()]
                checks.append({"case_id": row["case_id"], "target": target,
                               "changed_target_results": detected, "detected_both_orders": detected == ["FAIL", "FAIL"],
                               "normal_false_alarm": "FAIL" in normal, "normal_uncertain": "UNCERTAIN" in normal,
                               "changed_target_uncertain": "UNCERTAIN" in detected})
            metrics[group].update(control_checks=checks,
                target_detected_both_orders_pairs=sum(c["detected_both_orders"] for c in checks),
                normal_false_alarm_pairs=sum(c["normal_false_alarm"] for c in checks),
                normal_uncertain_pairs=sum(c["normal_uncertain"] for c in checks),
                changed_target_uncertain_pairs=sum(c["changed_target_uncertain"] for c in checks))
    # Queue selection is fixed, not a human judgment. Always sample clear cases too.
    real = [r for r in summaries if r["group"] in {"SAVED_REAL_PROPOSAL", "HISTORICAL_ANCHOR"}]
    targeted = [r["case_id"] for r in real if r["followup"] == "TARGETED_REVIEW"]
    clear = sorted(r["case_id"] for r in real if r["followup"] == "ELIGIBLE_FOR_RANDOM_SPOTCHECK")
    sample = random.Random(frozen["seed"]).sample(clear, min(1, len(clear)))
    return {"unit": "scene_pair_not_each_order_or_constraint", "planned_calls": len(expected_tasks),
            "completed_calls": len(results), "complete": seen == expected_tasks, "groups": metrics,
            "pairs": summaries, "spotcheck_queue": {"targeted": targeted, "random_clear": sample,
                "human_questions": ["是否改变原意：有/没有/不确定", "哪版说出来更自然：A/B/相当/无法判断", "指出一句具体依据"],
                "human_responses": 0, "distributed": False},
            "decision": "KEEP_ORIGINAL", "automatic_publication_allowed": False,
            "independent_judge_verified": False, "quality_improvement_established": False}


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
        pair = pairs[task["case_id"]]
        record["active_task"] = task

        report = await assess_pair(Recorder(number, task), pair["original"], pair["proposed"],
                                   rubric=frozen["rubric"], first=task["first"])
        record["results"].append({"case_id": pair["case_id"], "report": report})
    record.pop("active_task", None)
    record["status"] = "DIAGNOSTIC_COMPLETE_NOT_QUALITY_CERTIFICATION"


async def execute(directory, frozen, *, allow_same_model=False):
    summarize_benchmark(frozen, [])
    if directory.resolve().parent != (ROOT / "data/real_acceptance").resolve():
        raise ValueError("FRESH_ISOLATED_DIRECTORY_REQUIRED")
    profile, connection = judge_configuration(frozen["judge"]["source"])
    if profile != frozen["judge"] or not profile["credentials_ready"]:
        raise ValueError("FROZEN_JUDGE_CONFIGURATION_REQUIRED")
    if (profile["source"] == "existing" or profile["model"] == "deepseek-chat") and not allow_same_model:
        raise ValueError("EXPLICIT_SAME_MODEL_DIAGNOSTIC_REQUIRED")
    for name, expected in frozen["implementation_sha256"].items():
        if file_sha256(ROOT / name) != expected:
            raise ValueError("IMPLEMENTATION_CHANGED")
    directory.mkdir(mode=0o700, exist_ok=False)
    write_json(directory / "manifest.json", frozen)
    budget = RequestBudget(directory / "budget.sqlite", **frozen["budget"])
    record = initial_record(frozen)

    class CapturingProvider(BoundedDeepSeekProvider):
        raw_count = 0

        async def _generate_text(self, **kwargs):
            value = await super()._generate_text(**kwargs)
            self.raw_count += 1
            write_json(directory / f"raw-{self.raw_count:02d}.json", {
                "stage": kwargs["stage"], "prompt_version": kwargs["prompt_version"], "content": value})
            return value

    provider = None

    def persist(number, value):
        write_json(directory / f"structured-{number:02d}.json", value)
        print(json.dumps({"structured_responses": number, "logical_calls_max": len(frozen["tasks"])}), flush=True)

    try:
        provider = CapturingProvider(budget=budget, **connection, timeout_seconds=90)
        await run_benchmark(provider, frozen, record, persist)
    except Exception as exc:  # noqa: BLE001 - private result with safe type, no provider exception text.
        record.update(status="FAILED_STOPPED", error_type=type(exc).__name__)
    finally:
        if provider is not None:
            try:
                await provider.close()
            except Exception as exc:  # noqa: BLE001 - retain completed/partial evidence on close failure.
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
    """Zero-network readback. Integrity/binding is not semantic truth validation."""
    frozen, record = (read_json(directory / name) for name in ("manifest.json", "result.json"))
    if record["manifest_sha256"] != digest(frozen):
        raise ValueError("MANIFEST_BINDING_MISMATCH")
    summary = summarize_benchmark(frozen, record["results"])
    if summary != record["summary"]:
        raise ValueError("SUMMARY_BINDING_MISMATCH")
    if (record["decision"] != "KEEP_ORIGINAL" or record["published"] is not False
            or record["applied"] is not False or record["human_responses"] != 0
            or record["quality_improvement_established"] is not False):
        raise ValueError("READ_ONLY_BOUNDARY_VIOLATION")
    if (record["status"] not in {"DIAGNOSTIC_COMPLETE_NOT_QUALITY_CERTIFICATION", "FAILED_STOPPED"}
            or (record["status"] == "DIAGNOSTIC_COMPLETE_NOT_QUALITY_CERTIFICATION" and not summary["complete"])):
        raise ValueError("COMPLETION_STATUS_INVALID")
    # Bind persisted structured responses too; failed tasks may have an extra one.
    for number, row in enumerate(record["results"], 1):
        task = frozen["tasks"][number - 1]
        expected = {"task": task, "response": row["report"]["opinion"]}
        if (row["case_id"] != task["case_id"] or row["report"]["first"] != task["first"]
                or read_json(directory / f"structured-{number:02d}.json") != expected):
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
    parser.add_argument("--verify-dir", type=Path, help="Read saved result without any model call or writes")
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
        frozen = asyncio.run(manifest(include_saved=args.include_saved, judge_source=args.judge_source))
        if not args.execute:
            print(json.dumps({"status": "DRY_RUN", "writes": False, "model_calls": 0,
                "pairs": len(frozen["pairs"]), "logical_calls": len(frozen["tasks"]),
                "budget": frozen["budget"], "judge": frozen["judge"]}, ensure_ascii=False))
            return 0
        record = asyncio.run(execute(args.workdir, frozen, allow_same_model=args.allow_same_model))
    except (ValueError, OSError, KeyError, TypeError):
        parser.exit(2, "PAIRWISE_INPUT_OR_OUTPUT_REJECTED: check configuration, binding and fresh directory.\n")
    print(json.dumps({"status": record["status"], "budget": record["budget"], "decision": record["decision"]}))
    return 0 if record["status"] == "DIAGNOSTIC_COMPLETE_NOT_QUALITY_CERTIFICATION" else 1


if __name__ == "__main__":
    raise SystemExit(main())
