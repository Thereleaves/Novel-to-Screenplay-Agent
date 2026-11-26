"""Fixed three-scene scoring trial; no rewriting, retries or publication."""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import shutil

from packages.agent.dialogue_quality import QualityInput, RawQualityAssessment, build_quality_report
from packages.agent.quality_review_gate import quality_review_gate
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts import prepare_fresh_quality as inputs
from scripts import run_presentation_reference_diagnostic as parent
from scripts.run_capacity_200k import CapacityProvider, SettledBudget, implementation

ROOT, read, sha, digest, require = parent.ROOT, parent.read, parent.sha, parent.digest, parent.require
write_private = parent.write_private
PARENT = parent.OUTPUT / "budget.sqlite"
OUTPUT = ROOT / "data/real_acceptance/fresh-quality-20261125"
LIMITS = {"max_http_attempts": 3, "max_total_attempts": 185, "total_cny": 10,
          "max_output_tokens": 8192, "max_input_chars": 40000}


async def preflight():
    parent.replay()
    manifest = read(inputs.OUTPUT / "inputs.json")
    binding = manifest["binding"]
    store = ChapterCheckpointStore(parent.DIRECTORY / "chapters.sqlite", read_only=True)

    def loader():
        return store.load(project_id=binding["project_id"], run_id=binding["run_id"],
                          expected_source_sha256=binding["source_sha256"])

    rubric = read(ROOT / "notes/fixtures/dialogue_quality_rubric_v0.2.json")
    await inputs.verify(*loader(), rubric, manifest)
    before = SettledBudget(PARENT).status()
    require(before["accounted_cny"] == 5.164810
            and before["new_attempts"] == before["settled_attempts"] == 182, "LATEST_SETTLED_LEDGER_REQUIRED")
    rows = [r for r in manifest["scenes"] if r["request"] is not None]
    require(len(rows) == 3, "THREE_FIXED_SCENES_REQUIRED")
    sizes = [len(json.dumps({"messages": r["request"]["messages"],
                            "response_format": {"type": "json_object"}}, ensure_ascii=False)) for r in rows]
    require(max(sizes) <= LIMITS["max_input_chars"], "INPUT_ENVELOPE_EXCEEDED")
    hashes = implementation()
    for name in ("prepare_fresh_quality", "run_fresh_quality"):
        hashes[f"scripts/{name}.py"] = sha(ROOT / f"scripts/{name}.py")
    return {"kind": "FRESH_QUALITY_FIXED_TRIAL_V1", "inputs": manifest,
            "scene_ids": [r["screenplay_scene_id"] for r in rows], "limits": LIMITS,
            "starting_budget": before, "parent_ledger_sha256": sha(PARENT),
            "implementation_sha256": hashes, "input_chars": sizes,
            "model": "deepseek-flash", "thinking": "disabled",
            "pricing": "Conservative input 2/output 8 CNY per million; invoice unverified",
            "stop": "First invalid response/failure or exhausted 3 HTTP inclusive of repair. No continuation or rewrite."}, loader


def verify_files(plan):
    require(sha(PARENT) == plan["parent_ledger_sha256"], "PARENT_LEDGER_CHANGED")
    for name, value in plan["implementation_sha256"].items():
        path = (ROOT / name).resolve()
        require(path.is_relative_to(ROOT.resolve()) and sha(path) == value, "IMPLEMENTATION_CHANGED")


async def current(plan, loader):
    await inputs.verify(*loader(), plan["inputs"]["rubric"], plan["inputs"])


def score(raw, row, rubric):
    request = QualityInput.model_validate_json(row["request"]["messages"][1]["content"])
    return build_quality_report(RawQualityAssessment.model_validate(raw), request,
        rubric=rubric, prompt_version=row["request"]["prompt_version"]).model_dump(mode="json")


def bundle(plan, reports):
    return {"binding": plan["inputs"]["binding"], "reports": reports,
            "review_gates": [quality_review_gate(r) for r in reports],
            "no_dialogue_scene_ids": [r["screenplay_scene_id"] for r in plan["inputs"]["scenes"]
                                      if r["request"] is None],
            "decision": "KEEP_ORIGINAL", "automatic_publication_allowed": False,
            "suggestions_actionable": False, "semantic_fidelity_certified": False}


