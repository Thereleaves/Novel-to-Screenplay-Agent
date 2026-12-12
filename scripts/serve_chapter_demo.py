"""Serve the built chapter workbench on loopback, with opt-in, metered inference."""
from __future__ import annotations

import argparse
import json
import os
import secrets
import time
from pathlib import Path

import uvicorn
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from apps.api.chapter_experiment import create_chapter_experiment_app
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.run_capacity_200k import CapacityProvider, SettledBudget

ROOT = Path(__file__).resolve().parents[1]


class DemoProvider(CapacityProvider):
    def scene_resume_identity(self):
        return {"adapter": "chapter-demo-v1", "model": "deepseek-flash",
                "max_output_tokens": 8192, "thinking": "disabled", "max_retries": 0}

    async def _request_completion(self, **kwargs):
        start = time.monotonic()
        result = None
        try:
            result = await super()._request_completion(**kwargs)
            return result
        finally:
            row = {"seconds": round(time.monotonic() - start, 3),
                   "input": getattr(result, "prompt_tokens", None),
                   "output": getattr(result, "completion_tokens", None),
                   "budget": self.budget.status()}
            with self.budget.path.with_suffix(".jsonl").open("a", encoding="utf-8") as f:
                print(json.dumps(row), file=f)
            print(row, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=ROOT / "data/chapter-demo")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--read-only", action="store_true", help="Open an existing checkpoint without writes or inference")
    mode.add_argument("--live", action="store_true", help="Enable paid calls using DEEPSEEK_API_KEY")
    parser.add_argument("--budget-micro-cny", type=int, help="Initial spend ceiling, up to 10 CNY")
    parser.add_argument("--port", type=int, default=8001)
    parser.add_argument("--api-only", action="store_true")
    args = parser.parse_args()
    directory = args.directory.resolve()
    directory.mkdir(exist_ok=True, parents=True, mode=0o700)
    dist = ROOT / "apps/web/dist"
    if not args.api_only and not (dist / "index.html").is_file():
        parser.error("Build apps/web with VITE_CHAPTER_EXPERIMENT=true first")
    provider = None
    if args.live:
        key = os.environ.get("DEEPSEEK_API_KEY")
        if not key or not args.budget_micro_cny or not 0 < args.budget_micro_cny <= 10_000_000:
            parser.error("Set DEEPSEEK_API_KEY and --budget-micro-cny (1..10000000)")
        budget = SettledBudget(directory / "usage.sqlite")
        carry = 10_000_000 - args.budget_micro_cny
        if not budget.path.exists():
            if (directory / "chapters.sqlite").exists() or budget.path.with_suffix(".jsonl").exists():
                parser.error("Missing ledger in existing run. Restore it or use a fresh directory.")
            budget.create(carry)
        if budget.status()["prior_reserved_cny"] != carry / 1e6:
            parser.error("Use the original spend ceiling for this directory")
        provider = DemoProvider(budget, key)
    token = os.environ.get("CHAPTER_TOKEN") or secrets.token_urlsafe(32)
    app = create_chapter_experiment_app(enabled=True, access_token=token, provider=provider,
                                        store=ChapterCheckpointStore(directory / "chapters.sqlite", read_only=args.read_only))
    if not args.api_only:
        @app.get("/chapter-experiment")
        def page():
            return FileResponse(dist / "index.html")

        app.mount("/", StaticFiles(directory=dist, html=True))
    print(f"http://127.0.0.1:{args.port}/chapter-experiment", flush=True)
    if not os.environ.get("CHAPTER_TOKEN"):
        print("Local access token:", token, flush=True)
    uvicorn.run(app, host="127.0.0.1", port=args.port, access_log=False)


if __name__ == "__main__":
    main()
