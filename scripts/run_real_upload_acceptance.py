"""Opt-in real Provider acceptance through FastAPI TestClient (not a browser test).

No fixtures are injected into generation. The production factory is wrapped only
to collect call metadata and optional synthetic-source diagnostic output. Analyze
and resume are separate operator steps so
source attribution can be inspected before authorizing screenplay generation.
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
}


def sample_paths(sample: str | None, identity: dict | None = None) -> tuple[str, Path, Path]:
    """Bind resumed evidence to its original sample; never silently use another oracle."""
    if identity is not None:
        stored = identity.get("sample")
        if stored is None:  # Compatibility with the original single-sample harness.
            stored = next((key for key, path in SAMPLES.items()
                           if str(path) == identity.get("source_path")), None)
        if stored not in SAMPLES or (sample is not None and sample != stored):
            raise ValueError("sample does not match saved acceptance identity")
        sample = stored
    sample = sample or "rainy_archive"
    source = SAMPLES[sample]
    expected = source.with_suffix(".expected.json")
    if identity is not None:
        for key, path in (("source_sha256", source), ("expected_sha256", expected)):
            if key in identity and identity[key] != hashlib.sha256(path.read_bytes()).hexdigest():
                raise ValueError("sample or oracle changed since analysis")
    return sample, source, expected


def check_analysis(story: dict, expected: dict) -> dict:
    """Sample-specific local oracle. Never sent to Provider or used to edit output."""
    names = {c["id"]: c["canonical_name"] for c in story["characters"]}
    lines = story["dialogues"]
    spoken = [
        {"text": line["text"], "speaker": names.get(line["speaker_id"])}
        for line in lines if line["speaker_type"] == "CHARACTER"
    ]
    inner = [line for line in lines if line["speaker_type"] == "INNER_VOICE"]
    scenes = story["scenes"]
    checks = {
        "scene_count": len(scenes) == expected["scene_count"],
        "characters": sorted(names.values()) == sorted(expected["characters"])
            and len(names) == len(story["characters"]),
        "location_time": all(
            s["location"] == expected["location"] and s["time_of_day"] == expected["time_of_day"]
            for s in scenes
        ),
        "spoken_text_and_speakers": spoken == expected["spoken_lines"],
        "inner_voice_recall": [line["text"] for line in inner] == expected["inner_voice_lines"],
        "inner_voice_not_spoken": all(line["speaker_id"] is None for line in inner),
        "no_extra_lines": len(lines) == len(expected["spoken_lines"])
            + len(expected["inner_voice_lines"]),
    }
    return {"passed": all(checks.values()), "checks": checks,
            "scope": "Local original-sample oracle only; not generic production recall validation"}


def save(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true", help="Explicitly permit paid model calls")
    parser.add_argument("--step", choices=["analyze", "resume", "diagnose"], default="analyze")
    parser.add_argument("--workdir", type=Path, help="Existing evidence directory for resume/diagnose")
    parser.add_argument("--sample", choices=sorted(SAMPLES), help="Original sample; resume uses saved identity")
    args = parser.parse_args()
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

    if not api_main.settings.deepseek_api_key:
        print("CREDENTIALS_MISSING; no model request sent", flush=True)
        return 2
    logger = LLMCallLogger()
    factory = single_scene_runner._default_provider_factory
    providers = []
    raw_outputs = []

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
    })

    def observed_factory():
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
            "transport": "FastAPI TestClient / in-process ASGI; real configured Provider network calls",
            "elapsed_seconds": round(time.monotonic() - started, 2),
            "provider_call_records": records,
            "billing": "not verified; SDK transport retries may not be separate records",
        })

    def checked(response, status=200):
        if response.status_code != status:
            raise RuntimeError(f"HTTP status {response.status_code}, expected {status}")
        return response.json()

    try:
        with TestClient(api_main.app) as client:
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
            else:
                identity = json.loads((workdir / "identity.json").read_text("utf-8"))
                rid = identity["run_id"]
                current = checked(client.get(f"/api/runs/{rid}"))
                if current["phase"] != "ADAPT" or current["status"] != "PENDING":
                    raise RuntimeError("operator review must finish before explicit resume")
                snapshot = checked(client.get(f"/api/runs/{rid}/structure"))
                quality = check_analysis(
                    snapshot["structure"], json.loads(expected_path.read_text("utf-8")),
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
            if args.step == "analyze" and snapshot.status_code == 200:
                quality = check_analysis(
                    snapshot.json()["structure"], json.loads(expected_path.read_text("utf-8")),
                )
                save(workdir / "analyze-quality.json", quality)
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
