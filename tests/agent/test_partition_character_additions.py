from copy import deepcopy

import pytest

from packages.agent.chapter_analysis import ChapterAnalysisSession, fingerprint
from packages.agent.scene_partition_review import parse_partition_decision, replay_scene_partition
from packages.agent.state import AgentState
from packages.agent.structure_normalization import RawUnresolved
from tests.agent.test_chapter_entity_separation import roundtrip
from tests.agent.test_chapter_scene_partition import partition
from tests.agent.test_scene_partition_review import resolve
from tests.agent.test_scene_repartition_review import adjacent, confirmation


def missing_group():
    snapshot, spans, decision = adjacent()
    spans[1].normalized_text += '村人说：“先等消息。”'
    spans[1].original_text = spans[1].normalized_text
    snapshot.source_spans = deepcopy(spans)
    data = decision.model_dump(mode="python")
    citation = {"span_id": spans[1].id, "quote": spans[1].normalized_text}
    part = data["parts"][1]
    part["citations"] = [citation]
    part["cast"][0]["citations"] = [citation]
    part["cast"].append({"name": "村人", "citations": [citation], "reason": "原文群体直接发言，不虚构具体个人。"})
    data["added_characters"] = [{"name": "村人", "entity_kind": "GROUP", "citations": [citation],
        "reason": "原始人物表漏掉明确发言的群体；只在本单元补录，不合并其他场合的人。"}]
    return snapshot, spans, data


def confirmed(data, spans):
    value = deepcopy(data)
    value["character_confirmations"] = [{"character_id": "char:p:0002",
        "citations": [{"span_id": spans[1].id, "quote": spans[1].normalized_text}],
        "reason": "显式核对本段群体话语身份；不是模型置信度。"}]
    value["scene_confirmations"] = [confirmation(spans)]
    return value


def test_addition_is_append_only_and_pending_with_independent_local_cast_evidence():
    snapshot, spans, data = missing_group()
    before = deepcopy(snapshot)
    after, receipt = resolve(snapshot, spans, parse_partition_decision(data))
    assert snapshot == before and receipt["version"] == 3
    assert after.raw.characters[:-1] == snapshot.raw.characters
    added = after.raw.characters[-1]
    assert added.mention == "村人" and added.confidence == 0.0
    assert added.aliases == added.traits == [] and added.role_type is None
    assert after.normalized().pending_review_ids == ["char:p:0002", "scene:p:0002"]
    assert after.raw.scenes[1].cast_mentions == ["林青", "村人"]
    assert after.raw.scenes[0].cast_mentions == ["林青"]
    assert after.raw.scenes[-1] == snapshot.raw.scenes[-1]
    assert replay_scene_partition(snapshot, source_spans=spans, receipt=receipt) == after
    assert after.source_spans == spans


def test_explicit_confirmations_do_not_manufacture_confidence():
    snapshot, spans, data = missing_group()
    after, receipt = resolve(snapshot, spans, parse_partition_decision(confirmed(data, spans)))
    assert after.normalized().pending_review_ids == []
    assert after.raw.characters[-1].confidence == 0.0 and after.raw.scenes[1].confidence == 0.6
    assert replay_scene_partition(snapshot, source_spans=spans, receipt=receipt) == after


@pytest.mark.parametrize("change", ["duplicate", "existing", "alias", "normalization", "quote", "foreign",
    "outside_selected", "name_absent", "duplicate_citation", "unused", "cast_proof", "empty",
    "kind", "reason", "extra_confidence", "extra_aliases", "no_range", "unresolved", "unknown_raw_cast"])
def test_invalid_additions_fail_atomically(change):
    snapshot, spans, data = missing_group()
    added = data["added_characters"][0]
    if change == "duplicate":
        data["added_characters"] *= 2
    elif change == "existing":
        added["name"] = "林青"
    elif change == "alias":
        snapshot.raw.characters[0].aliases = ["村人"]
    elif change == "normalization":
        added["name"] = " 村人 "
    elif change == "quote":
        added["citations"] = [{"span_id": spans[1].id, "quote": "编造村人"}]
    elif change == "foreign":
        added["citations"] = [{"span_id": "src:foreign:0:1", "quote": "村人"}]
    elif change == "outside_selected":
        spans[3].normalized_text += "村人"
        snapshot.source_spans = deepcopy(spans)
        added["citations"] = [{"span_id": spans[3].id, "quote": "村人"}]
    elif change == "name_absent":
        added["citations"] = [{"span_id": spans[1].id, "quote": "客厅"}]
    elif change == "duplicate_citation":
        added["citations"] *= 2
    elif change == "unused":
        data["parts"][1]["cast"].pop()
    elif change == "cast_proof":
        data["parts"][1]["cast"][-1]["citations"] = [{"span_id": spans[0].id, "quote": spans[0].normalized_text}]
    elif change == "empty":
        data["added_characters"] = []
    elif change == "kind":
        added["entity_kind"] = "ANYONE"
    elif change == "reason":
        added["reason"] = " "
    elif change == "extra_confidence":
        added["confidence"] = 1.0
    elif change == "extra_aliases":
        added["aliases"] = ["路人"]
    elif change == "no_range":
        data.pop("end_scene_index")
    elif change == "unresolved":
        snapshot.raw.unresolved = [RawUnresolved(kind="ENTITY_UNSURE", mention="村人",
            span_ids=[spans[1].id], reason="身份关系不清")]
    else:
        snapshot.raw.scenes[-1].cast_mentions.append("村人")
    before = deepcopy(snapshot)
    with pytest.raises(ValueError):
        resolve(snapshot, spans, parse_partition_decision(data))
    assert snapshot == before


@pytest.mark.parametrize("change", ["version", "remove", "kind", "reason", "confirmation", "before",
                                    "missing_digest", "digest", "float_version", "extra"])
