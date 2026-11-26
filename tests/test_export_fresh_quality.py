import json
import os
from copy import deepcopy

import pytest

from packages.agent.quality_review_gate import quality_review_gate
from scripts import export_fresh_quality as exporter
from scripts import prepare_fresh_quality as prep
from tests.test_chapter_quality import saved  # noqa: F401


async def test_render_scores_nulls_na_and_escaped_text_without_mutation(saved):  # noqa: F811
    _, session, revision, rubric, bundle, _ = saved
    manifest = await prep.prepare(session, revision, rubric)
    reports = deepcopy(bundle["reports"])
    reports[0]["assessment"]["dimensions"]["naturalness"]["reason"] = "<script>alert(1)</script>"
    manifest["scenes"].append({"screenplay_scene_id": "empty", "source_scene_id": "empty", "request": None})
    view = {"inputs": manifest, "report": {"binding": manifest["binding"], "reports": reports},
            "report_sha256": "synthetic-only", "review": {"gates": [quality_review_gate(r) for r in reports],
                                                          "source_proof": "<img onerror='x'>"}}
    before = deepcopy(view)
    html = exporter.render(view)
    assert "<script>" not in html and "&lt;script&gt;" in html and "<img" not in html
    assert html.count("class='scene'") == 3 and html.count("class='na'") == 1
    assert html.count("class='score'>—") == 10
    assert "保留原稿 · 未接受 · 未发布" in html and "default-src 'none'" in html
    assert "不等于0分" in html and "不是自动验收结论" in html
    assert view == before


@pytest.mark.skipif(os.environ.get("LIVE_BROWSER_EVIDENCE") != "1", reason="private scoring evidence required")
async def test_real_export_binds_reservations_and_keeps_artifacts():
    paths = list(exporter.trial.OUTPUT.iterdir()) + list(exporter.review.OUTPUT.iterdir())
    before = {p: exporter.trial.sha(p) for p in paths}
    view = await exporter.prepare()
    html = exporter.render(view)
    assert html.count("class='scene'") == 4 and html.count("class='dialogue'") == 15
    assert html.count("class='finding'") == 3 and html.count("class='na'") == 1
    assert not view["workbench_import_supported"] and view["model_calls"] == 0
    assert before == {p: exporter.trial.sha(p) for p in paths}


@pytest.mark.skipif(os.environ.get("LIVE_BROWSER_EVIDENCE") != "1", reason="private scoring evidence required")
@pytest.mark.parametrize("field", ["decision", "source_proof", "extra"])
async def test_modified_review_rejected(tmp_path, monkeypatch, field):
    saved_review = exporter.trial.read(exporter.review.OUTPUT / "review.json")
    saved_review[field] = "ACCEPT"
    (tmp_path / "review.json").write_text(json.dumps(saved_review))
    monkeypatch.setattr(exporter.review, "OUTPUT", tmp_path)
    with pytest.raises(ValueError, match="SAVED_REVIEW.*CHANGED"):
        await exporter.prepare()
