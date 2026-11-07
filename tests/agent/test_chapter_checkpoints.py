import sqlite3
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from threading import Barrier

import pytest

from packages.agent.chapter_analysis import ChapterAnalysisSession, fingerprint
from packages.agent.vs1a import VS1AExecutionError
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from tests.agent.test_chapter_analysis import ChapterProvider, session


async def accept(run, target=None):
    candidate = await run.analyze_next(ChapterProvider())
    return run.accept_current({"char:book:0001": target},
                              expected_fingerprint=candidate["fingerprint"])


@pytest.mark.asyncio
async def test_restart_preserves_mapping_and_continues_next_chapter(tmp_path):
    run = session()
    before = await accept(run)
    store = ChapterCheckpointStore(tmp_path / "checkpoints.sqlite")
    assert store.save(run, expected_revision=0, request_id="first") == 1
    restarted = ChapterCheckpointStore(tmp_path / "checkpoints.sqlite")
    restored, version = restarted.load(project_id="book", run_id="run:book",
                                       expected_source_sha256=before["source_sha256"])
    assert version == 1 and restored.snapshot() == before
    after = await accept(restored, "char:book:0001")
    assert after["accepted_chapters"] == 2
    assert len(after["accepted_structure"]["characters"]) == 1
    assert restarted.save(restored, expected_revision=1, request_id="second") == 2
    # Delayed replay of an old request must not roll back the current row.
    assert store.save(run, expected_revision=0, request_id="first") == 1
    loaded, version = store.load(project_id="book", run_id="run:book",
                                 expected_source_sha256=before["source_sha256"])
    assert version == 2 and loaded.snapshot() == after


@pytest.mark.asyncio
async def test_save_conflicts_and_source_binding(tmp_path):
    run = session()
    store = ChapterCheckpointStore(tmp_path / "checkpoints.sqlite")
    store.save(run, expected_revision=0, request_id="first")
    with pytest.raises(ValueError, match="REVISION_CONFLICT"):
        store.save(run, expected_revision=0, request_id="stale")
    await accept(run)
    with pytest.raises(ValueError, match="IDEMPOTENCY_CONFLICT"):
        store.save(run, expected_revision=0, request_id="first")
    with pytest.raises(ValueError, match="SOURCE_MISMATCH"):
        store.load(project_id="book", run_id="run:book", expected_source_sha256="different")
    with pytest.raises(ValueError, match="NOT_FOUND"):
        store.load(project_id="other", run_id="run:book", expected_source_sha256="different")


@pytest.mark.asyncio
async def test_failure_survives_restart_and_requires_explicit_retry():
    run = session()
    await accept(run)
    with pytest.raises(VS1AExecutionError):
        await run.analyze_next(ChapterProvider(fail=True))
    restored = ChapterAnalysisSession.from_checkpoint(run.checkpoint())
    assert restored.snapshot() == run.snapshot()
    with pytest.raises(ValueError, match="EXPLICIT_RETRY"):
        await restored.analyze_next(ChapterProvider())
    await restored.analyze_next(ChapterProvider(), retry=True)


@pytest.mark.asyncio
async def test_pending_review_can_checkpoint_but_busy_and_generation_cannot():
    run = session()
    run._busy = True
    with pytest.raises(ValueError, match="BOUNDARY_REQUIRED"):
        run.checkpoint()
    run._busy = False
    await run.analyze_next(ChapterProvider(low=True))
    assert ChapterAnalysisSession.from_checkpoint(run.checkpoint()).snapshot() == run.snapshot()
    fresh = session()
    fresh._generation_attempted = True
    with pytest.raises(ValueError, match="BOUNDARY_REQUIRED"):
        fresh.checkpoint()


@pytest.mark.asyncio
@pytest.mark.parametrize("mutation", ["checksum", "mapping", "structure", "version", "pending", "source_owner"])
async def test_corrupted_checkpoint_rejected(mutation):
    run = session()
    await accept(run)
    checkpoint = deepcopy(run.checkpoint())
    payload = checkpoint["payload"]
    if mutation == "checksum":
        checkpoint["sha256"] = "broken"
    else:
        if mutation == "mapping":
            payload["snapshot"]["receipts"][0]["id_maps"] = {}
        elif mutation == "structure":
            payload["snapshot"]["accepted_structure"]["dialogues"] = []
        elif mutation == "version":
            payload["version"] = 3
        elif mutation == "source_owner":
            payload["accepted_candidates"][0]["state"]["source_artifact_id"] = "source:other"
        else:
            payload["accepted_candidates"][0]["pending_review_ids"] = ["unreviewed"]
        checkpoint["sha256"] = fingerprint(payload)
    with pytest.raises(ValueError):
        ChapterAnalysisSession.from_checkpoint(checkpoint)


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["structure", "dialogue"])
async def test_review_restart_keeps_gate_and_replays_decision(tmp_path, kind):
    run = session()
    provider = ChapterProvider(low=kind == "structure", low_dialogue=kind == "dialogue")
    paused = await run.analyze_next(provider)
    store = ChapterCheckpointStore(tmp_path / "review.sqlite")
    store.save(run, expected_revision=0, request_id="pause")
    run, revision = store.load(project_id="book", run_id="run:book",
                               expected_source_sha256=paused["source_sha256"])
    assert run.snapshot() == paused
    with pytest.raises(ValueError, match="LOCAL_REVIEW_REQUIRED"):
        run.accept_current({"char:book:0001": None}, expected_fingerprint=paused["fingerprint"])
    review_id = paused["candidate"]["pending_review_ids"][0]
    if kind == "structure":
        reviewed = run.review_structure(expected_fingerprint=paused["fingerprint"], review_id=review_id)
    else:
        reviewed = run.review_dialogue(expected_fingerprint=paused["fingerprint"], review_id=review_id,
            decision_id="decision:resume", expected_speaker_id="char:book:0001")
    assert store.save(run, expected_revision=revision, request_id="review") == 2
    run, _ = store.load(project_id="book", run_id="run:book",
                        expected_source_sha256=paused["source_sha256"])
    assert run.snapshot() == reviewed
    with pytest.raises(ValueError, match="STALE_CHAPTER_DECISION"):
        run.accept_current({"char:book:0001": None}, expected_fingerprint=paused["fingerprint"])
    if kind == "structure":
        # Confirmation alone is not attribution, even after a restart.
        with pytest.raises(ValueError, match="LOCAL_REVIEW_REQUIRED"):
            run.accept_current({"char:book:0001": None}, expected_fingerprint=reviewed["fingerprint"])
        reviewed = await run.continue_current(provider, expected_fingerprint=reviewed["fingerprint"])
    run = ChapterAnalysisSession.from_checkpoint(run.checkpoint())
    result = run.accept_current({"char:book:0001": None}, expected_fingerprint=reviewed["fingerprint"])
    assert result["accepted_chapters"] == 1
    assert [call["stage"] for call in provider.calls] == ["EXTRACT_STRUCTURE", "ATTRIBUTE_DIALOGUE"]
    assert ChapterAnalysisSession.from_checkpoint(run.checkpoint()).snapshot() == result


