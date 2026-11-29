import hashlib
import json
import os
from copy import deepcopy
from pathlib import Path

import pytest

from packages.agent.narrative_layer_review import (
    build_reviewed_messages,
    narrative_context_fingerprint,
    validate_narrative_review,
)
from packages.agent.structure_review import StructureReviewSnapshot
from packages.prompts.screenplay_generate_v0_1 import build_messages
from tests.agent.test_scene_partition_review import inputs


def fixture():
    snapshot, spans, _ = inputs()
    structure = snapshot.normalized().structure
    scene = structure.scenes[0]
    review = {"context_fingerprint": narrative_context_fingerprint(scene, spans), "reviewer": "AGENT",
              "reason": "测试标注，仅核验来源。", "paragraphs": [{"span_id": spans[0].id, "fragments": [
                  {"start": 0, "end": len(spans[0].normalized_text), "quote": spans[0].normalized_text,
                   "layer": "CURRENT_EVENT"}]}]}
    return scene, structure.characters, spans, review


def test_prompt_adapter_preserves_default_payload_and_does_not_mutate_inputs():
    scene, cast, spans, review = fixture()
    original = deepcopy((scene, cast, spans, review))
    base = build_messages(scene, cast, [], spans, target_format="话剧")
    revised = build_reviewed_messages(scene, cast, [], spans, target_format="话剧", review=review)
    payload = json.loads(revised[1]["content"])
    annotation = payload.pop("narrative_layer_review")
    assert payload == json.loads(base[1]["content"])
    assert annotation["coverage"] == "PARTIAL_SCENE"
    assert annotation["unreviewed_span_ids"] == [s.id for s in spans[1:]]
    assert "标注不是删文许可" in revised[0]["content"]
    assert "exactly-once" in revised[0]["content"]
    assert (scene, cast, spans, review) == original
    assert build_messages(scene, cast, [], spans, target_format="话剧") == base


@pytest.mark.parametrize("change", ["gap", "overlap", "omit", "quote", "foreign", "duplicate", "layer", "blank", "extra"])
def test_invalid_annotations_rejected(change):
    scene, _, spans, review = fixture()
    fragment = review["paragraphs"][0]["fragments"][0]
    if change == "gap":
        fragment["start"] = 1
    elif change == "overlap":
        review["paragraphs"][0]["fragments"] *= 2
    elif change == "omit":
        fragment["end"] -= 1
        fragment["quote"] = fragment["quote"][:-1]
    elif change == "quote":
        fragment["quote"] = "改变"
    elif change == "foreign":
        review["paragraphs"][0]["span_id"] = "src:d:0:99"
    elif change == "duplicate":
        review["paragraphs"] *= 2
    elif change == "layer":
        fragment["layer"] = "DELETE"
    elif change == "blank":
        review["reason"] = " "
    else:
        fragment["speaker_id"] = "char:p:0001"
    with pytest.raises(ValueError):
        validate_narrative_review(scene, spans, review)


@pytest.mark.parametrize("change", ["source", "scene", "scope"])
def test_stale_binding_rejected(change):
    scene, _, spans, review = fixture()
    if change == "source":
        spans[0].normalized_text += "变化"
    elif change == "scene":
        scene.summary += "变化"
    else:
        spans.pop()
    with pytest.raises(ValueError):
        validate_narrative_review(scene, spans, review)


def test_unresolved_can_be_recorded_but_cannot_build_generation_prompt():
    scene, cast, spans, review = fixture()
    review["paragraphs"][0]["fragments"][0]["layer"] = "UNRESOLVED"
    assert validate_narrative_review(scene, spans, review)["coverage"] == "PARTIAL_SCENE"
    with pytest.raises(ValueError, match="UNRESOLVED_NARRATIVE_LAYER"):
        build_reviewed_messages(scene, cast, [], spans, target_format="话剧", review=review)


def test_full_paragraph_character_offsets_are_not_substring_search():
    scene, _, spans, _ = fixture()
    spans[0].normalized_text = "我😀我😀"
    review = {"context_fingerprint": narrative_context_fingerprint(scene, spans), "reviewer": "AGENT",
              "reason": "重复文本用精确字符区间区分", "paragraphs": [{"span_id": spans[0].id, "fragments": [
                  {"start": 0, "end": 2, "quote": "我😀", "layer": "BACKGROUND"},
                  {"start": 2, "end": 4, "quote": "我😀", "layer": "CURRENT_EVENT"}]}]}
    assert validate_narrative_review(scene, spans, review)


