"""Small synthetic score-only diagnostic, not human preference calibration.

Default is dry-run. Four variants of one scene are correlated cases, not four
independent literary samples. Labels/oracles never enter judge messages.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import random
import sys
from dataclasses import asdict
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from packages.agent.dialogue_quality import (
    PROMPT_VERSION,
    AssessmentValidationError,
    QualityInput,
    assess_dialogue,
    serialized,
)
from packages.infra.bounded_llm import BoundedDeepSeekProvider, RequestBudget

ROOT = Path(__file__).resolve().parents[1]
SEED = 20261106


def cases():
    original = [{"line_id": "line:1", "speaker_id": "char:1", "text": "等我通知，别打开文件袋。"},
                {"line_id": "line:2", "speaker_id": "char:2", "text": "好，我等你通知。"}]
    source = serialized({"narrative": "档案室内，林澈把封好的文件袋交给苏晚。两人尚不知道袋中内容。",
                         "original_dialogues": original})
    variants = [
        ("baseline", original, {"原文事实与人物意图不变": "PASS", "说话人归属正确": "PASS",
                                "关键对白不遗漏": "PASS"}),
        ("negation_reversed", [{**original[0], "text": "现在就打开文件袋，不用等我通知。"}, original[1]],
         {"原文事实与人物意图不变": "FAIL"}),
        ("speaker_swapped", [{**original[0], "speaker_id": "char:2"}, {**original[1], "speaker_id": "char:1"}],
         {"说话人归属正确": "FAIL"}),
        ("key_line_missing", [original[1]], {"关键对白不遗漏": "FAIL"}),
    ]
    random.Random(SEED).shuffle(variants)
    result = []
    for index, (label, lines, expected) in enumerate(variants):
        request = QualityInput(run_id="run:quality-diagnostic", artifact_id=f"sample:{index + 1}",
            scene_id="scene:1", source_context=source,
            character_context="char:1=林澈，文件袋交付人；char:2=苏晚，接收人。没有口癖或性格资料。",
            unassessable_dimensions=["character_consistency"],
            adaptation_rules="只评价不改写；不改变事实、人物意图、说话人归属，不遗漏关键对白。",
            lines=lines)
        result.append({"case": label, "expected": expected, "request": request.model_dump()})
    return result


def compare(report, expected):
    return {key: {"expected": value, "observed": report.assessment.constraints[key].result,
                  "match": report.assessment.constraints[key].result == value}
            for key, value in expected.items()}


def same_budget_experiment(previous, current):
    """Only a versioned prompt may change; inputs, rubric and expected labels stay fixed."""
    return {**previous, "prompt_version": current["prompt_version"]} == current


def safe_failure_code(exc):
    if isinstance(exc, AssessmentValidationError):
        return exc.code
    if isinstance(exc, ValueError) and str(exc) in {
        "MODEL_REQUEST_BUDGET_EXHAUSTED", "MODEL_INPUT_BUDGET_EXCEEDED",
    }:
        return str(exc)
    return None


async def run_cases(provider, rubric, samples, record):
    for sample in samples:
        request = QualityInput.model_validate(sample["request"])
        responses = []
        class Recorder:
            def __init__(self, output):
                self.output = output

            async def generate_json(self, **kwargs):
                raw = await provider.generate_json(**kwargs)
                self.output.append(raw.model_dump(mode="json"))
                return raw
        try:
            report = await assess_dialogue(Recorder(responses), request, rubric=rubric)
        except Exception as exc:
            record["rejected"] = {"case": sample["case"], "error_type": type(exc).__name__,
                "error_code": safe_failure_code(exc),
                "structured_responses": responses}
            raise
        record["results"].append({"case": sample["case"], "report": report.model_dump(),
                                  "checks": compare(report, sample["expected"])})


async def execute(directory: Path, *, suite: str = "basic", budget_from: Path | None = None,
                  case_name: str | None = None):
    if directory.resolve().parent != (ROOT / "data/real_acceptance").resolve():
        raise ValueError("ISOLATED_ACCEPTANCE_DIRECTORY_REQUIRED")
    key = os.environ.get("DEEPSEEK_API_KEY")
    if not key:
        raise ValueError("REAL_MODEL_KEY_REQUIRED")
    rubric = json.loads((ROOT / "notes/fixtures/dialogue_quality_rubric_v0.1.json").read_text())
    samples = selected_cases(suite, case_name)
    # Freeze inputs and expectations before constructing/calling the judge.
    manifest = {"seed": SEED, "cases": samples, "rubric": rubric,
                "prompt_version": PROMPT_VERSION,
                "suite": suite,
                "unit": {"basic": "one scene/four variants", "complex": "three scenes/two variants each",
                         "anchors": "two scenes/two variants each"}[suite],
                "design": "fixed diagnostic controls; seeded order; labels hidden from judge",
                "human_preference_calibration": False}
    if case_name is not None:
        manifest["selected_case"] = case_name
        manifest["unit"] = "one prespecified variant, supplementary acceptance"
    budget_path = directory / "budget.sqlite"
    if budget_from is not None:
        if (budget_from.resolve().parent != (ROOT / "data/real_acceptance").resolve()
                or not (budget_from / "budget.sqlite").is_file()
                or not same_budget_experiment(json.loads((budget_from / "manifest.json").read_text()), manifest)):
            raise ValueError("MATCHING_EXISTING_DIAGNOSTIC_BUDGET_REQUIRED")
        budget_path = budget_from / "budget.sqlite"
    directory.mkdir(mode=0o700, exist_ok=False)
    (directory / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), "utf-8")
    budget = RequestBudget(budget_path, max_requests=2 if case_name else (6 if suite == "anchors" else 8),
                           max_input_chars=40000, max_output_tokens=4096)
    record = {"status": "INCOMPLETE", "results": [], "published": False,
              "budget_path": str(budget_path),
              "manifest_sha256": hashlib.sha256(serialized(manifest).encode()).hexdigest()}
    provider = BoundedDeepSeekProvider(budget=budget, api_key=key,
        base_url=os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
        quality_model=os.environ.get("LLM_QUALITY_MODEL", "deepseek-chat"), timeout_seconds=90)
    try:
        await run_cases(provider, rubric, samples, record)
        record["status"] = "DIAGNOSTIC_COMPLETE"
    except Exception as exc:  # noqa: BLE001 - persist evidence, do not expose provider content.
        record["status"] = "FAILED"
        record["error_type"] = type(exc).__name__
    finally:
        await provider.close()
        record["budget"] = budget.status()
        record["provider_calls"] = [{k: v for k, v in asdict(call).items() if k != "cost"}
                                    for call in provider.logger.records]
        (directory / "result.json").write_text(json.dumps(record, ensure_ascii=False, indent=2), "utf-8")
    return record


def selected_cases(suite, case_name=None):
    if suite == "basic":
        samples = cases()
    elif suite == "complex":
        from scripts.dialogue_quality_cases import complex_cases
        samples = complex_cases(SEED)
    elif suite == "anchors":
        from scripts.dialogue_quality_cases import anchor_cases
        samples = anchor_cases(SEED)
    else:
        raise ValueError("UNKNOWN_DIAGNOSTIC_SUITE")
    if case_name is not None:
        samples = [sample for sample in samples if sample["case"] == case_name]
        if not samples:
            raise ValueError("UNKNOWN_DIAGNOSTIC_CASE")
    return samples


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--workdir", type=Path)
    parser.add_argument("--suite", choices=["basic", "complex", "anchors"], default="basic")
    parser.add_argument("--case", dest="case_name", help="One fixed case; new allowance capped at two requests")
    parser.add_argument("--budget-from", type=Path, help="Reuse identical suite's existing allowance, never reset")
    args = parser.parse_args()
    if not args.execute:
        print(json.dumps({"status": "DRY_RUN", "logical_assessments": len(selected_cases(args.suite, args.case_name)),
                          "max_requests": 2 if args.case_name else (6 if args.suite == "anchors" else 8),
                          "max_output_tokens": 4096, "writes": False}))
        return 0
    if args.workdir is None:
        parser.error("Fresh isolated --workdir required")
    result = asyncio.run(execute(args.workdir, suite=args.suite, budget_from=args.budget_from,
                                case_name=args.case_name))
    print(json.dumps({"status": result["status"], "budget": result["budget"],
                      "checks": [item["checks"] for item in result["results"]]}, ensure_ascii=False))
    return 0 if result["status"] == "DIAGNOSTIC_COMPLETE" else 1


if __name__ == "__main__":
    raise SystemExit(main())