async def rebuild(plan, loader, record):
    await current(plan, loader)
    reports = []
    for index, row in enumerate(r for r in plan["inputs"]["scenes"] if r["request"] is not None):
        saved = read(OUTPUT / f"raw-{index + 1}.json")
        require(saved["request_sha256"] == row["request_sha256"], "RAW_INPUT_CHANGED")
        reports.append(score(saved["response"], row, plan["inputs"]["rubric"]))
    rebuilt = bundle(plan, reports)
    require(digest(rebuilt) == digest(record["report"]), "REPORT_REPLAY_MISMATCH")
    return rebuilt


async def replay():
    plan, loader = await preflight()
    require(digest(read(OUTPUT / "manifest.json")) == digest(plan), "FROZEN_PLAN_CHANGED")
    record = read(OUTPUT / "result.json")
    require(record["status"] == "SAVED_NOT_ACCEPTED" and record["manifest_sha256"] == digest(plan)
            and record["published"] is False and record["applied"] is False, "COMPLETE_REPORT_REQUIRED")
    actual = {p.name: sha(p) for p in OUTPUT.iterdir() if p.is_file() and p.name != "result.json"}
    expected = {"manifest.json", "budget.sqlite"} | {f"raw-{i + 1}.json" for i in range(len(plan["scene_ids"]))}
    require(set(actual) == expected
            and actual == record["artifacts_sha256"], "ARTIFACTS_CHANGED")
    require(record["budget"] == SettledBudget(OUTPUT / "budget.sqlite").status(), "BUDGET_CHANGED")
    verify_files(plan)
    report = await rebuild(plan, loader, record)
    return {"status": "REPLAY_VERIFIED_NOT_ACCEPTED", "model_calls": 0, "report_sha256": digest(report)}


async def execute(*, live=False, expected_plan=None):
    plan, loader = await preflight()
    if not live:
        return {"status": "DRY_RUN", "model_calls": 0, "plan_sha256": digest(plan),
                "limits": plan["limits"], "input_chars": plan["input_chars"], "starting_budget": plan["starting_budget"]}
    require(expected_plan == digest(plan), "EXACT_PLAN_HASH_REQUIRED")
    require(bool(os.environ.get("DEEPSEEK_API_KEY")), "MODEL_KEY_REQUIRED")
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
        await current(plan, loader)
        provider = CapacityProvider(budget, os.environ["DEEPSEEK_API_KEY"])
        reports = []
        for index, row in enumerate(r for r in plan["inputs"]["scenes"] if r["request"] is not None):
            await current(plan, loader)
            request = row["request"]
            raw = await provider.generate_json(**{k: request[k] for k in
                ("stage", "model_tier", "prompt_version", "messages")}, response_model=RawQualityAssessment)
            response = raw.model_dump(mode="json")
            write_private(OUTPUT / f"raw-{index + 1}.json",
                          {"request_sha256": row["request_sha256"], "response": response})
            await current(plan, loader)
            reports.append(score(response, row, plan["inputs"]["rubric"]))
        record.update(status="SAVED_NOT_ACCEPTED", report=bundle(plan, reports))
    except asyncio.CancelledError:
        record.update(status="CANCELLED", report=None)
        raise
    except Exception as exc:  # noqa: BLE001 - no error text or credentials in evidence
        record.update(status="FAILED", report=None, error_type=type(exc).__name__)
    finally:
        try:
            if provider is not None:
                await provider.close()
            verify_files(plan)
            if record["report"] is not None:
                await rebuild(plan, loader, record)
        except asyncio.CancelledError:
            record.update(status="CANCELLED", report=None)
            raise
        except Exception as exc:  # noqa: BLE001
            record.update(status="FAILED", report=None, error_type=type(exc).__name__)
        finally:
            record["budget"] = budget.status()
            record["artifacts_sha256"] = {p.name: sha(p) for p in OUTPUT.iterdir() if p.is_file()}
            write_private(OUTPUT / "result.json", record)
    return {"status": record["status"], "budget": record["budget"], "published": False, "applied": False}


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
    result = asyncio.run(replay() if args.replay else execute(live=args.execute,
                         expected_plan=args.expected_plan_sha256))
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["status"] in {"DRY_RUN", "SAVED_NOT_ACCEPTED", "REPLAY_VERIFIED_NOT_ACCEPTED"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
