import json
import os
from copy import deepcopy

import pytest

from scripts import prepare_presentation_scope as scope


@pytest.fixture
def sample():
    source = {"scene": {"id": "source-scene", "source_span_ids": ["s1"]},
              "source_spans": [{"id": "s1", "normalized_text": "原文私有线索"}],
              "original_dialogues": []}
    scene = {"id": "scene1", "source_scene_id": "source-scene", "blocks": [
        {"id": "b1", "scene_id": "scene1", "source_span_ids": ["s1"],
         "block_type": "ACTION", "speaker_id": None, "text": "他转述安排。"},
        {"id": "b2", "scene_id": "scene1", "source_span_ids": ["s1"],
         "block_type": "DIALOGUE", "speaker_id": "person1", "text": "先别封。"},
        {"id": "b3", "scene_id": "scene1", "source_span_ids": ["s1"],
         "block_type": "DIALOGUE", "speaker_id": "person1", "text": "先别封。"}]}
    return source, scene


def test_isolated_streams_keep_actions_repetition_and_no_mutation(sample):
    before = deepcopy(sample)
    result = scope.scene_inputs(*sample, "保留事实")
    candidate = result["candidate_payload"]
    assert [b["block_type"] for b in candidate["blocks"]] == ["ACTION", "DIALOGUE", "DIALOGUE"]
    assert candidate["blocks"][1]["speaker"] == candidate["blocks"][2]["speaker"] == "P1"
    assert candidate["blocks"][1]["block_id"] != candidate["blocks"][2]["block_id"]
    observer = result["candidate_messages"][1]["content"]
    assert "原文私有线索" not in observer and "source_span_ids" not in observer
    assert "person1" not in observer and "他转述安排。" in observer
    assert "他转述安排。" not in result["source_messages"][1]["content"]
    assert sample == before


def test_action_only_scene_is_not_skipped(sample):
    sample[1]["blocks"] = sample[1]["blocks"][:1]
    result = scope.scene_inputs(*sample, "规则")
    assert len(result["candidate_payload"]["blocks"]) == 1
    assert result["candidate_payload"]["blocks"][0]["block_type"] == "ACTION"


@pytest.mark.parametrize("mutation,code", [
    (lambda s, c: c.update(source_scene_id="wrong"), "SOURCE_SCENE_MISMATCH"),
    (lambda s, c: c["blocks"][0].update(scene_id="wrong"), "BLOCK_SCENE_MISMATCH"),
    (lambda s, c: c["blocks"][0].update(source_span_ids=["other"]), "BLOCK_SOURCE_OUT_OF_SCOPE"),
    (lambda s, c: c["blocks"].append(c["blocks"][0]), "DUPLICATE_BLOCK"),
    (lambda s, c: s["source_spans"].append(s["source_spans"][0]), "UNIQUE_SOURCE_SPANS_REQUIRED"),
    (lambda s, c: s["scene"].update(source_span_ids=["missing"]), "SOURCE_SPAN_ORDER_MISMATCH"),
])
def test_binding_rejects_mismatch(sample, mutation, code):
    mutation(*sample)
    with pytest.raises(ValueError, match=code):
        scope.scene_inputs(*sample, "规则")


@pytest.mark.parametrize("change,code", [
    ({"block_type": "DIALOGUE"}, "QUOTE_CHANNEL_MISMATCH"),
    ({"quote": "他没有转述"}, "QUOTE_TEXT_MISMATCH"),
    ({"start": True}, "QUOTE_OFFSETS_INVALID"),
    ({"start": -1}, "QUOTE_OFFSETS_INVALID"),
    ({"end": 100}, "QUOTE_OFFSETS_INVALID"),
    ({"block_id": "unknown"}, "UNKNOWN_OR_DUPLICATE_BLOCK"),
    ({"extra": "field"}, "QUOTE_FIELDS_INVALID"),
])
def test_invalid_observation_quotes_fail_closed(sample, change, code):
    payload = scope.scene_inputs(*sample, "规则")["candidate_payload"]
    evidence = {"block_id": "B0001", "block_type": "ACTION", "start": 0,
                "end": 6, "quote": "他转述安排。"}
    assert scope.validate_observation_quote(payload, evidence)["semantic_support_certified"] is False
    with pytest.raises(ValueError, match=code):
        scope.validate_observation_quote(payload, evidence | change)


@pytest.mark.parametrize("required,observed,comparable", [
    ("EITHER_ALLOWED", ["DIALOGUE"], False),
    ("EITHER_ALLOWED", ["ACTION"], False),
    ("EITHER_ALLOWED", ["DIALOGUE", "ACTION"], True),
    ("DIALOGUE_REQUIRED", ["ACTION"], False),
    ("DIALOGUE_REQUIRED", ["DIALOGUE"], True),
    ("ACTION_REQUIRED", ["DIALOGUE"], False),
    ("ACTION_REQUIRED", ["ACTION"], True),
    ("UNCERTAIN", ["DIALOGUE", "ACTION"], False),
    ("EITHER_ALLOWED", ["SCENE_HEADING", "PARENTHETICAL"], False),
])
def test_scope_comparability_never_certifies_omission(required, observed, comparable):
    result = scope.absence_scope(required, observed)
    assert (result["status"] == "SCOPE_COMPARABLE_NOT_SEMANTICALLY_ASSESSED") == comparable
    assert not result["automatic_publication_allowed"] and not result["automatic_rewrite_allowed"]


def test_unknown_scope_and_string_channel_rejected():
    with pytest.raises(ValueError, match="UNKNOWN_PRESENTATION_SCOPE"):
        scope.absence_scope("AUTO", ["ACTION"])
    with pytest.raises(ValueError, match="OBSERVATION_TYPES_REQUIRED"):
        scope.absence_scope("ACTION_REQUIRED", "ACTION")


def test_current_real_candidate_all_scenes_read_only():
    if os.environ.get("LIVE_BROWSER_EVIDENCE") != "1":
        pytest.skip("Requires private frozen candidate")
    from scripts.export_fresh_diagnostic_scope import DIRECTORY, EVIDENCE, read, sha

    paths = [DIRECTORY / "chapters.sqlite", *EVIDENCE.iterdir()]
    before = {str(p): sha(p) for p in paths}
    binding = read(EVIDENCE / "manifest.json")["inputs"]["binding"]
    session, revision = scope.ChapterCheckpointStore(paths[0], read_only=True).load(
        project_id=binding["project_id"], run_id=binding["run_id"],
        expected_source_sha256=binding["source_sha256"])
    report = scope.prepare(session, revision)
    assert report["binding"] == binding and len(report["scenes"]) == 4
    assert report["model_calls"] == 0 and not report["published"]
    blocks = [b for row in report["scenes"] for b in row["candidate_payload"]["blocks"]]
    assert sum(b["block_type"] == "DIALOGUE" for b in blocks) == 15
    relay = "江岚把梁松上午交代的事转告沈禾"
    assert any(b["block_type"] == "ACTION" and relay in b["text"] for b in blocks)
    assert any(not any(b["block_type"] == "DIALOGUE" for b in row["candidate_payload"]["blocks"])
               for row in report["scenes"])
    assert report == scope.prepare(session, revision)
    assert json.loads(report["scenes"][0]["candidate_messages"][1]["content"]) == report["scenes"][0]["candidate_payload"]
    assert before == {str(p): sha(p) for p in paths}
