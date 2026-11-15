"""Opt-in one-scene diagnostic; default offline preflight, no publication.

At most two HTTP attempts including repairs. No retries or folder reuse.
This bounds requests/output tokens, not a guaranteed currency cost.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import sys
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from packages.agent import dialogue_obligation_definitions as prompts
from packages.agent.chapter_obligation_binding import verify_obligation_inputs
from packages.agent.chapter_obligation_diagnostic import (
    diagnose_saved_scene,
    verify_saved_diagnostic,
)
from packages.agent.human_dialogue_review import digest
from packages.infra.bounded_llm import BoundedDeepSeekProvider, RequestBudget
from packages.storage.chapter_checkpoints import ChapterCheckpointStore

ROOT = Path(__file__).resolve().parents[1]
LIMITS = {"max_requests": 2, "max_input_chars": 40000, "max_output_tokens": 4096}


def write_private(path, value):
    raw = json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as f:
        f.write(raw)


async def execute(args):
    store = ChapterCheckpointStore(args.database, read_only=True)
    manifest = json.loads(args.inputs.read_text(encoding="utf-8"))

    def loader():
        return store.load(project_id=args.project_id, run_id=args.run_id,
                          expected_source_sha256=args.source_sha256)

    verify_obligation_inputs(*loader(), manifest)
    rows = [r for r in manifest["scenes"] if r["screenplay_scene_id"] == args.scene_id]
    if len(rows) != 1 or rows[0]["input"] is None:
        raise ValueError("ONE_NONEMPTY_SCREENPLAY_SCENE_REQUIRED")
    request = rows[0]["input"]
    contexts = [prompts.messages_for_source(request), prompts.messages_for_candidate(request)]
    sizes = [sum(len(v) for m in messages for v in m.values()) for messages in contexts]
    if max(sizes) > LIMITS["max_input_chars"]:
        raise ValueError("MODEL_INPUT_BUDGET_EXCEEDED")
    plan = {"kind": "SINGLE_SCENE_OBLIGATION_RUN_V1", "inputs": manifest, "scene_id": args.scene_id,
            "prompt_version": prompts.PROMPT_VERSION, "limits": LIMITS,
            "message_sha256": [digest(m) for m in contexts], "input_chars": sizes,
            "model": os.environ.get("LLM_QUALITY_MODEL", "deepseek-chat"),
            "implementation_sha256": {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
                for name in ("scripts/diagnose_chapter_obligations.py", "packages/agent/chapter_obligation_binding.py",
                    "packages/agent/chapter_obligation_diagnostic.py", "packages/agent/dialogue_obligation_definitions.py",
                    "packages/agent/dialogue_obligations.py", "packages/agent/dialogue_obligations_quotes.py")}}
    if not args.execute:
        return {"status": "DRY_RUN", "scene_id": args.scene_id, "input_chars": sizes,
                "limits": LIMITS, "model_calls": 0, "writes": False, "plan_sha256": digest(plan)}
    directory = args.workdir.resolve() if args.workdir else None
    if directory is None or directory.parent != (ROOT / "data/real_acceptance").resolve():
        raise ValueError("FRESH_PRIVATE_OUTPUT_REQUIRED")
    key = os.environ.get("DEEPSEEK_API_KEY")
    if not key:
        raise ValueError("MODEL_KEY_REQUIRED")
    directory.mkdir(mode=0o700, exist_ok=False)
    write_private(directory / "manifest.json", plan)
    budget = RequestBudget(directory / "budget.sqlite", **LIMITS)
    (directory / "budget.sqlite").chmod(0o600)
    provider = None
    record = {"status": "FAILED", "manifest_sha256": digest(plan), "report": None,
              "published": False, "applied": False, "automatic_publication_allowed": False}
    try:
        provider = BoundedDeepSeekProvider(budget=budget, api_key=key,
            base_url=os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
            quality_model=plan["model"], timeout_seconds=90)
        report = await diagnose_saved_scene(provider, loader, manifest, screenplay_scene_id=args.scene_id,
            persist=lambda phase, value: write_private(directory / f"raw-{phase.lower()}.json", value))
        verified = verify_saved_diagnostic(loader, manifest, report)
        record.update(status="DIAGNOSTIC_SAVED_NOT_ACCEPTED", report=verified["report"])
    except asyncio.CancelledError:
        record["status"] = "CANCELLED"
        raise
    except Exception as exc:  # noqa: BLE001 - fail closed, retain no secret/provider error text
        record["error_type"] = type(exc).__name__
    finally:
        try:
            if provider is not None:
                await provider.close()
        except Exception as exc:  # noqa: BLE001 - cleanup failure cannot leave a successful completion marker
            record.update(status="FAILED", report=None, error_type=type(exc).__name__)
        finally:
            record["budget"] = budget.status()
            record["artifacts_sha256"] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                for p in directory.iterdir() if p.is_file()}
            write_private(directory / "result.json", record)
    return {"status": record["status"], "budget": record["budget"], "published": False, "applied": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, required=True)
    parser.add_argument("--inputs", type=Path, required=True)
    for name in ("project-id", "run-id", "source-sha256", "scene-id"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--workdir", type=Path)
    try:
        result = asyncio.run(execute(parser.parse_args()))
    except (ValueError, KeyError, TypeError, OSError):
        parser.exit(2, "DIAGNOSTIC_PREFLIGHT_REJECTED: check inputs, saved state and private output.\n")
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["status"] in {"DRY_RUN", "DIAGNOSTIC_SAVED_NOT_ACCEPTED"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
