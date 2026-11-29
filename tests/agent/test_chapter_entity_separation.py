import hashlib
import json
import os
from copy import deepcopy
from pathlib import Path

import pytest

from apps.api.chapter_experiment import Command
from packages.agent.chapter_analysis import ChapterAnalysisSession, fingerprint
from packages.agent.chapter_runtime import ChapterRuntime
from packages.agent.state import AgentState
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from tests.agent.test_entity_separation_review import inputs


class Provider:
    def __init__(self):
        self.calls = 0

    async def generate_json(self, **kwargs):
        self.calls += 1
        raw = inputs()[0].raw.model_dump(mode="json") if kwargs["stage"] == "EXTRACT_STRUCTURE" else {"lines": []}
        return kwargs["response_model"].model_validate(raw)


async def pending():
    _, spans, decision = inputs()
    run = ChapterAnalysisSession(spans, state=AgentState(
        run_id="run:p", project_id="p", source_artifact_id="source:p:1"))
    provider = Provider()
    await run.analyze_next(provider)
    return run, provider, decision.model_dump(mode="json")


def review(run, decision):
    return run.review_entity_separation(expected_fingerprint=run.snapshot()["fingerprint"], decision=decision)


def roundtrip(run):
    restored = ChapterAnalysisSession.from_checkpoint(run.checkpoint())
    assert restored.snapshot() == run.snapshot()
    return restored


@pytest.mark.asyncio
async def test_split_continue_accept_restore_at_each_boundary():
    run, provider, decision = await pending()
    before = provider.calls
    review(run, decision)
    assert provider.calls == before
    assert run.checkpoint()["payload"]["version"] == 8
    run = roundtrip(run)
    with pytest.raises(ValueError, match="LOCAL_REVIEW_REQUIRED"):
        run.accept_current({"char:p:0001": None, "char:p:0002": None},
                           expected_fingerprint=run.snapshot()["fingerprint"])
    await run.continue_current(provider, expected_fingerprint=run.snapshot()["fingerprint"])
    run = roundtrip(run)
    run.accept_current({"char:p:0001": None, "char:p:0002": None},
                       expected_fingerprint=run.snapshot()["fingerprint"])
    run = roundtrip(run)
    assert run.snapshot()["accepted_chapters"] == 1
    assert len(run.snapshot()["accepted_structure"]["characters"]) == 2


@pytest.mark.asyncio
@pytest.mark.parametrize("stage", ["reviewed", "attributed", "accepted"])
@pytest.mark.parametrize("tamper", ["quote", "core", "missing", "duplicate", "unit", "before", "version"])
async def test_recomputed_checksum_cannot_bypass_split_receipt(stage, tamper):
    run, provider, decision = await pending()
    review(run, decision)
    if stage != "reviewed":
        await run.continue_current(provider, expected_fingerprint=run.snapshot()["fingerprint"])
    if stage == "accepted":
        run.accept_current({"char:p:0001": None, "char:p:0002": None},
                           expected_fingerprint=run.snapshot()["fingerprint"])
    checkpoint = run.checkpoint()
    payload = checkpoint["payload"]
    records = payload["snapshot"]["entity_separation_reviews"]
    if tamper == "quote":
        records[0]["receipt"]["decision"]["identities"][0]["citations"][0]["quote"] = "编造"
    elif tamper == "core":
        candidate = payload["accepted_candidates"][-1] if stage == "accepted" else payload["candidate_base"]
        candidate["structure_core"]["structure"]["characters"][0]["canonical_name"] = "他人"
    elif tamper == "missing":
        records.clear()
    elif tamper == "duplicate":
        records.append(deepcopy(records[0]))
    elif tamper == "unit":
        records[0]["unit_index"] = 1
    elif tamper == "before":
        records[0]["receipt"]["before"]["source_spans"][0]["normalized_text"] += "伪造"
    else:
        payload["version"] = 7
    checkpoint["sha256"] = fingerprint(payload)
    with pytest.raises(ValueError):
        ChapterAnalysisSession.from_checkpoint(checkpoint)


@pytest.mark.asyncio
async def test_stale_invalid_and_repeated_review_are_atomic():
    run, _, decision = await pending()
    before = run.snapshot()
    with pytest.raises(ValueError, match="STALE"):
        run.review_entity_separation(expected_fingerprint="stale", decision=decision)
    bad = deepcopy(decision)
    bad["scene_casts"] = []
    with pytest.raises(ValueError):
        review(run, bad)
    assert run.snapshot() == before
    review(run, decision)
    before = run.snapshot()
    with pytest.raises(ValueError, match="ALREADY_RECORDED"):
        review(run, decision)
    assert run.snapshot() == before


