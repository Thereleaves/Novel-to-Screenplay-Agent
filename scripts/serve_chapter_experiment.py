"""Explicit real-provider chapter server; dry-run by default, loopback only."""
from __future__ import annotations

import argparse
import os
import sqlite3
import sys
from contextlib import asynccontextmanager
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def validate_existing_workdir(workdir: Path, *, max_requests: int,
                              max_input_chars: int, max_output_tokens: int) -> None:
    """Read-only preflight; never replace a missing budget or reset reservations."""
    budget_path = workdir / "budget.sqlite"
    checkpoint_path = workdir / "chapters.sqlite"
    if not workdir.is_dir() or not budget_path.is_file() or not checkpoint_path.is_file():
        raise ValueError("EXISTING_EXPERIMENT_DATABASES_REQUIRED")
    with sqlite3.connect(budget_path.resolve().as_uri() + "?mode=ro", uri=True) as db:
        row = db.execute("SELECT requests,input_chars,output_tokens,used "
                         "FROM request_budget WHERE id=1").fetchone()
    if row is None or row[:3] != (max_requests, max_input_chars, max_output_tokens):
        raise ValueError("BUDGET_CONFIGURATION_MISMATCH")
    if type(row[3]) is not int or not 0 <= row[3] <= row[0]:
        raise ValueError("INVALID_EXISTING_BUDGET")
    with sqlite3.connect(checkpoint_path.resolve().as_uri() + "?mode=ro", uri=True) as db:
        db.execute("SELECT project,run,revision,source,payload FROM chapter_checkpoints LIMIT 0")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--workdir", type=Path)
    parser.add_argument("--resume-existing", action="store_true",
                        help="Reopen the original server directory with unchanged budget limits; never retry automatically")
    parser.add_argument("--max-requests", type=int, default=4)
    parser.add_argument("--max-input-chars", type=int, default=40000)
    parser.add_argument("--max-output-tokens", type=int, default=4096)
    parser.add_argument("--port", type=int, default=8001)
    args = parser.parse_args()
    if min(args.max_requests, args.max_input_chars, args.max_output_tokens) <= 0:
        parser.error("Budgets must be positive")
    if not 1 <= args.port <= 65535:
        parser.error("Invalid port")
    if args.resume_existing:
        if args.workdir is None:
            parser.error("--resume-existing requires --workdir")
        try:
            validate_existing_workdir(args.workdir, max_requests=args.max_requests,
                                      max_input_chars=args.max_input_chars,
                                      max_output_tokens=args.max_output_tokens)
        except (ValueError, sqlite3.Error, OSError):
            parser.error("Cannot resume: require both original databases, valid counters and unchanged budget limits")
    if not args.execute:
        print("DRY_RUN: no files, server or Provider calls; real key configured:",
              bool(os.environ.get("DEEPSEEK_API_KEY")))
        return 0
    key = os.environ.get("DEEPSEEK_API_KEY", "")
    token = os.environ.get("CHAPTER_EXPERIMENT_TOKEN", "")
    if not key or len(token) < 32 or not token.isascii() or args.workdir is None:
        parser.error("Require DEEPSEEK_API_KEY, ASCII CHAPTER_EXPERIMENT_TOKEN (32+ chars), --workdir")
    # New experiments must never overwrite evidence. Resume reuses both ledgers;
    # opening the server does not release RUNNING claims or schedule model calls.
    if not args.resume_existing:
        args.workdir.mkdir(mode=0o700, parents=True, exist_ok=False)
    from apps.api.chapter_experiment import create_chapter_experiment_app
    from packages.infra.bounded_llm import BoundedDeepSeekProvider, RequestBudget
    from packages.storage.chapter_checkpoints import ChapterCheckpointStore

    budget = RequestBudget(args.workdir / "budget.sqlite", max_requests=args.max_requests,
                           max_input_chars=args.max_input_chars,
                           max_output_tokens=args.max_output_tokens)
    store = ChapterCheckpointStore(args.workdir / "chapters.sqlite")
    provider = BoundedDeepSeekProvider(budget=budget, api_key=key,
        base_url=os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
        fast_model=os.environ.get("LLM_FAST_MODEL", "deepseek-chat"),
        quality_model=os.environ.get("LLM_QUALITY_MODEL", "deepseek-chat"), timeout_seconds=90)
    app = create_chapter_experiment_app(enabled=True, provider=provider, access_token=token,
        store=store)
    @asynccontextmanager
    async def lifespan(_app):
        try:
            yield
        finally:
            await provider.close()
    app.router.lifespan_context = lifespan
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=args.port, access_log=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
