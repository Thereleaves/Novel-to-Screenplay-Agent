"""Real upload/analysis/review/resume HTTP chain; only the Provider is fake."""
from __future__ import annotations

import asyncio
import json
import time
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from apps.api import analysis_runner, main, single_scene_runner
from apps.api.routers import runs, runtime, sources, structure_review
from packages.storage.db import get_session
from packages.storage.models import AgentRun, Artifact, SourceDocument
from packages.storage.runs import load_run


class UploadProvider:
    """Build outputs from actual uploaded spans and normalized IDs in prompts."""

    def __init__(self):
        self.calls = []
        self.review = True
        self.scenes = 1
        self.character_confidence = 0.99
        self.failure = None
        self.block = False
        self.adapt_payload = None
        self.alias_conflict = False

    async def generate_json(self, **kwargs):
        stage = kwargs["stage"]
        self.calls.append(stage)
        while self.block:
            await asyncio.sleep(0.01)
        if self.failure:
            raise self.failure
        payload = json.loads(kwargs["messages"][-1]["content"])
        if stage == "EXTRACT_STRUCTURE":
            spans = payload["source_spans"]
            ids = [span["id"] for span in spans]
            scene = {"start_span_id": ids[0], "end_span_id": ids[-1], "location": "巷口",
                         "time_of_day": "NIGHT", "summary": "林澈说话。", "cast_mentions": ["林澈"],
                         "confidence": 0.99, "evidence_span_ids": ids}
            result = {"characters": [{"mention": "林澈", "confidence": self.character_confidence,
                                          "evidence_span_ids": [ids[0]]}],
                          "scenes": [scene] * self.scenes}
            if self.scenes == 2:
                result["scenes"] = [
                    {**scene, "start_span_id": sid, "end_span_id": sid, "evidence_span_ids": [sid]}
                    for sid in (ids[0], ids[-1])
                ]
            if self.alias_conflict:
                result["characters"][0]["aliases"] = ["掌柜"]
                result["characters"].append({"mention": "苏晚", "aliases": ["掌柜"],
                    "confidence": 0.99, "evidence_span_ids": [ids[0]]})
                for item in result["scenes"]:
                    item["cast_mentions"] = ["掌柜"]
        elif stage == "ATTRIBUTE_DIALOGUE":
            span = payload["source_spans"][-1]
            result = {"lines": [{
                "text": "你来了。", "span_ids": [span["id"]], "speaker_id": payload["cast"][0]["character_id"],
                "speaker_type": "CHARACTER", "evidence_level": "E1",
                "confidence": 0.3 if self.review else 0.99, "reasoning": "测试证据",
            }]}
        elif stage == "ADAPT_SCENE":
            result = self.adapt_payload
        else:
            raise AssertionError(stage)
        return kwargs["response_model"].model_validate(result)


@pytest.fixture
def env(tmp_path, monkeypatch):
    cfg = replace(main.settings, database_url=f"sqlite:///{tmp_path / 'test.db'}",
                  project_data_dir=str(tmp_path / "data"))
    for module in (main, sources, runs, runtime, structure_review):
        monkeypatch.setattr(module, "settings", cfg)
    provider = UploadProvider()
    monkeypatch.setattr(single_scene_runner, "_default_provider_factory", lambda: provider)
    with TestClient(main.app) as client:
        yield client, provider, tmp_path
        assert single_scene_runner.drain_jobs(timeout=10)
    assert not analysis_runner._JOBS


def upload(client, text='林澈站在巷口。\n\n林澈说：“你来了。”'):
    project = client.post("/api/projects", json={"name": "真实上传链路测试"})
    assert project.status_code == 201
    pid = project.json()["id"]
    response = client.post(f"/api/projects/{pid}/sources", data={"text": text})
    assert response.status_code == 200, response.text
    return pid, response.json()


def start(client, pid):
    response = client.post(f"/api/projects/{pid}/runs/analyze")
    assert response.status_code == 201, response.text
    return response.json()["run_id"]


def settled(client, rid):
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        result = client.get(f"/api/runs/{rid}").json()
        if result["status"] != "RUNNING":
            return result
        time.sleep(0.01)
    pytest.fail("background run did not settle")


