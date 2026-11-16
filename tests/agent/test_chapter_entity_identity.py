from copy import deepcopy

import pytest

from apps.api.chapter_experiment import Command
from packages.agent.chapter_analysis import ChapterAnalysisSession, fingerprint
from packages.agent.chapter_runtime import ChapterRuntime
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from tests.agent.test_chapter_analysis import ChapterProvider, session


class EntityProvider(ChapterProvider):
    async def generate_json(self, **kwargs):
        result = await super().generate_json(**kwargs)
        if kwargs["stage"] == "EXTRACT_STRUCTURE" and result.characters[0].evidence_span_ids == ["src:book:1:1"]:
            data = result.model_dump(mode="json")
            data["unresolved"] = [{"kind": "ENTITY_UNSURE", "mention": "苏晚",
                                   "candidates": [], "span_ids": ["src:book:1:1"],
                                   "reason": "跨章身份待复核"}]
            return kwargs["response_model"].model_validate(data)
        return result


def decision():
    return {"review_id": "structure-issue:book:0", "local_character_id": "char:book:0001",
            "target_character_id": "char:book:0001", "reason": "同一人物的前章原文引用，显式确认。",
            "citations": [{"span_id": "src:book:0:0", "quote": "苏晚说"}]}


async def pending():
    run, provider = session(), EntityProvider()
    first = await run.analyze_next(provider)
    run.accept_current({"char:book:0001": None}, expected_fingerprint=first["fingerprint"])
    await run.analyze_next(provider)
    return run, provider


def review(run):
    return run.review_entity_identity(expected_fingerprint=run.snapshot()["fingerprint"], decision=decision())


def roundtrip(run):
    restored = ChapterAnalysisSession.from_checkpoint(run.checkpoint())
    assert restored.snapshot() == run.snapshot()
    return restored


@pytest.mark.asyncio
async def test_review_attribution_acceptance_all_restore_and_target_is_enforced():
    run, provider = await pending()
    calls = len(provider.calls)
    reviewed = review(run)
    assert len(provider.calls) == calls
    assert run.checkpoint()["payload"]["version"] == 6
    run = roundtrip(run)
    with pytest.raises(ValueError, match="LOCAL_REVIEW_REQUIRED"):
        run.accept_current({"char:book:0001": "char:book:0001"}, expected_fingerprint=reviewed["fingerprint"])
    await run.continue_current(provider, expected_fingerprint=run.snapshot()["fingerprint"])
    run = roundtrip(run)
    for target in [None, "char:book:0002"]:
        with pytest.raises(ValueError, match="ENTITY_IDENTITY_DECISION_MISMATCH"):
            run.accept_current({"char:book:0001": target}, expected_fingerprint=run.snapshot()["fingerprint"])
    run.accept_current({"char:book:0001": "char:book:0001"}, expected_fingerprint=run.snapshot()["fingerprint"])
    roundtrip(run)
    assert run.snapshot()["accepted_chapters"] == 2


@pytest.mark.asyncio
async def test_stale_and_invalid_review_do_not_mutate_session():
    run, _ = await pending()
    before = run.snapshot()
    with pytest.raises(ValueError, match="STALE"):
        run.review_entity_identity(expected_fingerprint="stale", decision=decision())
    invalid = decision()
    invalid["citations"][0]["span_id"] = "src:book:1:1"
    invalid["citations"][0]["quote"] = "伪造内容"
    with pytest.raises(ValueError, match="INVALID_ENTITY_CITATION"):
        run.review_entity_identity(expected_fingerprint=before["fingerprint"], decision=invalid)
    assert run.snapshot() == before


