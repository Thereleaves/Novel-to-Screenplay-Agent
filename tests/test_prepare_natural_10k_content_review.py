"""Offline source review: previews are not attribution, approval or paid authority."""
import json
import os
from copy import deepcopy

import pytest

from packages.agent.chapter_analysis import fingerprint
from packages.agent.narrative_layer_review import validate_narrative_review
from packages.agent.scene_partition_review import parse_partition_decision, replay_scene_partition
from packages.agent.structure_review import StructureReviewSnapshot
from packages.infra.llm import DeepSeekProvider
from packages.prompts import dialogue_attribute_v0_1 as attribution
from scripts import prepare_natural_10k_content_review as review
from tests.agent.test_partition_character_additions import missing_group
from tests.agent.test_scene_partition_review import resolve


def assert_previews(after, previews):
    assert previews["status"] == "DRAFT_PREVIEWS_NOT_AUTHORIZED_NOT_EXECUTED"
    assert not any(previews[k] for k in ("ready_for_paid_execution", "oracle_included", "narrative_annotations_included"))
    story = after.normalized().structure
    assert len(previews["requests"]) == len(story.scenes)
    for scene, request in zip(story.scenes, previews["requests"], strict=True):
        assert request["scene_id"] == scene.id
        expected = attribution.build_messages(scene,
            [c for c in story.characters if c.id in scene.cast_ids],
            [s for s in after.source_spans if s.id in scene.source_span_ids])
        assert request["messages"] == expected
        assert request["prompt_version"] == f"{attribution.PROMPT_ID}@{attribution.PROMPT_VERSION}"
        assert request["fingerprint"] == fingerprint({k: v for k, v in request.items() if k != "fingerprint"})
        payload = json.loads(request["messages"][1]["content"])
        assert not ({"expected_direct_speech", "expected_speaker_id", "narrative_layer_review"} & payload.keys())


def test_public_preview_is_exact_runtime_builder_without_oracle_or_annotation():
    before, spans, data = missing_group()
    after, _ = resolve(before, spans, parse_partition_decision(data))
    assert_previews(after, review.build_attribution_previews(after))


def test_fixed_source_annotation_builder_refuses_other_scope():
    before, _, _ = missing_group()
    with pytest.raises(ValueError, match="CONTENT_REVIEW_SCOPE_CHANGED"):
        review.build_narrative_reviews(before)


@pytest.fixture
def packet(monkeypatch):
    if os.environ.get("NATURAL_10K_STRUCTURE_PROBE_EVIDENCE") != "1":
        pytest.skip("private saved structure probe opt-in")

    def forbidden(*args, **kwargs):
        raise AssertionError("CONTENT_DRAFT_MUST_NOT_CONSTRUCT_PROVIDER")

    monkeypatch.setattr(DeepSeekProvider, "__init__", forbidden)
    result = review.prepare()
    yield result
    review.parent.check_guards(result["summary"]["protected_sha256"])


def test_real_composite_draft_preserves_old_evidence_and_keeps_review_gate(packet):
    summary = packet["summary"]
    assert summary["source_paragraphs"] == 19
    assert summary["source_ranges"] == [[0, 4], [5, 5], [6, 7], [8, 10], [11, 14], [15, 15], [16, 18]]
    assert summary["status"] == "ROLE_AND_NARRATIVE_DRAFT_NOT_APPLIED"
    assert summary["gate"] == "OTHER_STRUCTURE_REVIEW_REQUIRED" and summary["original_revision"] == 2
    assert summary["model_calls"] == summary["new_accounted_micro_cny"] == summary["accepted_units"] == 0
    assert not any(summary[k] for k in ("human_signoff", "attribution_executed", "generated", "published"))
    assert summary["accounted_micro_cny"] == 5790336 and len(summary["protected_sha256"]) == 42
    assert summary["pending_review_ids"] == [f"{kind}:natural-guduzhe-structure-probe:{suffix}"
                                            for kind, suffix in [("char", "0004"), ("char", "0005"), ("scene", "0007")]]
    assert packet["decision"]["character_confirmations"] == packet["decision"]["scene_confirmations"] == []
    before = StructureReviewSnapshot.model_validate(packet["receipt"]["before"])
    after = replay_scene_partition(before, source_spans=before.source_spans, receipt=packet["receipt"])
    assert after.model_dump(mode="json") == packet["draft"] and packet["receipt"]["version"] == 3
    assert after.source_spans == before.source_spans and after.raw.unresolved == before.raw.unresolved
    assert after.raw.characters[:3] == before.raw.characters
    assert [c.mention for c in after.raw.characters[3:]] == ["族长", "村人"]
    assert all(c.confidence == 0.0 and c.traits == c.aliases == [] and c.role_type is None
               for c in after.raw.characters[3:])
    assert [s.cast_mentions for s in after.raw.scenes] == [[], ["连殳的祖母"], ["族长", "村人"],
        ["魏连殳", "族长", "村人"], ["我", "魏连殳"], ["村人"], ["我", "魏连殳"]]
    assert after.raw.scenes[-1].confidence == 0.6


