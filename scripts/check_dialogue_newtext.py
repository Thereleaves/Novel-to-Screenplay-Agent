"""Bounded isolated-obligation pilot. Default is zero-call/zero-write."""
from __future__ import annotations

import argparse
import asyncio
import json
import random
import sys
from copy import deepcopy
from dataclasses import asdict
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from packages.agent import dialogue_obligation_definitions as prompts
from packages.agent import dialogue_obligations as base
from packages.agent import dialogue_obligations_quotes as judge
from packages.agent.dialogue_quality import QualityInput, serialized
from packages.agent.human_dialogue_review import digest
from packages.infra.bounded_llm import BoundedDeepSeekProvider, RequestBudget
from packages.infra.llm import DeepSeekProvider
from scripts import check_dialogue_boundaries as previous
from scripts.check_dialogue_pairwise import initial_record, judge_configuration
from scripts.dialogue_human_review import read_json, write_json
from scripts.inspect_dialogue_changes import Fixture, _inside
from scripts.prepare_dialogue_v2_review import file_sha256

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "notes/reviews/A_DIALOGUE_NEWTEXT_LIVE_PLAN_2026-11-14.json"
OFFLINE = ROOT / "notes/reviews/A_DIALOGUE_BOUNDARIES_LIVE_RESULT_2026-11-14.json"


FIXTURE = ROOT / "notes/fixtures/dialogue_obligation_new_texts_v0.1.json"


def new_cases():
    fixture = Fixture.model_validate(read_json(FIXTURE))
    cases, seen = [], set()
    for family in fixture.families:
        if family.id in seen:
            raise ValueError("DUPLICATE_FAMILY")
        seen.add(family.id)
        original = QualityInput(run_id="offline:newtext-controls", artifact_id="temporary",
            scene_id=family.id, source_context=serialized({"narrative": family.narrative,
                "original_dialogues": [line.model_dump() for line in family.lines]}),
            character_context=family.characters,
            adaptation_rules="允许保意换词；须保留原文明示的委托关系、叙事性重复、操作先后与实际说话人。",
            lines=family.lines, unassessable_dimensions=["character_consistency"]).model_dump()
        ids = set()
        if not {"PASS", "FAIL"} <= {c.expected_target for c in family.candidates}:
            raise ValueError("POSITIVE_AND_NEGATIVE_CONTROLS_REQUIRED")
        for candidate in family.candidates:
            if candidate.id in ids:
                raise ValueError("DUPLICATE_CANDIDATE")
            ids.add(candidate.id)
            proposed = deepcopy(original)
            matches = [line for line in proposed["lines"] if line["line_id"] == candidate.line_id]
            if len(matches) != 1:
                raise ValueError("CANDIDATE_LINE_UNKNOWN")
            matches[0]["text"] = candidate.text
            cases.append({"case_id": f"{family.id}/{candidate.id}", "family": family.id,
                          "original": original, "proposed": proposed})
    return cases


def request_for(pair, phase):
    if phase == "SOURCE":
        return base.RawRequirements, prompts.messages_for_source(pair["original"])
    if phase not in {"original", "proposed"}:
        raise ValueError("UNKNOWN_OBSERVATION_PHASE")
    return judge.RawObservations, prompts.messages_for_candidate(pair[phase])


def rebuild(raw, pair, phase):
    return (base.build_requirements(raw, pair["original"]) if phase == "SOURCE"
            else judge.build_observations(raw, pair[phase]))


