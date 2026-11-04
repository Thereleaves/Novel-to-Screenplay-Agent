"""Opt-in loopback server for a registered synthetic real-model browser run.

No fake responses or test Provider. A fresh mode allows one registered upload
chain; otherwise only the selected run's review/resume writes are allowed.
Historical evidence and ordinary production databases are excluded.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
from dataclasses import asdict
from pathlib import Path

# Direct file execution puts scripts/, not the repository root, on sys.path.
# Keep this documented CLI usable without a caller-provided PYTHONPATH.
if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.run_real_upload_acceptance import ROOT, check_analysis, sample_paths, save


def validate_workdir(workdir: Path) -> tuple[Path, dict]:
    workdir = workdir.resolve()
    if workdir.parent != (ROOT / "data/real_acceptance").resolve():
        raise ValueError("Only isolated local acceptance directories are allowed")
    if not (workdir / "app.db").is_file():
        raise ValueError("Existing acceptance database required")
    identity = json.loads((workdir / "identity.json").read_text("utf-8"))
    if identity.get("sample") not in {"dark_archive", "dark_archive_browser", "sound_booth", "archive_courtyard", "tide_ledger", "shared_shopkeeper", "uncertain_hour"}:
        raise ValueError("Only the registered synthetic-author review sample is supported")
    _, _, oracle = sample_paths(None, identity)
    if identity["sample"] in {"shared_shopkeeper", "uncertain_hour"}:
        from scripts.evaluate_fixed_samples import evaluate_run

        if evaluate_run(workdir)["status"] != "PASS":
            raise ValueError("Structure-review readback requires complete bound accepted results")
        return workdir, identity
    snapshot = json.loads((workdir / "analyze-structure.json").read_text("utf-8"))
    if snapshot["run_status"]["project_id"] != identity["project_id"]:
        raise ValueError("Project identity mismatch")
    if snapshot["run_status"]["run_id"] != identity["run_id"]:
        raise ValueError("Run identity mismatch")
    if not check_analysis(snapshot["structure"], json.loads(oracle.read_text("utf-8")))["passed"]:
        raise ValueError("Original analysis must pass its fixed oracle")
    return workdir, identity


def write_allowed(method: str, path: str, run_id: str, *, read_only: bool) -> bool:
    if method in {"GET", "HEAD", "OPTIONS"}:
        return True
    prefix = f"/api/runs/{run_id}"
    return not read_only and method == "POST" and (
        path == prefix + "/resume"
        or (path.startswith(prefix + "/reviews/") and path.endswith("/accept"))
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--workdir", type=Path)
    parser.add_argument("--read-only", action="store_true", help="Reject every write and Provider call")
    parser.add_argument("--fresh-upload", action="store_true", help="Fresh empty DB; browser creates project and uploads")
    parser.add_argument("--readback-label", help="New evidence label for another read-only session; never overwrites prior logs")
    args = parser.parse_args()
    if args.readback_label and (
        not args.read_only or not re.fullmatch(r"[a-z0-9-]{1,40}", args.readback_label)
    ):
        parser.error("--readback-label requires --read-only and 1-40 lowercase letters/digits/hyphens")
    if args.fresh_upload and (args.workdir is not None or args.read_only):
        parser.error("--fresh-upload cannot reuse a workdir or be read-only")
    if not args.execute:
        print("DRY_RUN: no server, mutations or Provider calls")
        return 0
    if args.workdir is None and not args.fresh_upload:
        parser.error("--workdir is required")
    if args.fresh_upload:
        root = ROOT / "data/real_acceptance"
        root.mkdir(parents=True, exist_ok=True)
        workdir = Path(tempfile.mkdtemp(prefix="browser-upload-", dir=root))
        sample, source, oracle = sample_paths("dark_archive_browser")
        identity = {
            "sample": sample, "project_id": None, "run_id": None,
            "source_path": str(source),
            "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
            "expected_sha256": hashlib.sha256(oracle.read_bytes()).hexdigest(),
            "harness": "fresh real browser project/upload/analyze/review/resume",
        }
        save(workdir / "identity.json", identity)
    else:
        workdir, identity = validate_workdir(args.workdir)
        if identity["sample"] in {"archive_courtyard", "tide_ledger", "shared_shopkeeper", "uncertain_hour"} and not args.read_only:
            raise ValueError("This sample is registered for read-only browser acceptance only")
    prefix = "browser-readback-server" if args.read_only else "browser-server"
    if args.readback_label:
        prefix = f"browser-readback-{args.readback_label}-server"
    if (workdir / f"{prefix}-code.json").exists():
        raise ValueError("Server evidence already exists; do not overwrite or blindly retry")
    os.environ["DATABASE_URL"] = f"sqlite:///{workdir / 'app.db'}"
    os.environ["PROJECT_DATA_DIR"] = str(workdir / "projects")
    import uvicorn
    from fastapi.responses import JSONResponse
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    from apps.api import main as api_main
    from apps.api import single_scene_runner
    from packages.infra import LLMCallLogger
    from packages.storage.runs import load_run

    # Uvicorn's lifespan has not initialized the global DB yet. Preflight is read-only.
    if not args.fresh_upload:
        uri = (workdir / "app.db").as_uri() + "?mode=ro"
        engine = create_engine("sqlite://", creator=lambda: sqlite3.connect(uri, uri=True))
        with Session(engine) as session:
            state = load_run(session, identity["run_id"])
        engine.dispose()
        if not args.read_only and state.lifecycle_status.value != "WAITING_REVIEW":
            raise ValueError("Review server requires an unconsumed waiting-review run")
    if not args.read_only and not api_main.settings.deepseek_api_key:
        raise ValueError("Configured real Provider credentials required")
    logger = LLMCallLogger()
    factory = single_scene_runner._default_provider_factory
    provider_instances = []
    from scripts.acceptance_upload import UploadSession

    upload = UploadSession(workdir, identity) if args.fresh_upload else None
    write_lock = asyncio.Lock()

    def record():
        records = [asdict(item) for item in logger.records]
        for item in records:
            item.pop("cost", None)
        save(workdir / f"{prefix}-calls.json", {
            "transport": "Loopback Uvicorn; production Provider, no mocked business responses",
            "read_only": args.read_only, "provider_instances": len(provider_instances),
            "fresh_browser_upload": args.fresh_upload,
            "provider_call_records": records, "billing": "Not verified",
        })

    def observed_factory():
        if args.read_only or len(provider_instances) >= (2 if args.fresh_upload else 1):
            raise RuntimeError("Acceptance server Provider allowance exhausted")
        provider = factory()
        provider_instances.append(provider)
        provider.logger = logger
        generate = provider.generate_json

        async def observed(**kwargs):
            try:
                return await generate(**kwargs)
            finally:
                record()

        provider.generate_json = observed
        record()
        return provider

    @api_main.app.middleware("http")
    async def isolated_writes(request, call_next):
        if upload is not None:
            if request.method in {"GET", "HEAD", "OPTIONS"}:
                return await call_next(request)
            async with write_lock:
                upload.refresh()
                if not upload.allowed(request.method, request.url.path):
                    return JSONResponse({"detail": "Acceptance upload boundary rejected write"}, status_code=403)
                response = await call_next(request)
                upload.refresh()
                return response
        if not write_allowed(request.method, request.url.path, identity["run_id"], read_only=args.read_only):
            return JSONResponse({"detail": "Acceptance server rejects this write"}, status_code=403)
        return await call_next(request)

    save(workdir / f"{prefix}-code.json", {
        "base_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "local_changes": subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True).splitlines(),
        "server_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "run_id": identity["run_id"], "read_only": args.read_only,
        "fresh_browser_upload": args.fresh_upload,
        "upload_boundary_sha256": hashlib.sha256(
            (ROOT / "scripts/acceptance_upload.py").read_bytes(),
        ).hexdigest(),
        "scope": "Synthetic-author acceptance only; not human review or generic production server",
    })
    single_scene_runner._default_provider_factory = observed_factory
    record()
    print(f"workdir={workdir}", flush=True)
    try:
        uvicorn.run(api_main.app, host="127.0.0.1", port=18000, access_log=False, log_level="warning")
    finally:
        single_scene_runner._default_provider_factory = factory
        record()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:  # noqa: BLE001 — no credential-bearing exception payloads
        print(f"ACCEPTANCE_SERVER_FAILED: {type(exc).__name__}", flush=True)
        raise SystemExit(1) from None
