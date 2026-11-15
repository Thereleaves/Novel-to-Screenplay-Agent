"""Frozen generation-only regression over an already accepted chapter structure.

Not fresh analysis, a continuation of the old run, or publication. New run ID,
private outputs and ledger; never reuse previous generated scenes. Dry-run by
default, explicit plan required for execution, no resume after any outcome.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from dataclasses import asdict
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pydantic import TypeAdapter

from packages.agent.multi_scene_execution import MultiSceneResult, execute_multi_scene
from packages.agent.multi_scene_plan import build_multi_scene_plan
from packages.agent.state import AgentState
from packages.domain import SourceSpan, StoryStructure
from packages.infra.bounded_llm import BoundedDeepSeekProvider, RequestBudget
from packages.infra.llm import scene_resume_profile
from packages.prompts import screenplay_generate_v0_1 as prompt
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.check_segmented_chapter import RecordedProvider
from scripts.diagnose_saved_scene import digest, file_hash, read_inputs, replay, write_private

ROOT = Path(__file__).resolve().parents[1]
LIMITS = {"max_requests": 10, "max_input_chars": 40000, "max_output_tokens": 8192}


def prepare(report: Path, gate_report: Path, directory: Path, *, scene_id: str | None = None) -> tuple[dict, dict]:
    # This validates the old stopped run's byte hashes before opening it read-only.
    diagnostic = read_inputs(report, scene_id=scene_id)
    gate = json.loads(gate_report.read_text("utf-8"))
    if gate["status"] != "PASSED_FIXED_SCENE_ENGINEERING_REVIEW_NOT_HUMAN_SIGNOFF":
        raise ValueError("SINGLE_SCENE_GATE_NOT_PASSED")
    gate_dir = ROOT / gate["evidence_directory"]
    for name, expected in gate["frozen_sha256"].items():
        if file_hash(gate_dir / name) != expected:
            raise ValueError("SINGLE_SCENE_EVIDENCE_CHANGED")
    gate_inputs = json.loads((gate_dir / "inputs.json").read_text("utf-8"))
    gate_plan = json.loads((gate_dir / "plan.json").read_text("utf-8"))
    if (gate_inputs != diagnostic or gate_plan["prompt_version"] != f"{prompt.PROMPT_ID}@{prompt.PROMPT_VERSION}"
            or replay(gate_dir)["status"] != "LOCAL_VERIFY_PASSED"):
        raise ValueError("SINGLE_SCENE_GATE_CONTEXT_CHANGED")
    evidence = json.loads(report.read_text("utf-8"))
    old_dir = ROOT / evidence["evidence_directory"]
    manifest = json.loads((old_dir / "manifest.json").read_text("utf-8"))
    session, revision = ChapterCheckpointStore(old_dir / "chapters.sqlite", read_only=True).load(
        project_id=manifest["project_id"], run_id=manifest["run_id"],
        expected_source_sha256=manifest["source_sha256"])
    payload = session.checkpoint()["payload"]
    story = StoryStructure.model_validate(payload["snapshot"]["accepted_structure"])
    spans = [SourceSpan.model_validate(s) for s in payload["spans"]]
    project = payload["state"]["project_id"]
    state = AgentState(project_id=project, run_id=f"run:{project}:{directory.name}", phase="ADAPT",
        source_artifact_id=payload["state"]["source_artifact_id"],
        structure_artifact_id=f"experimental-structure:{project}:{digest(story.model_dump(mode='json'))}")
    execution_plan = build_multi_scene_plan(story, spans, state=state,
                                            structure_artifact_id=state.structure_artifact_id)
    if execution_plan.status != "READY" or len(execution_plan.scenes) > LIMITS["max_requests"]:
        raise ValueError("CHAPTER_PREFLIGHT_NOT_READY")
    inputs = {"old_revision": revision, "old_run_id": manifest["run_id"],
        "state": state.model_dump(mode="json"), "structure": story.model_dump(mode="json"),
        "spans": [s.model_dump(mode="json") for s in spans],
        "target_format": payload["generation"]["binding"]["target_format"],
        "provider_profile": diagnostic["provider_profile"]}
    paths = sorted({*ROOT.glob("packages/**/*.py"), Path(__file__).resolve(),
                    ROOT / "scripts/check_segmented_chapter.py", ROOT / "scripts/diagnose_saved_scene.py"})
    plan = {"version": "accepted-chapter-generation-v1", "directory": str(directory.relative_to(ROOT)),
        "prior_result_sha256": file_hash(report), "gate_report_sha256": file_hash(gate_report),
        "input_sha256": digest(inputs), "prompt_version": gate_plan["prompt_version"],
        "execution_plan": asdict(execution_plan), "limits": LIMITS,
        "provider_profile": inputs["provider_profile"],
        "implementation_sha256": {str(p.relative_to(ROOT)): file_hash(p) for p in paths},
        "scope": "Generation-only regression, accepted source/structure reused; no fresh analysis, no old generated prefix reuse",
        "stop": "First runtime/VERIFY/provider/budget failure; one attempt only. Content review follows complete generation, never automatic publication",
        "acceptance": ["All planned scenes, exact input dialogue coverage/speakers/order",
            "Metadata/Unicode/evidence guards, freshly derived rolebooks and aggregate VERIFY",
            "Independent literal fixture checks plus AGENT content comparison; retain uncertainty/warnings",
            "Complete result readback equals saved candidate; no partial or failed output as complete",
            "All prior inputs/budgets/results unchanged"], "published": False}
    # JSON roundtrip normalizes tuple fields for exact frozen-plan comparison.
    return inputs, json.loads(json.dumps(plan))


async def run_once(provider, directory: Path, inputs: dict, plan: dict, budget) -> dict:
    receipt = {"status": "INCOMPLETE", "plan_sha256": digest(plan), "published": False,
               "complete_candidate_saved": False, "private_verified_prefix": 0}
    wrapped = RecordedProvider(provider, directory, "generate")
    async def save_scene(candidate):
        ordinal = receipt["private_verified_prefix"] + 1
        write_private(directory / f"verified-scene-{ordinal:03d}.json", candidate.model_dump(mode="json"))
        receipt["private_verified_prefix"] = ordinal
    try:
        state = AgentState.model_validate(inputs["state"])
        result = await execute_multi_scene(wrapped, StoryStructure.model_validate(inputs["structure"]),
            [SourceSpan.model_validate(s) for s in inputs["spans"]], state=state,
            structure_artifact_id=state.structure_artifact_id, target_format=inputs["target_format"],
            save_scene=save_scene)
        data = TypeAdapter(MultiSceneResult).dump_python(result, mode="json")
        write_private(directory / "result.json", data)
        if TypeAdapter(MultiSceneResult).validate_json((directory / "result.json").read_text("utf-8")) != result:
            raise ValueError("GENERATION_READBACK_MISMATCH")
        receipt.update(status="READY_CANDIDATE_NEEDS_CONTENT_REVIEW" if result.candidate else result.outcome,
            error_code=result.error_code, failed_scene_id=result.failed_scene_id,
            logical_calls=result.logical_calls, result_sha256=file_hash(directory / "result.json"),
            complete_candidate_saved=result.candidate is not None, readback_verified=True)
    except Exception as exc:  # noqa: BLE001 -- Persist safe classification, not raw messages.
        receipt.update(status="FAILED", error_type=type(exc).__name__, complete_candidate_saved=False)
    finally:
        try:
            await provider.close()
        finally:
            receipt["provider_calls"] = [{k: v for k, v in asdict(r).items() if k != "cost"}
                                          for r in provider.logger.records]
            receipt["budget"] = budget.status()
            write_private(directory / "receipt.json", receipt)
    return receipt


async def execute(report: Path, gate_report: Path, directory: Path, frozen: Path,
                  *, scene_id: str | None = None) -> dict:
    inputs, plan = prepare(report, gate_report, directory, scene_id=scene_id)
    if json.loads(frozen.read_text("utf-8")) != plan:
        raise ValueError("FROZEN_CHAPTER_PLAN_CHANGED")
    if directory.parent.resolve() != (ROOT / "data/real_acceptance").resolve():
        raise ValueError("ISOLATED_GENERATION_DIRECTORY_REQUIRED")
    key = os.environ.get("DEEPSEEK_API_KEY")
    if not key:
        raise ValueError("REAL_MODEL_KEY_REQUIRED")
    directory.mkdir(mode=0o700, parents=False, exist_ok=False)
    write_private(directory / "inputs.json", inputs)
    write_private(directory / "plan.json", plan)
    budget = RequestBudget(directory / "budget.sqlite", **LIMITS)
    os.chmod(directory / "budget.sqlite", 0o600)
    provider = BoundedDeepSeekProvider(budget=budget, api_key=key,
        base_url=os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
        fast_model=os.environ.get("LLM_FAST_MODEL", "deepseek-chat"),
        quality_model=os.environ.get("LLM_QUALITY_MODEL", "deepseek-chat"), timeout_seconds=120)
    if scene_resume_profile(provider) != inputs["provider_profile"]:
        await provider.close()
        raise ValueError("FROZEN_PROVIDER_PROFILE_CHANGED")
    return await run_once(provider, directory, inputs, plan, budget)


def prepare_replay(report: Path, directory: Path) -> tuple[dict, dict, list[dict]]:
    """Bind a new zero-network replay to immutable real responses, not edited copies."""
    evidence = json.loads(report.read_text("utf-8"))
    original = ROOT / evidence["evidence_directory"]
    for name, expected in evidence["frozen_sha256"].items():
        if file_hash(original / name) != expected:
            raise ValueError("REPLAY_SOURCE_EVIDENCE_CHANGED")
    receipt = json.loads((original / "receipt.json").read_text("utf-8"))
    old_plan = json.loads((original / "plan.json").read_text("utf-8"))
    inputs = json.loads((original / "inputs.json").read_text("utf-8"))
    if digest(inputs) != old_plan["input_sha256"] or digest(old_plan) != receipt["plan_sha256"]:
        raise ValueError("REPLAY_INPUT_BINDING_INVALID")
    # Only the captured first responses are replayed here; no simulated quote repair.
    responses = [json.loads((original / f"structured-generate-{n:03d}.json").read_text("utf-8"))
                 for n in range(1, receipt["logical_calls"] + 1)]
    if (len(responses) != len(old_plan["execution_plan"]["scenes"])
            or any(r["status"] != "UNNORMALIZED_MODEL_OUTPUT" or r["published"] is not False
                   or r["stage"] != "ADAPT_SCENE" or r["prompt_version"] != old_plan["prompt_version"]
                   for r in responses)):
        raise ValueError("ONE_RECORDED_RESPONSE_PER_SCENE_REQUIRED")
    prompt_path = "packages/prompts/screenplay_generate_v0_1.py"
    if file_hash(ROOT / prompt_path) != old_plan["implementation_sha256"][prompt_path]:
        raise ValueError("REPLAY_PROMPT_CHANGED")
    inputs["state"]["run_id"] = f"run:{inputs['state']['project_id']}:{directory.name}"
    paths = sorted({*ROOT.glob("packages/**/*.py"), Path(__file__).resolve()})
    plan = {"version": "real-response-offline-replay-v1", "mode": "OFFLINE_REPLAY_REAL_RESPONSES",
        "directory": str(directory.relative_to(ROOT)), "source_report_sha256": file_hash(report),
        "source_evidence_directory": evidence["evidence_directory"], "input_sha256": digest(inputs),
        "max_http_requests": 0, "prompt_version": old_plan["prompt_version"],
        "captured_responses_sha256": digest(responses),
        "implementation_sha256": {str(p.relative_to(ROOT)): file_hash(p) for p in paths},
        "meaning": "New deterministic pipeline applied to unchanged recorded model responses; not a new successful online run or content approval",
        "published": False}
    return inputs, plan, responses


class RecordedResponseReplay:
    """No network client, key lookup, transport, retry, or new model response."""

    def __init__(self, responses: list[dict]):
        from types import SimpleNamespace
        self.responses = responses
        self.calls = 0
        self.normalization_receipts = []
        self.logger = SimpleNamespace(records=[])

    async def generate_json(self, **kwargs):
        from packages.agent.screenplay_normalization import normalize_duplicate_evidence
        if self.calls >= len(self.responses):
            raise ValueError("NO_ADDITIONAL_REPLAY_RESPONSES")
        captured = self.responses[self.calls]
        payload = json.loads(kwargs["messages"][1]["content"])
        if (kwargs["prompt_version"] != captured["prompt_version"] or kwargs["stage"] != captured["stage"]
                or payload["scene"]["scene_id"] != captured["response"]["source_scene_id"]):
            raise ValueError("REPLAY_CALL_BINDING_MISMATCH")
        self.calls += 1
        response = kwargs["response_model"].model_validate(captured["response"])
        # Record the predicted exact mechanical change, but return untouched raw.
        _, changes = normalize_duplicate_evidence(response)
        self.normalization_receipts.extend({"scene_id": response.source_scene_id, **c.model_dump()}
                                           for c in changes)
        return response

    async def close(self):
        pass


async def execute_replay(report: Path, directory: Path, frozen: Path) -> dict:
    inputs, plan, responses = prepare_replay(report, directory)
    if json.loads(frozen.read_text("utf-8")) != plan:
        raise ValueError("FROZEN_REPLAY_PLAN_CHANGED")
    if directory.parent.resolve() != (ROOT / "data/real_acceptance").resolve():
        raise ValueError("ISOLATED_GENERATION_DIRECTORY_REQUIRED")
    directory.mkdir(mode=0o700, parents=False, exist_ok=False)
    write_private(directory / "inputs.json", inputs)
    write_private(directory / "plan.json", plan)
    provider = RecordedResponseReplay(responses)
    class ZeroNetworkBudget:
        def status(self):
            return {"max_requests": 0, "reserved_requests": 0}
    result = await run_once(provider, directory, inputs, plan, ZeroNetworkBudget())
    summary = {"mode": plan["mode"], "status": result["status"], "model_calls": 0,
        "replayed_responses": provider.calls, "normalization_receipts": provider.normalization_receipts,
        "generation_receipt_sha256": file_hash(directory / "receipt.json"), "published": False}
    write_private(directory / "replay-summary.json", summary)
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--gate-report", type=Path)
    parser.add_argument("--scene-id", help="Explicit accepted scene used by the single-scene gate for an unpublished candidate")
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--replay", action="store_true", help="Offline replay only; --execute permits private writes, never network")
    args = parser.parse_args()
    report, directory = args.report.resolve(), args.directory.resolve()
    if args.execute and args.plan is None:
        parser.error("--execute requires --plan")
    if args.replay:
        if args.execute:
            result = asyncio.run(execute_replay(report, directory, args.plan))
        else:
            _, plan, _ = prepare_replay(report, directory)
            result = {"status": "DRY_RUN_NO_WRITES_NO_MODEL", "plan": plan}
    elif args.gate_report is None:
        parser.error("online planning/execution requires --gate-report")
    elif args.execute:
        if args.plan is None:
            parser.error("--execute requires --plan")
        result = asyncio.run(execute(report, args.gate_report.resolve(), directory, args.plan, scene_id=args.scene_id))
    else:
        _, plan = prepare(report, args.gate_report.resolve(), directory, scene_id=args.scene_id)
        result = {"status": "DRY_RUN_NO_WRITES_NO_MODEL", "plan": plan}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
