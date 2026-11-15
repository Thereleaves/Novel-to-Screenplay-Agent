"""One explicit step of a frozen synthetic long-chapter acceptance.

Dry-run by default. No automatic review, retry, escalation or publication. A new
private directory holds one immutable fixture/implementation manifest and one
cumulative budget; restarting must never replace its ledger or evidence.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import re
import sys
from dataclasses import asdict
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from packages.agent.chapter_analysis import ChapterAnalysisSession
from packages.agent.state import AgentState
from packages.infra.parsing import parse_text
from scripts.check_capacity_ladder import source_for

PROJECT = "real-segmented"
RUN = f"run:{PROJECT}"
UNIT_CHARS = 2600
LIMITS = {"max_requests": 22, "max_input_chars": 40000, "max_output_tokens": 8192}
ROOT = Path(__file__).resolve().parents[1]


class RecordedProvider:
    """Private structured output before normalization; no headers/keys/prompts.

    This is diagnostic evidence, never a candidate or content approval. Recording
    failures stop the call chain; existing files are never overwritten or retried.
    """
    def __init__(self, provider, directory, request_id):
        if not re.fullmatch(r"[a-z0-9-]{1,60}", request_id):
            raise ValueError("INVALID_DIAGNOSTIC_REQUEST")
        self.provider, self.directory, self.request_id = provider, directory, request_id
        self.calls = 0

    def __getattr__(self, name):
        return getattr(self.provider, name)

    async def generate_json(self, **kwargs):
        self.calls += 1
        path = self.directory / f"structured-{self.request_id}-{self.calls:03d}.json"
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            try:
                response = await self.provider.generate_json(**kwargs)
            except BaseException as exc:
                json.dump({"status": "NO_STRUCTURED_RESPONSE", "error_type": type(exc).__name__}, handle)
                raise
            json.dump({"status": "UNNORMALIZED_MODEL_OUTPUT", "stage": kwargs.get("stage"),
                "prompt_version": kwargs.get("prompt_version"),
                "response": response.model_dump(mode="json"), "published": False}, handle, ensure_ascii=False, indent=2)
        return response


def source_text() -> str:
    # Fixed first four rooms from our existing original synthetic fixture. Remove
    # its chapter headings, not body text, so the parser sees one original chapter.
    four = source_for("medium").split("\n\n第5章", 1)[0]
    body = [p for p in four.split("\n\n") if not re.match(r"^第\d+章 ", p)]
    return "第一章 连续巡查\n\n" + "\n\n".join(body)


def fresh_session() -> ChapterAnalysisSession:
    doc = parse_text(source_text(), filename="segmented-acceptance.txt")
    return ChapterAnalysisSession(doc.spans, state=AgentState(project_id=PROJECT, run_id=RUN,
        source_artifact_id=f"experimental-source:{doc.source_hash}"),
        max_chapter_chars=UNIT_CHARS, split_long_chapters=True)


def implementation_hashes() -> dict:
    # Freeze runtime/prompts/schema/storage and this probe; docs/tests can change.
    paths = sorted({*ROOT.glob("packages/**/*.py"), ROOT / "apps/api/chapter_experiment.py",
                    ROOT / "scripts/check_capacity_ladder.py", Path(__file__).resolve()})
    return {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}


def manifest() -> dict:
    run = fresh_session()
    return {"version": "segmented-real-acceptance-v2", "project_id": PROJECT, "run_id": RUN,
        "private_diagnostics": "structured outputs recorded before normalization; never publish as candidates",
        "source_text_sha256": hashlib.sha256(source_text().encode()).hexdigest(),
        "source_sha256": run.snapshot()["source_sha256"], "characters": len(source_text()),
        "chapter_count": run.snapshot()["chapter_count"], "plan": run.snapshot()["analysis_units"],
        "limits": LIMITS, "implementation_sha256": implementation_hashes(),
        "expected_dialogues": expected_dialogues(run.checkpoint()["payload"]["spans"]),
        "stop_conditions": ["failed command or provider/transport error", "truncation",
                            "dialogue oracle mismatch", "unresolved unsupported review",
                            "budget exhaustion", "changed fixture, code or model profile"],
        "scope": "Synthetic engineering acceptance; not natural-novel quality or human content signoff"}


def expected_dialogues(source: list[dict]) -> list[dict]:
    result = []
    for span in source:
        text = span["normalized_text"]
        for quote in re.findall(r"“([^”]+)”", text):
            if not text.startswith(("林澈", "苏晚")):
                raise ValueError("FIXTURE_SPEAKER_NOT_EXPLICIT")
            result.append({"speaker": text[:2], "text": quote, "source_span_ids": [span["id"]]})
    return result


def inspect_session(session: ChapterAnalysisSession) -> dict:
    checkpoint = session.checkpoint()["payload"]
    snapshot = checkpoint["snapshot"]
    plan = snapshot["analysis_units"]
    current = plan["current_unit_index"]
    unit = plan["units"][current] if current is not None else None
    spans = [s for s in checkpoint["spans"] if unit is None or s["id"] in unit["source_span_ids"]]
    expected = expected_dialogues(spans)
    candidate = snapshot["candidate"]
    story = candidate.get("story_structure") if candidate else None
    actual = []
    if story:
        names = {c["id"]: c["canonical_name"] for c in story["characters"]}
        actual = [{"speaker": names.get(line["speaker_id"]), "text": line["text"],
                   "source_span_ids": line["source_span_ids"]} for line in story["dialogues"]]
    ready = bool(candidate and not candidate["structure_review_snapshot"] and story is not None)
    generated = session.generation_result()
    generation_oracle = None
    if generated and generated["candidate"]:
        names = {c["id"]: c["canonical_name"] for c in snapshot["accepted_structure"]["characters"]}
        actual_script = [{"speaker": names.get(block["speaker_id"]), "text": block["text"],
                          "source_span_ids": block["source_span_ids"]}
                         for scene in generated["candidate"]["screenplay"]["scenes"]
                         for block in scene["blocks"] if block["block_type"] == "DIALOGUE"]
        generation_oracle = {"status": "PASS" if actual_script == expected_dialogues(checkpoint["spans"]) else "FAIL",
                             "actual_dialogues": actual_script}
    return {"unit": unit, "source_spans": spans, "expected_dialogues": expected,
        "candidate": candidate, "actual_dialogues": actual,
        "dialogue_oracle": "PASS" if ready and actual == expected else "FAIL" if ready else "NOT_READY",
        "generation_oracle": generation_oracle,
        "accepted_structure": snapshot["accepted_structure"], "generation_result": generated}


def validate_command(action: str, arguments: dict) -> None:
    if not isinstance(arguments, dict) or ("retry" in arguments and arguments["retry"] is not False):
        raise ValueError("NO_RETRY_IN_FROZEN_ACCEPTANCE")
    if action not in {"analyze", "continue", "review_structure", "review_dialogue", "review_scene_metadata", "accept", "generate"}:
        raise ValueError("INVALID_ACCEPTANCE_ACTION")


async def execute(directory: Path, *, action: str, revision: int | None = None,
                  request_id: str | None = None, arguments: dict | None = None) -> dict:
    from packages.agent.chapter_runtime import ChapterRuntime
    from packages.infra.bounded_llm import BoundedDeepSeekProvider, RequestBudget
    from packages.infra.llm import scene_resume_profile
    from packages.storage.chapter_checkpoints import ChapterCheckpointStore

    if directory.resolve().parent != (ROOT / "data/real_acceptance").resolve():
        raise ValueError("ISOLATED_ACCEPTANCE_DIRECTORY_REQUIRED")
    frozen = manifest()
    if action == "init":
        directory.mkdir(mode=0o700, parents=True, exist_ok=False)
        (directory / "source.txt").write_text(source_text(), encoding="utf-8")
        (directory / "manifest.json").write_text(json.dumps(frozen, ensure_ascii=False, indent=2), encoding="utf-8")
        RequestBudget(directory / "budget.sqlite", **LIMITS)
        store = ChapterCheckpointStore(directory / "chapters.sqlite")
        store.save(fresh_session(), expected_revision=0, request_id="import")
        return {"status": "INITIALIZED_NO_MODEL", "revision": 1, "characters": frozen["characters"],
                "units": len(frozen["plan"]["units"]), "limits": LIMITS}
    if (not (directory / "manifest.json").is_file()
            or json.loads((directory / "manifest.json").read_text("utf-8")) != frozen
            or not (directory / "source.txt").is_file()
            or (directory / "source.txt").read_text("utf-8") != source_text()
            or not (directory / "budget.sqlite").is_file()
            or not (directory / "chapters.sqlite").is_file()):
        raise ValueError("FROZEN_ACCEPTANCE_CHANGED_OR_INCOMPLETE")
    binding = {"project_id": PROJECT, "run_id": RUN, "source_sha256": frozen["source_sha256"]}
    reader = ChapterCheckpointStore(directory / "chapters.sqlite", read_only=True)
    session, current = reader.load(project_id=PROJECT, run_id=RUN,
                                   expected_source_sha256=frozen["source_sha256"])
    if action == "inspect":
        return {"revision": current, "snapshot": session.snapshot(), "inspection": inspect_session(session)}
    # Runtime failures can leave a valid unchanged snapshot with error=None.
    # An explicit stop is still required; never bypass it with a new request ID.
    for evidence in directory.glob("step-*.json"):
        previous = json.loads(evidence.read_text("utf-8"))
        inspection = previous.get("inspection", {})
        if (previous.get("status") != "SUCCEEDED" or inspection.get("dialogue_oracle") == "FAIL"
                or (inspection.get("generation_oracle") or {}).get("status") == "FAIL"):
            raise ValueError("ACCEPTANCE_STOPPED_ON_PREVIOUS_EVIDENCE")
    args = arguments if arguments is not None else {}
    validate_command(action, args)
    if revision != current or not request_id or not re.fullmatch(r"[a-z0-9-]{1,60}", request_id):
        raise ValueError("CURRENT_REVISION_AND_UNIQUE_REQUEST_REQUIRED")
    if session.snapshot()["error"]:
        raise ValueError("ACCEPTANCE_STOPPED_ON_FAILURE")
    check = inspect_session(session)
    if check["dialogue_oracle"] == "FAIL" or (action == "accept" and check["dialogue_oracle"] != "PASS"):
        raise ValueError("ACCEPTANCE_STOPPED_ON_DIALOGUE_MISMATCH")
    output = directory / f"step-{request_id}.json"
    if output.exists():
        raise ValueError("EVIDENCE_ALREADY_EXISTS")
    # Read-only preflight protects against missing/corrupt/reset budget databases.
    from scripts.serve_chapter_experiment import validate_existing_workdir
    validate_existing_workdir(directory, **LIMITS)
    budget = RequestBudget(directory / "budget.sqlite", **LIMITS)
    if action == "generate":
        scenes = session.snapshot()["accepted_structure"]["scenes"]
        status = budget.status()
        if len(scenes) > status["max_requests"] - status["reserved_requests"]:
            raise ValueError("INSUFFICIENT_BUDGET_FOR_ONE_CALL_PER_SCENE")
    provider = None
    if action in {"analyze", "continue", "generate"}:
        key = os.environ.get("DEEPSEEK_API_KEY")
        if not key:
            raise ValueError("REAL_MODEL_KEY_REQUIRED")
        provider = BoundedDeepSeekProvider(budget=budget, api_key=key,
            base_url=os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
            fast_model=os.environ.get("LLM_FAST_MODEL", "deepseek-chat"),
            quality_model=os.environ.get("LLM_QUALITY_MODEL", "deepseek-chat"), timeout_seconds=120)
        profile = scene_resume_profile(provider)
        profile_file = directory / "provider-profile.json"
        if profile_file.exists():
            if json.loads(profile_file.read_text("utf-8")) != profile:
                await provider.close()
                raise ValueError("FROZEN_PROVIDER_CHANGED")
        else:
            profile_file.write_text(json.dumps(profile, ensure_ascii=False, indent=2), encoding="utf-8")
        provider = RecordedProvider(provider, directory, request_id)
    receipt = {"status": "INCOMPLETE", "action": action, "arguments": args,
               "request_id": request_id, "reviewer": "agent-engineering-review-not-human-signoff"}
    try:
        store = ChapterCheckpointStore(directory / "chapters.sqlite")
        result = await ChapterRuntime(store).execute(**binding, expected_revision=current,
            request_id=request_id, action=action, arguments=args, provider=provider)
        saved, saved_revision = ChapterCheckpointStore(store.path, read_only=True).load(
            project_id=PROJECT, run_id=RUN, expected_source_sha256=frozen["source_sha256"])
        if result["revision"] != saved_revision or result["snapshot"] != saved.snapshot():
            raise ValueError("CHECKPOINT_READBACK_MISMATCH")
        receipt.update(status=result["status"], result=result, inspection=inspect_session(saved), readback_verified=True)
    finally:
        receipt["provider_calls"] = []
        if provider:
            await provider.close()
            for item in provider.logger.records:
                record = asdict(item)
                record.pop("cost", None)  # Static pricing is not billing evidence.
                receipt["provider_calls"].append(record)
        receipt["budget"] = budget.status()
        # Exclusive creation also prevents silent overwriting during operator mistakes.
        with output.open("x", encoding="utf-8") as stream:
            json.dump(receipt, stream, ensure_ascii=False, indent=2)
    return receipt


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--workdir", type=Path)
    parser.add_argument("--action", default="inspect", choices=["init", "inspect", "analyze", "continue",
        "review_structure", "review_dialogue", "review_scene_metadata", "accept", "generate"])
    parser.add_argument("--revision", type=int)
    parser.add_argument("--request-id")
    parser.add_argument("--arguments", default="{}")
    args = parser.parse_args()
    if not args.execute:
        plan = manifest()
        print(json.dumps({"status": "DRY_RUN_NO_WRITES_NO_MODEL", "characters": plan["characters"],
                          "chapters": plan["chapter_count"], "plan": plan["plan"], "limits": LIMITS}, ensure_ascii=False))
        return 0
    if args.workdir is None:
        parser.error("--workdir required")
    try:
        result = asyncio.run(execute(args.workdir, action=args.action, revision=args.revision,
                                    request_id=args.request_id, arguments=json.loads(args.arguments)))
    except Exception as exc:  # noqa: BLE001 -- Do not print source-bearing provider/validation exceptions.
        print(json.dumps({"status": "ACCEPTANCE_STOPPED", "error_type": type(exc).__name__}))
        return 1
    if args.action in {"inspect", "init"}:
        print(json.dumps(result, ensure_ascii=False))
        return 0
    inspection = result.get("inspection", {})
    print(json.dumps({"status": result["status"], "revision": result.get("result", {}).get("revision"),
        "budget": result["budget"], "dialogue_oracle": inspection.get("dialogue_oracle"),
        "generation_oracle": (inspection.get("generation_oracle") or {}).get("status"),
        "pending_review_ids": (inspection.get("candidate") or {}).get("pending_review_ids", [])}, ensure_ascii=False))
    return 0 if (result["status"] == "SUCCEEDED" and inspection.get("dialogue_oracle") != "FAIL"
                 and (inspection.get("generation_oracle") or {}).get("status") != "FAIL") else 1


if __name__ == "__main__":
    raise SystemExit(main())
