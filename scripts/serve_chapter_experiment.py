"""Explicit real-provider chapter server; dry-run by default, loopback only."""
from __future__ import annotations

import argparse
import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--workdir", type=Path)
    parser.add_argument("--max-requests", type=int, default=4)
    parser.add_argument("--max-input-chars", type=int, default=40000)
    parser.add_argument("--max-output-tokens", type=int, default=4096)
    parser.add_argument("--port", type=int, default=8001)
    args = parser.parse_args()
    if min(args.max_requests, args.max_input_chars, args.max_output_tokens) <= 0:
        parser.error("Budgets must be positive")
    if not 1 <= args.port <= 65535:
        parser.error("Invalid port")
    if not args.execute:
        print("DRY_RUN: no files, server or Provider calls; real key configured:",
              bool(os.environ.get("DEEPSEEK_API_KEY")))
        return 0
    key = os.environ.get("DEEPSEEK_API_KEY", "")
    token = os.environ.get("CHAPTER_EXPERIMENT_TOKEN", "")
    if not key or len(token) < 32 or not token.isascii() or args.workdir is None:
        parser.error("Require DEEPSEEK_API_KEY, ASCII CHAPTER_EXPERIMENT_TOKEN (32+ chars), --workdir")
    # A dedicated directory avoids overwriting production or historical evidence.
    args.workdir.mkdir(mode=0o700, parents=True, exist_ok=False)
    from apps.api.chapter_experiment import create_chapter_experiment_app
    from packages.infra.bounded_llm import BoundedDeepSeekProvider, RequestBudget
    from packages.storage.chapter_checkpoints import ChapterCheckpointStore

    budget = RequestBudget(args.workdir / "budget.sqlite", max_requests=args.max_requests,
                           max_input_chars=args.max_input_chars,
                           max_output_tokens=args.max_output_tokens)
    provider = BoundedDeepSeekProvider(budget=budget, api_key=key,
        base_url=os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
        fast_model=os.environ.get("LLM_FAST_MODEL", "deepseek-chat"),
        quality_model=os.environ.get("LLM_QUALITY_MODEL", "deepseek-chat"), timeout_seconds=90)
    app = create_chapter_experiment_app(enabled=True, provider=provider, access_token=token,
        store=ChapterCheckpointStore(args.workdir / "chapters.sqlite"))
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