def test_composite_receipt_tampering_rejected(change):
    snapshot, spans, data = missing_group()
    _, receipt = resolve(snapshot, spans, parse_partition_decision(data))
    if change == "version":
        receipt["version"] = 2
    elif change == "remove":
        receipt["decision"].pop("added_characters")
    elif change == "kind":
        receipt["decision"]["added_characters"][0]["entity_kind"] = "INDIVIDUAL"
    elif change == "reason":
        receipt["decision"]["added_characters"][0]["reason"] = "篡改理由"
    elif change == "confirmation":
        receipt["decision"] = confirmed(receipt["decision"], spans)
    elif change == "before":
        receipt["before"]["raw"]["characters"][0]["mention"] = "外人"
    elif change == "missing_digest":
        receipt.pop("decision_fingerprint")
    elif change == "digest":
        receipt["decision_fingerprint"] = "0" * 64
    elif change == "float_version":
        receipt["version"] = 3.0
    else:
        receipt["paid_authority"] = True
    with pytest.raises(ValueError):
        replay_scene_partition(snapshot, source_spans=spans, receipt=receipt)


@pytest.mark.parametrize("receipt", [None, [], {}, {"version": True}, {"version": 3}])
def test_malformed_receipt_rejected_with_contract_error(receipt):
    snapshot, spans, _ = missing_group()
    with pytest.raises(ValueError, match="INVALID_PARTITION_RECEIPT"):
        replay_scene_partition(snapshot, source_spans=spans, receipt=receipt)


async def pending_missing():
    original, spans, data = missing_group()

    class Provider:
        def __init__(self):
            self.calls = []

        async def generate_json(self, **kwargs):
            self.calls.append(kwargs["stage"])
            raw = original.raw.model_dump(mode="json") if kwargs["stage"] == "EXTRACT_STRUCTURE" else {"lines": []}
            return kwargs["response_model"].model_validate(raw)

    provider = Provider()
    run = ChapterAnalysisSession(spans, state=AgentState(project_id="p", run_id="run:p", source_artifact_id="source:p:1"),
                                 require_structure_review=True)
    await run.analyze_next(provider)
    return run, provider, data, spans


@pytest.mark.asyncio
async def test_composite_session_gate_roundtrip_and_explicit_attribution():
    run, provider, data, spans = await pending_missing()
    before = run.checkpoint()
    with pytest.raises(ValueError, match="OTHER_STRUCTURE_REVIEW_REQUIRED"):
        partition(run, data)
    assert run.checkpoint() == before and provider.calls == ["EXTRACT_STRUCTURE"]
    partition(run, confirmed(data, spans))
    run = roundtrip(run)
    assert run.snapshot()["scene_partition_reviews"][0]["receipt"]["version"] == 3
    assert run.checkpoint()["payload"]["version"] == 10
    assert len(provider.calls) == 1
    with pytest.raises(ValueError, match="LOCAL_REVIEW_REQUIRED"):
        run.accept_current({"char:p:0001": None, "char:p:0002": None}, expected_fingerprint=run.snapshot()["fingerprint"])
    await run.continue_current(provider, expected_fingerprint=run.snapshot()["fingerprint"])
    run = roundtrip(run)
    with pytest.raises(ValueError, match="PRE_ATTRIBUTION"):
        partition(run, data)
    run.accept_current({"char:p:0001": None, "char:p:0002": None}, expected_fingerprint=run.snapshot()["fingerprint"])
    assert len(roundtrip(run).snapshot()["accepted_structure"]["characters"]) == 2


@pytest.mark.asyncio
@pytest.mark.parametrize("tamper", ["remove_addition", "downgrade", "confidence", "remove_record"])
async def test_checkpoint_tampering_does_not_pass_recomputed_checksum(tamper):
    run, _, data, spans = await pending_missing()
    partition(run, confirmed(data, spans))
    checkpoint = run.checkpoint()
    payload = checkpoint["payload"]
    record = payload["snapshot"]["scene_partition_reviews"][0]["receipt"]
    if tamper == "remove_addition":
        record["decision"].pop("added_characters")
    elif tamper == "downgrade":
        record["version"] = 2
    elif tamper == "confidence":
        payload["candidate_base"]["structure_review_snapshot"]["raw"]["characters"][-1]["confidence"] = 1.0
    else:
        payload["snapshot"]["scene_partition_reviews"] = []
    checkpoint["sha256"] = fingerprint(payload)
    with pytest.raises(ValueError):
        ChapterAnalysisSession.from_checkpoint(checkpoint)


@pytest.mark.asyncio
async def test_http_additions_without_provider_and_idempotent_reopen(tmp_path):
    from tests.test_chapter_experiment_api import client

    http, store = client(tmp_path)
    run, provider, data, spans = await pending_missing()
    store.save(run, expected_revision=0, request_id="initial")
    body = {"request_id": "add-and-repartition", "source_sha256": run.snapshot()["source_sha256"],
        "expected_revision": 1, "action": "review_scene_partition", "arguments": {"decision": confirmed(data, spans)}}
    url = "/experimental/chapters/p/run:p/commands"
    result = http.post(url, json=body)
    assert result.status_code == 200 and result.json()["status"] == "SUCCEEDED"
    assert http.post(url, json=body).json() == result.json()
    changed = deepcopy(body)
    changed["arguments"]["decision"]["added_characters"][0]["entity_kind"] = "INDIVIDUAL"
    assert http.post(url, json=changed).status_code == 409
    loaded, revision = store.load(project_id="p", run_id="run:p", expected_source_sha256=body["source_sha256"])
    assert revision == 2 and loaded.snapshot() == result.json()["snapshot"]
    assert provider.calls == ["EXTRACT_STRUCTURE"]
