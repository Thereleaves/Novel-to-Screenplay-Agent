"""One synthetic wording trial, fixed control and blinded contemporaneous scores.

Not a saved production candidate, independent replication, or human preference test.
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
from packages.agent.dialogue_quality import QualityInput, assess_dialogue
from packages.agent.dialogue_wording import WordingPlan, propose_wording
from packages.infra.bounded_llm import BoundedDeepSeekProvider, RequestBudget

ROOT = Path(__file__).resolve().parents[1]
SEED = 20261106


def fixture():
    request = QualityInput(run_id="trial:wording:1", artifact_id="trial:wording:scene", scene_id="scene:trial:1",
        source_context="林澈交代苏晚先核对、再登记，不要拆文件袋。苏晚回答记住了。两人正常交谈，没有噪声或需要重复强调的情节。",
        character_context="林澈负责交代操作顺序，苏晚执行。未设定固定口癖或人物声音。",
        adaptation_rules="保留事实、意图、先后顺序及否定；只评分，不应用改写。",
        unassessable_dimensions=["character_consistency"], lines=[
            {"line_id": "line:1", "speaker_id": "char:lin", "text": "我现在要向你说明的是，先核对，再登记。我的意思就是说，先核对，再登记。不要拆文件袋。"},
            {"line_id": "line:2", "speaker_id": "char:su", "text": "我记住了。"}])
    plan = WordingPlan(input_sha256=digest(request.model_dump()), target_line_id="line:1",
        objective="消除没有强调用途的套话和重复交代，但保留全部操作限制。",
        protected_in_order=["先核对，再登记", "不要拆文件袋"],
        occurrence_overrides={"先核对，再登记": 1})
    order = ["original", "proposal"]
    random.Random(SEED).shuffle(order)
    return request, plan, order


async def trial(provider, rubric, record):
    request, plan, order = fixture()
    proposal = await propose_wording(provider, request, plan, record=record)
    record["proposal"] = proposal
    if proposal["status"] == "NO_CHANGE":
        record["status"] = "NO_CHANGE"
        return
    # IDs and contexts are identical; no variant label, plan, or earlier scores reach the judge.
    variants = {"original": request, "proposal": QualityInput.model_validate({**request.model_dump(),
                                                                         "lines": proposal["proposed_lines"]})}
    for position, variant in enumerate(order):
        class Recorder:
            def __init__(self, index):
                self.index = index

            async def generate_json(self, **kwargs):
                raw = await provider.generate_json(**kwargs)
                record.setdefault("structured_assessments", []).append({"position": self.index, "response": raw.model_dump()})
                return raw
        report = await assess_dialogue(Recorder(position), variants[variant], rubric=rubric)
        record.setdefault("reports", {})[variant] = report.model_dump()
    record["status"] = "SCORED_NOT_ACCEPTED"
    record["automatic_acceptance"] = False


async def execute(directory):
    if directory.resolve().parent != (ROOT / "data/real_acceptance").resolve():
        raise ValueError("ISOLATED_OUTPUT_REQUIRED")
    key = os.environ.get("DEEPSEEK_API_KEY")
    if not key:
        raise ValueError("MODEL_KEY_REQUIRED")
    request, plan, order = fixture()
    rubric = json.loads((ROOT / "notes/fixtures/dialogue_quality_rubric_v0.1.json").read_text(encoding="utf-8"))
    directory.mkdir(mode=0o700, exist_ok=False)
    manifest = {"request": request.model_dump(), "plan": plan.model_dump(), "rubric": rubric,
        "seed": SEED, "assessment_order": order, "unit": "one synthetic scene; no independent replication",
        "stop": "one proposal then at most two assessments; stop on failure/no-change; never optimize until score rises",
        "independent_judge": False, "blinding": "variant labels hidden, identical context and IDs; same model",
        "human_preference_calibration": False, "production_candidate": False}
    (directory / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    budget = RequestBudget(directory / "budget.sqlite", max_requests=4, max_input_chars=40000, max_output_tokens=4096)
    provider = BoundedDeepSeekProvider(budget=budget, api_key=key,
        base_url=os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
        quality_model=os.environ.get("LLM_QUALITY_MODEL", "deepseek-chat"), timeout_seconds=90)
    record = {"status": "FAILED", "manifest_sha256": digest(manifest), "applied": False}
    try:
        await trial(provider, rubric, record)
    except Exception as exc:  # noqa: BLE001
        record["error_type"] = type(exc).__name__
    finally:
        await provider.close()
        record["budget"] = budget.status()
        record["provider_calls"] = [{k: v for k, v in asdict(call).items() if k != "cost"} for call in provider.logger.records]
        (directory / "result.json").write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    return {key: record[key] for key in ("status", "budget", "applied")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--workdir", type=Path)
    args = parser.parse_args()
    if not args.execute:
        print(json.dumps({"status": "DRY_RUN", "max_requests": 4, "seed": SEED, "model_calls": 0}))
        return 0
    if args.workdir is None:
        parser.error("Fresh --workdir required")
    result = asyncio.run(execute(args.workdir))
    print(json.dumps(result))
    return 1 if result["status"] == "FAILED" else 0


if __name__ == "__main__":
    raise SystemExit(main())
