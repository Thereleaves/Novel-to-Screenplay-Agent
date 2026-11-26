"""Fixed scoped diagnostic, dry-run by default; inherited 10 CNY total cap.

Two HTTP attempts inclusive of repair. New immutable directory, no retry/resume,
no rewriting/publication. --execute requires the exact dry-run plan hash.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import shutil
from copy import deepcopy

from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts import presentation_reference_protocol as protocol
from scripts.diagnose_chapter_obligations import write_private
from scripts.export_fresh_diagnostic_scope import DIRECTORY, EVIDENCE, REPORT, ROOT, read, sha
from scripts.export_fresh_diagnostic_scope import prepare as verify_parent
from scripts.prepare_presentation_scope import digest, prepare, require
from scripts.run_capacity_200k import CapacityProvider, SettledBudget, implementation

PARENT_FAILURE = ROOT / "notes/reviews/A_PRESENTATION_DIAGNOSTIC_FAILURE_2026-11-25.json"
PARENT = ROOT / "data/real_acceptance/presentation-diagnostic-20261125/budget.sqlite"
OUTPUT = ROOT / "data/real_acceptance/presentation-reference-diagnostic-20261125"
SCENE = "screenplay-scene:fresh-archive:0001"
LIMITS = {"max_http_attempts": 2, "max_total_attempts": 182,
          "max_input_chars": 40000, "max_output_tokens": 8192, "total_cny": 10}


def current(loader, manifest):
    session, revision = loader()
    rebuilt = prepare(session, revision)
    require(rebuilt == manifest and digest(rebuilt) == digest(manifest), "CURRENT_CHECKPOINT_CHANGED")
    return session, revision


def select(manifest, scene_id):
    rows = [r for r in manifest["scenes"] if r["scene_id"] == scene_id]
    require(len(rows) == 1, "UNIQUE_SCENE_REQUIRED")
    return rows[0]


async def diagnose(provider, loader, manifest, scene_id, persist):
    manifest = deepcopy(manifest)
    current(loader, manifest)
    row = select(manifest, scene_id)
    responses = {}
    for stream, schema in (("source", protocol.SourceResponse), ("candidate", protocol.CandidateResponse)):
        current(loader, manifest)
        messages = protocol.messages(row, stream)
        raw = await provider.generate_json(stage=f"PRESENTATION_SCOPE_{stream.upper()}", model_tier="quality",
            prompt_version=protocol.VERSION, response_model=schema, messages=messages)
        response = raw.model_dump(mode="json")
        persist(stream, {"stream": stream, "messages_sha256": digest(messages), "response": response})
        current(loader, manifest)
        protocol.validate_stream(response, row, stream)
        responses[stream] = response
    session, revision = current(loader, manifest)
    return protocol.verify_saved_responses(session, revision, manifest, scene_id,
                                           responses["source"], responses["candidate"])


def preflight():
    verify_parent()  # Preserve and recheck the older accepted diagnostic.
    parent = read(PARENT_FAILURE)
    require(parent["status"] == "FAILED_SOURCE_QUOTATION_VALIDATION_NO_ACCEPTED_REPORT", "PARENT_FAILURE_REQUIRED")
    for name, checksum in parent["files_sha256"].items():
        require(sha(PARENT.parent / name) == checksum, "PARENT_FAILURE_CHANGED")
    binding = read(EVIDENCE / "manifest.json")["inputs"]["binding"]
    store = ChapterCheckpointStore(DIRECTORY / "chapters.sqlite", read_only=True)

    def loader():
        return store.load(project_id=binding["project_id"], run_id=binding["run_id"],
                          expected_source_sha256=binding["source_sha256"])

    inputs = prepare(*loader())
    row = select(inputs, SCENE)
    messages = [protocol.messages(row, s) for s in ("source", "candidate")]
    # Match the budget's actual envelope format; repairs are bounded again before HTTP.
    sizes = [len(json.dumps({"messages": m, "response_format": {"type": "json_object"}},
                            ensure_ascii=False)) for m in messages]
    require(max(sizes) <= LIMITS["max_input_chars"], "INPUT_ENVELOPE_EXCEEDED")
    before = SettledBudget(PARENT).status()
    require(before["accounted_cny"] == 5.140142
            and before["new_attempts"] == before["settled_attempts"] == 180, "LATEST_SETTLED_LEDGER_REQUIRED")
    hashes = implementation()
    for name in ("run_presentation_reference_diagnostic", "run_presentation_diagnostic", "presentation_reference_protocol",
                 "presentation_source_references", "presentation_scope_protocol", "prepare_presentation_scope",
                 "export_fresh_diagnostic_scope", "export_chapter_diagnostic", "diagnose_chapter_obligations",
                 "verify_fresh_workflow_result", "check_fresh_workflow_content"):
        path = f"scripts/{name}.py"
        hashes[path] = sha(ROOT / path)
    plan = {"kind": "REFERENCE_SCOPED_DIAGNOSTIC_TRIAL_V2", "protocol": protocol.VERSION, "inputs": inputs,
            "scene_id": SCENE, "limits": LIMITS, "starting_budget": before,
            "parent_ledger_sha256": sha(PARENT), "parent_report_sha256": sha(REPORT), "parent_failure_sha256": sha(PARENT_FAILURE),
            "implementation_sha256": hashes, "input_chars": sizes,
            "message_sha256": [digest(m) for m in messages],
            "model": "deepseek-flash", "thinking": "disabled",
            "pricing": "Inherited ledger rate assumption: input 2/output 8 CNY per million tokens; invoice unverified",
            "stop": "First failure or exhaustion; no retries, alternative directory, rewrite or publication"}
    return plan, loader


def verify_files(plan):
    require(sha(PARENT) == plan["parent_ledger_sha256"], "PARENT_LEDGER_CHANGED")
    for name, checksum in plan["implementation_sha256"].items():
        path = (ROOT / name).resolve()
        require(path.is_relative_to(ROOT.resolve()) and sha(path) == checksum, "IMPLEMENTATION_CHANGED")


def rebuild(plan, loader, record):
    manifest = plan["inputs"]
    row = select(manifest, plan["scene_id"])
    raw = []
    for stream in ("source", "candidate"):
        saved = read(OUTPUT / f"raw-{stream}.json")
        require(set(saved) == {"stream", "messages_sha256", "response"}
                and saved["stream"] == stream
                and saved["messages_sha256"] == digest(protocol.messages(row, stream)), "RAW_RESPONSE_BINDING_CHANGED")
        raw.append(saved["response"])
    session, revision = current(loader, manifest)
    report = protocol.verify_saved_responses(session, revision, manifest, plan["scene_id"], *raw)
    require(report == record["report"] and digest(report) == digest(record["report"]), "REPORT_REPLAY_MISMATCH")
    return report


def replay():
    plan, loader = preflight()
    require(read(OUTPUT / "manifest.json") == plan, "FROZEN_PLAN_CHANGED")
    record = read(OUTPUT / "result.json")
    require(record["manifest_sha256"] == digest(plan) and record["status"] == "SAVED_NOT_ACCEPTED"
            and record["published"] is False and record["applied"] is False, "COMPLETE_REPORT_REQUIRED")
    actual = {p.name: sha(p) for p in OUTPUT.iterdir() if p.is_file() and p.name != "result.json"}
    require(set(actual) == {"manifest.json", "budget.sqlite", "raw-source.json", "raw-candidate.json"}
            and actual == record["artifacts_sha256"], "ARTIFACTS_CHANGED")
    require(record["budget"] == SettledBudget(OUTPUT / "budget.sqlite").status(), "BUDGET_CHANGED")
    verify_files(plan)
    report = rebuild(plan, loader, record)
    return {"status": "REPLAY_VERIFIED_NOT_ACCEPTED", "model_calls": 0, "report_sha256": digest(report)}


async def execute(*, live=False, expected_plan=None):
    plan, loader = preflight()
    if not live:
        return {"status": "DRY_RUN", "model_calls": 0, "writes": False,
                "plan_sha256": digest(plan), "limits": plan["limits"],
                "input_chars": plan["input_chars"], "starting_budget": plan["starting_budget"]}
    require(expected_plan == digest(plan), "EXACT_PLAN_HASH_REQUIRED")
    key = os.environ.get("DEEPSEEK_API_KEY")
    require(bool(key), "MODEL_KEY_REQUIRED")
    OUTPUT.mkdir(mode=0o700, exist_ok=False)
    write_private(OUTPUT / "manifest.json", plan)
    shutil.copy2(PARENT, OUTPUT / "budget.sqlite")
    (OUTPUT / "budget.sqlite").chmod(0o600)
    require(sha(OUTPUT / "budget.sqlite") == sha(PARENT) == plan["parent_ledger_sha256"], "PARENT_COPY_CHANGED")
    budget = SettledBudget(OUTPUT / "budget.sqlite", max_attempts=plan["limits"]["max_total_attempts"])
    provider = None
    record = {"status": "FAILED", "manifest_sha256": digest(plan), "report": None,
              "applied": False, "published": False}
    try:
        verify_files(plan)
        provider = CapacityProvider(budget, key)
        record["report"] = await diagnose(provider, loader, plan["inputs"], plan["scene_id"],
            lambda stream, value: write_private(OUTPUT / f"raw-{stream}.json", value))
        record["status"] = "SAVED_NOT_ACCEPTED"
    except asyncio.CancelledError:
        record.update(status="CANCELLED", report=None)
        raise
    except Exception as exc:  # noqa: BLE001 - persist no provider/key/error text
        record.update(status="FAILED", report=None, error_type=type(exc).__name__)
    finally:
        try:
            if provider is not None:
                await provider.close()
            verify_files(plan)
            if record["report"] is not None:
                rebuild(plan, loader, record)
        except asyncio.CancelledError:
            record.update(status="CANCELLED", report=None)
            raise
        except Exception as exc:  # noqa: BLE001
            record.update(status="FAILED", report=None, error_type=type(exc).__name__)
        finally:
            record["budget"] = budget.status()
            record["artifacts_sha256"] = {p.name: sha(p) for p in OUTPUT.iterdir() if p.is_file()}
            write_private(OUTPUT / "result.json", record)
    return {"status": record["status"], "budget": record["budget"], "applied": False, "published": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--execute", action="store_true")
    mode.add_argument("--replay", action="store_true")
    parser.add_argument("--expected-plan-sha256")
    args = parser.parse_args()
    if args.execute:
        from dotenv import load_dotenv
        load_dotenv()
    result = replay() if args.replay else asyncio.run(execute(live=args.execute, expected_plan=args.expected_plan_sha256))
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["status"] in {"DRY_RUN", "REPLAY_VERIFIED_NOT_ACCEPTED", "SAVED_NOT_ACCEPTED"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
