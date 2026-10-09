"""A candidate seam against merged C HTTP contracts, NOT production scheduling.

The test explicitly invokes A after resume and never publishes its candidate.
C must separately test automatic HTTP-triggered execution and atomic storage.
"""

import asyncio

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from apps.api.main import app
from apps.api.routers.runtime import RunResultsResponse, StructureSnapshotResponse
from packages.agent import SingleSceneExecutionResult, execute_single_scene
from packages.domain import Phase, SourceSpan
from packages.storage.models import Artifact
from packages.storage.runs import load_run
from tests import test_runtime_api
from tests.integration import test_runtime_single_scene_acceptance as joint

runtime_env = test_runtime_api.runtime_env
joint_env = joint.joint_env


@pytest.fixture(autouse=True)
def _no_production_dispatch(monkeypatch):
    """屏蔽 C 的生产后台派发，保留本文件"显式调用 A 入口"的原始范围。

    本文件按 A 的声明只验证候选接缝（resume 后手动调用 execute_single_scene、
    无发布副作用）；C 的 resume 现已真派发生成任务，与"checkpoint 不变"断言
    竞争。自动触发与原子发布由
    ``tests/integration/test_single_scene_runtime_chain.py`` 单独覆盖。
    """
    monkeypatch.setattr(
        joint.single_scene_runner, "spawn_execution_job", lambda **_kwargs: True
    )


def _artifact_ids(engine):
    with Session(engine) as session:
        return set(session.scalars(select(Artifact.id)).all())


@pytest.mark.parametrize("action", ["CONFIRM", "REASSIGN_SPEAKER"])
def test_current_http_checkpoint_can_feed_candidate_without_publishing(joint_env, action):
    env = joint_env
    with TestClient(app) as client:
        claimed, _ = joint._accept_and_resume(env, client, action)
        snapshot = StructureSnapshotResponse.model_validate(
            client.get(f"/api/runs/{joint.RUN_ID}/structure").json(),
        )
        spans = [
            SourceSpan.model_validate(item)
            for item in client.get(
                "/api/projects/proj_demo/sources/source:proj_demo:001/spans",
            ).json()["spans"]
        ]
        before_ids = _artifact_ids(env["engine"])
        provider = joint.RecordingProvider(joint._raw_scene(snapshot.structure))

        result = asyncio.run(
            execute_single_scene(
                provider,
                snapshot.structure,
                spans,
                state=claimed,
                structure_artifact_id=snapshot.artifact_id,
                scene_id=joint.SCENE_ID,
                target_format="short_drama",
            )
        )
        assert result.outcome == "READY_TO_PUBLISH"
        assert result.state.phase is Phase.VERIFY
        assert result.logical_calls == provider.calls == 1
        assert result.candidate.structure_artifact_id == snapshot.artifact_id
        expected_speaker = joint.CHAR_ONE if action == "REASSIGN_SPEAKER" else joint.CHAR_TWO
        assert [book.character_id for book in result.candidate.rolebooks] == [expected_speaker]
        assert result.candidate.validation.passed
        assert SingleSceneExecutionResult.model_validate_json(result.model_dump_json()) == result

        # The A entry does not modify C's checkpoint, index, or HTTP result visibility.
        with Session(env["engine"]) as session:
            assert load_run(session, joint.RUN_ID) == claimed
        assert _artifact_ids(env["engine"]) == before_ids
        results = RunResultsResponse.model_validate(
            client.get(f"/api/runs/{joint.RUN_ID}/results").json(),
        )
        assert results.run_status.phase is Phase.ADAPT
        assert results.run_status.status.value == "RUNNING"
        assert results.screenplay is None and results.rolebooks == []
        assert results.validation is None


@pytest.mark.parametrize("failure", ["version", "quote"])
def test_candidate_failure_does_not_mutate_merged_c_checkpoint(joint_env, failure):
    env = joint_env
    with TestClient(app) as client:
        claimed, structure = joint._accept_and_resume(env, client, "CONFIRM")
        raw = joint._raw_scene(structure)
        version = claimed.structure_artifact_id
        if failure == "version":
            version = "structure:proj_demo:wrong-version"
        else:
            raw["blocks"][1]["text"] = "篡改原台词。"
        provider = joint.RecordingProvider(raw)
        before_ids = _artifact_ids(env["engine"])
        result = asyncio.run(
            execute_single_scene(
                provider,
                structure,
                env["spans"],
                state=claimed,
                structure_artifact_id=version,
                scene_id=joint.SCENE_ID,
                target_format="short_drama",
            )
        )
        assert result.outcome == "FAILED" and result.candidate is None
        assert result.logical_calls == provider.calls == (0 if failure == "version" else 1)
        with Session(env["engine"]) as session:
            assert load_run(session, joint.RUN_ID) == claimed
        assert _artifact_ids(env["engine"]) == before_ids
        results = client.get(f"/api/runs/{joint.RUN_ID}/results").json()
        assert results["screenplay"] is None and results["rolebooks"] == []
        assert results["validation"] is None


def test_pending_review_still_blocks_http_resume_and_the_a_entry(joint_env):
    env = joint_env
    before_ids = _artifact_ids(env["engine"])
    with TestClient(app) as client:
        response = client.post(f"/api/runs/{joint.RUN_ID}/resume")
        assert response.status_code == 409
        assert response.json()["detail"]["code"] == "REVIEWS_OUTSTANDING"
        provider = joint.RecordingProvider(joint._raw_scene(env["structure"]))
        result = asyncio.run(
            execute_single_scene(
                provider,
                env["structure"],
                env["spans"],
                state=env["state"],
                structure_artifact_id=env["state"].structure_artifact_id,
                scene_id=joint.SCENE_ID,
                target_format="short_drama",
            )
        )
        assert result.outcome == "BLOCKED_REVIEW"
        assert result.candidate is None and result.logical_calls == provider.calls == 0
        with Session(env["engine"]) as session:
            assert load_run(session, joint.RUN_ID) == env["state"]
        assert _artifact_ids(env["engine"]) == before_ids
