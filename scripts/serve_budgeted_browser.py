"""Opt-in, one-shot live browser continuation of frozen real analysis.

No automatic calls, network retries, publication, resume or budget reset. The
original checkpoint and currency ledger remain frozen. Not a fresh upload run.
"""
import argparse
import hashlib
import json
import os
import shutil
from contextlib import asynccontextmanager
from pathlib import Path

from apps.api.chapter_experiment import create_chapter_experiment_app
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.check_borrowed_identity import PROJECT, ROOT, RUN, inputs
from scripts.run_capacity_200k import (
    CapacityProvider,
    RecordedProvider,
    SettledBudget,
    implementation,
)
from scripts.run_last_ferry import write
from scripts.serve_replay_readback import frozen_files

OUTPUT = ROOT / "data/real_acceptance/borrowed-live-browser-20261116"
REPORTS = (
    "A_BORROWED_REVIEWED_CONTINUATION_2026-11-16.json",
    "A_BORROWED_GENERATION_PREFLIGHT_2026-11-16.json",
    "A_BORROWED_V013_GENERATION_RESULT_2026-11-16.json",
)
MAX_ATTEMPTS = 156  # Carry 148 previous reservations; at most eight new calls.


def preflight():
    reports = [json.loads((ROOT / "notes/reviews" / name).read_text("utf-8")) for name in REPORTS]
    prior, _ = frozen_files(ROOT, reports[0])
    _, reviewed = frozen_files(ROOT, reports[1])
    generation, _ = frozen_files(ROOT, reports[2])
    ledger = generation / "currency.sqlite"
    budget = SettledBudget(ledger).status()
    if (budget["accounted_cny"] != 4.379426 or budget["new_attempts"] != 148
            or budget["settled_attempts"] != 148):
        raise ValueError("LATEST_SETTLED_LEDGER_REQUIRED")
    fresh, _ = inputs()
    source = fresh.snapshot()["source_sha256"]
    session, _ = ChapterCheckpointStore(prior / "chapters.sqlite", read_only=True).load(
        project_id=PROJECT, run_id=RUN, expected_source_sha256=source)
    snapshot = session.snapshot()
    if (snapshot["status"] != "COMPLETE_ANALYSIS" or snapshot["error"]
            or snapshot.get("generation_outcome") or snapshot.get("scene_beat_reviews")
            or len(snapshot["accepted_structure"]["scenes"]) != 5):
        raise ValueError("UNGENERATED_ANALYSIS_REQUIRED")
    old = reviewed["review-receipt.json"]
    decision = {k: old[k] for k in ("scene_id", "beat_index", "before", "span_id", "reason")}
    decision["quote"] = old["replacement"]
    return session, ledger, budget, decision, reviewed["inputs.json"]["structure"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    serve_trial(prepare=preflight, output=OUTPUT, max_attempts=MAX_ATTEMPTS,
                execute=args.execute, pricing_checked="2026-11-16")


def serve_trial(*, prepare, output, max_attempts, execute, pricing_checked, parent_report=None):
    """Serve one fixed trial; the owning preflight supplies the immutable inputs."""
    session, ledger, before, decision, expected = prepare()
    allowance = max_attempts - before["new_attempts"]
    if allowance <= 0:
        raise ValueError("POSITIVE_REQUEST_ALLOWANCE_REQUIRED")
    if not execute:
        print(json.dumps({"status": "PREFLIGHT_NO_WRITES_NO_CALLS", "budget": before,
                          "max_new_requests": allowance, "scope": "review-to-live-generation-to-export"}))
        return
    key, token = os.environ.get("DEEPSEEK_API_KEY"), os.environ.get("CHAPTER_EXPERIMENT_TOKEN", "")
    if not key or len(token) < 32 or not token.isascii():
        raise ValueError("KEY_AND_PRIVATE_TOKEN_REQUIRED")
    output.mkdir(mode=0o700, exist_ok=False)
    shutil.copy2(ledger, output / "currency.sqlite")
    store = ChapterCheckpointStore(output / "chapters.sqlite")
    store.save(session, expected_revision=0, request_id="frozen-analysis-copy")
    from packages.agent.screenplay_content import CONTENT_CONTRACT
    from packages.prompts.screenplay_generate_v0_1 import PROMPT_VERSION

    hashes = implementation()
    files = [Path(__file__), ROOT / "scripts/serve_v014_browser.py", ROOT / "scripts/serve_v015_browser.py",
             ROOT / "scripts/check_live_browser_content.py",
             ROOT / "apps/web/playwright.live-budgeted.config.ts",
             ROOT / "apps/web/tests/e2e-live-budgeted/review.spec.ts"]
    files.extend((ROOT / "apps/web/src").rglob("*.ts"))
    files.extend((ROOT / "apps/web/src").rglob("*.tsx"))
    for path in files:
        if path.is_file():
            # Tests may replace ROOT with a synthetic fixture directory.
            label = str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else path.name
            hashes[label] = hashlib.sha256(path.read_bytes()).hexdigest()
    write(output / "plan.json", {
        "scope": "Previously seen real analysis; browser beat review then fresh generation and export. Not fresh upload/analysis or semantic certification.",
        "starting_budget": before, "max_new_requests": allowance, "max_total_attempts": max_attempts,
        "prompt_version": PROMPT_VERSION, "content_contract": CONTENT_CONTRACT,
        "parent_report": str(parent_report.relative_to(ROOT)) if parent_report else None,
        "parent_report_sha256": hashlib.sha256(parent_report.read_bytes()).hexdigest() if parent_report else None,
        "ledger_parent": str(ledger.relative_to(ROOT)),
        "ledger_parent_sha256": hashlib.sha256(ledger.read_bytes()).hexdigest(),
        "implementation": hashes, "decision": decision,
        "pricing_checked": pricing_checked, "pricing_source": "https://api-docs.deepseek.com/zh-cn/quick_start/pricing/",
        "design": "experimental-design: fixed engineering regression, one previously seen story; no statistical quality claim",
        "stop": "First failed command, unexpected review, export mismatch or budget limit; no automatic browser retries",
        "published": False, "human_signoff": False,
    })
    budget = SettledBudget(output / "currency.sqlite", max_attempts=max_attempts)
    provider = RecordedProvider(CapacityProvider(budget, key), output, "browser")
    app = create_chapter_experiment_app(enabled=True, provider=provider, access_token=token, store=store)

    @app.get("/health")
    def health():
        return {"project_id": PROJECT, "run_id": RUN, "source_sha256": session.snapshot()["source_sha256"],
                "decision": decision, "expected_structure": expected, "budget": budget.status(),
                "starting_attempts": before["new_attempts"], "max_total_attempts": max_attempts,
                "prompt_version": PROMPT_VERSION, "content_contract": CONTENT_CONTRACT}

    @asynccontextmanager
    async def lifespan(_app):
        try:
            yield
        finally:
            await provider.close()
            restored, revision = store.load(project_id=PROJECT, run_id=RUN,
                expected_source_sha256=session.snapshot()["source_sha256"])
            write(output / "final-snapshot.json", restored.snapshot())
            write(output / "receipt.json", {"revision": revision, "budget": budget.status(),
                "new_accounted_cny": round(budget.status()["accounted_cny"] - before["accounted_cny"], 6),
                "published": False, "human_signoff": False,
                "browser_acceptance": "See separate Playwright result; server shutdown is not acceptance"})
            prepare()  # Frozen predecessors must remain untouched.

    app.router.lifespan_context = lifespan
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8001, access_log=False)


if __name__ == "__main__":
    main()
