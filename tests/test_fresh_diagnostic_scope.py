import json
import os
from copy import deepcopy

import pytest

from scripts import export_fresh_diagnostic_scope as scope


@pytest.fixture
def example():
    source = {"source_spans": [{"id": "s1", "normalized_text": "甲转述先前安排。"}],
              "original_dialogues": []}
    request = {"scene_id": "source-scene", "source_context": json.dumps(source)}
    scene = {"source_scene_id": "source-scene", "blocks": [
        {"id": "b1", "block_type": "ACTION", "text": "甲转述先前安排。", "source_span_ids": ["s1"],
         "transformation_type": "QUOTE", "speaker_id": None, "line_id": None}]}
    return request, scene


def test_exact_narration_note_is_not_an_override(example):
    before = deepcopy(example)
    note = scope.exact_action_note(*example, "s1")
    assert note["status"] == "EXACT_SOURCE_NARRATION_PRESENT_AS_ACTION"
    assert not note["override_raw_diagnostic"] and not note["semantic_fidelity_certified"]
    assert example == before


@pytest.mark.parametrize(("field", "value"), [
    ("text", "甲没有转述。"), ("block_type", "DIALOGUE"), ("source_span_ids", ["s1", "s2"]),
    ("transformation_type", "PARAPHRASE"), ("line_id", "l1"), ("speaker_id", "c1"),
])
def test_no_paraphrase_negation_speech_or_multisource_exemption(example, field, value):
    example[1]["blocks"][0][field] = value
    with pytest.raises(ValueError, match="EXACT_ACTION_COPY_REQUIRED"):
        scope.exact_action_note(*example, "s1")


def test_action_copy_cannot_replace_original_dialogue(example):
    source = json.loads(example[0]["source_context"])
    source["original_dialogues"] = [{"source_span_ids": ["s1"]}]
    example[0]["source_context"] = json.dumps(source)
    with pytest.raises(ValueError, match="SOURCE_DIALOGUE_CANNOT_BE_WAIVED"):
        scope.exact_action_note(*example, "s1")


def test_wrong_scene_or_duplicate_block_rejected(example):
    request, scene = example
    scene["source_scene_id"] = "other"
    with pytest.raises(ValueError, match="WRONG_SOURCE_SCENE"):
        scope.exact_action_note(request, scene, "s1")
    scene["source_scene_id"] = request["scene_id"]
    scene["blocks"] *= 2
    with pytest.raises(ValueError, match="UNIQUE_BODY_BLOCK_REQUIRED"):
        scope.exact_action_note(request, scene, "s1")


def test_scope_html_escapes_source_and_keeps_raw_report(example, monkeypatch):
    monkeypatch.setattr(scope, "render_html", lambda view: "<h1>单候选台词诊断</h1><p>BLOCKED</p>")
    coverage = scope.exact_action_note(*example, "s1")
    coverage["source_text"] = "<script>alert(1)</script>"
    html = scope.render({}, {"coverage": coverage, "finding": "范围待复核", "limits": "不改判"})
    assert "<script>" not in html and "&lt;script&gt;" in html
    assert "原始模型诊断（未改判）" in html and "BLOCKED" in html


def test_real_scope_readback_retains_raw_blocker_and_evidence():
    if os.environ.get("LIVE_BROWSER_EVIDENCE") != "1":
        pytest.skip("Requires private saved diagnostic evidence")
    before = {p: scope.sha(p) for p in scope.EVIDENCE.iterdir()}
    view, note = scope.prepare()
    assert view["diagnostic"]["outcome"]["status"] == note["raw_outcome"]["status"] == "BLOCKED"
    assert note["coverage"]["source_text"] == note["coverage"]["candidate_text"]
    assert note["model_calls"] == 0 and not note["published"]
    assert before == {p: scope.sha(p) for p in scope.EVIDENCE.iterdir()}
