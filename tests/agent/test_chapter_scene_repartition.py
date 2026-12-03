from copy import deepcopy

import pytest

from packages.agent.chapter_analysis import ChapterAnalysisSession, fingerprint
from packages.agent.state import AgentState
from tests.agent.test_chapter_entity_separation import roundtrip
from tests.agent.test_chapter_scene_partition import partition, pending
from tests.agent.test_scene_repartition_review import adjacent, confirmation


async def pending_adjacent():
    original, spans, decision = adjacent()
    raw = original.raw.model_dump(mode="json")

    class Provider:
        def __init__(self):
            self.calls = []

        async def generate_json(self, **kwargs):
            self.calls.append(kwargs["stage"])
            return kwargs["response_model"].model_validate(
                raw if kwargs["stage"] == "EXTRACT_STRUCTURE" else {"lines": []})

    provider = Provider()
    run = ChapterAnalysisSession(spans, state=AgentState(project_id="p", run_id="run:p",
        source_artifact_id="source:p:1"), require_structure_review=True)
    await run.analyze_next(provider)
    return run, provider, decision.model_dump(mode="json"), spans


@pytest.mark.asyncio
async def test_unconfirmed_heading_blocks_session_atomic_then_explicit_confirmation_persists():
    run, provider, decision, spans = await pending_adjacent()
    before = run.checkpoint()
    with pytest.raises(ValueError, match="OTHER_STRUCTURE_REVIEW_REQUIRED"):
        partition(run, decision)
    assert run.checkpoint() == before and provider.calls == ["EXTRACT_STRUCTURE"]
    decision["scene_confirmations"] = [confirmation(spans)]
    partition(run, decision)
    run = roundtrip(run)
    assert run.checkpoint()["payload"]["version"] == 10
    candidate = run.snapshot()["candidate"]
    assert candidate["structure_review_snapshot"]["raw"]["scenes"][1]["confidence"] == 0.6
    assert candidate["pending_review_ids"] == [] and candidate["dialogue_results"] == []
    with pytest.raises(ValueError, match="LOCAL_REVIEW_REQUIRED"):
        run.accept_current({"char:p:0001": None}, expected_fingerprint=run.snapshot()["fingerprint"])
    await run.continue_current(provider, expected_fingerprint=run.snapshot()["fingerprint"])
    run = roundtrip(run)
    before = run.checkpoint()
    with pytest.raises(ValueError, match="PRE_ATTRIBUTION"):
        partition(run, decision)
    assert run.checkpoint() == before
    run.accept_current({"char:p:0001": None}, expected_fingerprint=run.snapshot()["fingerprint"])
    run = roundtrip(run)
    assert run.snapshot()["accepted_chapters"] == 1
    assert run.generation_result() is None and not run.snapshot()["publication_allowed"]


@pytest.mark.asyncio
async def test_v1_split_then_v2_merge_chain_roundtrips_without_changing_v1_receipt():
    run, provider, first, _ = await pending()
    partition(run, first)
    v1 = deepcopy(run.snapshot()["scene_partition_reviews"][0])
    merged = deepcopy(first)
    merged["end_scene_index"] = 1
    merged["parts"][0]["end_span_id"] = first["parts"][-1]["end_span_id"]
    merged["parts"][0]["cast"] += merged["parts"][1]["cast"]
    merged["parts"] = merged["parts"][:1]
    partition(run, merged)
    run = roundtrip(run)
    records = run.snapshot()["scene_partition_reviews"]
    assert records[0] == v1
    assert [r["receipt"]["version"] for r in records] == [1, 2]
    assert run.checkpoint()["payload"]["version"] == 9
    await run.continue_current(provider, expected_fingerprint=run.snapshot()["fingerprint"])
    run.accept_current({"char:p:0001": None, "char:p:0002": None},
                       expected_fingerprint=run.snapshot()["fingerprint"])
    assert len(roundtrip(run).snapshot()["accepted_structure"]["scenes"]) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("stage", ["reviewed", "attributed", "accepted"])
@pytest.mark.parametrize("tamper", ["version", "range", "confirmation", "quote", "confidence", "remove"])
async def test_repartition_checkpoint_tampering_with_recomputed_checksum_is_rejected(stage, tamper):
    run, provider, decision, spans = await pending_adjacent()
    decision["scene_confirmations"] = [confirmation(spans)]
    partition(run, decision)
    if stage != "reviewed":
        await run.continue_current(provider, expected_fingerprint=run.snapshot()["fingerprint"])
    if stage == "accepted":
        run.accept_current({"char:p:0001": None}, expected_fingerprint=run.snapshot()["fingerprint"])
    checkpoint = run.checkpoint()
    payload = checkpoint["payload"]
    records = payload["snapshot"]["scene_partition_reviews"]
    receipt = records[0]["receipt"]
    if tamper == "version":
        receipt["version"] = 1
    elif tamper == "range":
        receipt["decision"]["end_scene_index"] = 2
    elif tamper == "confirmation":
        receipt["decision"]["scene_confirmations"] = []
    elif tamper == "quote":
        receipt["decision"]["scene_confirmations"][0]["citations"][0]["quote"] = "编造"
    elif tamper == "confidence":
        base = payload["accepted_candidates"][-1] if stage == "accepted" else payload["candidate_base"]
        base["structure_core"]["structure"]["scenes"][1]["confidence"] = 0.9
    else:
        records.clear()
    checkpoint["sha256"] = fingerprint(payload)
    with pytest.raises(ValueError):
        ChapterAnalysisSession.from_checkpoint(checkpoint)


@pytest.mark.asyncio
async def test_http_repartition_has_no_provider_and_preserves_idempotency_and_revision(tmp_path):
    from tests.test_chapter_experiment_api import client

    http, store = client(tmp_path)  # No Provider: any accidental online path must fail.
    run, provider, decision, spans = await pending_adjacent()
    decision["scene_confirmations"] = [confirmation(spans)]
    store.save(run, expected_revision=0, request_id="initial")
    body = {"request_id": "range", "source_sha256": run.snapshot()["source_sha256"],
        "expected_revision": 1, "action": "review_scene_partition", "arguments": {"decision": decision}}
    url = "/experimental/chapters/p/run:p/commands"
    invalid = deepcopy(body)
    invalid["arguments"]["decision"]["end_scene_index"] = True
    assert http.post(url, json=invalid).status_code == 422
    result = http.post(url, json=body)
    assert result.status_code == 200 and result.json()["status"] == "SUCCEEDED"
    assert http.post(url, json=body).json() == result.json()
    changed = deepcopy(body)
    changed["arguments"]["decision"]["reason"] += "不同决策"
    assert http.post(url, json=changed).status_code == 409
    assert http.post(url, json={**body, "request_id": "stale"}).status_code == 409
    loaded, revision = store.load(project_id="p", run_id="run:p", expected_source_sha256=body["source_sha256"])
    assert revision == 2 and loaded.snapshot() == result.json()["snapshot"]
    assert provider.calls == ["EXTRACT_STRUCTURE"]
    assert loaded.snapshot()["candidate"]["dialogue_results"] == []
