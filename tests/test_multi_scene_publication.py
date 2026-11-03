"""Real SQLite/files with offline fake-model candidate; no HTTP rollout."""
import json
from dataclasses import replace

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from packages.agent.state import RunLifecycleStatus
from packages.storage.artifacts import read_artifact, save_artifact
from packages.storage.models import Artifact, Base, Project, SourceDocument
from packages.storage.multi_scene_runtime import (
    MultiScenePublicationError,
    publish_multi_scene_candidate,
)
from packages.storage.runs import load_run, persist_run
from packages.storage.single_scene_runtime import ClaimStaleError, resolve_validation_for_results
from tests.agent.test_multi_scene_execution import Provider, run, setup


@pytest.fixture
def env(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'db.sqlite'}")
    Base.metadata.create_all(engine)
    data = setup()
    story, spans, state = data
    candidate = run(data, Provider()).candidate
    source = tmp_path / "source"
    source.mkdir()
    (source / "spans.json").write_text(json.dumps([s.model_dump(mode="json") for s in spans]))
    with Session(engine) as session:
        session.add(Project(id="demo", name="Synthetic", target_format="short_drama"))
        session.commit()
        session.add(SourceDocument(
            id=state.source_artifact_id, project_id="demo", filename="sample.txt",
            sha256="test", text_path=str(source / "normalized.txt"), version=1,
        ))
        session.commit()
        artifact = save_artifact(session, project_id="demo", artifact_type="structure",
                                 data=story, data_dir=tmp_path)
        assert artifact.id == state.structure_artifact_id
        claimed = state.model_copy(update={"lifecycle_status": RunLifecycleStatus.RUNNING})
        persist_run(session, claimed)
    yield engine, tmp_path, candidate, claimed.model_dump_json()
    engine.dispose()


def publish(env, candidate=None, claim=None):
    engine, root, original, checkpoint = env
    with Session(engine) as session:
        return publish_multi_scene_candidate(
            session, candidate=candidate or original,
            claimed_checkpoint=claim or checkpoint, data_dir=root,
        )


def assert_empty(env):
    engine, root, _, checkpoint = env
    with Session(engine) as session:
        assert session.scalars(select(Artifact).where(Artifact.type != "structure")).all() == []
        assert load_run(session, "run:demo:1").model_dump_json() == checkpoint
    for kind in ("screenplay", "rolebook", "validation"):
        assert not list(root.glob(f"demo/artifacts/{kind}/*"))


def test_complete_aggregate_publishes_and_reads_from_fresh_session(env):
    ids = publish(env)
    with Session(env[0]) as session:
        state = load_run(session, "run:demo:1")
        assert state.lifecycle_status is RunLifecycleStatus.COMPLETED
        assert len(state.rolebook_artifact_ids) == 1
        _, screenplay = read_artifact(session, artifact_id=state.screenplay_artifact_id)
        assert len(screenplay["scenes"]) == 2
        report = resolve_validation_for_results(session, screenplay_artifact_id=ids[0])
        assert report.id == ids[-1]
    with pytest.raises(ClaimStaleError):
        publish(env)


@pytest.mark.parametrize("damage", ["omit_scene", "reverse", "text", "speaker", "rolebook",
                                    "warnings", "plan", "format", "source", "missing_books"])
def test_tampered_candidate_rejected_before_writes(env, damage):
    candidate = env[2]
    if damage == "omit_scene":
        candidate.screenplay.scenes.pop()
    elif damage == "reverse":
        candidate.screenplay.scenes.reverse()
    elif damage == "text":
        candidate.screenplay.scenes[0].blocks[1].text = "PRIVATE_CHANGED_SOURCE"
    elif damage == "speaker":
        candidate.screenplay.scenes[0].blocks[1].speaker_id = "char:demo:0999"
    elif damage == "rolebook":
        candidate.rolebooks[0].scenes.pop()
    elif damage == "warnings":
        candidate.validation.issues.clear()
    elif damage == "plan":
        candidate = replace(candidate, plan=replace(candidate.plan, structure_artifact_id="other"))
    elif damage == "format":
        candidate = replace(candidate, target_format="other")
    elif damage == "source":
        candidate = replace(candidate, source_artifact_id="other")
    elif damage == "missing_books":
        candidate = replace(candidate, rolebooks=())
    with pytest.raises(MultiScenePublicationError) as error:
        publish(env, candidate)
    assert "PRIVATE_CHANGED_SOURCE" not in str(error.value)
    assert error.value.__context__ is None
    assert_empty(env)


@pytest.mark.parametrize("failure", ["file", "commit"])
def test_mid_publication_failure_rolls_back_files_rows_and_checkpoint(env, monkeypatch, failure):
    from packages.storage import single_scene_runtime as storage
    if failure == "file":
        original = storage.os.link
        calls = []
        def fail_second(*args):
            calls.append(args)
            if len(calls) == 2:
                raise OSError("injected")
            return original(*args)
        monkeypatch.setattr(storage.os, "link", fail_second)
    else:
        monkeypatch.setattr(Session, "commit", lambda self: (_ for _ in ()).throw(OSError("injected")))
    with pytest.raises(OSError):
        publish(env)
    assert_empty(env)


def test_late_claim_conflict_cleans_staged_artifacts(env, monkeypatch):
    from packages.storage import single_scene_runtime as storage
    def conflict(*args, **kwargs):
        raise ClaimStaleError("injected CAS conflict")
    monkeypatch.setattr(storage, "conditional_write_checkpoint", conflict)
    with pytest.raises(ClaimStaleError):
        publish(env)
    assert_empty(env)


def test_existing_version_file_is_never_overwritten_or_deleted(env):
    path = env[1] / "demo/artifacts/rolebook/v1.json"
    path.parent.mkdir(parents=True)
    path.write_text("existing recovery evidence")
    with pytest.raises(FileExistsError):
        publish(env)
    assert path.read_text() == "existing recovery evidence"
    assert not list((env[1] / "demo/artifacts/screenplay").glob("*"))
    with Session(env[0]) as session:
        assert session.scalars(select(Artifact).where(Artifact.type != "structure")).all() == []
        assert load_run(session, "run:demo:1").model_dump_json() == env[3]