def no_artifacts(rid):
    with get_session() as session:
        state = load_run(session, rid)
        assert state.structure_artifact_id is None
        assert not session.scalars(select(Artifact).where(
            Artifact.project_id == state.project_id,
        )).all()


@pytest.mark.parametrize("review", [True, False])
def test_upload_to_persisted_results(env, review):
    client, provider, _ = env
    provider.review = review
    pid, source = upload(client)
    assert source["source_id"] == f"src:{pid}:001"
    assert source["source_id"] != source["document_id"]
    evidence = client.get(f"/api/projects/{pid}/sources/{source['source_id']}/spans")
    assert evidence.status_code == 200
    assert evidence.json()["spans"][0]["document_id"] == source["document_id"]
    rid = start(client, pid)
    status = settled(client, rid)
    assert status["status"] == ("WAITING_REVIEW" if review else "PENDING"), status
    assert status["phase"] == ("REVIEW" if review else "ADAPT")
    assert provider.calls == ["EXTRACT_STRUCTURE", "ATTRIBUTE_DIALOGUE"]
    assert client.post(f"/api/projects/{pid}/runs/analyze").status_code == 409
    snapshot = client.get(f"/api/runs/{rid}/structure").json()
    assert snapshot["source_id"] == source["source_id"]
    line = snapshot["structure"]["dialogues"][0]
    if review:
        assert client.post(f"/api/runs/{rid}/resume").status_code == 409
        accepted = client.post(f"/api/runs/{rid}/reviews/{line['id']}/accept", json={
            "decision_id": "decision:upload:1", "action": "CONFIRM",
            "expected_structure_artifact_id": snapshot["artifact_id"],
            "expected_speaker_id": line["speaker_id"],
        })
        assert accepted.status_code == 200, accepted.text
        assert accepted.json()["run_status"]["status"] == "PENDING"
    story = client.get(f"/api/runs/{rid}/structure").json()["structure"]
    provider.adapt_payload = {
        "source_scene_id": story["scenes"][0]["id"], "blocks": [{
            "block_type": "SCENE_HEADING", "text": "EXT. 巷口 - NIGHT",
            "source_span_ids": story["scenes"][0]["source_span_ids"],
            "transformation_type": "PARAPHRASE",
        }, *[{
            "block_type": "DIALOGUE", "line_id": line["id"], "speaker_id": line["speaker_id"],
            "text": line["text"], "confidence": line["confidence"],
            "source_span_ids": line["source_span_ids"], "transformation_type": "QUOTE",
        } for line in story["dialogues"]]],
    }
    assert client.post(f"/api/runs/{rid}/resume").status_code == 202
    final = settled(client, rid)
    assert final["status"] == "COMPLETED", final
    assert provider.calls == ["EXTRACT_STRUCTURE", "ATTRIBUTE_DIALOGUE", "ADAPT_SCENE"]
    results = client.get(f"/api/runs/{rid}/results").json()
    assert results["screenplay"]["content"]["scenes"]
    assert len(results["rolebooks"]) == 1
    assert results["validation"]["content"]["passed"]
    with get_session() as session:
        restored = load_run(session, rid)
        assert restored.screenplay_artifact_id == results["screenplay"]["artifact_id"]


def test_empty_scenes_never_calls_dialogue_or_publishes(env):
    client, provider, _ = env
    provider.scenes = 0
    pid, _ = upload(client)
    rid = start(client, pid)
    status = settled(client, rid)
    assert status["status"] == "FAILED"
    assert status["error"]["code"] == "VS1A_STRUCTURE_NORMALIZATION_FAILED"
    assert provider.calls == ["EXTRACT_STRUCTURE"]
    no_artifacts(rid)


