"""Real HTTP scheduling/SQLite/files; fake model, not live model acceptance."""
import asyncio
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from apps.api.main import app
from packages.agent.state import RunLifecycleStatus
from packages.domain import Phase, ReviewStatus, StoryStructure
from packages.storage.artifacts import save_artifact
from packages.storage.models import Artifact, SourceDocument
from packages.storage.runs import load_run, persist_run
from tests.agent.test_multi_scene_execution import Provider, setup
from tests.integration.test_single_scene_runtime_chain import (  # noqa: F401
    RUN_ID,
    _isolate_runner_registry,
    _resume_via_http,
    _wait_for_job_settled,
)
from tests.test_runtime_api import runtime_env  # noqa: F401


@pytest.fixture
def multi_env(runtime_env):  # noqa: F811
    env = runtime_env
    story, spans, _ = setup()
    story = StoryStructure.model_validate_json(
        story.model_dump_json().replace(":demo:", ":proj_demo:"),
    )
    with Session(env["engine"]) as session:
        artifact = save_artifact(
            session, project_id="proj_demo", artifact_type="structure",
            data=story, data_dir=env["data_dir"],
        )
        state = env["state"].model_copy(update={
            "phase": Phase.ADAPT, "lifecycle_status": RunLifecycleStatus.PENDING,
            "pending_review_ids": [], "task": None, "errors": [],
            "structure_artifact_id": artifact.id,
            "screenplay_artifact_id": None, "rolebook_artifact_ids": [],
        })
        persist_run(session, state)
        source = session.get(SourceDocument, state.source_artifact_id)
        path = Path(source.text_path).with_name("spans.json")
        path.write_text(json.dumps([s.model_dump(mode="json") for s in spans]))
    return {**env, "state": state, "structure": story}


@pytest.mark.parametrize("fail_at", [None, 1, 2])
def test_multi_scene_http_all_or_nothing(multi_env, fail_at):
    provider = Provider(fail_at)
    with TestClient(app) as client:
        assert _resume_via_http(client, provider).status_code == 202
        final = _wait_for_job_settled(multi_env)
        assert client.post(f"/api/runs/{RUN_ID}/resume").status_code == 409
    assert len(provider.calls) == (fail_at or 2)
    with TestClient(app) as client:
        body = client.get(f"/api/runs/{RUN_ID}/results").json()
    if fail_at is None:
        assert final.lifecycle_status.value == "COMPLETED"
        assert final.progress == 1.0
        assert len(body["screenplay"]["content"]["scenes"]) == 2
        assert len(body["rolebooks"]) == 1
        assert body["validation"]["content"]["passed"]
        assert [s["core"]["scene_order"] for s in body["rolebooks"][0]["content"]["scenes"]] == [0, 1]
    else:
        assert final.lifecycle_status.value == "FAILED"
        assert final.errors[-1].code == "MULTI_SCENE_EXECUTION_FAILED"
        assert final.errors[-1].detail["logical_calls"] == fail_at
        assert final.errors[-1].detail["failed_scene_id"] == f"scene:proj_demo:{fail_at:04d}"
        if fail_at == 2:
            assert final.progress == pytest.approx(0.65)
        assert body["screenplay"] is None and body["rolebooks"] == [] and body["validation"] is None
        with Session(multi_env["engine"]) as session:
            assert session.scalars(select(Artifact).where(Artifact.type != "structure")).all() == []
        for kind in ("screenplay", "rolebook", "validation"):
            assert not list(Path(multi_env["data_dir"]).glob(f"**/artifacts/{kind}/*"))


def test_claim_change_after_first_scene_prevents_second_call(multi_env):
    def invalidate():
        with Session(multi_env["engine"]) as session:
            state = load_run(session, RUN_ID)
            persist_run(session, state.model_copy(update={"progress": 0.61}))
    provider = Provider(mutate=invalidate)
    with TestClient(app) as client:
        assert _resume_via_http(client, provider).status_code == 202
        final = _wait_for_job_settled(multi_env)
        body = client.get(f"/api/runs/{RUN_ID}/results").json()
    assert len(provider.calls) == 1
    assert final.progress == 0.61 and final.lifecycle_status.value == "RUNNING"
    assert body["screenplay"] is None


