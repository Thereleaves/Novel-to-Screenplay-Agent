"""A-owned offline joint acceptance over C's HTTP/persistence and A/B contracts.

The test invokes VS1B explicitly AFTER HTTP resume. It does not imply that the
production endpoint schedules a Provider, publishes results atomically, or
finishes a whole project. All source text is synthetic; no real LLM is used.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from apps.api import single_scene_runner
from apps.api.main import app
from apps.api.routers.runtime import RunResultsResponse
from packages.agent import AgentState, run_vs1b_one_scene
from packages.agent.validation import (
    derive_rolebook,
    validate_evidence_integrity,
    validate_references,
    validate_rolebook_consistency,
)
from packages.agent.vs1b import VS1BExecutionError
from packages.domain import CanonicalScreenplay, SourceSpan, StoryStructure
from packages.infra import MockProvider
from packages.storage.artifacts import read_artifact, save_artifact
from packages.storage.models import Artifact, ReviewDecisionReceipt, SourceDocument
from packages.storage.runs import load_run, persist_run
from tests import test_runtime_api
from tests.test_review_acceptance_storage import REVIEW_ID

runtime_env = test_runtime_api.runtime_env

RUN_ID = "run:proj_demo:0001"
SCENE_ID = "scene:proj_demo:0001"
CHAR_ONE = "char:proj_demo:0001"
CHAR_TWO = "char:proj_demo:0002"
NARRATOR_ID = "line:scene:proj_demo:0001:0003"
INNER_ID = "line:scene:proj_demo:0001:0004"


class RecordingProvider(MockProvider):
    """Record actual logical calls without recording messages or source text."""

    def __init__(self, payload):
        super().__init__({"ADAPT_SCENE": payload})
        self.calls = 0

    async def generate_json(self, **kwargs):
        self.calls += 1
        assert kwargs["stage"] == "ADAPT_SCENE"
        return await super().generate_json(**kwargs)


@pytest.fixture(autouse=True)
def _no_production_dispatch(monkeypatch):
    """屏蔽 C 的生产后台派发，保留本文件"显式调用 VS1B"的原始范围。

    C 的集成 PR 之后 ``POST /api/runs/{run_id}/resume`` 会真的派发生成任务：
    无 ``DEEPSEEK_API_KEY`` 时任务安全失败并把 checkpoint 写为 FAILED，与本
    文件"显式调用 VS1B 前后 checkpoint 不变"的断言竞争（非确定性失败）。
    本文件仍按 A 的原始范围工作——resume 只验证 HTTP/持久化契约（202 →
    RUNNING → 重复 409），VS1B 由用例显式驱动；生产调度与原子发布由 C 的
    ``tests/integration/test_single_scene_runtime_chain.py`` 覆盖。
    """
    monkeypatch.setattr(
        single_scene_runner, "spawn_execution_job", lambda **_kwargs: True
    )


@pytest.fixture
def joint_env(runtime_env):
    env = runtime_env
    data = env["structure"].model_dump(mode="json")
    spans = [SourceSpan(
        id="src:doc:0:0", document_id="doc", chapter_index=0, paragraph_index=0,
        original_text="你来了。", normalized_text="你来了。",
    )]
    for index, (line_id, kind, text) in enumerate([
        (NARRATOR_ID, "NARRATOR", "巷口的灯还亮着。"),
        (INNER_ID, "INNER_VOICE", "他心想，也许还能赶上。"),
    ], start=1):
        span = SourceSpan(
            id=f"src:doc:0:{index}", document_id="doc", chapter_index=0,
            paragraph_index=index, original_text=text, normalized_text=text,
        )
        spans.append(span)
        data["scenes"][0]["source_span_ids"].append(span.id)
        data["dialogues"].append({
            "id": line_id, "scene_id": SCENE_ID, "speaker_id": None,
            "speaker_type": kind, "text": text, "confidence": 0.8,
            "source_span_ids": [span.id], "evidence_level": "E1",
            "review_status": "NOT_REQUIRED",
        })
    story = StoryStructure.model_validate(data)
    with Session(env["engine"]) as session:
        artifact = save_artifact(
            session, project_id="proj_demo", artifact_type="structure", data=story,
            data_dir=env["data_dir"],
        )
        state = AgentState.model_validate({
            **env["state"].model_dump(mode="python"),
            "structure_artifact_id": artifact.id,
            "screenplay_artifact_id": "screenplay:proj_demo:stale",
            "rolebook_artifact_ids": ["rolebook:proj_demo:stale"],
        })
        persist_run(session, state)
        source = session.get(SourceDocument, "source:proj_demo:001")
        Path(source.text_path).with_name("spans.json").write_text(
            json.dumps([span.model_dump(mode="json") for span in spans], ensure_ascii=False),
            encoding="utf-8",
        )
    return {**env, "state": state, "structure": story, "spans": spans}


def _accept_and_resume(env, client, action):
    payload = {
        "decision_id": f"decision:joint:{action}",
        "expected_structure_artifact_id": env["state"].structure_artifact_id,
        "expected_speaker_id": CHAR_TWO,
        "action": action,
    }
    if action == "REASSIGN_SPEAKER":
        payload["to_character_id"] = CHAR_ONE
    url = f"/api/runs/{RUN_ID}/reviews/{REVIEW_ID}/accept"
    accepted = client.post(url, json=payload)
    assert accepted.status_code == 200, accepted.text
    body = accepted.json()
    assert body["run_status"]["phase"] == "ADAPT"
    assert body["run_status"]["status"] == "PENDING"
    assert set(body["stale_artifact_ids"]) == {
        "screenplay:proj_demo:stale", "rolebook:proj_demo:stale",
    }
    replay = client.post(url, json=payload)
    assert replay.status_code == 200
    assert replay.json() == {**body, "replayed": True}
    with Session(env["engine"]) as session:
        receipts = session.scalars(select(ReviewDecisionReceipt)).all()
        assert len(receipts) == 1
        versions = session.scalars(select(Artifact).where(Artifact.type == "structure")).all()
        assert len(versions) == 3  # seed v1, mixed fixture v2, exactly one accepted v3
    cleared = client.get(f"/api/runs/{RUN_ID}/results").json()
    assert cleared["screenplay"] is None
    assert cleared["rolebooks"] == []
    assert cleared["validation"] is None
    resumed = client.post(f"/api/runs/{RUN_ID}/resume")
    assert resumed.status_code == 202
    assert resumed.json()["run_status"]["status"] == "RUNNING"
    duplicate = client.post(f"/api/runs/{RUN_ID}/resume")
    assert duplicate.status_code == 409  # sequential duplicate, not a concurrency proof
    with Session(env["engine"]) as session:
        state = load_run(session, RUN_ID)
        _, content = read_artifact(session, artifact_id=state.structure_artifact_id)
    return state, StoryStructure.model_validate(content)


def _raw_scene(story):
    return {
        "source_scene_id": SCENE_ID,
        "blocks": [{
            "block_type": "SCENE_HEADING", "text": "EXT. 巷口 - NIGHT",
            "source_span_ids": ["src:doc:0:0"], "transformation_type": "PARAPHRASE",
        }, *[{
            "block_type": "DIALOGUE" if line.speaker_id is not None else "ACTION",
            "line_id": line.id, "speaker_id": line.speaker_id, "text": line.text,
            "confidence": line.confidence, "source_span_ids": line.source_span_ids,
            "transformation_type": "QUOTE",
        } for line in story.dialogues]],
    }


@pytest.mark.parametrize("action", ["CONFIRM", "REASSIGN_SPEAKER"])
def test_review_to_one_scene_rolebooks_and_http_results(joint_env, action):
    env = joint_env
    with TestClient(app) as client:
        spans_response = client.get(
            "/api/projects/proj_demo/sources/source:proj_demo:001/spans",
        )
        assert spans_response.status_code == 200
        spans = [SourceSpan.model_validate(item) for item in spans_response.json()["spans"]]
        state, story = _accept_and_resume(env, client, action)
        reviewed = story.dialogues[0]
        expected_speaker = CHAR_ONE if action == "REASSIGN_SPEAKER" else CHAR_TWO
        assert reviewed.speaker_id == expected_speaker
        # Review acceptance approves the corrected line; it does not inflate confidence.
        assert reviewed.review_status.value == "APPROVED"
        assert reviewed.confidence == env["structure"].dialogues[0].confidence
        assert reviewed.source_span_ids == env["structure"].dialogues[0].source_span_ids
        provider = RecordingProvider(_raw_scene(story))
        # Explicit test harness invocation: production HTTP resume does NOT do this.
        result = asyncio.run(run_vs1b_one_scene(
            provider, story, spans, scene_id=SCENE_ID, state=state, target_format="short_drama",
        ))
        assert result.task_status == "SUCCEEDED"
        assert result.logical_calls == provider.calls == 1
        screenplay = CanonicalScreenplay(
            id="screenplay:proj_demo", project_id="proj_demo", scenes=[result.screenplay_scene],
        )
        blocks = {block.line_id: block for block in screenplay.scenes[0].blocks if block.line_id}
        assert set(blocks) == {REVIEW_ID, NARRATOR_ID, INNER_ID}
        for line_id in (NARRATOR_ID, INNER_ID):
            assert blocks[line_id].block_type.value == "ACTION"
            assert blocks[line_id].speaker_id is None
        rolebooks = [derive_rolebook(screenplay, character.id) for character in story.characters]
        all_refs = [line.line_id for rb in rolebooks for scene in rb.scenes for line in scene.core.lines]
        assert all_refs == [REVIEW_ID]  # neither narration nor inner voice enters a Rolebook
        assert next(rb for rb in rolebooks if rb.scenes).character_id == expected_speaker
        assert validate_references(
            source_spans=spans, structure=story, screenplay=screenplay, rolebooks=rolebooks,
        ).passed
        assert validate_evidence_integrity(
            source_spans=spans, structure=story, screenplay=screenplay,
        ).passed
        assert validate_rolebook_consistency(screenplay=screenplay, rolebooks=rolebooks).passed
        # Test-only sequential publication; not a production transaction/scheduler.
        with Session(env["engine"]) as session:
            saved_screenplay = save_artifact(
                session, project_id="proj_demo", artifact_type="screenplay", data=screenplay,
                data_dir=env["data_dir"],
            )
            saved_rolebooks = [save_artifact(
                session, project_id="proj_demo", artifact_type="rolebook", data=rb,
                data_dir=env["data_dir"],
            ) for rb in rolebooks]
            updated = AgentState.model_validate({
                **result.state.model_dump(mode="python"), "phase": "VERIFY",
                "screenplay_artifact_id": saved_screenplay.id,
                "rolebook_artifact_ids": [artifact.id for artifact in saved_rolebooks],
            })
            persist_run(session, updated)
        response = client.get(f"/api/runs/{RUN_ID}/results")
        assert response.status_code == 200, response.text
        loaded = RunResultsResponse.model_validate(response.json())
        assert loaded.screenplay.content == screenplay
        assert [envelope.content for envelope in loaded.rolebooks] == rolebooks
        assert loaded.run_status.phase.value == "VERIFY"
        assert loaded.run_status.status.value == "RUNNING"  # never claim whole-project completion
        assert loaded.validation is None  # no persisted validation pointer in current AgentState


def test_bad_quote_does_not_publish_results_or_change_checkpoint(joint_env):
    env = joint_env
    with TestClient(app) as client:
        state, story = _accept_and_resume(env, client, "CONFIRM")
        raw = _raw_scene(story)
        raw["blocks"][1]["text"] = "伪造的台词。"
        provider = RecordingProvider(raw)
        with pytest.raises(VS1BExecutionError) as error:
            asyncio.run(run_vs1b_one_scene(
                provider, story, env["spans"], scene_id=SCENE_ID,
                state=state, target_format="short_drama",
            ))
        assert error.value.code == "VS1B_NORMALIZATION_FAILED"
        assert provider.calls == 1
        with Session(env["engine"]) as session:
            assert load_run(session, RUN_ID) == state
            assert session.scalars(select(Artifact).where(Artifact.type == "screenplay")).all() == []
        results = client.get(f"/api/runs/{RUN_ID}/results").json()
        assert results["screenplay"] is None
        assert results["rolebooks"] == []


def test_pending_review_blocks_http_resume_and_provider(runtime_env):
    env = runtime_env
    with TestClient(app) as client:
        response = client.post(f"/api/runs/{RUN_ID}/resume")
        assert response.status_code == 409
        assert response.json()["detail"]["code"] == "REVIEWS_OUTSTANDING"
    provider = RecordingProvider(_raw_scene(env["structure"]))
    result = asyncio.run(run_vs1b_one_scene(
        provider, env["structure"], [SourceSpan(
            id="src:doc:0:0", document_id="doc", chapter_index=0, paragraph_index=0,
            original_text="你来了。", normalized_text="你来了。",
        )], scene_id=SCENE_ID, state=env["state"], target_format="short_drama",
    ))
    assert result.task_status == "NOT_RUN"
    assert result.logical_calls == provider.calls == 0
    with Session(env["engine"]) as session:
        assert load_run(session, RUN_ID) == env["state"]


@pytest.mark.parametrize("target", ["char:proj_demo:9999", "char:another_project:0001"])
def test_invalid_reassignment_does_not_persist(joint_env, target):
    env = joint_env
    with TestClient(app) as client:
        response = client.post(f"/api/runs/{RUN_ID}/reviews/{REVIEW_ID}/accept", json={
            "decision_id": "decision:joint:invalid",
            "expected_structure_artifact_id": env["state"].structure_artifact_id,
            "expected_speaker_id": CHAR_TWO,
            "action": "REASSIGN_SPEAKER",
            "to_character_id": target,
        })
        assert response.status_code == 422, response.text
    with Session(env["engine"]) as session:
        assert load_run(session, RUN_ID) == env["state"]
        assert session.scalars(select(ReviewDecisionReceipt)).all() == []
        assert len(session.scalars(select(Artifact).where(Artifact.type == "structure")).all()) == 2


@pytest.mark.parametrize("decision_id", ["", " ", " decision:joint:padded "])
@pytest.mark.parametrize("action", ["CONFIRM", "REASSIGN_SPEAKER"])
def test_invalid_decision_id_is_422_without_writes(joint_env, decision_id, action):
    env = joint_env
    payload = {
        "decision_id": decision_id,
        "expected_structure_artifact_id": env["state"].structure_artifact_id,
        "expected_speaker_id": CHAR_TWO,
        "action": action,
    }
    if action == "REASSIGN_SPEAKER":
        payload["to_character_id"] = CHAR_ONE
    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.post(f"/api/runs/{RUN_ID}/reviews/{REVIEW_ID}/accept", json=payload)
        assert response.status_code == 422, response.text
    with Session(env["engine"]) as session:
        assert load_run(session, RUN_ID) == env["state"]
        assert session.scalars(select(ReviewDecisionReceipt)).all() == []