def test_real_narrative_fragments_cover_exact_source_with_uncertainty_and_reports(packet):
    after = StructureReviewSnapshot.model_validate(packet["draft"])
    reviews = packet["narrative_reviews"]
    assert len(reviews) == 7 and packet["summary"]["fragment_count"] == 45
    paragraphs = {}
    for scene in after.normalized().structure.scenes:
        spans = [s for s in after.source_spans if s.id in scene.source_span_ids]
        entry = reviews[scene.id]
        assert validate_narrative_review(scene, spans, entry["review"]) == entry
        assert entry["coverage"] == "FULL_SCENE" and entry["unreviewed_span_ids"] == []
        assert entry["semantic_verification"] == "EXPLICIT_REVIEWER_JUDGMENT"
        assert entry["review"]["reviewer"] == "AGENT" and "presentation" not in entry["review"]
        for span, p in zip(spans, entry["review"]["paragraphs"], strict=True):
            assert p["span_id"] == span.id
            assert "".join(f["quote"] for f in p["fragments"]) == span.normalized_text
            paragraphs[span.paragraph_index] = p["fragments"]
    assert sorted(paragraphs) == list(range(19))
    for i in (8, 9, 15):
        assert {f["layer"] for f in paragraphs[i]} == {"REPORTED_EVENT"}
    assert paragraphs[14][-1]["layer"] == "REPORTED_EVENT"
    assert "窥探的人来报告" in paragraphs[14][-1]["quote"] and "似乎就睡熟了" in paragraphs[14][-1]["quote"]
    assert paragraphs[13][1]["layer"] == "BACKGROUND" and paragraphs[13][1]["quote"].startswith("像一匹受伤的狼")
    assert paragraphs[7][0]["layer"] == "INTENTION" and "谈判" in paragraphs[7][0]["quote"]
    assert paragraphs[17][0]["layer"] == "CURRENT_EVENT"
    assert paragraphs[18][0]["layer"] == "BACKGROUND" and paragraphs[18][0]["quote"] == "二"


@pytest.mark.parametrize("changed", ["cast", "quote", "offset"])
def test_real_layer_binding_rejects_changed_context_and_quotes(packet, changed):
    after = StructureReviewSnapshot.model_validate(packet["draft"])
    scene = after.normalized().structure.scenes[3]
    spans = [s for s in after.source_spans if s.id in scene.source_span_ids]
    entry = deepcopy(packet["narrative_reviews"][scene.id]["review"])
    if changed == "cast":
        scene.cast_ids.pop()
    elif changed == "quote":
        entry["paragraphs"][0]["fragments"][0]["quote"] += "伪造"
    else:
        entry["paragraphs"][0]["fragments"][0]["end"] -= 1
    with pytest.raises(ValueError, match="STALE_NARRATIVE_REVIEW|NARRATIVE_EXACT_COVERAGE_REQUIRED"):
        validate_narrative_review(scene, spans, entry)


def test_real_speech_expectations_are_source_only_not_generated_lines(packet):
    after = StructureReviewSnapshot.model_validate(packet["draft"])
    audit = packet["speech_audit"]
    expected = audit["expected_direct_speech"]
    assert audit["status"] == "SOURCE_REVIEW_EXPECTATIONS_NOT_ATTRIBUTION_RESULT"
    assert audit["generated_dialogue_lines"] == 0 and not audit["oracle_sent_to_provider"]
    assert len(expected) == packet["summary"]["expected_direct_speech_count"] == 4
    assert [e["expected_speaker_name"] for e in expected] == ["连殳的祖母", "魏连殳", "村人", "魏连殳"]
    assert expected[2]["citation"]["quote"] == "奇怪！他说‘都可以’哩！我们看去罢！"
    assert len(audit["not_separate_lines"]) == 4 and len(audit["review_only_fragments"]) == 1
    spans = {s.id: s for s in after.source_spans}
    for item in expected + audit["not_separate_lines"] + audit["review_only_fragments"]:
        c = item["citation"]
        assert spans[c["span_id"]].normalized_text[c["start"]:c["end"]] == c["quote"]
        assert "line_id" not in item and "speaker_id" not in item
    assert_previews(after, packet["attribution_previews"])


def test_real_export_is_private_new_non_executable_draft(packet, tmp_path):
    output = tmp_path / "content-review"
    review.export(packet, output)
    assert output.stat().st_mode & 0o777 == 0o700
    assert {p.name for p in output.iterdir()} == {f"{k}.json" for k in packet}
    assert len(packet) == 7
    for key, value in packet.items():
        path = output / f"{key}.json"
        assert path.stat().st_mode & 0o777 == 0o600 and review.parent.read(path) == value
    with pytest.raises(FileExistsError):
        review.export(packet, output)


@pytest.mark.parametrize("changed", ["guard", "approval", "annotation", "oracle"])
def test_forged_export_does_not_create_files(packet, tmp_path, changed):
    packet = deepcopy(packet)
    if changed == "guard":
        key = review.PARENT_REPORT.relative_to(review.ROOT).as_posix()
        packet["summary"]["protected_sha256"][key] = "0" * 64
    elif changed == "approval":
        packet["summary"]["human_signoff"] = True
    elif changed == "annotation":
        next(iter(packet["narrative_reviews"].values()))["review"]["reason"] += "改写"
    else:
        packet["attribution_previews"]["requests"][0]["messages"][1]["content"] += "答案"
    output = tmp_path / "forged"
    with pytest.raises(ValueError, match="PARENT_EVIDENCE_CHANGED|CONTENT_DRAFT_BINDING_CHANGED"):
        review.export(packet, output)
    assert not output.exists()
