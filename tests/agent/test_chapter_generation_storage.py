import asyncio
import sqlite3
from copy import deepcopy

import pytest

from packages.agent.chapter_analysis import ChapterAnalysisSession, fingerprint
from packages.agent.chapter_runtime import ChapterRuntime
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from tests.agent.test_chapter_analysis import accepted_session
from tests.agent.test_multi_scene_execution import Provider


async def setup(tmp_path):
    session = await accepted_session()
    store = ChapterCheckpointStore(tmp_path / "chapters.sqlite")
    store.save(session, expected_revision=0, request_id="initial")
    common = {"project_id": "book", "run_id": "run:book",
              "source_sha256": session.snapshot()["source_sha256"]}
    return store, ChapterRuntime(store), common


@pytest.mark.asyncio
async def test_generated_candidate_persists_reopens_and_replay_calls_nothing(tmp_path):
    store, runtime, common = await setup(tmp_path)
    provider = Provider()
    args = dict(**common, expected_revision=1, request_id="generate", action="generate",
                arguments={"target_format": "short_drama"}, provider=provider)
    result = await runtime.execute(**args)
    assert result["status"] == "SUCCEEDED"
    reopened = ChapterCheckpointStore(store.path)
    session, revision = reopened.load(project_id="book", run_id="run:book",
                                      expected_source_sha256=common["source_sha256"])
    assert revision == 2 and session.snapshot() == result["snapshot"]
    candidate = session.generation_result()["candidate"]
    assert len(candidate["screenplay"]["scenes"]) == 2
    assert len(candidate["rolebooks"]) == 1
    assert not session.snapshot()["publication_allowed"]
    assert await ChapterRuntime(reopened).execute(**args) == result
    assert len(provider.calls) == 2
    duplicate = await runtime.execute(**{**args, "expected_revision": 2, "request_id": "duplicate"})
    assert duplicate["status"] == "FAILED" and len(provider.calls) == 2


@pytest.mark.asyncio
async def test_failed_generation_has_no_partial_output_and_requires_explicit_retry(tmp_path):
    store, runtime, common = await setup(tmp_path)
    args = dict(**common, action="generate", arguments={"target_format": "short_drama"})
    failed = await runtime.execute(**args, expected_revision=1, request_id="bad", provider=Provider(fail_at=2))
    assert failed["status"] == "FAILED"
    session, _ = store.load(project_id="book", run_id="run:book", expected_source_sha256=common["source_sha256"])
    assert session.generation_result()["candidate"] is None
    provider = Provider()
    blocked = await runtime.execute(**args, expected_revision=2, request_id="blocked", provider=provider)
    assert blocked["status"] == "FAILED" and not provider.calls
    args["arguments"]["retry"] = True
    passed = await runtime.execute(**args, expected_revision=3, request_id="retry", provider=provider)
    assert passed["status"] == "SUCCEEDED" and len(provider.calls) == 2


@pytest.mark.asyncio
async def test_cancelled_generation_is_saved_without_candidate(tmp_path):
    store, runtime, common = await setup(tmp_path)
    class Cancel:
        async def generate_json(self, **kwargs):
            raise asyncio.CancelledError
    with pytest.raises(asyncio.CancelledError):
        await runtime.execute(**common, action="generate", expected_revision=1, request_id="cancel",
                              arguments={"target_format": "short_drama"}, provider=Cancel())
    restored, revision = store.load(project_id="book", run_id="run:book",
                                     expected_source_sha256=common["source_sha256"])
    assert revision == 2 and restored.generation_result() is None
    assert restored.snapshot()["error"] == "GENERATION_CANCELLED"


@pytest.mark.asyncio
async def test_real_http_contract_generation_readback(tmp_path):
    import httpx

    from apps.api.chapter_experiment import create_chapter_experiment_app

    store, _, common = await setup(tmp_path)
    provider = Provider()
    token = "test-only-generation-token-not-production"
    app = create_chapter_experiment_app(enabled=True, store=store, provider=provider, access_token=token)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test",
                                 headers={"X-Chapter-Token": token}) as client:
        url = "/experimental/chapters/book/run:book"
        body = {"request_id": "generate", "expected_revision": 1, "source_sha256": common["source_sha256"],
                "action": "generate", "arguments": {"target_format": "short_drama"}}
        generated = await client.post(url + "/commands", json=body)
        assert generated.status_code == 200 and generated.json()["status"] == "SUCCEEDED"
        read = await client.get(url, params={"source_sha256": common["source_sha256"]})
        assert read.status_code == 200
        assert len(read.json()["generation_result"]["candidate"]["screenplay"]["scenes"]) == 2
        assert (await client.post(url + "/commands", json=body)).json() == generated.json()
        assert len(provider.calls) == 2


@pytest.mark.asyncio
async def test_commit_failure_rolls_back_candidate_and_keeps_claim(tmp_path):
    store, runtime, common = await setup(tmp_path)
    with sqlite3.connect(store.path) as db:
        db.execute("CREATE TRIGGER fail_finish BEFORE UPDATE ON chapter_commands "
                   "BEGIN SELECT RAISE(ABORT, 'test failure'); END")
    with pytest.raises(sqlite3.IntegrityError):
        await runtime.execute(**common, action="generate", expected_revision=1, request_id="generate",
                              arguments={"target_format": "short_drama"}, provider=Provider())
    restored, revision = store.load(project_id="book", run_id="run:book",
                                     expected_source_sha256=common["source_sha256"])
    assert revision == 1 and restored.generation_result() is None
    assert store.diagnose(project_id="book", run_id="run:book",
                          expected_source_sha256=common["source_sha256"])["execution_state"] == "CLAIMED"


@pytest.mark.asyncio
@pytest.mark.parametrize("mutation", ["project", "source", "rolebooks", "scenes", "report"])
async def test_candidate_revalidated_even_if_checksum_recomputed(mutation):
    session = await accepted_session()
    await session.generate_candidate(Provider(), expected_fingerprint=session.snapshot()["fingerprint"],
                                     target_format="short_drama")
    checkpoint = deepcopy(session.checkpoint())
    candidate = checkpoint["payload"]["generation"]["result"]["candidate"]
    if mutation == "project":
        candidate["screenplay"]["project_id"] = "foreign"
    elif mutation == "source":
        candidate["source_artifact_id"] = "foreign"
    elif mutation == "rolebooks":
        candidate["rolebooks"] = []
    elif mutation == "scenes":
        candidate["screenplay"]["scenes"].reverse()
    else:
        candidate["validation"]["issues"] = []
        # Ensure a change even when an original fixture has no warnings.
        candidate["validation"]["issues"].append({"code": "FORGED", "severity": "warning", "message": "forged"})
    checkpoint["sha256"] = fingerprint(checkpoint["payload"])
    with pytest.raises(ValueError):
        ChapterAnalysisSession.from_checkpoint(checkpoint)