@pytest.mark.parametrize("scenes", [1, 2])
def test_structure_review_pauses_and_continues_after_confirmation(env, scenes):
    client, provider, _ = env
    provider.character_confidence = 0.3
    provider.scenes = scenes
    pid, _ = upload(client)
    rid = start(client, pid)
    status = settled(client, rid)
    assert status["status"] == "WAITING_REVIEW"
    assert provider.calls == ["EXTRACT_STRUCTURE"]
    path = f"/api/runs/{rid}/structure-review"
    snapshot = client.get(path).json()
    target = snapshot["pending_review_ids"][0]
    version = {"expected_artifact_id": snapshot["artifact_id"],
               "expected_fingerprint": snapshot["fingerprint"]}
    assert client.post(path + "/continue", json=version).status_code == 409
    accepted = client.post(path + "/accept", json={**version, "decision_id": "confirm",
        "action": "CONFIRM", "review_id": target})
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["snapshot"]["raw"]["characters"][0]["confidence"] == 0.3
    assert provider.calls == ["EXTRACT_STRUCTURE"]
    assert client.post(f"/api/runs/{rid}/resume").status_code == 409
    snapshot = accepted.json()
    response = client.post(path + "/continue", json={"expected_artifact_id": snapshot["artifact_id"],
        "expected_fingerprint": snapshot["fingerprint"]})
    assert response.status_code == 202, response.text
    assert settled(client, rid)["phase"] == "REVIEW"  # dialogue review, not structure
    assert provider.calls == ["EXTRACT_STRUCTURE"] + ["ATTRIBUTE_DIALOGUE"] * scenes


@pytest.mark.parametrize("alias", [False, True])
def test_authored_structure_review_helper_uses_real_routes_without_model_calls(env, alias):
    from copy import deepcopy

    from scripts.acceptance_structure_review import exercise_structure_review, plan_structure_review

    client, provider, _ = env
    provider.alias_conflict = alias
    provider.character_confidence = 0.99 if alias else 0.3
    provider.review = False
    pid, _ = upload(client)
    rid = start(client, pid)
    assert settled(client, rid)["status"] == "WAITING_REVIEW"
    path = f"/api/runs/{rid}/structure-review"
    before = client.get(path).json()
    expected = {"scene_count": 1, "characters": ["林澈", "苏晚"] if alias else ["林澈"],
        "location": "巷口", "time_of_day": "NIGHT", "structure_review": {
            "basis": "SYNTHETIC_AUTHOR_CHOICE_NOT_SOURCE_INFERENCE",
            "kind": "alias" if alias else "low_confidence", "alias": "掌柜", "target": "林澈"}}
    invalid = deepcopy(expected)
    invalid["characters"] = ["非原文角色"]
    with pytest.raises(ValueError, match="frozen fixture"):
        exercise_structure_review(client, rid, invalid)
    assert client.get(path).json() == before
    unresolved = deepcopy(before)
    unresolved["unresolved"].append({"kind": "ENTITY_UNSURE", "mention": "未识别人物"})
    with pytest.raises(ValueError):
        plan_structure_review(unresolved, expected)
    report = exercise_structure_review(client, rid, expected)
    assert report["status"] == "PENDING" and report["source_and_confidence_preserved"]
    assert provider.calls == ["EXTRACT_STRUCTURE"]
    after = client.get(path).json()
    response = client.post(path + "/continue", json={"expected_artifact_id": after["artifact_id"],
        "expected_fingerprint": after["fingerprint"]})
    assert response.status_code == 202
    assert settled(client, rid)["phase"] == "ADAPT"
    assert provider.calls == ["EXTRACT_STRUCTURE", "ATTRIBUTE_DIALOGUE"]