@pytest.mark.asyncio
async def test_runtime_sqlite_revision_and_idempotency(tmp_path):
    run, _, decision = await pending()
    store = ChapterCheckpointStore(tmp_path / "split.sqlite")
    store.save(run, expected_revision=0, request_id="initial")
    command = {"project_id": "p", "run_id": "run:p", "source_sha256": run.snapshot()["source_sha256"],
               "expected_revision": 1, "request_id": "split", "action": "review_entity_separation",
               "arguments": {"decision": decision}}
    runtime = ChapterRuntime(store)
    result = await runtime.execute(**command)
    assert result["status"] == "SUCCEEDED"
    assert await runtime.execute(**command) == result
    with pytest.raises(ValueError, match="REVISION_CONFLICT"):
        await runtime.execute(**{**command, "request_id": "stale"})
    loaded, revision = store.load(project_id="p", run_id="run:p",
                                  expected_source_sha256=command["source_sha256"])
    assert revision == 2 and loaded.snapshot() == result["snapshot"]


def test_api_command_validates_split_decision():
    data = {"request_id": "split", "source_sha256": "a" * 64, "expected_revision": 1,
            "action": "review_entity_separation", "arguments": {"decision": inputs()[2].model_dump(mode="json")}}
    assert Command.model_validate(data).arguments == data["arguments"]
    data["arguments"]["decision"]["identities"] = []
    with pytest.raises(ValueError):
        Command.model_validate(data)


@pytest.mark.asyncio
async def test_http_split_without_provider_replay_and_stale_revision(tmp_path):
    from tests.test_chapter_experiment_api import client

    http, store = client(tmp_path)
    run, _, decision = await pending()
    store.save(run, expected_revision=0, request_id="initial")
    url = "/experimental/chapters/p/run:p/commands"
    body = {"request_id": "split", "source_sha256": run.snapshot()["source_sha256"],
            "expected_revision": 1, "action": "review_entity_separation",
            "arguments": {"decision": decision}}
    response = http.post(url, json=body)
    assert response.status_code == 200 and response.json()["status"] == "SUCCEEDED"
    assert http.post(url, json=body).json() == response.json()
    assert http.post(url, json={**body, "request_id": "stale"}).status_code == 409


@pytest.mark.asyncio
async def test_other_structure_issues_still_block_split_atomically():
    run, _, decision = await pending()
    candidate = run._candidate
    candidate.structure_review_snapshot.raw.unresolved.append(
        candidate.structure_review_snapshot.raw.unresolved[0].model_copy(deep=True))
    before = run.snapshot()
    with pytest.raises(ValueError, match="OTHER_STRUCTURE_REVIEW_REQUIRED"):
        review(run, decision)
    assert run.snapshot() == before


@pytest.mark.asyncio
@pytest.mark.parametrize("split_second", [False, True])
async def test_cross_chapter_reuse_keeps_separated_identities_distinct(split_second):
    original, spans, decision = inputs()
    later = [s.model_copy(update={"id": f"src:d:1:{i}", "chapter_index": 1})
             for i, s in enumerate(spans)]

    class TwoChapterProvider:
        async def generate_json(self, **kwargs):
            if kwargs["stage"] != "EXTRACT_STRUCTURE":
                return kwargs["response_model"].model_validate({"lines": []})
            source = json.loads(kwargs["messages"][-1]["content"])["source_spans"]
            second = source[0]["chapter_index"] == 1
            raw = original.raw.model_dump(mode="json")
            if second and not split_second:
                # Deliberately reverse local order: local IDs are not global identities.
                raw["characters"] = [
                    {"mention": name, "aliases": [], "confidence": 0.9,
                     "evidence_span_ids": [spans[i].id]}
                    for name, i in [("大良们的祖母", 1), ("连殳的祖母", 0)]]
                raw["unresolved"] = []
                for i, name in enumerate(["连殳的祖母", "大良们的祖母"]):
                    raw["scenes"][i]["cast_mentions"] = [name]
            if second:
                serialized = json.dumps(raw, ensure_ascii=False)
                for old, new in zip(spans, later, strict=True):
                    serialized = serialized.replace(old.id, new.id)
                raw = json.loads(serialized)
            return kwargs["response_model"].model_validate(raw)

    run = ChapterAnalysisSession(spans + later, state=AgentState(
        run_id="run:p", project_id="p", source_artifact_id="source:p:1"))
    provider = TwoChapterProvider()
    await run.analyze_next(provider)
    review(run, decision.model_dump(mode="json"))
    await run.continue_current(provider, expected_fingerprint=run.snapshot()["fingerprint"])
    run.accept_current({"char:p:0001": None, "char:p:0002": None},
                       expected_fingerprint=run.snapshot()["fingerprint"])
    run = roundtrip(run)
    await run.analyze_next(provider)
    if split_second:
        raw_decision = json.dumps(decision.model_dump(mode="json"), ensure_ascii=False)
        for old, new in zip(spans, later, strict=True):
            raw_decision = raw_decision.replace(old.id, new.id)
        review(run, json.loads(raw_decision))
        run = roundtrip(run)
        await run.continue_current(provider, expected_fingerprint=run.snapshot()["fingerprint"])
    run = roundtrip(run)
    before = run.snapshot()
    with pytest.raises(ValueError, match="MANY_TO_ONE_REQUIRES_REVIEW"):
        run.accept_current({"char:p:0001": "char:p:0001", "char:p:0002": "char:p:0001"},
                           expected_fingerprint=before["fingerprint"])
    assert run.snapshot() == before
    targets = ["char:p:0001", "char:p:0002"] if split_second else ["char:p:0002", "char:p:0001"]
    run.accept_current(dict(zip(["char:p:0001", "char:p:0002"], targets, strict=True)),
                       expected_fingerprint=run.snapshot()["fingerprint"])
    run = roundtrip(run)
    story = run.snapshot()["accepted_structure"]
    assert len(story["characters"]) == 2
    assert [scene["cast_ids"] for scene in story["scenes"]] == [
        ["char:p:0001"], ["char:p:0002"], ["char:p:0001"], ["char:p:0002"]]


