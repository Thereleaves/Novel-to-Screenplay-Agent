"""Opt-in real Provider acceptance through FastAPI TestClient (not a browser test).

Normal analysis/generation wraps the production factory only for call metadata
and synthetic-source diagnostic output. Explicit opt-in review and fault exercises
instead prohibit network calls and are labelled separately in saved evidence.
Analyze and resume are separate steps so source attribution can be inspected
before authorizing screenplay generation.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import subprocess
import tempfile
import time
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "notes/fixtures/original/rainy_archive_20261029.txt"
EXPECTED = SOURCE.with_suffix(".expected.json")
SAMPLES = {
    "rainy_archive": SOURCE,
    "repair_shop": SOURCE.parent / "repair_shop_20261102.txt",
    "greenhouse": SOURCE.parent / "greenhouse_20261102.txt",
    "packing_room": SOURCE.parent / "packing_room_20261103.txt",
    "dark_archive": SOURCE.parent / "dark_archive_20261103.txt",
    "dark_archive_browser": SOURCE.parent / "dark_archive_browser_20261103.txt",
    "print_room": SOURCE.parent / "print_room_20261103.txt",
    "sound_booth": SOURCE.parent / "sound_booth_20261103.txt",
    "repeated_reply": SOURCE.parent / "repeated_reply_20261103.txt",
    "written_quote": SOURCE.parent / "written_quote_20261103.txt",
    "archive_courtyard": SOURCE.parent / "archive_courtyard_20261103.txt",
}
# Keep the historical eleven-sample baseline stable as new experiments are added.
ADDITIONAL_SAMPLES = {
    "tide_ledger": SOURCE.parent / "tide_ledger_20261104.txt",
    "shared_shopkeeper": SOURCE.parent / "shared_shopkeeper_20261104.txt",
    "uncertain_hour": SOURCE.parent / "uncertain_hour_20261104.txt",
}
REGISTERED_SAMPLES = {**SAMPLES, **ADDITIONAL_SAMPLES}


def sample_paths(sample: str | None, identity: dict | None = None) -> tuple[str, Path, Path]:
    """Bind resumed evidence to its original sample; never silently use another oracle."""
    if identity is not None:
        stored = identity.get("sample")
        if stored is None:  # Compatibility with the original single-sample harness.
            stored = next((key for key, path in REGISTERED_SAMPLES.items()
                           if str(path) == identity.get("source_path")), None)
        if stored not in REGISTERED_SAMPLES or (sample is not None and sample != stored):
            raise ValueError("sample does not match saved acceptance identity")
        sample = stored
    sample = sample or "rainy_archive"
    source = REGISTERED_SAMPLES[sample]
    expected = source.with_suffix(".expected.json")
    if identity is not None:
        for key, path in (("source_sha256", source), ("expected_sha256", expected)):
            if key in identity and identity[key] != hashlib.sha256(path.read_bytes()).hexdigest():
                raise ValueError("sample or oracle changed since analysis")
    return sample, source, expected


def check_analysis(story: dict, expected: dict, *, after_review: bool = False) -> dict:
    """Sample-specific local oracle. Never sent to Provider or used to edit output."""
    names = {c["id"]: c["canonical_name"] for c in story["characters"]}
    lines = story["dialogues"]
    spoken = [
        {"text": line["text"], "speaker": names.get(line["speaker_id"])}
        for line in lines if line["speaker_type"] == "CHARACTER"
    ]
    inner = [line for line in lines if line["speaker_type"] == "INNER_VOICE"]
    unknown = [line for line in lines if line["speaker_type"] == "UNKNOWN"]
    wanted_spoken = expected.get("reviewed_spoken_lines", expected["spoken_lines"]) \
        if after_review else expected["spoken_lines"]
    wanted_unknown = [] if after_review else expected.get("unknown_lines", [])
    scenes = story["scenes"]
    expected_scenes = expected.get("scenes")
    location_time = (
        len(scenes) == len(expected_scenes) and all(
            scene["location"] == wanted["location"]
            and scene["time_of_day"] == wanted["time_of_day"]
            for scene, wanted in zip(scenes, expected_scenes, strict=True)
        ) if expected_scenes is not None else all(
            s["location"] == expected["location"] and s["time_of_day"] == expected["time_of_day"]
            for s in scenes
        )
    )
    checks = {
        "scene_count": len(scenes) == expected["scene_count"],
        "characters": sorted(names.values()) == sorted(expected["characters"])
            and len(names) == len(story["characters"]),
        "location_time": location_time,
        "spoken_text_and_speakers": spoken == wanted_spoken,
        "unknown_recall": [line["text"] for line in unknown] == wanted_unknown,
        "unknown_requires_review": all(
            line["speaker_id"] is None and line.get("review_status") == "PENDING"
            for line in unknown
        ),
        "review_resolved": not after_review or all(
            line.get("review_status") != "PENDING" for line in lines
        ),
        "inner_voice_recall": [line["text"] for line in inner] == expected["inner_voice_lines"],
        "inner_voice_not_spoken": all(line["speaker_id"] is None for line in inner),
        "no_extra_lines": len(lines) == len(wanted_spoken)
            + len(expected["inner_voice_lines"]) + len(wanted_unknown),
    }
    if expected_scenes is not None:
        # Flat recall is insufficient: the same lines can be assigned to wrong
        # scenes and still pass. Bind each expected ordered line list to its scene.
        checks["scene_line_assignment"] = len(scenes) == len(expected_scenes) and all(
            [{"text": line["text"], "speaker": names.get(line["speaker_id"])}
             for line in lines if line["scene_id"] == scene["id"]
             and line["speaker_type"] == "CHARACTER"]
            == (wanted.get("reviewed_spoken_lines", wanted["spoken_lines"])
                if after_review else wanted["spoken_lines"])
            for scene, wanted in zip(scenes, expected_scenes, strict=True)
        )
        checks["unique_scene_and_line_ids"] = (
            len({s["id"] for s in scenes}) == len(scenes)
            and len({line["id"] for line in lines}) == len(lines)
            and all(line["scene_id"] in {s["id"] for s in scenes} for line in lines)
        )
    return {"passed": all(checks.values()), "checks": checks,
            "scope": "Local original-sample oracle only; not generic production recall validation"}


def save(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true", help="Explicitly permit paid model calls")
    parser.add_argument("--step", choices=[
        "analyze", "resume", "diagnose", "review-probe", "review",
        "structure-review", "structure-continue",
    ], default="analyze")
    parser.add_argument("--workdir", type=Path, help="Existing evidence directory for resume/diagnose")
    parser.add_argument("--sample", choices=sorted(REGISTERED_SAMPLES), help="Original sample; resume uses saved identity")
    parser.add_argument("--apply-synthetic-review", action="store_true",
                        help="Explicitly apply the fixed test-author choices, not source inference")
    parser.add_argument("--inject-provider-failure", action="store_true",
                        help="Resume only: inject a local Provider failure; no ADAPT network call")
    args = parser.parse_args()
    review_only = args.step.startswith("review") or args.step == "structure-review"
    if args.apply_synthetic_review != (args.step in {"review", "structure-review"}):
        parser.error("review and structure-review require --apply-synthetic-review; forbidden on other steps")
    if args.inject_provider_failure and args.step != "resume":
        parser.error("--inject-provider-failure is restricted to --step resume")
    if not args.execute:
        print("DRY_RUN: no Provider calls. Use --execute after operator authorization.")
        return 0
    if args.step == "analyze":
        if args.workdir:
            parser.error("analysis always creates a fresh isolated directory")
        sample, source_path, expected_path = sample_paths(args.sample)
        root = ROOT / "data/real_acceptance"
        root.mkdir(parents=True, exist_ok=True)
        workdir = Path(tempfile.mkdtemp(prefix="single-scene-", dir=root))
    else:
        if not args.workdir:
            parser.error("resume requires --workdir from a completed analysis step")
        workdir = args.workdir.resolve()
        if ((review_only or args.step == "structure-continue" or args.inject_provider_failure)
                and workdir.parent != (ROOT / "data/real_acceptance").resolve()):
            parser.error("review/fault exercises require an isolated local acceptance directory")
        if not (workdir / "identity.json").is_file() or not (workdir / "app.db").is_file():
            parser.error("resume requires an existing acceptance run, not a production directory")
        if (workdir / f"{args.step}-status.json").exists():
            parser.error("step evidence already exists; inspect it instead of repeating calls")
        try:
            sample, source_path, expected_path = sample_paths(
                args.sample, json.loads((workdir / "identity.json").read_text("utf-8")),
            )
        except ValueError as exc:
            parser.error(str(exc))

    # Import settings only after choosing a separate DB/artifact namespace.
    os.environ["DATABASE_URL"] = f"sqlite:///{workdir / 'app.db'}"
    os.environ["PROJECT_DATA_DIR"] = str(workdir / "projects")
    logging.basicConfig(level=logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("openai").setLevel(logging.WARNING)

    from fastapi.testclient import TestClient

    from apps.api import main as api_main
    from apps.api import single_scene_runner
    from packages.agent import quote_repair
    from packages.infra import LLMCallLogger
    from packages.prompts import dialogue_attribute_v0_1 as dialogue_prompt
    from packages.prompts import screenplay_generate_v0_1 as screenplay_prompt
    from packages.prompts import structure_extract_v0_1 as structure_prompt

    exercise_only = review_only or args.inject_provider_failure
    if not exercise_only and not api_main.settings.deepseek_api_key:
        print("CREDENTIALS_MISSING; no model request sent", flush=True)
        return 2
    logger = LLMCallLogger()
    factory = single_scene_runner._default_provider_factory
    providers = []
    raw_outputs = []
    injected_calls = []
    forbidden_review_calls = []

    # Record uncommitted prompt provenance, not just the baseline Git commit.
    save(workdir / f"{args.step}-code.json", {
        "structure_prompt_version": structure_prompt.PROMPT_VERSION,
        "structure_message_sha256": hashlib.sha256(
            structure_prompt.SYSTEM_MESSAGE.encode("utf-8"),
        ).hexdigest(),
        "prompt_version": screenplay_prompt.PROMPT_VERSION,
        "quote_repair_version": quote_repair.CALL_VERSION,
        "quote_repair_sha256": hashlib.sha256(
            (ROOT / "packages/agent/quote_repair.py").read_bytes(),
        ).hexdigest(),
        "dialogue_prompt_version": dialogue_prompt.PROMPT_VERSION,
        "dialogue_message_sha256": hashlib.sha256(
            dialogue_prompt.SYSTEM_MESSAGE.encode("utf-8"),
        ).hexdigest(),
        "normalizer_sha256": hashlib.sha256(
            (ROOT / "packages/agent/screenplay_normalization.py").read_bytes(),
        ).hexdigest(),
        "source_order_plan_sha256": hashlib.sha256(
            (ROOT / "packages/prompts/source_order_plan.py").read_bytes(),
        ).hexdigest(),
        "source_order_validator_sha256": hashlib.sha256(
            (ROOT / "packages/agent/validation/source_order.py").read_bytes(),
        ).hexdigest(),
        "system_message_sha256": hashlib.sha256(
            screenplay_prompt.SYSTEM_MESSAGE.encode("utf-8"),
        ).hexdigest(),
        "sample": sample,
        "source_sha256": hashlib.sha256(source_path.read_bytes()).hexdigest(),
        "expected_sha256": hashlib.sha256(expected_path.read_bytes()).hexdigest(),
        "code_sha": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True,
        ).strip(),
        "local_changes": subprocess.check_output(
            ["git", "status", "--porcelain"], cwd=ROOT, text=True,
        ).splitlines(),
        "capture_scope": "Original synthetic acceptance source only; local structured outputs, "
                         "not credentials, prompts, HTTP payloads or production logging",
        "injected_provider_failure": args.inject_provider_failure,
        "synthetic_review_automation": review_only,
        "harness_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "review_helper_sha256": hashlib.sha256(
            (ROOT / "scripts/acceptance_review.py").read_bytes(),
        ).hexdigest(),
        "structure_review_helper_sha256": hashlib.sha256(
            (ROOT / "scripts/acceptance_structure_review.py").read_bytes(),
        ).hexdigest(),
    })

    def observed_factory():
        if review_only:
            forbidden_review_calls.append(True)
            raise AssertionError("Review exercise must never instantiate a Provider")
        if args.inject_provider_failure:
            class FaultProvider:
                async def generate_json(self, **kwargs):
                    injected_calls.append(kwargs["stage"])
                    raise RuntimeError("ACCEPTANCE_INJECTED_PROVIDER_FAILURE")
            return FaultProvider()
        provider = factory()
        provider.logger = logger
        generate = provider.generate_json

        async def capture(**kwargs):
            raw = await generate(**kwargs)
            raw_outputs.append({
                "stage": kwargs["stage"],
                "output": raw.model_dump(mode="json"),
            })
            save(workdir / f"{args.step}-raw-outputs.json", raw_outputs)
            return raw  # Preserve actual output and all production validation.

        provider.generate_json = capture
        providers.append(provider)
        return provider

    single_scene_runner._default_provider_factory = observed_factory
    started = time.monotonic()
    print(f"workdir={workdir}", flush=True)

    def record_calls():
        records = []
        for item in logger.records:
            record = asdict(item)
            # Embedded price table is not a verified bill or current quotation.
            record.pop("cost", None)
            records.append(record)
        save(workdir / f"{args.step}-calls.json", {
            "transport": (
                "FastAPI TestClient / zero-network synthetic review or injected local fault"
                if exercise_only else
                "FastAPI TestClient / in-process ASGI; real configured Provider network calls"
            ),
            "elapsed_seconds": round(time.monotonic() - started, 2),
            "provider_call_records": records,
            "injected_provider_calls": injected_calls,
            "forbidden_review_provider_attempts": len(forbidden_review_calls),
            "network_calls_expected": not exercise_only,
            "billing": "not verified; SDK transport retries may not be separate records",
        })

    def checked(response, status=200):
        if response.status_code != status:
            raise RuntimeError(f"HTTP status {response.status_code}, expected {status}")
        return response.json()

    try:
        with TestClient(api_main.app) as client:
            if args.step == "structure-review":
                from scripts.acceptance_structure_review import exercise_structure_review

                identity = json.loads((workdir / "identity.json").read_text("utf-8"))
                rid = identity["run_id"]
                before = checked(client.get(f"/api/runs/{rid}/structure-review"))
                if before["run_status"]["project_id"] != identity["project_id"]:
                    raise ValueError("Structure review project mismatch")
                save(workdir / "structure-review-before.json", before)
                report = exercise_structure_review(
                    client, rid, json.loads(expected_path.read_text("utf-8")),
                )
                assert not forbidden_review_calls and not logger.records
                save(workdir / "structure-review-status.json", report)
                save(workdir / "structure-review-after.json", checked(client.get(
                    f"/api/runs/{rid}/structure-review",
                )))
                print("structure review accepted; zero Provider calls; continuation still required", flush=True)
                return 0
            if args.step.startswith("review"):
                from scripts.acceptance_review import exercise_review

                identity = json.loads((workdir / "identity.json").read_text("utf-8"))
                rid = identity["run_id"]
                expected = json.loads(expected_path.read_text("utf-8"))
                snapshot = checked(client.get(f"/api/runs/{rid}/structure"))
                if snapshot["run_status"]["project_id"] != identity["project_id"]:
                    raise ValueError("Saved identity and run project do not match")
                if not check_analysis(snapshot["structure"], expected)["passed"]:
                    raise ValueError("Analysis oracle failed; no review mutation allowed")
                report = exercise_review(client, rid, expected, apply=args.apply_synthetic_review)
                assert not forbidden_review_calls and not logger.records
                save(workdir / f"{args.step}-status.json", report)
                save(workdir / f"{args.step}-structure.json", checked(client.get(
                    f"/api/runs/{rid}/structure",
                )))
                print(f"review={report['status']}; zero Provider calls; synthetic author only", flush=True)
                return 0
            if args.step == "diagnose":
                from packages.agent import AgentState, RunLifecycleStatus
                from packages.agent.screenplay_normalization import QuoteFidelityError
                from packages.agent.vs1b import VS1BExecutionError, run_vs1b_one_scene
                from packages.domain import SourceSpan, StoryStructure
                from packages.storage.db import get_session
                from packages.storage.runs import load_run

                identity = json.loads((workdir / "identity.json").read_text("utf-8"))
                rid, pid = identity["run_id"], identity["project_id"]
                before = checked(client.get(f"/api/runs/{rid}/results"))
                if before["run_status"]["status"] != "FAILED":
                    raise RuntimeError("diagnosis is restricted to a failed acceptance run")
                snapshot = checked(client.get(f"/api/runs/{rid}/structure"))
                spans = checked(client.get(
                    f"/api/projects/{pid}/sources/{snapshot['source_id']}/spans",
                ))["spans"]
                with get_session() as session:
                    state = load_run(session, rid)
                # In-memory replay only: never reset, resume or publish the failed run.
                state = AgentState.model_validate({**state.model_dump(mode="python"),
                    "lifecycle_status": RunLifecycleStatus.PENDING, "errors": [],
                })
                story = StoryStructure.model_validate(snapshot["structure"])
                provider = observed_factory()
                generate = provider.generate_json

                async def capture(**kwargs):
                    raw = await generate(**kwargs)
                    save(workdir / "diagnose-raw.json", raw.model_dump(mode="json"))
                    return raw  # No edits, no replacement output, no relaxed validation.

                provider.generate_json = capture

                async def diagnose():
                    try:
                        result = await run_vs1b_one_scene(
                            provider, story, [SourceSpan.model_validate(s) for s in spans],
                            scene_id=story.scenes[0].id, state=state, target_format="short_drama",
                        )
                        return {"status": result.task_status, "result": result.model_dump(mode="json"),
                                "published": False,
                                "scope": "one in-memory invocation; generation plus at most "
                                         "one quote correction"}
                    except VS1BExecutionError as exc:
                        report = {"status": "FAILED", "code": exc.code,
                                  "cause_type": exc.cause_type, "published": False}
                        # Only a local normalization rule, never a Provider exception payload.
                        if exc.code == "VS1B_NORMALIZATION_FAILED" and (
                            type(exc.__cause__) is ValueError
                            or isinstance(exc.__cause__, QuoteFidelityError)
                        ):
                            report["rule"] = str(exc.__cause__).split(":", 1)[0]
                        return report
                    finally:
                        await provider._client.close()

                report = client.portal.call(diagnose)
                save(workdir / "diagnose-status.json", report)
                assert checked(client.get(f"/api/runs/{rid}/results")) == before
                print(f"diagnosis={report['status']}; original failed run unchanged", flush=True)
                return 1 if report["status"] == "FAILED" else 0
            if args.step == "analyze":
                pid = checked(client.post("/api/projects", json={
                    "name": f"真实模型验收：{sample}", "target_format": "short_drama",
                }), 201)["id"]
                source = checked(client.post(f"/api/projects/{pid}/sources", data={
                    "text": source_path.read_text("utf-8"), "filename": source_path.name,
                }))
                save(workdir / "source.json", source)
                status = checked(client.post(f"/api/projects/{pid}/runs/analyze"), 201)
                rid = status["run_id"]
                save(workdir / "identity.json", {
                    "project_id": pid, "run_id": rid, "source_path": str(source_path),
                    "sample": sample,
                    "source_sha256": hashlib.sha256(source_path.read_bytes()).hexdigest(),
                    "expected_sha256": hashlib.sha256(expected_path.read_bytes()).hexdigest(),
                    "code_sha": subprocess.check_output(
                        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True,
                    ).strip(),
                    "harness": "local opt-in acceptance script",
                })
            elif args.step == "structure-continue":
                identity = json.loads((workdir / "identity.json").read_text("utf-8"))
                rid = identity["run_id"]
                review = json.loads((workdir / "structure-review-status.json").read_text("utf-8"))
                if review.get("status") != "PENDING" or not review.get("receipts"):
                    raise ValueError("A saved explicit structure review is required")
                current = checked(client.get(f"/api/runs/{rid}/structure-review"))
                saved = json.loads((workdir / "structure-review-after.json").read_text("utf-8"))
                if current != saved or current["pending_review_ids"] or current["unresolved"]:
                    raise ValueError("Review changed or remains incomplete")
                accepted = checked(client.post(f"/api/runs/{rid}/structure-review/continue", json={
                    "expected_artifact_id": current["artifact_id"],
                    "expected_fingerprint": current["fingerprint"],
                }), 202)
                status = accepted["run_status"]
            else:
                identity = json.loads((workdir / "identity.json").read_text("utf-8"))
                rid = identity["run_id"]
                current = checked(client.get(f"/api/runs/{rid}"))
                if current["phase"] != "ADAPT" or current["status"] != "PENDING":
                    raise RuntimeError("operator review must finish before explicit resume")
                snapshot = checked(client.get(f"/api/runs/{rid}/structure"))
                quality = check_analysis(
                    snapshot["structure"], json.loads(expected_path.read_text("utf-8")),
                    after_review=True,
                )
                save(workdir / "resume-input-check.json", quality)
                if not quality["passed"]:
                    print("ANALYSIS_QUALITY_FAILED; resume not requested; zero ADAPT calls", flush=True)
                    return 3
                accepted = checked(client.post(f"/api/runs/{rid}/resume"), 202)
                status = accepted["run_status"]

            deadline = time.monotonic() + 900
            last_report = 0.0
            while status["status"] == "RUNNING":
                if time.monotonic() > deadline:
                    raise TimeoutError("acceptance timeout; inspect persisted run before retrying")
                if time.monotonic() - last_report >= 15:
                    print(f"{status['phase']}/{status['status']} records={len(logger.records)}", flush=True)
                    record_calls()
                    last_report = time.monotonic()
                time.sleep(0.5)
                status = checked(client.get(f"/api/runs/{rid}"))
            save(workdir / f"{args.step}-status.json", status)
            snapshot = client.get(f"/api/runs/{rid}/structure")
            if snapshot.status_code == 200:
                save(workdir / f"{args.step}-structure.json", snapshot.json())
            results = checked(client.get(f"/api/runs/{rid}/results"))
            save(workdir / f"{args.step}-results.json", results)
            print(f"result={status['phase']}/{status['status']}", flush=True)
            if status["error"]:
                print(f"error_code={status['error']['code']}", flush=True)
            record_calls()
            if args.inject_provider_failure:
                from sqlalchemy import select

                from packages.storage.db import get_session
                from packages.storage.models import Artifact

                assert status["status"] == "FAILED" and status["error"]["code"] == "VS1B_PROVIDER_FAILED"
                assert injected_calls == ["ADAPT_SCENE"] and not logger.records
                assert results["screenplay"] is None and results["rolebooks"] == []
                assert results["validation"] is None
                rejected = checked(client.post(f"/api/runs/{rid}/resume"), 409)
                assert rejected["detail"]["code"] == "RESUME_NOT_AVAILABLE"
                assert checked(client.get(f"/api/runs/{rid}/results")) == results
                with get_session() as session:
                    assert not session.scalars(select(Artifact).where(
                        Artifact.project_id == identity["project_id"],
                        Artifact.type.in_(["screenplay", "rolebook", "validation"]),
                    )).all()
                for kind in ("screenplay", "rolebook", "validation"):
                    directory = workdir / "projects" / identity["project_id"] / "artifacts" / kind
                    assert not directory.exists() or not any(directory.iterdir())
                assert "ACCEPTANCE_INJECTED_PROVIDER_FAILURE" not in json.dumps(results)
                save(workdir / "fault-check.json", {
                    "scope": "INJECTED_LOCAL_PROVIDER_FAILURE_NOT_A_REAL_OUTAGE",
                    "failed_without_results": True, "repeat_resume_rejected": True,
                    "no_result_artifact_rows_or_files": True, "raw_error_marker_not_exposed": True,
                    "network_adapt_calls": 0, "logical_injected_calls": len(injected_calls),
                })
                return 0  # Success of fault exercise, not success of generation.
            if args.step in {"analyze", "structure-continue"} and snapshot.status_code == 200:
                if status["task"] == "EXTRACT_STRUCTURE" and status["status"] == "WAITING_REVIEW":
                    save(workdir / f"{args.step}-quality.json", {
                        "passed": False, "status": "STRUCTURE_REVIEW_PENDING",
                        "scope": "Attribution has not run; full analysis oracle not yet applicable",
                    })
                    print("STRUCTURE_REVIEW_PENDING; no attribution or generation acceptance", flush=True)
                    return 3
                quality = check_analysis(
                    snapshot.json()["structure"], json.loads(expected_path.read_text("utf-8")),
                )
                save(workdir / f"{args.step}-quality.json", quality)
                if args.step == "structure-continue":
                    assert all(record.stage == "ATTRIBUTE_DIALOGUE" for record in logger.records)
                print(f"sample_analysis_passed={quality['passed']}", flush=True)
                if not quality["passed"]:
                    return 3
            return 1 if status["status"] == "FAILED" else 0
    finally:
        single_scene_runner._default_provider_factory = factory
        record_calls()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:  # noqa: BLE001 — never print credential-bearing exception payloads
        print(f"ACCEPTANCE_FAILED: {type(exc).__name__}", flush=True)
        raise SystemExit(1) from None