@pytest.mark.parametrize("fail_dialogue", [False, True])
def test_alias_review_receipt_stale_and_continuation(env, fail_dialogue):
    client, provider, _ = env
    provider.alias_conflict = True
    provider.review = False
    pid, _ = upload(client)
    rid = start(client, pid)
    assert settled(client, rid)["status"] == "WAITING_REVIEW"
    path = f"/api/runs/{rid}/structure-review"
    snapshot = client.get(path).json()
    target = snapshot["structure"]["characters"][0]["id"]
    body = {"expected_artifact_id": snapshot["artifact_id"],
            "expected_fingerprint": snapshot["fingerprint"], "decision_id": "alias:1",
            "action": "RESOLVE_ALIAS", "alias": "掌柜", "target_character_id": target}
    invalid = client.post(path + "/accept", json={**body, "target_character_id": "foreign"})
    assert invalid.status_code == 422
    accepted = client.post(path + "/accept", json=body)
    assert accepted.status_code == 200, accepted.text
    current = accepted.json()
    assert current["structure"]["scenes"][0]["cast_ids"] == [target]
    assert current["pending_review_ids"] == []
    assert current["run_status"]["phase"] == "REVIEW"
    assert client.post(path + "/accept", json=body).json()["replayed"] is True
    assert client.post(path + "/accept", json={**body, "alias": "other"}).status_code == 409
    assert client.post(path + "/accept", json={**body, "decision_id": "alias:2"}).status_code == 409
    assert client.post(f"/api/runs/{rid}/resume").status_code == 409
    if fail_dialogue:
        provider.failure = RuntimeError("private failure")
    response = client.post(path + "/continue", json={"expected_artifact_id": current["artifact_id"],
        "expected_fingerprint": current["fingerprint"]})
    assert response.status_code == 202, response.text
    final = settled(client, rid)
    assert final["status"] == ("FAILED" if fail_dialogue else "PENDING"), final
    assert provider.calls == ["EXTRACT_STRUCTURE", "ATTRIBUTE_DIALOGUE"]
    assert client.post(path + "/continue", json={"expected_artifact_id": current["artifact_id"],
        "expected_fingerprint": current["fingerprint"]}).status_code in {404, 409}
    results = client.get(f"/api/runs/{rid}/results").json()
    assert results["screenplay"] is None
    assert results["rolebooks"] == []


@pytest.mark.parametrize("failure", ["commit", "existing_file", "stale"])
def test_structure_decision_failure_rolls_back_only_owned_files(env, monkeypatch, failure):
    from sqlalchemy.orm import Session

    from packages.storage.single_scene_runtime import ClaimStaleError

    client, provider, root = env
    provider.alias_conflict = True
    pid, _ = upload(client)
    rid = start(client, pid)
    settled(client, rid)
    path = f"/api/runs/{rid}/structure-review"
    snapshot = client.get(path).json()
    directory = root / "data" / pid / "artifacts" / "structure"
    original_files = {p.name: p.read_bytes() for p in directory.iterdir()}
    original_commit = Session.commit
    if failure == "commit":
        def broken_commit(self):
            raise RuntimeError("private database failure")
        monkeypatch.setattr(Session, "commit", broken_commit)
    elif failure == "existing_file":
        (directory / "v2.review.json").write_text("existing unrelated orphan", encoding="utf-8")
        original_files["v2.review.json"] = b"existing unrelated orphan"
    else:
        def stale(*args, **kwargs):
            raise ClaimStaleError("newer checkpoint")
        monkeypatch.setattr("packages.storage.analysis.conditional_write_checkpoint", stale)
    response = client.post(path + "/accept", json={
        "expected_artifact_id": snapshot["artifact_id"], "expected_fingerprint": snapshot["fingerprint"],
        "decision_id": "failure", "action": "RESOLVE_ALIAS", "alias": "掌柜",
        "target_character_id": snapshot["structure"]["characters"][0]["id"],
    })
    monkeypatch.setattr(Session, "commit", original_commit)
    assert response.status_code == (409 if failure == "stale" else 500), response.text
    assert "private" not in response.text
    assert client.get(path).json() == snapshot
    assert {p.name: p.read_bytes() for p in directory.iterdir()} == original_files
    assert provider.calls == ["EXTRACT_STRUCTURE"]


