import json
import os

import pytest

from packages.agent.chapter_runtime import ChapterRuntime
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.check_borrowed_identity import PROJECT, ROOT, RUN, inputs
from scripts.serve_replay_readback import frozen_files


@pytest.mark.asyncio
async def test_real_analysis_checkpoint_review_matches_previous_explicit_preflight(tmp_path):
    if os.environ.get("REAL_IDENTITY_BROWSER") != "1":
        pytest.skip("requires explicit private real evidence opt-in")
    reports = [json.loads((ROOT / "notes/reviews" / name).read_text("utf-8")) for name in (
        "A_BORROWED_REVIEWED_CONTINUATION_2026-11-16.json", "A_BORROWED_GENERATION_PREFLIGHT_2026-11-16.json")]
    prior, _ = frozen_files(ROOT, reports[0])
    _, preflight = frozen_files(ROOT, reports[1])
    fresh, _ = inputs()
    source = fresh.snapshot()["source_sha256"]
    session, _ = ChapterCheckpointStore(prior / "chapters.sqlite", read_only=True).load(
        project_id=PROJECT, run_id=RUN, expected_source_sha256=source)
    store = ChapterCheckpointStore(tmp_path / "review.sqlite")
    store.save(session, expected_revision=0, request_id="copy")
    old = preflight["review-receipt.json"]
    decision = {k: old[k] for k in ("scene_id", "beat_index", "before", "span_id", "reason")}
    decision["quote"] = old["replacement"]
    result = await ChapterRuntime(store).execute(project_id=PROJECT, run_id=RUN, source_sha256=source,
        expected_revision=1, request_id="review", action="review_scene_beat", arguments={"decision": decision})
    assert result["status"] == "SUCCEEDED"
    assert result["snapshot"]["accepted_structure"] == preflight["inputs.json"]["structure"]
    restored, _ = store.load(project_id=PROJECT, run_id=RUN, expected_source_sha256=source)
    assert restored.snapshot() == result["snapshot"]
    assert restored.checkpoint()["payload"]["version"] == 7
    for report in reports:
        frozen_files(ROOT, report)