@pytest.mark.asyncio
@pytest.mark.skipif(os.environ.get("NATURAL_10K_EVIDENCE") != "1", reason="private real evidence opt-in")
@pytest.mark.parametrize("with_partition", [False, True])
async def test_saved_real_analysis_split_sqlite_reopen_without_live_provider(tmp_path, with_partition):
    from packages.agent.structure_review import StructureReviewSnapshot

    path = Path("data/real_acceptance/natural-10k-guduzhe-live-20261126/result-step-1-analyze.json")
    content = path.read_bytes()
    assert hashlib.sha256(content).hexdigest() == "16722df252185d0606d8a644d4b47ae191a96fc1052ac1b3e15eaaf0f318ac39"
    original = StructureReviewSnapshot.model_validate(
        json.loads(content)["snapshot"]["candidate"]["structure_review_snapshot"])

    class SavedAnalysisProvider:
        async def generate_json(self, **kwargs):
            assert kwargs["stage"] == "EXTRACT_STRUCTURE"
            return kwargs["response_model"].model_validate(original.raw.model_dump(mode="json"))

    run = ChapterAnalysisSession(original.source_spans, state=AgentState(
        run_id="run:offline-separation", project_id=original.project_id,
        source_artifact_id="source:offline-separation:1"))
    await run.analyze_next(SavedAnalysisProvider())
    spans = {s.paragraph_index: s for s in original.source_spans}
    decision = {"review_id": "structure-issue:natural-guduzhe:0", "character_index": 2,
                "identities": [{"name": name, "citations": [{"span_id": spans[i].id,
                                 "quote": spans[i].normalized_text}]}
                               for name, i in [("连殳的祖母", 4), ("大良们的祖母", 57)]],
                "retired_aliases": ["祖母"], "reason": "原文指向两种家庭关系，显式拆分。",
                "scene_casts": [{"scene_index": 0, "names": ["连殳的祖母"]},
                                {"scene_index": 2, "names": ["大良们的祖母"]}]}
    review(run, decision)
    run = roundtrip(run)
    if with_partition:
        def cite(i):
            return {"span_id": spans[i].id, "quote": spans[i].normalized_text}

        run.review_scene_partition(expected_fingerprint=run.snapshot()["fingerprint"], decision={
            "scene_index": 1, "reviewer": "AGENT", "reason": "先修复36段明确转场；前区间内部仍待审。",
            "parts": [
                {"start_span_id": spans[18].id, "end_span_id": spans[35].id,
                 "summary": "客厅交谈及背景叙述，内部层次仍待复核。", "location": "客厅",
                 "boundary_reason": "保留区间起点", "citations": [cite(18), cite(19)],
                 "cast": [{"name": name, "citations": [cite(i)], "reason": "本区间原文参与交谈或进入客厅。"}
                          for name, i in [("我", 19), ("魏连殳", 19), ("大良", 22), ("二良", 22)]]},
                {"start_span_id": spans[36].id, "end_span_id": spans[52].id,
                 "summary": "三个月后，叙述者与连殳在叙述者寓所交谈。", "location": "我的寓里",
                 "boundary_reason": "原文明示三月间隔及我的寓里", "citations": [cite(36)],
                 "cast": [{"name": "我", "citations": [cite(36)], "reason": "叙述者在自己寓所交谈。"},
                          {"name": "魏连殳", "citations": [cite(36), cite(40)],
                           "antecedent_citations": [cite(19)], "reason": "前文对象连殳到访叙述者寓所。"}]}]})
        run = roundtrip(run)
        assert run.checkpoint()["payload"]["version"] == 9
    store = ChapterCheckpointStore(tmp_path / "offline-copy.sqlite")
    store.save(run, expected_revision=0, request_id="split-copy")
    loaded, revision = ChapterCheckpointStore(tmp_path / "offline-copy.sqlite").load(
        project_id=original.project_id, run_id="run:offline-separation",
        expected_source_sha256=run.snapshot()["source_sha256"])
    assert revision == 1 and loaded.snapshot() == run.snapshot()
    assert loaded.snapshot()["accepted_chapters"] == 0
    assert path.read_bytes() == content