@pytest.mark.asyncio
async def test_attribution_failure_checkpoint_retains_review_and_explicit_retry():
    run = session()
    paused = await run.analyze_next(ChapterProvider(low=True))
    reviewed = run.review_structure(expected_fingerprint=paused["fingerprint"],
                                    review_id=paused["candidate"]["pending_review_ids"][0])
    with pytest.raises(VS1AExecutionError):
        await run.continue_current(ChapterProvider(fail=True), expected_fingerprint=reviewed["fingerprint"])
    failed = run.snapshot()
    restored = ChapterAnalysisSession.from_checkpoint(run.checkpoint())
    assert restored.snapshot() == failed
    provider = ChapterProvider()
    with pytest.raises(ValueError, match="EXPLICIT_RETRY_REQUIRED"):
        await restored.continue_current(provider, expected_fingerprint=failed["fingerprint"])
    await restored.continue_current(provider, expected_fingerprint=failed["fingerprint"], retry=True)
    assert [call["stage"] for call in provider.calls] == ["ATTRIBUTE_DIALOGUE"]


@pytest.mark.asyncio
@pytest.mark.parametrize("mutation", ["owner", "source", "pending", "receipt", "offset"])
async def test_review_checkpoint_cross_field_corruption_rejected(mutation):
    run = session()
    paused = await run.analyze_next(ChapterProvider(low=True))
    run.review_structure(expected_fingerprint=paused["fingerprint"],
                         review_id=paused["candidate"]["pending_review_ids"][0])
    checkpoint = run.checkpoint()
    payload = checkpoint["payload"]
    base = payload["candidate_base"]
    if mutation == "owner":
        base["state"]["run_id"] = "run:other"
    elif mutation == "source":
        base["structure_review_snapshot"]["source_spans"][0]["normalized_text"] = "changed"
    elif mutation == "pending":
        base["pending_review_ids"] = []
    elif mutation == "receipt":
        payload["snapshot"]["review_receipts"][0]["review_id"] = "not-real"
    else:
        payload["candidate_review_offset"] = 1
    checkpoint["sha256"] = fingerprint(payload)
    with pytest.raises(ValueError):
        ChapterAnalysisSession.from_checkpoint(checkpoint)


@pytest.mark.asyncio
async def test_v1_boundary_checkpoint_still_loads():
    run = session()
    await accept(run)
    checkpoint = run.checkpoint()
    payload = checkpoint["payload"]
    payload["version"] = 1
    del payload["candidate_base"], payload["candidate_review_offset"]
    checkpoint["sha256"] = fingerprint(payload)
    assert ChapterAnalysisSession.from_checkpoint(checkpoint).snapshot() == run.snapshot()


def test_two_writers_with_same_revision_cannot_both_win(tmp_path):
    store = ChapterCheckpointStore(tmp_path / "concurrent.sqlite")
    barrier = Barrier(2)

    def write(request_id):
        barrier.wait(timeout=5)
        try:
            return store.save(session(), expected_revision=0, request_id=request_id)
        except ValueError as exc:
            return str(exc)

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(write, ["one", "two"]))
    assert results.count(1) == 1
    assert results.count("CHECKPOINT_REVISION_CONFLICT") == 1


def test_database_payload_corruption_is_not_silently_reset(tmp_path):
    path = tmp_path / "corrupt.sqlite"
    store = ChapterCheckpointStore(path)
    run = session()
    store.save(run, expected_revision=0, request_id="one")
    with sqlite3.connect(path) as db:
        db.execute("UPDATE chapter_checkpoints SET payload=?", ('{"payload":{},"sha256":"bad"}',))
    with pytest.raises(ValueError, match="CHECKSUM_MISMATCH"):
        store.load(project_id="book", run_id="run:book",
                   expected_source_sha256=run.snapshot()["source_sha256"])
