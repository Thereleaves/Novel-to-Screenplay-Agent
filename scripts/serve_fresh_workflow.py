"""Fixed fresh-story trial with an inherited currency ledger and explicit restart.

Defaults to read-only preflight. Opening the server never imports or analyzes.
Only the fixed source, run, limits and implementation may be resumed. A failed
command permanently closes this trial to writes; readback remains available.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import secrets
import shutil
import sqlite3
import uuid
from contextlib import asynccontextmanager

from fastapi import Request
from fastapi.responses import JSONResponse, Response

from apps.api.chapter_experiment import create_chapter_experiment_app
from packages.agent.chapter_analysis import ChapterAnalysisSession
from packages.agent.state import AgentState
from packages.infra.parsing import parse_text
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.check_fresh_workflow_fixture import ROOT, SOURCE, budget_preflight, check_fixture
from scripts.run_capacity_200k import (
    CapacityProvider,
    RecordedProvider,
    SettledBudget,
    implementation,
)
from scripts.run_last_ferry import write

OUTPUT = ROOT / "data/real_acceptance/fresh-workflow-20261125"
PROJECT = "fresh-archive"
RUN = "run:fresh-archive:20261117"
MAX_ATTEMPTS = 180
PREFIX = f"/experimental/chapters/{PROJECT}/{RUN}"
ACTIONS = {"analyze", "continue", "accept", "review_structure", "review_dialogue",
           "review_scene_metadata", "review_entity_identity", "review_scene_beat", "generate"}


def import_source_sha256():
    # The normal text API uses its own filename when deriving span identities.
    # Keep the original file preflight intact and record both source bindings.
    document = parse_text(SOURCE.read_text("utf-8"), filename="chapter-experiment.txt")
    session = ChapterAnalysisSession(document.spans, state=AgentState(project_id=PROJECT,
        run_id=RUN, source_artifact_id=f"experimental-source:{document.source_hash}"),
        max_chapter_chars=6000, split_long_chapters=True)
    return session.snapshot()["source_sha256"]


def manifest():
    fixture, before = check_fixture(), budget_preflight()
    hashes = implementation()
    paths = [ROOT / "scripts/serve_fresh_workflow.py", ROOT / "apps/api/chapter_experiment.py",
             ROOT / "scripts/check_fresh_workflow_fixture.py",
             ROOT / "apps/web/scripts/fresh-workflow-browser.mjs"]
    paths.extend((ROOT / "apps/web/src").rglob("*.ts"))
    paths.extend((ROOT / "apps/web/src").rglob("*.tsx"))
    for path in paths:
        hashes[str(path.relative_to(ROOT))] = hashlib.sha256(path.read_bytes()).hexdigest()
    return {"version": "fresh-workflow-v1", "fixture": fixture, "starting_budget": before,
            "project_id": PROJECT, "run_id": RUN, "max_total_attempts": MAX_ATTEMPTS,
            "import_source_sha256": import_source_sha256(),
            "max_new_attempts": 16, "max_output_tokens": 8192, "currency_limit_cny": 10,
            "pricing_checked": "2026-11-25", "pricing_source":
            "https://api-docs.deepseek.com/zh-cn/quick_start/pricing/",
            "implementation": hashes, "oracle_sent_to_provider": False,
            "scope": "One fresh authored story, from import to export; no literary-quality generalization",
            "stop": "First failed command, unsupported review, content discrepancy or budget exhaustion",
            "resume": "Same databases, append-only evidence and cumulative ledger; no automatic retry"}


def ledger_rows(path):
    with sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True) as db:
        config = db.execute("SELECT carry,config FROM budget WHERE id=1").fetchone()
        rows = db.execute("SELECT id,reserved,charged,input_bound,settled FROM calls ORDER BY id").fetchall()
    return config, rows


def relay_successor_manifest():
    plan = manifest()
    report_path = ROOT / "notes/reviews/A_FRESH_WORKFLOW_RELAY_FAILURE_2026-11-25.json"
    report = json.loads(report_path.read_text("utf-8"))
    directory = ROOT / report["evidence_directory"]
    for name, expected in report["frozen_sha256"].items():
        if hashlib.sha256((directory / name).read_bytes()).hexdigest() != expected:
            raise ValueError("FAILED_TRIAL_EVIDENCE_CHANGED")
    ledger = directory / "currency.sqlite"
    status = SettledBudget(ledger).status()
    if (status["accounted_cny"] != 4.927432 or status["new_attempts"] != 166
            or status["settled_attempts"] != 166):
        raise ValueError("LATEST_SETTLED_BALANCE_REQUIRED")
    from packages.prompts.dialogue_attribute_v0_1 import PROMPT_VERSION
    if PROMPT_VERSION != "v0.1.3":
        raise ValueError("RELAY_FIX_REQUIRED")
    plan.update(version="fresh-workflow-v2-relay-fix", max_new_attempts=14,
        starting_budget={**status, "ledger": str(ledger.relative_to(ROOT)),
            "ledger_sha256": hashlib.sha256(ledger.read_bytes()).hexdigest()},
        failed_predecessor=str(report_path.relative_to(ROOT)),
        failed_predecessor_sha256=hashlib.sha256(report_path.read_bytes()).hexdigest())
    return plan


def validate_existing(directory, plan):
    if json.loads((directory / "plan.json").read_text("utf-8")) != plan:
        raise ValueError("FROZEN_TRIAL_CHANGED")
    parent = ROOT / plan["starting_budget"]["ledger"]
    prior_config, prior_rows = ledger_rows(parent)
    config, rows = ledger_rows(directory / "currency.sqlite")
    if config != prior_config or rows[:len(prior_rows)] != prior_rows or not len(prior_rows) <= len(rows) <= MAX_ATTEMPTS:
        raise ValueError("CUMULATIVE_LEDGER_CHANGED")
    for _, reserved, charged, bound, settled in rows[len(prior_rows):]:
        if (any(type(n) is not int for n in (reserved, charged, bound, settled))
                or not 0 < charged <= reserved or bound < 4096 or settled not in (0, 1)
                or reserved != bound * 2 + 8192 * 8 or (not settled and charged != reserved)):
            raise ValueError("INVALID_RESERVATION")
    budget = SettledBudget(directory / "currency.sqlite", max_attempts=MAX_ATTEMPTS)
    if not plan["starting_budget"]["accounted_cny"] <= budget.status()["accounted_cny"] <= 10:
        raise ValueError("CUMULATIVE_BALANCE_CHANGED")
    with sqlite3.connect((directory / "chapters.sqlite").resolve().as_uri() + "?mode=ro", uri=True) as db:
        owners = db.execute("SELECT project,run,source FROM chapter_checkpoints").fetchall()
        if owners and owners != [(PROJECT, RUN, plan["import_source_sha256"])]:
            raise ValueError("FOREIGN_RUN")
        db.execute("SELECT status FROM chapter_commands LIMIT 0")
    return budget


def initialize(directory, plan):
    directory.mkdir(mode=0o700, exist_ok=False)
    write(directory / "plan.json", plan)
    shutil.copy2(ROOT / plan["starting_budget"]["ledger"], directory / "currency.sqlite")
    ChapterCheckpointStore(directory / "chapters.sqlite")  # Empty, never copy analysis.
    (directory / "chapters.sqlite").chmod(0o600)


def make_app(directory, plan, token, provider=None):
    budget = validate_existing(directory, plan)
    store = ChapterCheckpointStore(directory / "chapters.sqlite", read_only=True)
    try:
        session, _ = store.load(project_id=PROJECT, run_id=RUN,
                                expected_source_sha256=plan["import_source_sha256"])
        complete = session.generation_result() is not None
    except ValueError as exc:
        if str(exc) != "CHECKPOINT_NOT_FOUND":
            raise
        complete = False
    readonly = complete or (directory / "STOP.json").exists()
    if not readonly:
        store = ChapterCheckpointStore(directory / "chapters.sqlite")
    app = create_chapter_experiment_app(enabled=True, provider=provider,
                                       access_token=token, store=store)
    lock = asyncio.Lock()
    epoch = uuid.uuid4().hex

    def stop(reason):
        if not (directory / "STOP.json").exists():
            write(directory / "STOP.json", {"reason": reason, "budget": budget.status()})

    @app.middleware("http")
    async def record_mutation(request: Request, call_next):
        nonlocal readonly
        if request.method not in {"POST", "PUT", "PATCH", "DELETE"}:
            return await call_next(request)
        supplied = request.headers.get("X-Chapter-Token", "")
        if not secrets.compare_digest(supplied.encode(), token.encode()):
            return JSONResponse({"detail": "EXPERIMENT_AUTH_REQUIRED"}, status_code=401)
        async with lock:
            if readonly or (directory / "STOP.json").exists():
                return JSONResponse({"detail": "TRIAL_READ_ONLY"}, status_code=403)
            try:
                body = await request.json()
            except ValueError:
                return JSONResponse({"detail": "INVALID_JSON"}, status_code=400)
            if not isinstance(body, dict):
                return JSONResponse({"detail": "INVALID_JSON"}, status_code=400)
            importing = request.method == "PUT" and request.url.path == PREFIX + "/source-text"
            command = request.method == "POST" and request.url.path == PREFIX + "/commands"
            allowed = (importing and body.get("text") == SOURCE.read_text("utf-8")
                       and body.get("max_chapter_chars", 6000) == 6000
                       and body.get("split_long_chapters") is True)
            arguments = body.get("arguments", {})
            allowed |= (command and body.get("action") in ACTIONS and isinstance(arguments, dict)
                        and not arguments.get("retry")
                        and body.get("source_sha256") == plan["import_source_sha256"])
            if not allowed:
                return JSONResponse({"detail": "FIXED_TRIAL_SCOPE_REQUIRED"}, status_code=403)
            event = uuid.uuid4().hex
            write(directory / f"request-{event}.json", {"path": request.url.path, "body": body})
            try:
                response = await call_next(request)
                raw = b"".join([chunk async for chunk in response.body_iterator])
                result = json.loads(raw)
                write(directory / f"response-{event}.json", {
                    "http_status": response.status_code, "result": result, "budget": budget.status()})
                if (response.status_code >= 400 or result.get("status") == "FAILED"
                        or result.get("snapshot", {}).get("error")):
                    stop("FAILED_COMMAND")
                if result.get("snapshot", {}).get("generation_outcome") == "READY_CANDIDATE":
                    readonly = True
                return Response(raw, status_code=response.status_code,
                                headers=dict(response.headers), media_type=response.media_type)
            except BaseException:
                stop("INTERRUPTED_OR_UNRECORDED_COMMAND")
                raise

    @app.get("/health")
    def health():
        return {"project_id": PROJECT, "run_id": RUN, "source_sha256": plan["import_source_sha256"],
                "budget": budget.status(), "starting_attempts": plan["starting_budget"]["new_attempts"],
                "max_total_attempts": MAX_ATTEMPTS, "server_epoch": epoch,
                "read_only": readonly or (directory / "STOP.json").exists()}

    @asynccontextmanager
    async def lifespan(_app):
        write(directory / f"startup-{epoch}.json", health())
        try:
            yield
        finally:
            if provider is not None:
                await provider.close()
            saved = None
            with store._connect() as db:
                exists = db.execute("SELECT count(*) FROM chapter_checkpoints").fetchone()[0]
            if exists:
                session, revision = store.load(project_id=PROJECT, run_id=RUN,
                    expected_source_sha256=plan["import_source_sha256"])
                saved = {"revision": revision, "snapshot": session.snapshot(),
                         "generation_result": session.generation_result()}
            write(directory / f"shutdown-{epoch}.json", {"state": saved, **health()})

    app.router.lifespan_context = lifespan
    return app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--resume-existing", action="store_true")
    parser.add_argument("--after-relay-fix", action="store_true")
    args = parser.parse_args()
    plan = relay_successor_manifest() if args.after_relay_fix else manifest()
    output = OUTPUT.with_name(OUTPUT.name + "-relay-fix") if args.after_relay_fix else OUTPUT
    if args.resume_existing:
        validate_existing(output, plan)
    if not args.execute:
        print(json.dumps({"status": "PREFLIGHT_NO_WRITES_NO_CALLS", "budget": plan["starting_budget"],
                          "max_new_attempts": plan.get("max_new_attempts", 16), "resume": args.resume_existing}))
        return
    key, token = os.environ.get("DEEPSEEK_API_KEY"), os.environ.get("CHAPTER_EXPERIMENT_TOKEN", "")
    if not key or len(token) < 32 or not token.isascii():
        raise ValueError("KEY_AND_PRIVATE_TOKEN_REQUIRED")
    if not args.resume_existing:
        initialize(output, plan)
    # A server lifetime lock prevents concurrent processes from racing the stop
    # marker or duplicating evidence. The ledger also serializes each reservation.
    import fcntl
    with (output / "server.lock").open("a") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        budget = validate_existing(output, plan)
        provider = RecordedProvider(CapacityProvider(budget, key), output, "server-" + uuid.uuid4().hex)
        app = make_app(output, plan, token, provider)
        import uvicorn
        uvicorn.run(app, host="127.0.0.1", port=8001, access_log=False)


if __name__ == "__main__":
    main()