def test_structure_continue_duplicate_and_dispatch_failure(env, monkeypatch):
    client, provider, _ = env
    provider.character_confidence = 0.2
    pid, _ = upload(client)
    rid = start(client, pid)
    settled(client, rid)
    path = f"/api/runs/{rid}/structure-review"
    snapshot = client.get(path).json()
    accepted = client.post(path + "/accept", json={"expected_artifact_id": snapshot["artifact_id"],
        "expected_fingerprint": snapshot["fingerprint"], "decision_id": "low", "action": "CONFIRM",
        "review_id": snapshot["pending_review_ids"][0]}).json()
    body = {"expected_artifact_id": accepted["artifact_id"], "expected_fingerprint": accepted["fingerprint"]}
    def no_dispatch(**kwargs):
        raise RuntimeError("private dispatch failure")
    monkeypatch.setattr(analysis_runner, "spawn_analysis_job", no_dispatch)
    assert client.post(path + "/continue", json=body).status_code == 500
    assert client.get(f"/api/runs/{rid}").json()["status"] == "FAILED"
    assert client.post(path + "/continue", json=body).status_code == 409
    assert provider.calls == ["EXTRACT_STRUCTURE"]


@pytest.mark.parametrize("field", ["run_id", "source_id", "project_id"])
def test_corrupt_review_binding_never_dispatches(env, field):
    client, provider, root = env
    provider.character_confidence = 0.2
    pid, _ = upload(client)
    rid = start(client, pid)
    settled(client, rid)
    path = f"/api/runs/{rid}/structure-review"
    original = client.get(path).json()
    file = root / "data" / pid / "artifacts" / "structure" / "v1.review.json"
    payload = json.loads(file.read_text("utf-8"))
    if field == "project_id":
        payload["snapshot"][field] = "other"
    else:
        payload[field] = "other"
    file.write_text(json.dumps(payload), encoding="utf-8")
    assert client.get(path).status_code == 500
    assert client.post(path + "/continue", json={"expected_artifact_id": original["artifact_id"],
        "expected_fingerprint": original["fingerprint"]}).status_code == 500
    assert provider.calls == ["EXTRACT_STRUCTURE"]


@pytest.mark.parametrize("failure_stage", [None, "ATTRIBUTE_DIALOGUE", "ADAPT_SCENE"])
@pytest.mark.parametrize("review", [False, True])
def test_multi_scene_upload_review_resume(env, monkeypatch, failure_stage, review):
    client, _, _ = env

    class MultiProvider(UploadProvider):
        async def generate_json(self, **kwargs):
            stage = kwargs["stage"]
            if stage == failure_stage and self.calls.count(stage) == 1:
                self.calls.append(stage)
                raise RuntimeError("private provider failure")
            if stage == "ADAPT_SCENE":
                self.adapt_payload = self.outputs[self.calls.count(stage)]
            return await super().generate_json(**kwargs)

    provider = MultiProvider()
    provider.scenes = 2
    provider.review = review
    monkeypatch.setattr(single_scene_runner, "_default_provider_factory", lambda: provider)
    # Deliberate repeated text: separate scene/line IDs must survive end to end.
    pid, _ = upload(client, '林澈在巷口说：“你来了。”\n\n林澈走到门口，又说：“你来了。”')
    rid = start(client, pid)
    status = settled(client, rid)
    assert provider.calls == ["EXTRACT_STRUCTURE", "ATTRIBUTE_DIALOGUE", "ATTRIBUTE_DIALOGUE"]
    if failure_stage == "ATTRIBUTE_DIALOGUE":
        assert status["status"] == "FAILED"
        no_artifacts(rid)
        return
    assert status["status"] == ("WAITING_REVIEW" if review else "PENDING"), status
    snapshot = client.get(f"/api/runs/{rid}/structure").json()
    story = snapshot["structure"]
    assert len(story["scenes"]) == len(story["dialogues"]) == 2
    assert len({line["id"] for line in story["dialogues"]}) == 2
    assert len({line["speaker_id"] for line in story["dialogues"]}) == 1
    if review:
        for index, line in enumerate(story["dialogues"]):
            # Even after approving the first scene, the second blocks all ADAPT.
            assert client.post(f"/api/runs/{rid}/resume").status_code == 409
            snapshot = client.get(f"/api/runs/{rid}/structure").json()
            accepted = client.post(f"/api/runs/{rid}/reviews/{line['id']}/accept", json={
                "decision_id": f"decision:multi:{index}", "action": "CONFIRM",
                "expected_structure_artifact_id": snapshot["artifact_id"],
                "expected_speaker_id": line["speaker_id"],
            })
            assert accepted.status_code == 200, accepted.text
        story = client.get(f"/api/runs/{rid}/structure").json()["structure"]
    provider.outputs = [{
        "source_scene_id": scene["id"], "blocks": [{
            "block_type": "SCENE_HEADING", "text": "EXT. 巷口 - NIGHT",
            "source_span_ids": scene["source_span_ids"], "transformation_type": "PARAPHRASE",
        }, *[{
            "block_type": "DIALOGUE", "line_id": line["id"], "speaker_id": line["speaker_id"],
            "text": line["text"], "confidence": line["confidence"],
            "source_span_ids": line["source_span_ids"], "transformation_type": "QUOTE",
        } for line in story["dialogues"] if line["scene_id"] == scene["id"]]],
    } for scene in story["scenes"]]
    assert client.post(f"/api/runs/{rid}/resume").status_code == 202
    final = settled(client, rid)
    assert provider.calls[-2:] == ["ADAPT_SCENE", "ADAPT_SCENE"]
    results = client.get(f"/api/runs/{rid}/results").json()
    if failure_stage == "ADAPT_SCENE":
        assert final["status"] == "FAILED", final
        assert results["screenplay"] is None and results["rolebooks"] == []
        assert results["validation"] is None
        with get_session() as session:
            assert all(a.type == "structure" for a in session.scalars(
                select(Artifact).where(Artifact.project_id == pid)))
        return
    assert final["status"] == "COMPLETED", final
    scenes = results["screenplay"]["content"]["scenes"]
    assert [scene["source_scene_id"] for scene in scenes] == [s["id"] for s in story["scenes"]]
    assert [b["line_id"] for s in scenes for b in s["blocks"] if b["block_type"] == "DIALOGUE"] == [
        line["id"] for line in story["dialogues"]]
    assert len(results["rolebooks"]) == 1
    assert results["validation"]["content"]["passed"]
    with get_session() as session:
        assert load_run(session, rid).screenplay_artifact_id == results["screenplay"]["artifact_id"]