def test_second_scene_cancellation_fails_without_publication(multi_env):
    class Cancel(Provider):
        async def generate_json(self, **kwargs):
            if len(self.calls) == 1:
                self.calls.append("cancelled")
                raise asyncio.CancelledError
            return await super().generate_json(**kwargs)
    provider = Cancel()
    with TestClient(app) as client:
        assert _resume_via_http(client, provider).status_code == 202
        final = _wait_for_job_settled(multi_env)
        body = client.get(f"/api/runs/{RUN_ID}/results").json()
    assert final.lifecycle_status.value == "FAILED"
    assert final.errors[-1].code == "EXECUTION_CANCELLED"
    assert final.progress == pytest.approx(0.65)
    assert len(provider.calls) == 2
    assert body["screenplay"] is None and body["rolebooks"] == [] and body["validation"] is None


def test_orphaned_running_checkpoint_does_not_auto_retry(multi_env):
    with Session(multi_env["engine"]) as session:
        state = load_run(session, RUN_ID).model_copy(update={
            "lifecycle_status": RunLifecycleStatus.RUNNING,
        })
        persist_run(session, state)
    provider = Provider()
    with TestClient(app) as client:
        assert _resume_via_http(client, provider).status_code == 409
        assert client.get(f"/api/runs/{RUN_ID}/results").json()["screenplay"] is None
    assert provider.calls == []


def test_later_scene_pending_in_canonical_structure_blocks_generation(multi_env):
    story = multi_env["structure"].model_copy(deep=True)
    story.dialogues[1].review_status = ReviewStatus.PENDING
    with Session(multi_env["engine"]) as session:
        artifact = save_artifact(session, project_id="proj_demo", artifact_type="structure",
                                 data=story, data_dir=multi_env["data_dir"])
        state = load_run(session, RUN_ID).model_copy(update={"structure_artifact_id": artifact.id})
        persist_run(session, state)
    provider = Provider()
    with TestClient(app) as client:
        response = _resume_via_http(client, provider)
        assert response.status_code == 202
        final = _wait_for_job_settled(multi_env)
    assert final.lifecycle_status.value == "WAITING_REVIEW"
    assert final.pending_review_ids == [story.dialogues[1].id]
    assert not provider.calls


def test_progress_is_visible_between_scenes_without_partial_results(multi_env):
    observed = []

    class Observe(Provider):
        async def generate_json(self, **kwargs):
            with Session(multi_env["engine"]) as session:
                state = load_run(session, RUN_ID)
                observed.append(state.progress)
                assert state.lifecycle_status is RunLifecycleStatus.RUNNING
                assert state.screenplay_artifact_id is None
                assert state.rolebook_artifact_ids == []
            return await super().generate_json(**kwargs)

    with TestClient(app) as client:
        assert _resume_via_http(client, Observe()).status_code == 202
        final = _wait_for_job_settled(multi_env)
    assert len(observed) == 2
    assert observed[1] == pytest.approx(0.65) and observed[0] < observed[1]
    assert final.lifecycle_status is RunLifecycleStatus.COMPLETED


@pytest.mark.parametrize("fence_at", [1, 2])
def test_operator_fence_blocks_late_worker_progress_and_publication(multi_env, fence_at):
    from packages.storage.models import AgentRun
    from packages.storage.run_recovery import checkpoint_digest, close_interrupted_run

    def fence():
        # Simulate a late worker despite the operator acknowledgement. The CAS
        # must still reject it, rather than adopting the newly FAILED checkpoint.
        with Session(multi_env["engine"]) as session:
            digest = checkpoint_digest(session.get(AgentRun, RUN_ID).checkpoint)
            close_interrupted_run(session, run_id=RUN_ID,
                                  expected_checkpoint_sha256=digest, workers_stopped=True)
            session.commit()

    class LateWorker(Provider):
        async def generate_json(self, **kwargs):
            if len(self.calls) + 1 == fence_at:
                fence()
            return await super().generate_json(**kwargs)

    provider = LateWorker()
    with TestClient(app) as client:
        assert _resume_via_http(client, provider).status_code == 202
        final = _wait_for_job_settled(multi_env)
        assert client.get(f"/api/runs/{RUN_ID}/results").json()["screenplay"] is None
        assert client.post(f"/api/runs/{RUN_ID}/resume").status_code == 409
    assert final.errors[-1].code == "EXECUTION_INTERRUPTED_BY_OPERATOR"
    assert final.lifecycle_status is RunLifecycleStatus.FAILED
    assert len(provider.calls) == fence_at
