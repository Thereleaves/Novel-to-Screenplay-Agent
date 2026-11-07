import asyncio
import sqlite3

import pytest

from packages.agent.chapter_runtime import ChapterRuntime
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from tests.agent.test_chapter_analysis import ChapterProvider, session


def setup(tmp_path):
    run = session()
    store = ChapterCheckpointStore(tmp_path / "runtime.sqlite")
    store.save(run, expected_revision=0, request_id="initial")
    common = {"project_id": "book", "run_id": "run:book",
              "source_sha256": run.snapshot()["source_sha256"]}
    return store, ChapterRuntime(store), common


@pytest.mark.asyncio
async def test_full_review_flow_autosaves_and_replay_does_not_call_provider(tmp_path):
    store, runtime, common = setup(tmp_path)
    provider = ChapterProvider(low=True)
    first = await runtime.execute(**common, expected_revision=1, request_id="analyze",
                                  action="analyze", provider=provider)
    assert first["status"] == "SUCCEEDED" and first["revision"] == 2
    review_id = first["snapshot"]["candidate"]["pending_review_ids"][0]
    second = await runtime.execute(**common, expected_revision=2, request_id="review",
        action="review_structure", arguments={"review_id": review_id})
    assert second["revision"] == 3
    # New controller instance needs no in-memory session from the old process.
    runtime = ChapterRuntime(ChapterCheckpointStore(store.path))
    third = await runtime.execute(**common, expected_revision=3, request_id="continue",
                                   action="continue", provider=provider)
    assert third["status"] == "SUCCEEDED"
    fourth = await runtime.execute(**common, expected_revision=4, request_id="accept",
        action="accept", arguments={"decisions": {"char:book:0001": None}})
    assert fourth["snapshot"]["accepted_chapters"] == 1
    repeated = await runtime.execute(**common, expected_revision=1, request_id="analyze",
                                     action="analyze", provider=provider)
    assert repeated == first  # Historical reply; does not overwrite latest state.
    assert [c["stage"] for c in provider.calls] == ["EXTRACT_STRUCTURE", "ATTRIBUTE_DIALOGUE"]
    loaded, revision = store.load(project_id="book", run_id="run:book",
                                  expected_source_sha256=common["source_sha256"])
    assert revision == 5 and loaded.snapshot() == fourth["snapshot"]


@pytest.mark.asyncio
async def test_failure_is_saved_and_replay_never_implicitly_retries(tmp_path):
    _, runtime, common = setup(tmp_path)
    provider = ChapterProvider(fail=True)
    failed = await runtime.execute(**common, expected_revision=1, request_id="bad",
                                   action="analyze", provider=provider)
    assert failed["status"] == "FAILED"
    assert failed["snapshot"]["error"] == "CHAPTER_ANALYSIS_FAILED"
    assert await runtime.execute(**common, expected_revision=1, request_id="bad",
                                  action="analyze", provider=provider) == failed
    assert len(provider.calls) == 1
    good = ChapterProvider()
    blocked = await runtime.execute(**common, expected_revision=2, request_id="no-retry",
                                     action="analyze", provider=good)
    assert blocked["status"] == "FAILED" and not good.calls
    retried = await runtime.execute(**common, expected_revision=3, request_id="retry",
        action="analyze", arguments={"retry": True}, provider=good)
    assert retried["status"] == "SUCCEEDED" and len(good.calls) == 2


