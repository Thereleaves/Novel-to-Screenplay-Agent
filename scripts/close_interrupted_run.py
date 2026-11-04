"""Inspect a specific SQLite run (default read-only) or explicitly fence it FAILED.

First stop ALL API/worker processes owning this database. Inspect with
PYTHONPATH=. python scripts/close_interrupted_run.py --database /absolute/app.db --run-id ID
Then use --execute --confirm-workers-stopped --expected-checkpoint-sha256 DIGEST.
No auto-retry, model call, artifact deletion or partial-candidate recovery.
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from packages.agent.state import AgentState
from packages.storage.models import AgentRun
from packages.storage.run_recovery import (
    checkpoint_digest,
    close_interrupted_run,
    recovery_eligible,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--confirm-workers-stopped", action="store_true")
    parser.add_argument("--expected-checkpoint-sha256")
    args = parser.parse_args()
    if args.execute and (not args.confirm_workers_stopped or not re.fullmatch(
        r"[a-f0-9]{64}", args.expected_checkpoint_sha256 or "",
    )):
        parser.error("execution requires worker-stop acknowledgement and exact checkpoint SHA256")
    if not args.execute and (args.confirm_workers_stopped or args.expected_checkpoint_sha256):
        parser.error("write acknowledgement and digest require --execute")
    database = args.database.resolve(strict=True)
    if not database.is_file():
        parser.error("existing SQLite database file required")
    uri = database.as_uri() + ("?mode=rw" if args.execute else "?mode=ro")
    engine = create_engine("sqlite://", creator=lambda: sqlite3.connect(uri, uri=True))
    try:
        with Session(engine) as session:
            row = session.get(AgentRun, args.run_id)
            if row is None:
                raise ValueError("RUN_NOT_FOUND")
            before = row.checkpoint
            state = AgentState.model_validate_json(before)
            result = {
                "mode": "EXECUTE" if args.execute else "READ_ONLY",
                "run_id": state.run_id, "project_id": state.project_id,
                "status": state.lifecycle_status.value, "phase": state.phase.value,
                "progress": state.progress, "eligible": recovery_eligible(state),
                "checkpoint_sha256": checkpoint_digest(before),
                "liveness": "NOT_CHECKED; operator must stop all owning processes before execution",
            }
            if args.execute:
                closed = close_interrupted_run(
                    session, run_id=args.run_id,
                    expected_checkpoint_sha256=args.expected_checkpoint_sha256,
                    workers_stopped=args.confirm_workers_stopped,
                )
                session.commit()
                result.update(status=closed.lifecycle_status.value, eligible=False,
                              after_checkpoint_sha256=checkpoint_digest(closed.model_dump_json()),
                              error_code=closed.errors[-1].code)
            print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    finally:
        engine.dispose()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:  # noqa: BLE001 -- never print DB/source-bearing exception payloads
        print(json.dumps({"status": "RECOVERY_REJECTED", "error_type": type(exc).__name__}))
        raise SystemExit(1) from None
