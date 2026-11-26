import os
from copy import deepcopy

import pytest

from scripts import export_reference_diagnostic as exporter
from scripts import presentation_reference_protocol as protocol
from tests.test_presentation_reference_protocol import responses

pytest_plugins = ["tests.test_chapter_obligation_binding"]


def test_html_keeps_opinions_review_flags_and_escapes_text(saved):
    _, session, revision, _, _ = saved
    manifest = protocol.prepare(session, revision)
    row = manifest["scenes"][0]
    source, candidate = responses(row)
    source["requirements"][0].update(requirement="REQUIRED", presentation_scope="DIALOGUE_REQUIRED",
                                     basis="NARRATIVE_INFORMATION", claim="<script>alert(1)</script>")
    report = protocol.verify_saved_responses(session, revision, manifest, row["scene_id"], source, candidate)
    before = deepcopy(report)
    html = exporter.render(report)
    assert "<script>" not in html and "&lt;script&gt;" in html
    assert "DIALOGUE_REQUIREMENT_WITHOUT_BOUND_SPEECH_EVENT" in html
    assert "保留原稿 · 待复核 · 未发布" in html and "旧 BLOCKED 未被覆盖" in html
    assert html.count("class='receipt'") == len(row["candidate_payload"]["blocks"])
    assert "default-src 'none'" in html and "@media(max-width:700px)" in html
    assert report == before


def test_real_export_rebuild_zero_calls_and_unchanged_evidence():
    if os.environ.get("LIVE_BROWSER_EVIDENCE") != "1":
        pytest.skip("Requires private live v0.2 trial")
    paths = list(exporter.trial.OUTPUT.iterdir())
    before = {str(p): exporter.trial.sha(p) for p in paths}
    view = exporter.prepare()
    assert view["model_calls"] == 0 and not view["workbench_import_supported"]
    assert view["report"]["decision"] == "KEEP_ORIGINAL"
    assert before == {str(p): exporter.trial.sha(p) for p in paths}
