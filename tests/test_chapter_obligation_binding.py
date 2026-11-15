import json
from copy import deepcopy
from types import SimpleNamespace

import pytest

from packages.agent.chapter_obligation_binding import (
    prepare_obligation_inputs,
    verify_obligation_inputs,
)
from packages.agent.human_dialogue_review import digest
from scripts import prepare_chapter_obligations as cli
from tests.agent.test_chapter_generation_storage import setup
from tests.agent.test_multi_scene_execution import Provider


@pytest.fixture
async def saved(tmp_path):
    store, runtime, common = await setup(tmp_path)
    provider = Provider()
    await runtime.execute(**common, action="generate", expected_revision=1, request_id="binding",
                          arguments={"target_format": "short_drama"}, provider=provider)
    session, revision = store.load(project_id=common["project_id"], run_id=common["run_id"],
                                  expected_source_sha256=common["source_sha256"])
    return store, session, revision, common, provider


async def test_complete_mapping_and_no_mutation(saved):
    store, session, revision, _, provider = saved
    before, checkpoint, calls = store.path.read_bytes(), deepcopy(session.checkpoint()), len(provider.calls)
    manifest = prepare_obligation_inputs(session, revision)
    assert len(manifest["scenes"]) == 2
    for row in manifest["scenes"]:
        assert row["source_scene_id"] == row["input"]["scene_id"]
        assert row["screenplay_scene_id"] != row["source_scene_id"]
        assert row["input_sha256"] == digest(row["input"])
        assert all(row["input"][key] for key in ("source_context", "character_context", "adaptation_rules", "lines"))
    result = verify_obligation_inputs(session, revision, manifest)
    assert result["status"] == "SAME_SOURCE_INPUTS_VERIFIED_NOT_ASSESSED"
    assert result["model_calls"] == 0 and not result["automatic_publication_allowed"]
    assert store.path.read_bytes() == before and session.checkpoint() == checkpoint
    assert len(provider.calls) == calls


@pytest.mark.parametrize("field", ["source_context", "character_context", "adaptation_rules", "speaker_id",
                                  "text", "line_id", "evaluation_scope", "scene_id", "revision", "mapping"])
async def test_rehashed_changed_inputs_rejected(saved, field):
    _, session, revision, _, _ = saved
    manifest = prepare_obligation_inputs(session, revision)
    row = manifest["scenes"][0]
    if field == "revision":
        manifest["binding"]["revision"] += 1
    elif field == "mapping":
        row["screenplay_scene_id"] = "other"
    elif field in {"speaker_id", "text", "line_id"}:
        row["input"]["lines"][0][field] += " changed"
    else:
        row["input"][field] += " changed"
    row["input_sha256"] = digest(row["input"])
    manifest["manifest_sha256"] = digest({k: v for k, v in manifest.items() if k != "manifest_sha256"})
    with pytest.raises(ValueError, match="BINDING_MISMATCH"):
        verify_obligation_inputs(session, revision, manifest)


async def test_stale_revision_and_missing_scene_rejected(saved):
    _, session, revision, _, _ = saved
    manifest = prepare_obligation_inputs(session, revision)
    with pytest.raises(ValueError):
        verify_obligation_inputs(session, revision + 1, manifest)
    manifest["scenes"].pop()
    with pytest.raises(ValueError):
        verify_obligation_inputs(session, revision, manifest)
    with pytest.raises(ValueError):
        prepare_obligation_inputs(session, True)


async def test_pending_cannot_prepare(tmp_path):
    store, _, common = await setup(tmp_path)
    session, revision = store.load(project_id=common["project_id"], run_id=common["run_id"],
                                  expected_source_sha256=common["source_sha256"])
    with pytest.raises(ValueError, match="COMPLETE_SAVED_CANDIDATE_REQUIRED"):
        prepare_obligation_inputs(session, revision)


async def test_empty_dialogue_scene_is_explicit_not_pass(saved):
    _, session, revision, _, _ = saved
    result = deepcopy(session.generation_result())
    scene = result["candidate"]["screenplay"]["scenes"][0]
    scene["blocks"] = [b for b in scene["blocks"] if b["block_type"] != "DIALOGUE"]
    view = SimpleNamespace(generation_result=lambda: result, snapshot=session.snapshot, checkpoint=session.checkpoint)
    manifest = prepare_obligation_inputs(view, revision)
    assert manifest["scenes"][0]["status"] == "NOT_APPLICABLE_NO_DIALOGUE"
    assert manifest["scenes"][0]["input"] is None
    checked = verify_obligation_inputs(view, revision, manifest)
    assert checked["prepared_scene_count"] == 1 and checked["no_dialogue_scene_count"] == 1
    assert checked["status"].endswith("NOT_ASSESSED")


async def test_concurrent_revision_change_rejects_before_export(saved, tmp_path, monkeypatch):
    store, _, _, common, _ = saved
    original = cli.ChapterCheckpointStore.load
    calls = 0

    def changed(self, **kwargs):
        nonlocal calls
        calls += 1
        session, revision = original(self, **kwargs)
        return session, revision + (1 if calls == 2 else 0)

    monkeypatch.setattr(cli.ChapterCheckpointStore, "load", changed)
    directory = tmp_path / "never-created"
    args = SimpleNamespace(database=store.path, **common, verify=None, export_dir=directory)
    with pytest.raises(ValueError, match="BINDING_MISMATCH"):
        cli.execute(args)
    assert not directory.exists()


async def test_cli_default_export_verify_and_fresh_private_directory(saved, tmp_path, monkeypatch):
    store, _, _, common, provider = saved
    monkeypatch.setattr(cli, "ROOT", tmp_path)
    private = tmp_path / "data/real_acceptance"
    private.mkdir(parents=True)
    args = SimpleNamespace(database=store.path, **common, verify=None, export_dir=None)
    before, calls = store.path.read_bytes(), len(provider.calls)
    assert cli.execute(args)["writes"] is False
    assert not list(private.iterdir())
    args.export_dir = private / "new-inputs"
    assert cli.execute(args)["writes"] is True
    assert args.export_dir.stat().st_mode & 0o777 == 0o700
    path = args.export_dir / "inputs.json"
    assert path.stat().st_mode & 0o777 == 0o600
    with pytest.raises(FileExistsError):
        cli.execute(args)
    args.export_dir, args.verify = None, path
    assert cli.execute(args)["writes"] is False
    data = json.loads(path.read_text())
    data["binding"]["source_sha256"] = "wrong"
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        cli.execute(args)
    args.verify, args.export_dir = None, tmp_path / "public"
    with pytest.raises(ValueError, match="PRIVATE_EXPORT"):
        cli.execute(args)
    assert store.path.read_bytes() == before and len(provider.calls) == calls
