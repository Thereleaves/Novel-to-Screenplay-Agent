from copy import deepcopy
from types import SimpleNamespace

import pytest

from packages.infra.llm import MockProvider
from scripts.score_saved_chapter import execute, prepare, score
from tests.test_chapter_quality import saved  # noqa: F401


@pytest.mark.asyncio
async def test_saved_scene_roundtrip_without_mutation(saved):  # noqa: F811
    store, session, _, rubric, bundle, _ = saved
    before = store.path.read_bytes()
    _, binding, request = prepare(store, project_id=bundle["project_id"], run_id=bundle["run_id"],
        source_sha256=bundle["source_sha256"], scene_id=bundle["reports"][0]["scene_id"])
    provider = MockProvider({"ASSESS_DIALOGUE_QUALITY": bundle["reports"][0]["assessment"]})
    record = {"structured_responses": []}
    output = await score(provider, session, binding, request, rubric, record)
    assert output == {**binding, "reports": bundle["reports"][:1]}
    assert record["readback_status"] == "PARTIALLY_ASSESSED"
    assert len(record["structured_responses"]) == 1
    assert store.path.read_bytes() == before


@pytest.mark.asyncio
async def test_invalid_model_evidence_retained_but_not_bundled(saved):  # noqa: F811
    store, session, _, rubric, bundle, _ = saved
    _, binding, request = prepare(store, project_id=bundle["project_id"], run_id=bundle["run_id"],
        source_sha256=bundle["source_sha256"], scene_id=bundle["reports"][0]["scene_id"])
    raw = deepcopy(bundle["reports"][0]["assessment"])
    raw["dimensions"]["naturalness"]["evidence"][0]["quote"] = "不存在的引用"
    record = {"structured_responses": []}
    with pytest.raises(ValueError):
        await score(MockProvider({"ASSESS_DIALOGUE_QUALITY": raw}), session, binding, request, rubric, record)
    assert record["structured_responses"] == [raw]


@pytest.mark.asyncio
async def test_unknown_scene_rejected_before_model(saved):  # noqa: F811
    store, _, _, _, bundle, _ = saved
    with pytest.raises(ValueError, match="ONE_SAVED_SCENE_REQUIRED"):
        prepare(store, project_id=bundle["project_id"], run_id=bundle["run_id"],
                source_sha256=bundle["source_sha256"], scene_id="unknown")


@pytest.mark.asyncio
async def test_dry_run_no_key_no_provider_no_output(saved, monkeypatch, tmp_path):  # noqa: F811
    store, _, _, _, bundle, _ = saved
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    def forbidden(**kwargs):
        raise AssertionError("Must not construct a network provider")
    monkeypatch.setattr("scripts.score_saved_chapter.BoundedDeepSeekProvider", forbidden)
    output = tmp_path / "unused"
    args = SimpleNamespace(database=store.path, execute=False, workdir=output,
        project_id=bundle["project_id"], run_id=bundle["run_id"], source_sha256=bundle["source_sha256"],
        scene_id=bundle["reports"][0]["scene_id"])
    result = await execute(args)
    assert result["status"] == "DRY_RUN" and result["model_calls"] == 0
    assert not output.exists()
