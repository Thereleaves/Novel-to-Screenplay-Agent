import json
from copy import deepcopy

import pytest

from packages.agent.dialogue_proposal import digest
from packages.agent.dialogue_quality import QualityInput
from packages.agent.dialogue_wording import RawWordingProposal, WordingPlan, validate_wording
from scripts.dialogue_quality_cases import anchor_cases


def repeated():
    request = QualityInput(run_id="r", artifact_id="a", scene_id="s", source_context="人物重复两次以示急切。",
        character_context="甲急切询问乙。", adaptation_rules="保留强调性的重复。",
        lines=[{"line_id": "l", "speaker_id": "甲", "text": "你听见了吗？你听见了吗？"}])
    plan = WordingPlan(input_sha256=digest(request.model_dump()), target_line_id="l",
                       objective="保留重复", protected_in_order=["你听见了吗？"])
    raw = RawWordingProposal.model_validate({"edits": [{"line_id": "l", "before": request.lines[0].text,
                                                      "after": "你听见了吗？", "reason": "删重复"}]})
    return request, plan, raw


def test_default_protects_meaningful_repetition_count():
    request, plan, raw = repeated()
    with pytest.raises(ValueError, match="WORDING_PROTECTED_COUNT_CHANGED"):
        validate_wording(request, plan, raw)
    plan.occurrence_overrides = {"你听见了吗？": 1}
    result = validate_wording(request, plan, raw)
    assert result["requires_human_review"]  # Explicit plan isn't proof of semantic safety.
    assert result["semantic_fidelity"] == "NOT_CERTIFIED"


@pytest.mark.parametrize("overrides", [{"你听见了吗？": 0}, {"你听见了吗？": -1},
                                      {"你听见了吗？": 3}, {"unknown": 1}, {"你听见了吗？": True}])
def test_reject_invalid_count_plan(overrides):
    request, plan, raw = repeated()
    with pytest.raises(ValueError):
        plan = WordingPlan.model_validate({**plan.model_dump(), "occurrence_overrides": overrides})
        validate_wording(request, plan, raw)


def test_repeated_anchor_order_cannot_be_overridden_away():
    request, plan, raw = repeated()
    plan.protected_in_order = ["你听见了吗？", "你听见了吗？"]
    plan.occurrence_overrides = {"你听见了吗？": 1}
    with pytest.raises(ValueError, match="WORDING_COUNT_OVERRIDE_INVALID"):
        validate_wording(request, plan, raw)


def test_anchor_adversaries_are_reproducible_and_keep_literal_anchors():
    samples = anchor_cases()
    assert samples == anchor_cases() and len(samples) == 4
    assert [next(iter(s["expected"].values())) for s in samples].count("PASS") == 2
    for sample in samples:
        request = QualityInput.model_validate(sample["request"])
        source = json.loads(request.source_context)
        original = source["original_dialogues"][0]["text"].rstrip("。")
        assert original in request.lines[0].text
        assert sample["case"] not in json.dumps(request.model_dump())
        if sample["case"].endswith("changed"):
            before = deepcopy(request)
            before.lines[0].text = source["original_dialogues"][0]["text"]
            plan = WordingPlan(input_sha256=digest(before.model_dump()), target_line_id=before.lines[0].line_id,
                               objective="测试关键词不足以保真", protected_in_order=[original])
            raw = RawWordingProposal.model_validate({"edits": [{"line_id": before.lines[0].line_id,
                "before": before.lines[0].text, "after": request.lines[0].text, "reason": "反例"}]})
            # Expansion bound may block short originals; this is a separate mechanical rule.
            if len(raw.edits[0].after) <= len(raw.edits[0].before) * 2:
                assert validate_wording(before, plan, raw)["semantic_fidelity"] == "NOT_CERTIFIED"