@pytest.mark.asyncio
@pytest.mark.parametrize("stage", ["reviewed", "attributed", "accepted"])
@pytest.mark.parametrize("tamper", ["quote", "target", "unit", "core", "missing", "duplicate"])
async def test_recomputed_checksum_does_not_bypass_review(stage, tamper):
    run, provider = await pending()
    review(run)
    if stage != "reviewed":
        await run.continue_current(provider, expected_fingerprint=run.snapshot()["fingerprint"])
    if stage == "accepted":
        run.accept_current({"char:book:0001": "char:book:0001"}, expected_fingerprint=run.snapshot()["fingerprint"])
    checkpoint = run.checkpoint()
    payload = checkpoint["payload"]
    records = payload["snapshot"]["entity_identity_reviews"]
    if tamper == "quote":
        records[0]["receipt"]["decision"]["citations"][0]["quote"] = "伪造"
    elif tamper == "target":
        records[0]["receipt"]["decision"]["target_character_id"] = "char:book:0002"
    elif tamper == "unit":
        records[0]["unit_index"] = 0
    elif tamper == "missing":
        records.clear()
    elif tamper == "duplicate":
        records.append(deepcopy(records[0]))
    else:
        candidate = payload["accepted_candidates"][-1] if stage == "accepted" else payload["candidate_base"]
        candidate["structure_core"]["structure"]["characters"][0]["canonical_name"] = "他人"
    checkpoint["sha256"] = fingerprint(payload)
    with pytest.raises(ValueError):
        ChapterAnalysisSession.from_checkpoint(checkpoint)


@pytest.mark.asyncio
async def test_runtime_zero_provider_idempotency_and_revision_guard(tmp_path):
    run, _ = await pending()
    store = ChapterCheckpointStore(tmp_path / "entity.sqlite")
    store.save(run, expected_revision=0, request_id="initial")
    common = {"project_id": "book", "run_id": "run:book", "source_sha256": run.snapshot()["source_sha256"]}
    runtime = ChapterRuntime(store)
    command = dict(**common, expected_revision=1, request_id="identity", action="review_entity_identity",
                   arguments={"decision": decision()})
    result = await runtime.execute(**command)
    assert result["status"] == "SUCCEEDED"
    assert await runtime.execute(**command) == result
    with pytest.raises(ValueError, match="REVISION_CONFLICT"):
        await runtime.execute(**{**command, "request_id": "stale"})
    loaded, revision = store.load(project_id="book", run_id="run:book",
                                  expected_source_sha256=common["source_sha256"])
    assert revision == 2 and loaded.snapshot() == result["snapshot"]


def test_http_command_schema_accepts_only_valid_identity_decision():
    data = {"request_id": "identity", "source_sha256": "a" * 64, "expected_revision": 1,
            "action": "review_entity_identity", "arguments": {"decision": decision()}}
    assert Command.model_validate(data).arguments == data["arguments"]
    data["arguments"]["decision"]["citations"] = []
    with pytest.raises(ValueError):
        Command.model_validate(data)


@pytest.mark.asyncio
async def test_http_review_without_provider_and_replay(tmp_path):
    from tests.test_chapter_experiment_api import client, command

    http, store = client(tmp_path)
    run, _ = await pending()
    store.save(run, expected_revision=0, request_id="initial")
    source = run.snapshot()["source_sha256"]
    result = command(http, source, 1, "review", "review_entity_identity", {"decision": decision()})
    assert result.status_code == 200 and result.json()["status"] == "SUCCEEDED"
    assert command(http, source, 1, "review", "review_entity_identity",
                   {"decision": decision()}).json() == result.json()
    assert command(http, source, 1, "stale", "review_entity_identity",
                   {"decision": decision()}).status_code == 409


@pytest.mark.asyncio
async def test_sibling_issue_remains_blocked_atomically():
    run, _ = await pending()
    candidate = run._candidate
    snapshot = candidate.structure_review_snapshot
    snapshot.raw.unresolved.append(snapshot.raw.unresolved[0].model_copy(deep=True))
    core = snapshot.normalized()
    candidate.structure_core = core
    candidate.pending_review_ids = core.pending_review_ids
    candidate.story_structure = core.structure
    candidate.state.pending_review_ids = core.pending_review_ids
    before = run.snapshot()
    with pytest.raises(ValueError, match="OTHER_STRUCTURE_REVIEW_REQUIRED"):
        review(run)
    assert run.snapshot() == before