@pytest.mark.asyncio
async def test_inflight_blocks_other_runtime_and_direct_save_cancellation_persists(tmp_path):
    store, runtime, common = setup(tmp_path)
    entered = asyncio.Event()

    class Waiting:
        async def generate_json(self, **kwargs):
            entered.set()
            await asyncio.Event().wait()

    task = asyncio.create_task(runtime.execute(**common, expected_revision=1,
        request_id="waiting", action="analyze", provider=Waiting()))
    await asyncio.wait_for(entered.wait(), timeout=5)
    other = ChapterRuntime(ChapterCheckpointStore(store.path))
    provider = ChapterProvider()
    for request in ("waiting", "other"):
        with pytest.raises(ValueError, match="EXECUTION_BUSY"):
            await other.execute(**common, expected_revision=1, request_id=request,
                                 action="analyze", provider=provider)
    assert not provider.calls
    with pytest.raises(ValueError, match="EXECUTION_BUSY"):
        store.save(session(), expected_revision=1, request_id="bypass")
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    replay = await other.execute(**common, expected_revision=1, request_id="waiting",
                                 action="analyze", provider=provider)
    assert replay["status"] == "CANCELLED"
    assert replay["snapshot"]["error"] == "ANALYSIS_CANCELLED"
    assert not provider.calls


@pytest.mark.asyncio
async def test_stale_revision_and_request_reuse_rejected_before_provider(tmp_path):
    _, runtime, common = setup(tmp_path)
    provider = ChapterProvider()
    await runtime.execute(**common, expected_revision=1, request_id="one",
                           action="analyze", provider=provider)
    count = len(provider.calls)
    with pytest.raises(ValueError, match="REVISION_CONFLICT"):
        await runtime.execute(**common, expected_revision=1, request_id="two",
                               action="analyze", provider=provider)
    with pytest.raises(ValueError, match="IDEMPOTENCY_CONFLICT"):
        await runtime.execute(**common, expected_revision=1, request_id="one",
                               action="analyze", arguments={"retry": True}, provider=provider)
    assert len(provider.calls) == count


@pytest.mark.asyncio
async def test_crashed_claim_remains_blocked_after_reopen(tmp_path):
    store, _, common = setup(tmp_path)
    store.claim(project_id="book", run_id="run:book", expected_source_sha256=common["source_sha256"],
                expected_revision=1, request_id="crashed", command={"action": "analyze", "arguments": {}})
    runtime = ChapterRuntime(ChapterCheckpointStore(store.path))
    provider = ChapterProvider()
    with pytest.raises(ValueError, match="EXECUTION_BUSY"):
        await runtime.execute(**common, expected_revision=1, request_id="fresh",
                               action="analyze", provider=provider)
    assert not provider.calls


@pytest.mark.asyncio
async def test_failed_completion_transaction_rolls_back_checkpoint_and_keeps_claim(tmp_path):
    store, runtime, common = setup(tmp_path)
    with sqlite3.connect(store.path) as db:
        db.execute("""CREATE TRIGGER fail_completion BEFORE UPDATE ON chapter_commands
            BEGIN SELECT RAISE(ABORT, 'injected failure'); END""")
    with pytest.raises(sqlite3.IntegrityError):
        await runtime.execute(**common, expected_revision=1, request_id="one",
                               action="analyze", provider=ChapterProvider())
    restored, revision = store.load(project_id="book", run_id="run:book",
                                    expected_source_sha256=common["source_sha256"])
    assert revision == 1 and restored.snapshot()["candidate"] is None
    with pytest.raises(ValueError, match="EXECUTION_BUSY"):
        await runtime.execute(**common, expected_revision=1, request_id="two",
                               action="analyze", provider=ChapterProvider())


@pytest.mark.asyncio
@pytest.mark.parametrize("action,args", [("generate", {}), ("analyze", {"retry": 1}),
                                        ("accept", {"expected_fingerprint": "bad"})])
async def test_invalid_command_does_not_claim_or_call(tmp_path, action, args):
    store, runtime, common = setup(tmp_path)
    provider = ChapterProvider()
    with pytest.raises(ValueError):
        await runtime.execute(**common, expected_revision=1, request_id="one",
                               action=action, arguments=args, provider=provider)
    assert not provider.calls
    with sqlite3.connect(store.path) as db:
        assert db.execute("SELECT COUNT(*) FROM chapter_commands").fetchone()[0] == 0
