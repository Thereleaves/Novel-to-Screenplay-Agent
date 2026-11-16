"""Opt-in browser review of a frozen real-model checkpoint; no provider configured."""
import hashlib
import json
import os
import tempfile
from pathlib import Path

from apps.api.chapter_experiment import create_chapter_experiment_app
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.check_borrowed_identity import PROJECT, ROOT, RUN, inputs
from scripts.run_capacity_200k import SettledBudget


def frozen_evidence():
    files = {}
    for name in ("A_BORROWED_V015_RESULT_2026-11-15.json",
                 "A_BORROWED_V013_GENERATION_RESULT_2026-11-16.json"):
        report = json.loads((ROOT / "notes/reviews" / name).read_text("utf-8"))
        directory = ROOT / report["evidence_directory"]
        for relative, expected in report["frozen_sha256"].items():
            path = directory / relative
            if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
                raise ValueError("FROZEN_EVIDENCE_CHANGED")
            files[str(path.relative_to(ROOT))] = expected
    return files


def main():
    import uvicorn

    if os.environ.get("REAL_IDENTITY_BROWSER") != "1":
        raise ValueError("EXPLICIT_OPT_IN_REQUIRED")
    frozen = frozen_evidence()
    fresh, _ = inputs()
    source = fresh.snapshot()["source_sha256"]
    prior = ROOT / "data/real_acceptance/borrowed-identity-v015-20261115/chapters.sqlite"
    session, _ = ChapterCheckpointStore(prior, read_only=True).load(
        project_id=PROJECT, run_id=RUN, expected_source_sha256=source)
    snapshot = session.snapshot()
    target = next(c["id"] for c in snapshot["accepted_structure"]["characters"]
                  if c["canonical_name"] == "陈岳")
    quote = "周岑一直把陈岳称作老陈，许宁也知道老陈和陈岳是同一个人。"
    span = next(s["id"] for s in fresh.checkpoint()["payload"]["spans"]
                if quote in s["normalized_text"])
    ledger = ROOT / "data/real_acceptance/borrowed-v013-reviewed-20261116/currency.sqlite"
    budget = SettledBudget(ledger).status()
    if budget["accounted_cny"] != 4.379426 or budget["new_attempts"] != 148:
        raise ValueError("LATEST_LEDGER_REQUIRED")
    with tempfile.TemporaryDirectory(prefix="real-identity-browser-") as directory:
        store = ChapterCheckpointStore(Path(directory) / "chapters.sqlite")
        store.save(session, expected_revision=0, request_id="isolated-real-checkpoint-copy")
        app = create_chapter_experiment_app(enabled=True, store=store, provider=None,
            access_token="test-only-real-identity-browser-no-provider")

        @app.get("/health")
        def health():
            return {"scope": "FROZEN_REAL_MODEL_CHECKPOINT_TEMPORARY_COPY_NO_PROVIDER",
                "project_id": PROJECT, "run_id": RUN, "source_sha256": source,
                "target": target, "span": span, "quote": quote, "budget": budget,
                "frozen_unchanged": frozen_evidence() == frozen}

        uvicorn.run(app, host="127.0.0.1", port=8001, log_level="warning")
    if frozen_evidence() != frozen:
        raise ValueError("FROZEN_EVIDENCE_CHANGED")


if __name__ == "__main__":
    main()
