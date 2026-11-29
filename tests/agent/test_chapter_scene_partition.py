from copy import deepcopy

import pytest

from packages.agent.chapter_analysis import ChapterAnalysisSession, fingerprint
from packages.agent.state import AgentState
from tests.agent.test_chapter_entity_separation import roundtrip
from tests.agent.test_entity_separation_review import inputs


async def pending():
    original, spans, separation = inputs()
    third = spans[1].model_copy(update={"id": "src:d:0:2", "paragraph_index": 2})
    spans = spans + [third]
    raw = original.raw.model_dump(mode="json")
    raw["scenes"] = [raw["scenes"][0]]
    raw["scenes"][0]["end_span_id"] = third.id
    separation = separation.model_dump(mode="json")
    separation["scene_casts"] = [{"scene_index": 0, "names": ["连殳的祖母", "大良们的祖母"]}]

    class Provider:
        async def generate_json(self, **kwargs):
            data = raw if kwargs["stage"] == "EXTRACT_STRUCTURE" else {"lines": []}
            return kwargs["response_model"].model_validate(data)

    run = ChapterAnalysisSession(spans, state=AgentState(run_id="run:p", project_id="p",
                                                       source_artifact_id="source:p:1"))
    provider = Provider()
    await run.analyze_next(provider)
    run.review_entity_separation(expected_fingerprint=run.snapshot()["fingerprint"], decision=separation)

    def part(start, end, name):
        citation = {"span_id": spans[start].id, "quote": spans[start].normalized_text}
        return {"start_span_id": spans[start].id, "end_span_id": spans[end].id,
                "summary": spans[start].normalized_text, "boundary_reason": "显式按源段修订",
                "citations": [citation], "cast": [{"name": name, "citations": [citation], "reason": "原文依据"}]}

    first = {"scene_index": 0, "reviewer": "AGENT", "reason": "分步修订边界",
             "parts": [part(0, 1, "连殳的祖母"), part(2, 2, "大良们的祖母")]}
    second = {"scene_index": 0, "reviewer": "AGENT", "reason": "继续拆开前一区间",
              "parts": [part(0, 0, "连殳的祖母"), part(1, 1, "大良们的祖母")]}
    return run, provider, first, second


def partition(run, decision):
    return run.review_scene_partition(expected_fingerprint=run.snapshot()["fingerprint"], decision=decision)


@pytest.mark.asyncio
async def test_two_partitions_after_entity_split_restore_continue_accept():
    run, provider, first, second = await pending()
    run = roundtrip(run)
    partition(run, first)
    run = roundtrip(run)
    partition(run, second)
    assert run.checkpoint()["payload"]["version"] == 9
    run = roundtrip(run)
    with pytest.raises(ValueError, match="LOCAL_REVIEW_REQUIRED"):
        run.accept_current({"char:p:0001": None, "char:p:0002": None},
                           expected_fingerprint=run.snapshot()["fingerprint"])
    await run.continue_current(provider, expected_fingerprint=run.snapshot()["fingerprint"])
    run = roundtrip(run)
    before = run.snapshot()
    with pytest.raises(ValueError, match="PRE_ATTRIBUTION"):
        partition(run, first)
    assert run.snapshot() == before
    run.accept_current({"char:p:0001": None, "char:p:0002": None},
                       expected_fingerprint=run.snapshot()["fingerprint"])
    run = roundtrip(run)
    assert len(run.snapshot()["accepted_structure"]["scenes"]) == 3


@pytest.mark.asyncio
@pytest.mark.parametrize("stage", ["reviewed", "attributed", "accepted"])
@pytest.mark.parametrize("tamper", ["reorder", "remove_first", "duplicate", "quote", "core", "version", "unit", "remove_all"])
async def test_partition_chain_tampering_rejected_with_recomputed_checksum(stage, tamper):
    run, provider, first, second = await pending()
    partition(run, first)
    partition(run, second)
    if stage != "reviewed":
        await run.continue_current(provider, expected_fingerprint=run.snapshot()["fingerprint"])
    if stage == "accepted":
        run.accept_current({"char:p:0001": None, "char:p:0002": None},
                           expected_fingerprint=run.snapshot()["fingerprint"])
    checkpoint = run.checkpoint()
    payload = checkpoint["payload"]
    records = payload["snapshot"]["scene_partition_reviews"]
    if tamper == "reorder":
        records.reverse()
    elif tamper == "remove_first":
        records.pop(0)
    elif tamper == "duplicate":
        records.append(deepcopy(records[-1]))
    elif tamper == "quote":
        records[0]["receipt"]["decision"]["parts"][0]["citations"][0]["quote"] = "编造"
    elif tamper == "version":
        payload["version"] = 8
    elif tamper == "unit":
        records[0]["unit_index"] = 1
    elif tamper == "remove_all":
        records.clear()
    else:
        base = payload["accepted_candidates"][-1] if stage == "accepted" else payload["candidate_base"]
        base["structure_core"]["structure"]["scenes"][0]["summary"] = "改动"
    checkpoint["sha256"] = fingerprint(payload)
    with pytest.raises(ValueError):
        ChapterAnalysisSession.from_checkpoint(checkpoint)


@pytest.mark.asyncio
async def test_stale_invalid_and_wrong_operation_order_are_atomic():
    run, _, first, _ = await pending()
    before = run.snapshot()
    with pytest.raises(ValueError, match="STALE"):
        run.review_scene_partition(expected_fingerprint="stale", decision=first)
    invalid = deepcopy(first)
    invalid["parts"][0]["end_span_id"] = "src:d:0:2"
    with pytest.raises(ValueError):
        partition(run, invalid)
    assert run.snapshot() == before
    partition(run, first)
    before = run.snapshot()
    with pytest.raises(ValueError, match="MUST_PRECEDE"):
        run.review_entity_separation(expected_fingerprint=before["fingerprint"], decision={})
    assert run.snapshot() == before


@pytest.mark.asyncio
async def test_http_partition_without_provider_idempotency_revision_and_reopen(tmp_path):
    from tests.test_chapter_experiment_api import client

    http, store = client(tmp_path)
    run, _, first, _ = await pending()
    store.save(run, expected_revision=0, request_id="initial")
    body = {"request_id": "partition", "source_sha256": run.snapshot()["source_sha256"],
            "expected_revision": 1, "action": "review_scene_partition", "arguments": {"decision": first}}
    url = "/experimental/chapters/p/run:p/commands"
    result = http.post(url, json=body)
    assert result.status_code == 200 and result.json()["status"] == "SUCCEEDED"
    assert http.post(url, json=body).json() == result.json()
    assert http.post(url, json={**body, "request_id": "stale"}).status_code == 409
    loaded, revision = store.load(project_id="p", run_id="run:p", expected_source_sha256=body["source_sha256"])
    assert revision == 2 and loaded.snapshot() == result.json()["snapshot"]
