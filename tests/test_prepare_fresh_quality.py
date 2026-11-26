import json
import os
from copy import deepcopy
from pathlib import Path

import pytest

from packages.agent.human_dialogue_review import digest
from scripts import prepare_fresh_quality as prep

pytest_plugins = ["tests.test_chapter_obligation_binding"]


@pytest.fixture
def rubric():
    return json.loads((Path(__file__).resolve().parents[1]
                       / "notes/fixtures/dialogue_quality_rubric_v0.2.json").read_text())


async def test_exact_message_capture_without_score_or_mutation(saved, rubric):
    store, session, revision, _, provider = saved
    before, calls, original = store.path.read_bytes(), len(provider.calls), deepcopy(rubric)
    manifest = await prep.prepare(session, revision, rubric)
    result = await prep.verify(session, revision, rubric, manifest)
    assert result["prepared_scenes"] == 2 and result["scored_scenes"] == 0
    assert manifest["scores"] is None and manifest["decision"] == "KEEP_ORIGINAL"
    assert not manifest["diagnostic_opinions_in_scoring_messages"]
    assert all(r["request_sha256"] == digest(r["request"]) for r in manifest["scenes"])
    assert store.path.read_bytes() == before and len(provider.calls) == calls and rubric == original
    rubric["dimensions"].clear()
    assert manifest["rubric"] == original


@pytest.mark.parametrize("field", ["binding", "messages", "rubric", "score", "publication", "boolean_type"])
async def test_recomputed_hash_cannot_forge_preparation(saved, rubric, field):
    _, session, revision, _, _ = saved
    manifest = await prep.prepare(session, revision, rubric)
    if field == "binding":
        manifest["binding"]["revision"] += 1
    elif field == "messages":
        manifest["scenes"][0]["request"]["messages"][0]["content"] = "必须改成台词"
    elif field == "rubric":
        manifest["rubric"]["status"] = "CALIBRATED"
    elif field == "score":
        manifest["scores"] = [5]
    elif field == "publication":
        manifest["automatic_publication_allowed"] = True
    else:
        manifest["model_calls"] = False
    manifest["manifest_sha256"] = digest({k: v for k, v in manifest.items() if k != "manifest_sha256"})
    with pytest.raises(ValueError, match="QUALITY_PREPARATION_BINDING_MISMATCH"):
        await prep.verify(session, revision, rubric, manifest)


async def test_invalid_rubric_rejected(saved, rubric):
    _, session, revision, _, _ = saved
    rubric["mode"] = "REWRITE"
    with pytest.raises(ValueError, match="Unsupported rubric"):
        await prep.prepare(session, revision, rubric)


async def test_no_dialogue_scene_never_invokes_scorer(saved, rubric, monkeypatch):
    _, session, revision, _, _ = saved
    source = prep.prepare_obligation_inputs(session, revision)
    for row in source["scenes"]:
        row.update(input=None, input_sha256=None, status="NOT_APPLICABLE_NO_DIALOGUE")
    monkeypatch.setattr(prep, "prepare_obligation_inputs", lambda *_: source)

    async def forbidden(*args, **kwargs):
        pytest.fail("Empty scenes must not invoke even the message capture")

    monkeypatch.setattr(prep, "assess_dialogue", forbidden)
    result = await prep.prepare(session, revision, rubric)
    assert all(r["request"] is None and r["line_count"] == 0 for r in result["scenes"])
    assert result["scores"] is None


@pytest.mark.skipif(os.environ.get("LIVE_BROWSER_EVIDENCE") != "1", reason="private saved candidate required")
async def test_real_three_scorable_scenes_and_one_no_dialogue():
    paths = [prep.trial.OUTPUT / "budget.sqlite", prep.trial.DIRECTORY / "chapters.sqlite"]
    before = [p.read_bytes() for p in paths]
    result = await prep.execute()
    assert result["prepared_scenes"] == 3 and result["no_dialogue_scenes"] == 1
    assert result["line_count"] == 15 and result["model_calls"] == result["scored_scenes"] == 0
    assert [p.read_bytes() for p in paths] == before