def test_overlapping_analysis_stops_before_dialogue(env, monkeypatch):
    client, _, _ = env

    class OverlappingProvider(UploadProvider):
        async def generate_json(self, **kwargs):
            result = await super().generate_json(**kwargs)
            if kwargs["stage"] == "EXTRACT_STRUCTURE":
                result.scenes.append(result.scenes[0].model_copy(deep=True))
            return result

    provider = OverlappingProvider()
    provider.review = False
    monkeypatch.setattr(single_scene_runner, "_default_provider_factory", lambda: provider)
    pid, _ = upload(client)
    rid = start(client, pid)
    status = settled(client, rid)
    assert status["error"]["code"] == "VS1A_STRUCTURE_NORMALIZATION_FAILED"
    assert provider.calls == ["EXTRACT_STRUCTURE"]
    no_artifacts(rid)


def test_source_speaker_conflict_requires_review_before_any_adapt(env, monkeypatch):
    client, _provider, _ = env

    class ConflictProvider(UploadProvider):
        async def generate_json(self, **kwargs):
            result = await super().generate_json(**kwargs)
            if kwargs["stage"] == "EXTRACT_STRUCTURE":
                result.characters.append(result.characters[0].model_copy(update={"mention": "苏晚"}))
                result.scenes[0].cast_mentions.append("苏晚")
            return result

    provider = ConflictProvider()
    provider.review = False  # High confidence, legal but wrong cast ID.
    monkeypatch.setattr(single_scene_runner, "_default_provider_factory", lambda: provider)
    pid, _source = upload(client, '林澈和苏晚站在巷口。\n\n“你来了。”苏晚说。')
    rid = start(client, pid)
    status = settled(client, rid)
    assert (status["phase"], status["status"]) == ("REVIEW", "WAITING_REVIEW")
    snapshot = client.get(f"/api/runs/{rid}/structure").json()
    story = snapshot["structure"]
    line = story["dialogues"][0]
    assert line["confidence"] == 0.99 and line["review_status"] == "PENDING"
    assert line["speaker_id"] == story["characters"][0]["id"]  # Never silently fixed.
    assert client.post(f"/api/runs/{rid}/resume").status_code == 409
    assert provider.calls == ["EXTRACT_STRUCTURE", "ATTRIBUTE_DIALOGUE"]
    with get_session() as session:
        assert load_run(session, rid).pending_review_ids == [line["id"]]
        assert [a.type for a in session.scalars(select(Artifact).where(Artifact.project_id == pid))] == ["structure"]
    results = client.get(f"/api/runs/{rid}/results").json()
    assert results["screenplay"] is None and results["rolebooks"] == [] and results["validation"] is None

    target = story["characters"][1]["id"]
    accepted = client.post(f"/api/runs/{rid}/reviews/{line['id']}/accept", json={
        "decision_id": "decision:source-conflict:1", "action": "REASSIGN_SPEAKER",
        "expected_structure_artifact_id": snapshot["artifact_id"],
        "expected_speaker_id": line["speaker_id"], "to_character_id": target,
    })
    assert accepted.status_code == 200, accepted.text
    corrected = client.get(f"/api/runs/{rid}/structure").json()["structure"]["dialogues"][0]
    assert corrected["speaker_id"] == target and corrected["review_status"] == "APPROVED"
    assert corrected["confidence"] == 0.99
    assert accepted.json()["run_status"]["status"] == "PENDING"
    provider.adapt_payload = {"source_scene_id": story["scenes"][0]["id"], "blocks": [
        {"block_type": "SCENE_HEADING", "text": "EXT. 巷口 - NIGHT",
         "source_span_ids": story["scenes"][0]["source_span_ids"], "transformation_type": "PARAPHRASE"},
        {"block_type": "DIALOGUE", "text": corrected["text"], "line_id": corrected["id"],
         "speaker_id": target, "confidence": corrected["confidence"],
         "source_span_ids": corrected["source_span_ids"], "transformation_type": "QUOTE"},
    ]}
    assert client.post(f"/api/runs/{rid}/resume").status_code == 202
    assert settled(client, rid)["status"] == "COMPLETED"
    assert provider.calls == ["EXTRACT_STRUCTURE", "ATTRIBUTE_DIALOGUE", "ADAPT_SCENE"]