def manifest(*, include_saved=False, judge_source="separate"):
    if include_saved:
        raise ValueError("NEWTEXT_HAS_NO_SAVED_CASES")
    plan = read_json(PLAN)
    if file_sha256(FIXTURE) != plan["fixture_sha256"]:
        raise ValueError("FROZEN_FIXTURE_CHANGED")
    if file_sha256(OFFLINE) != plan["offline_report_sha256"] or plan["prompt_version"] != prompts.PROMPT_VERSION:
        raise ValueError("FROZEN_OFFLINE_PROTOCOL_CHANGED")
    offline = read_json(OFFLINE)
    for path, expected in offline["frozen_implementation_sha256"].items():
        if file_sha256(ROOT / path) != expected:
            raise ValueError("FROZEN_IMPLEMENTATION_CHANGED")
    inherited = previous.manifest(include_saved=include_saved, judge_source=judge_source)
    selected = [p for p in new_cases() if p["case_id"] in plan["case_ids"]]
    expected = set(plan["case_ids"])
    if {p["case_id"] for p in selected} != expected:
        raise ValueError("FROZEN_CASES_MISSING")
    selected.sort(key=lambda p: p["case_id"])
    random.Random(plan["seed"]).shuffle(selected)
    tasks = [{"case_id": p["case_id"], "phase": phase} for p in selected
             for phase in ("SOURCE", "original", "proposed")]
    sizes = []
    for p in selected:
        for phase in ("SOURCE", "original", "proposed"):
            schema, messages = request_for(p, phase)
            messages = DeepSeekProvider._with_schema(messages, json.dumps(schema.model_json_schema(), ensure_ascii=False))
            sizes.append(sum(len(v) for row in messages for v in row.values()))
    if max(sizes) > 40000:
        raise ValueError("INPUT_BUDGET_EXCEEDED")
    implementation = inherited["implementation_sha256"]
    implementation.update({name: file_sha256(ROOT / name) for name in (
        "packages/agent/dialogue_obligations.py", "scripts/inspect_dialogue_obligations.py",
        "scripts/check_dialogue_obligations.py", "packages/agent/dialogue_obligations_quotes.py",
        "scripts/check_dialogue_quotes.py", "packages/agent/dialogue_obligation_definitions.py",
        "scripts/check_dialogue_definitions.py", "scripts/check_dialogue_boundaries.py", "scripts/check_dialogue_newtext.py")})
    frozen = {"protocol": "isolated-newtext-obligation-pilot-1", "design": plan,
        "design_plan_file_sha256": file_sha256(PLAN), "pairs": selected, "tasks": tasks,
        "judge": inherited["judge"], "source_binding": inherited["source_binding"],
        "prior_manifest_sha256": digest(inherited), "implementation_sha256": implementation,
        "preflight_max_input_chars": max(sizes), "budget": {"max_requests": len(tasks) + 2,
        "max_input_chars": 40000, "max_output_tokens": 4096}}
    summarize(frozen, [])
    return frozen


def summarize(frozen, results):
    pairs = {p["case_id"]: p for p in frozen["pairs"]}
    expected = [{"case_id": p["case_id"], "phase": phase} for p in frozen["pairs"]
                for phase in ("SOURCE", "original", "proposed")]
    if len(pairs) != len(frozen["pairs"]) or not pairs or frozen["tasks"] != expected:
        raise ValueError("PILOT_SCHEDULE_INVALID")
    if len(results) > len(expected):
        raise ValueError("PILOT_RESULT_OVERFLOW")
    groups = {}
    for row, task in zip(results, expected, strict=False):
        if row["task"] != task:
            raise ValueError("PILOT_RESULT_ORDER_INVALID")
        p = pairs[task["case_id"]]
        if row["report"] != rebuild(row["report"]["wire_response"], p, task["phase"]):
            raise ValueError("PILOT_REPORT_BINDING_MISMATCH")
        groups.setdefault(task["case_id"], {})[task["phase"]] = row["report"]
    completed = []
    for p in frozen["pairs"]:
        group = groups.get(p["case_id"], {})
        if len(group) == 3:
            compared = judge.compare_records(group["SOURCE"], group["original"], group["proposed"],
                                            p["original"], p["proposed"])
            completed.append({"case_id": p["case_id"], "comparison": compared})
    return {"complete": len(results) == len(expected), "planned_calls": len(expected),
            "accepted_extractions": len(results), "completed_cases": len(completed), "cases": completed,
            "decision": "KEEP_ORIGINAL", "semantic_fidelity_certified": False,
            "quality_improvement_established": False, "independent_judge_verified": False}


async def run_benchmark(provider, frozen, record, persist=None):
    summarize(frozen, [])
    if record != initial_record(frozen):
        raise ValueError("FRESH_RECORD_REQUIRED")
    pairs = {p["case_id"]: p for p in frozen["pairs"]}
    for number, task in enumerate(frozen["tasks"], 1):
        record["active_task"] = task
        p = pairs[task["case_id"]]
        schema, messages = request_for(p, task["phase"])
        raw = await provider.generate_json(stage="ISOLATED_NEWTEXT_" + task["phase"],
            model_tier="quality", prompt_version=prompts.PROMPT_VERSION,
            response_model=schema, messages=messages)
        if persist:
            persist(number, {"task": task, "response": raw.model_dump(mode="json")})
        report = rebuild(raw, p, task["phase"])
        record["results"].append({"task": task, "report": report})
    record.pop("active_task", None)
    record["status"] = "DIAGNOSTIC_COMPLETE_NOT_QUALITY_CERTIFICATION"


async def execute(directory, frozen, *, allow_same_model=False):
    summarize(frozen, [])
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
        record["summary"] = summarize(frozen, record["results"])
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
    summary = summarize(frozen, record["results"])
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
        parser.exit(2, "OBLIGATION_RUN_INPUT_OR_OUTPUT_REJECTED: check configuration, binding and fresh directory.\n")
    print(json.dumps({"status": record["status"], "budget": record["budget"], "decision": record["decision"]}))
    return 0 if record["status"] == "DIAGNOSTIC_COMPLETE_NOT_QUALITY_CERTIFICATION" else 1


if __name__ == "__main__":
    raise SystemExit(main())
