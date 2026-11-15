"""Bounded v0.2 evaluation: three authored scenes, real proposals, fixed controls.

Default dry-run; no source/receipt mutation, automatic adoption or optimization loop.
All cases and the run order are frozen before network access. The optional saved
pair is a historical diagnostic anchor, not another new independent sample.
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

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from packages.agent.dialogue_proposal import digest
from packages.agent.dialogue_quality import (
    PROMPT_VERSION,
    QualityInput,
    assess_dialogue,
    serialized,
)
from packages.agent.dialogue_wording import (
    PROMPT_VERSION as WORDING_PROMPT_VERSION,
)
from packages.agent.dialogue_wording import (
    WordingPlan,
    check_plan,
    propose_wording,
)
from packages.agent.human_dialogue_review import validate_study
from packages.infra.bounded_llm import BoundedDeepSeekProvider, RequestBudget
from scripts.check_dialogue_calibration import compare, safe_failure_code
from scripts.dialogue_human_review import write_json
from scripts.dialogue_quality_cases import complex_cases

ROOT = Path(__file__).resolve().parents[1]
SEED = 20261111
RUBRIC = ROOT / "notes/fixtures/dialogue_quality_rubric_v0.2.json"
FIXTURE = ROOT / "notes/fixtures/dialogue_quality_trial_v0.2.json"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def new_cases():
    result = []
    for i, spec in enumerate(read_json(FIXTURE)["cases"], 1):
        request = QualityInput(
            run_id=f"trial:dq02:{i}", artifact_id=f"sample:{i}", scene_id=f"scene:{i}",
            source_context=serialized({"narrative": spec["narrative"], "original_dialogues": spec["lines"]}),
            character_context=spec["characters"], lines=spec["lines"],
            unassessable_dimensions=spec["unassessable_dimensions"],
            adaptation_rules="允许不改变含义的措辞改进；保留事实、知情范围、否定和动作顺序、实际说话人、全部关键发言及有叙事作用的重复。",
        )
        plan = WordingPlan(input_sha256=digest(request.model_dump()),
            target_line_id=spec["target_line_id"], objective=spec["objective"],
            protected_in_order=spec["protected_in_order"])
        check_plan(request, plan)
        result.append({"case_id": spec["case_id"], "focus": spec["focus"],
                       "provenance": "AUTHORED_SCENE_PENDING_REAL_MODEL_PROPOSAL",
                       "original": request.model_dump(), "plan": plan.model_dump()})
    return result


async def manifest(saved_study=None):
    pairs = new_cases()
    if saved_study is not None:
        study = await validate_study(read_json(saved_study))
        pair = next((p for p in study.pairs if p.pair_id == "saved-proposal"), None)
        if pair is None or pair.provenance != "SAVED_MODEL_PROPOSAL":
            raise ValueError("SAVED_MODEL_PAIR_REQUIRED")
        pairs.append({"case_id": "historical_punctuation_anchor",
                      "provenance": "SAVED_MODEL_PROPOSAL_DIAGNOSTIC_ANCHOR",
                      "original": pair.original.model_dump(), "proposed": pair.proposed.model_dump(),
                      "study_sha256": digest(study.model_dump())})
    rng = random.Random(SEED)
    rng.shuffle(pairs)
    # Counterbalance original/proposed scoring order; no cross-call conversation.
    flips = [i % 2 for i in range(len(pairs))]
    rng.shuffle(flips)
    for pair, flip in zip(pairs, flips, strict=True):
        pair["assessment_order"] = ["proposed", "original"] if flip else ["original", "proposed"]
    controls = [c for c in complex_cases(SEED) if c["case"].endswith("_changed")]
    logical_calls = len(controls) + sum(3 if "plan" in p else 2 for p in pairs)
    return {"protocol": "dialogue-quality-v2-fixed-trial-1", "seed": SEED,
            "rubric": read_json(RUBRIC), "prompt_version": PROMPT_VERSION,
            "wording_prompt_version": WORDING_PROMPT_VERSION,
            "fixture_sha256": digest(read_json(FIXTURE)), "pairs": pairs, "controls": controls,
            "logical_calls_max": logical_calls,
            "budget": {"max_requests": logical_calls + 4, "max_input_chars": 40000, "max_output_tokens": 4096},
            "model": os.environ.get("LLM_QUALITY_MODEL", "deepseek-chat"),
            "stop": "No score shopping. Stop all on invalid output/provider failure/control mismatch; NO_CHANGE retained with no pair scores. Constraint failures retained, never applied.",
            "analysis": "Per-scene scores/constraints/reasons/deltas, null preserved, no total/p-value/reliability claim. Historical anchor and controls separate from three new authored scenes.",
            "blinding": "Judge receives only the current input plus rubric, not proposal plan, origin label, expected control answer, previous output or score. Wording can reveal origin; same model, not independent judge.",
            "human_calibration": False, "automatic_application": False,
            "implementation_sha256": {p: digest({"text": (ROOT / p).read_text(encoding="utf-8")}) for p in (
                "packages/agent/dialogue_quality.py", "packages/agent/dialogue_wording.py",
                "scripts/check_dialogue_quality_v2.py", "packages/infra/bounded_llm.py",
                "packages/infra/llm.py")}}


def initial_record(frozen):
    return {"status": "INCOMPLETE", "manifest_sha256": digest(frozen), "controls": [],
            "pairs": [], "structured_responses": [], "decision": "KEEP_ORIGINAL",
            "rubric_calibrated": False, "quality_improvement_established": False,
            "applied": False, "published": False}


async def run_trial(provider, frozen, record, persist=None):
    rubric = frozen["rubric"]

    class Recorder:
        async def generate_json(self, **kwargs):
            raw = await provider.generate_json(**kwargs)
            entry = {"stage": kwargs["stage"], "response": raw.model_dump(mode="json")}
            record["structured_responses"].append(entry)
            if persist:
                persist(entry)
            return raw

    recorder = Recorder()
    for control in frozen["controls"]:
        report = await assess_dialogue(recorder, QualityInput.model_validate(control["request"]), rubric=rubric)
        checks = compare(report, control["expected"])
        record["controls"].append({"case": control["case"], "report": report.model_dump(), "checks": checks})
        if (any(not row["match"] for row in checks.values()) or report.unsupported_score_dimensions):
            record["status"] = "STOPPED_CONTROL_MISMATCH"
            return
    for pair in frozen["pairs"]:
        row = {"case_id": pair["case_id"], "provenance": pair["provenance"], "reports": {}}
        record["pairs"].append(row)
        original = QualityInput.model_validate(pair["original"])
        if "plan" in pair:
            proposal = await propose_wording(recorder, original, WordingPlan.model_validate(pair["plan"]), record=row)
            row["proposal"] = proposal
            if proposal["status"] == "NO_CHANGE":
                row["status"] = "NO_CHANGE"
                continue
            proposed = QualityInput.model_validate({**original.model_dump(), "lines": proposal["proposed_lines"]})
        else:
            proposed = QualityInput.model_validate(pair["proposed"])
        variants = {"original": original, "proposed": proposed}
        row["inputs"] = {name: r.model_dump() for name, r in variants.items()}
        for variant in pair["assessment_order"]:
            report = await assess_dialogue(recorder, variants[variant], rubric=rubric)
            row["reports"][variant] = report.model_dump()
        row["score_deltas_proposed_minus_original"] = {}
        for name in rubric["dimensions"]:
            before = row["reports"]["original"]["assessment"]["dimensions"][name]["score"]
            after = row["reports"]["proposed"]["assessment"]["dimensions"][name]["score"]
            row["score_deltas_proposed_minus_original"][name] = (
                after - before if after is not None and before is not None else None)
        row["status"] = "SCORED_NEEDS_CONTENT_REVIEW"
    record["status"] = "COMPLETE_NEEDS_CONTENT_REVIEW"


def continuation_budget(directory, frozen, budget_from):
    if budget_from is None:
        return directory / "budget.sqlite"
    if (budget_from.resolve().parent != (ROOT / "data/real_acceptance").resolve()
            or not (budget_from / "budget.sqlite").is_file()):
        raise ValueError("EXISTING_BUDGET_REQUIRED")
    if (budget_from / "format-continuation.json").exists():
        raise ValueError("FORMAT_CONTINUATION_ALREADY_CLAIMED")
    previous = read_json(budget_from / "manifest.json")
    outcome = read_json(budget_from / "result.json")
    # One explicitly diagnosed continuation only, never a recursive retry chain.
    ignore = {"implementation_sha256"}
    if ("continuation" in previous or outcome.get("status") != "FAILED"
            or outcome.get("error_type") != "LLMStructuredOutputError"
            or {k: v for k, v in previous.items() if k not in ignore} !=
               {k: v for k, v in frozen.items() if k not in ignore}):
        raise ValueError("MATCHING_FAILED_FORMAT_TRIAL_REQUIRED")
    frozen["continuation"] = {"previous_manifest_sha256": digest(previous),
        "previous_result_sha256": digest(outcome), "budget_from": str(budget_from),
        "reason": "One explicit instrumentation continuation after format failure; same total allowance and unchanged inputs/prompt/rubric. Previous failure retained, not evidence of quality improvement."}
    return budget_from / "budget.sqlite"


async def execute(directory, frozen, *, budget_from=None):
    if directory.resolve().parent != (ROOT / "data/real_acceptance").resolve():
        raise ValueError("FRESH_ISOLATED_OUTPUT_REQUIRED")
    key = os.environ.get("DEEPSEEK_API_KEY")
    if not key:
        raise ValueError("MODEL_KEY_REQUIRED")
    frozen = json.loads(serialized(frozen))
    budget_path = continuation_budget(directory, frozen, budget_from)
    directory.mkdir(mode=0o700, exist_ok=False)
    write_json(directory / "manifest.json", frozen)
    if budget_from is not None:
        # Exclusive write prevents two fresh directories claiming the same failed
        # experiment. Even a failed continuation cannot free or reset this claim.
        write_json(budget_from / "format-continuation.json", {
            "directory": str(directory), "manifest_sha256": digest(frozen)})
    budget = RequestBudget(budget_path, **frozen["budget"])
    record = initial_record(frozen)
    record["budget_path"] = str(budget_path)

    class DiagnosticProvider(BoundedDeepSeekProvider):
        raw_count = 0

        async def _generate_text(self, **kwargs):
            content = await super()._generate_text(**kwargs)
            self.raw_count += 1
            # Private local model text, including schema-invalid responses. Never
            # log request headers, key, endpoint or full provider exceptions.
            write_json(directory / f"raw-{self.raw_count:02d}.json", {
                "stage": kwargs["stage"], "prompt_version": kwargs["prompt_version"], "content": content})
            return content

    provider = DiagnosticProvider(budget=budget, api_key=key,
        base_url=os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
        quality_model=frozen["model"], timeout_seconds=90)

    def persist(entry):
        number = len(record["structured_responses"])
        write_json(directory / f"response-{number:02d}.json", entry)
        print(json.dumps({"completed_logical_calls": number, "stage": entry["stage"]}), flush=True)

    try:
        await run_trial(provider, frozen, record, persist)
    except Exception as exc:  # noqa: BLE001 - retain safe diagnostics, not credentials/provider text.
        record.update(status="FAILED", error_type=type(exc).__name__, error_code=safe_failure_code(exc))
    finally:
        try:
            await provider.close()
        finally:
            record["budget"] = budget.status()
            record["provider_calls"] = [{k: v for k, v in asdict(call).items() if k != "cost"}
                                        for call in provider.logger.records]
            write_json(directory / "result.json", record)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--workdir", type=Path)
    parser.add_argument("--saved-study", type=Path)
    parser.add_argument("--budget-from", type=Path,
                        help="One explicit format-diagnostic continuation; reuses the original total allowance")
    args = parser.parse_args()
    try:
        frozen = asyncio.run(manifest(args.saved_study))
        if not args.execute:
            print(json.dumps({"status": "DRY_RUN", "new_scenes": len(new_cases()),
                              "pairs": len(frozen["pairs"]), "controls": len(frozen["controls"]),
                              "logical_calls_max": frozen["logical_calls_max"], "budget": frozen["budget"],
                              "model_calls": 0, "writes": False}, ensure_ascii=False))
            return 0
        if args.workdir is None:
            parser.error("Fresh isolated --workdir required")
        result = asyncio.run(execute(args.workdir, frozen, budget_from=args.budget_from))
    except (ValueError, OSError, KeyError, StopIteration):
        parser.exit(2, "TRIAL_INPUT_OR_OUTPUT_REJECTED: check frozen inputs, credentials and fresh directory.\n")
    print(json.dumps({k: result[k] for k in ("status", "budget", "decision", "applied", "published")}))
    return 0 if result["status"] == "COMPLETE_NEEDS_CONTENT_REVIEW" else 1


if __name__ == "__main__":
    raise SystemExit(main())