def test_provider_error_is_safe_and_retry_can_create_new_run(env):
    client, provider, _ = env
    provider.failure = RuntimeError("secret-api-key PRIVATE_SOURCE_TEXT")
    pid, _ = upload(client)
    rid = start(client, pid)
    status = settled(client, rid)
    assert status["status"] == "FAILED"
    assert "secret-api-key" not in json.dumps(status)
    assert "PRIVATE_SOURCE_TEXT" not in json.dumps(status)
    no_artifacts(rid)
    provider.failure = None
    retry = start(client, pid)
    assert retry != rid
    assert settled(client, retry)["status"] == "WAITING_REVIEW"


@pytest.mark.parametrize("text", ["第一章 相遇\n\n你好。\n\n第二章 离开\n\n再见。", None])
def test_invalid_source_rejected_before_provider(env, text):
    client, provider, _ = env
    pid, source = upload(client, text) if text else upload(client)
    if text is None:
        with get_session() as session:
            row = session.get(SourceDocument, source["source_id"])
            Path(row.text_path.replace("normalized.txt", "spans.json")).write_text("[]")
    rid = start(client, pid)
    status = settled(client, rid)
    assert status["status"] == "FAILED"
    assert provider.calls == []
    no_artifacts(rid)


def test_dispatch_failure_marks_failed(env, monkeypatch):
    client, provider, _ = env
    def fail(**kwargs):
        raise RuntimeError("dispatch secret")
    monkeypatch.setattr(analysis_runner, "spawn_analysis_job", fail)
    pid, _ = upload(client)
    response = client.post(f"/api/projects/{pid}/runs/analyze")
    assert response.status_code == 500
    assert "secret" not in response.text
    with get_session() as session:
        row = session.scalar(select(AgentRun).where(AgentRun.project_id == pid))
        assert row.status == "FAILED"
        assert "ANALYZE_DISPATCH_FAILED" in row.error
    assert provider.calls == []