def test_full_scope_is_explicit_and_reordered_paragraphs_are_rejected():
    scene, _, spans, review = fixture()
    review["paragraphs"] = [{"span_id": s.id, "fragments": [{"start": 0, "end": len(s.normalized_text),
        "quote": s.normalized_text, "layer": "CURRENT_EVENT"}]} for s in spans]
    checked = validate_narrative_review(scene, spans, review)
    assert checked["coverage"] == "FULL_SCENE" and checked["unreviewed_span_ids"] == []
    assert checked["semantic_verification"] == "EXPLICIT_REVIEWER_JUDGMENT"
    review["paragraphs"].reverse()
    with pytest.raises(ValueError, match="PARAGRAPH_ORDER_OR_SCOPE"):
        validate_narrative_review(scene, spans, review)


@pytest.mark.skipif(os.environ.get("NATURAL_10K_EVIDENCE") != "1", reason="private evidence opt-in")
def test_real_paragraphs_19_30_55_readonly_layer_pilot():
    path = Path("data/real_acceptance/natural-10k-guduzhe-live-20261126/result-step-1-analyze.json")
    raw = path.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == "16722df252185d0606d8a644d4b47ae191a96fc1052ac1b3e15eaaf0f318ac39"
    snapshot = StructureReviewSnapshot.model_validate(
        json.loads(raw)["snapshot"]["candidate"]["structure_review_snapshot"])
    structure = snapshot.normalized().structure
    # Explicit reviewed anchors, not an automatic narrative classifier.
    markers = {
        19: [("两间连通的客厅", "CURRENT_EVENT")],
        30: [("听说有一回", "REPORTED_EVENT")],
        55: [("有一天，我路过大街", "CURRENT_EVENT"), ("他喜欢书", "BACKGROUND"),
             ("难道他失业", "UNRESOLVED"), ("于是我便决意", "INTENTION"), ("顺便在街上", "CURRENT_EVENT")],
    }
    for scene in structure.scenes[1:]:
        spans = [s for s in snapshot.source_spans if s.id in scene.source_span_ids]
        paragraphs = []
        for span in spans:
            if span.paragraph_index not in markers:
                continue
            text = span.normalized_text
            points = [(0, "BACKGROUND")]
            for marker, layer in markers[span.paragraph_index]:
                assert text.count(marker) == 1
                points.append((text.index(marker), layer))
            assert [p[0] for p in points] == sorted({p[0] for p in points})
            ends = [p[0] for p in points[1:]] + [len(text)]
            paragraphs.append({"span_id": span.id, "fragments": [
                {"start": start, "end": end, "quote": text[start:end], "layer": layer}
                for (start, layer), end in zip(points, ends, strict=True)]})
        review = {"context_fingerprint": narrative_context_fingerprint(scene, spans), "paragraphs": paragraphs,
                  "reviewer": "AGENT", "reason": "段内层次试点；疑问推测暂不裁定，禁止生成。"}
        checked = validate_narrative_review(scene, spans, review)
        assert checked["coverage"] == "PARTIAL_SCENE"
        assert all("".join(f["quote"] for f in p["fragments"]) == next(
            s.normalized_text for s in spans if s.id == p["span_id"]) for p in paragraphs)
        if scene == structure.scenes[-1]:
            with pytest.raises(ValueError, match="UNRESOLVED_NARRATIVE_LAYER"):
                build_reviewed_messages(scene, [], [], spans, target_format="话剧", review=review)
        else:
            cast = [c for c in structure.characters if c.id in scene.cast_ids]
            messages = build_reviewed_messages(scene, cast, [], spans, target_format="话剧", review=review)
            payload = json.loads(messages[1]["content"])
            assert payload["narrative_layer_review"] == checked
            assert [s["normalized_text"] for s in payload["source_spans"]] == [s.normalized_text for s in spans]
    assert path.read_bytes() == raw