def test_shutdown_cancels_analysis_without_publishing(env):
    client, provider, _ = env
    provider.block = True
    pid, _ = upload(client)
    rid = start(client, pid)
    client.portal.call(analysis_runner.cancel_analysis_jobs)
    status = settled(client, rid)
    assert status["status"] == "FAILED"
    assert status["error"]["code"] == "ANALYZE_CANCELLED"
    no_artifacts(rid)


def test_publication_collision_does_not_overwrite_or_index_existing_file(env):
    client, _provider, tmp_path = env
    pid, _ = upload(client)
    destination = tmp_path / "data" / pid / "artifacts" / "structure" / "v1.json"
    destination.parent.mkdir(parents=True)
    destination.write_text("existing orphan must survive", encoding="utf-8")
    rid = start(client, pid)
    assert settled(client, rid)["error"]["code"] == "ANALYZE_PUBLISH_FAILED"
    assert destination.read_text("utf-8") == "existing orphan must survive"
    assert list(destination.parent.iterdir()) == [destination]
    no_artifacts(rid)


def test_missing_provider_configuration_is_not_a_fake_success(env, monkeypatch):
    client, provider, _ = env

    def unavailable():
        raise RuntimeError("provider configuration secret")

    monkeypatch.setattr(single_scene_runner, "_default_provider_factory", unavailable)
    pid, _ = upload(client)
    rid = start(client, pid)
    status = settled(client, rid)
    assert status["error"]["code"] == "ANALYZE_PROVIDER_UNAVAILABLE"
    assert "secret" not in json.dumps(status)
    assert provider.calls == []
    no_artifacts(rid)


def test_shutdown_before_coroutine_starts_still_marks_failed(env, monkeypatch):
    client, provider, tmp_path = env
    spawn = analysis_runner.spawn_analysis_job
    monkeypatch.setattr(analysis_runner, "spawn_analysis_job", lambda **kwargs: None)
    pid, _ = upload(client)
    rid = start(client, pid)
    with get_session() as session:
        state = load_run(session, rid)

    async def cancel_before_start():
        spawn(state=state, data_dir=str(tmp_path / "data"))
        await analysis_runner.cancel_analysis_jobs()

    client.portal.call(cancel_before_start)
    assert settled(client, rid)["error"]["code"] == "ANALYZE_CANCELLED"
    assert provider.calls == []
    no_artifacts(rid)


def test_publication_commit_failure_rolls_back_index_checkpoint_and_file(env, monkeypatch):
    client, _provider, tmp_path = env
    publish = analysis_runner.publish_analysis

    def failed_commit(session, **kwargs):
        def fail():
            raise RuntimeError("injected commit failure")
        monkeypatch.setattr(session, "commit", fail)
        publish(session, **kwargs)

    monkeypatch.setattr(analysis_runner, "publish_analysis", failed_commit)
    pid, _ = upload(client)
    rid = start(client, pid)
    assert settled(client, rid)["error"]["code"] == "ANALYZE_PUBLISH_FAILED"
    no_artifacts(rid)
    assert list((tmp_path / "data" / pid / "artifacts" / "structure").iterdir()) == []


def test_stale_analysis_cannot_publish_or_overwrite_newer_checkpoint(env, monkeypatch):
    from packages.agent import AgentError, RunLifecycleStatus
    from packages.domain import Phase
    from packages.storage.runs import persist_run

    client, _provider, _ = env
    publish = analysis_runner.publish_analysis

    def superseded(session, **kwargs):
        newer = kwargs["original"].model_copy(update={
            "lifecycle_status": RunLifecycleStatus.FAILED, "progress": 0.123,
            "errors": [AgentError(code="SUPERSEDED", message="New owner", phase=Phase.ANALYZE)],
        })
        persist_run(session, newer)
        publish(session, **kwargs)

    monkeypatch.setattr(analysis_runner, "publish_analysis", superseded)
    pid, _ = upload(client)
    rid = start(client, pid)
    status = settled(client, rid)
    assert status["status"] == "FAILED"
    assert status["progress"] == 0.123
    no_artifacts(rid)
