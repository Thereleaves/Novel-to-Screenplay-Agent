from copy import deepcopy

import pytest

from packages.agent.dialogue_proposal import (
    PausePlan,
    RawPauseProposal,
    digest,
    propose_pauses,
    validate_proposal,
)
from packages.infra.llm import MockProvider
from tests.agent.test_dialogue_quality import inputs  # noqa: F401


def case(values):
    request, _, _ = values
    request.lines[0].text = "第1号档案室登记核对完了。"
    plan = PausePlan(input_sha256=digest(request.model_dump()), target_line_id="line:1", objective="仅调整停顿")
    raw = {"edits": [{"line_id": "line:1", "before": request.lines[0].text,
                      "after": "第1号档案室登记，核对完了。", "reason": "分开登记与核对完了"}]}
    return request, plan, raw


@pytest.mark.asyncio
async def test_proposes_without_mutating_or_approving(inputs):  # noqa: F811
    request, plan, raw = case(inputs)
    before = deepcopy(request.model_dump())
    record = {}
    result = await propose_pauses(MockProvider({"PROPOSE_DIALOGUE_PAUSES": raw}), request, plan, record=record)
    assert request.model_dump() == before
    assert result["proposed_lines"][0]["speaker_id"] == request.lines[0].speaker_id
    assert result["proposed_lines"][0]["text"] == raw["edits"][0]["after"]
    assert not result["applied"] and not result["canonical_artifact"]
    assert not result["automatic_publication_allowed"] and result["requires_human_review"]
    assert result["quality_improved"] == "NOT_EVALUATED"
    assert record["structured_response"] == raw


def test_no_change_is_valid(inputs):  # noqa: F811
    request, plan, _ = case(inputs)
    result = validate_proposal(request, plan, RawPauseProposal(edits=[]))
    assert result["status"] == "NO_CHANGE"
    assert result["original_lines"] == result["proposed_lines"]


def test_untargeted_lines_and_order_are_frozen(inputs):  # noqa: F811
    request, _, raw = case(inputs)
    request.lines.append(request.lines[0].model_copy(update={"line_id": "line:2", "text": "先核对，再登记。"}))
    plan = PausePlan(input_sha256=digest(request.model_dump()), target_line_id="line:1", objective="停顿")
    result = validate_proposal(request, plan, RawPauseProposal.model_validate(raw))
    assert result["proposed_lines"][1] == request.lines[1].model_dump()
    assert [line["line_id"] for line in result["proposed_lines"]] == ["line:1", "line:2"]
    assert result["proposal_sha256"] == digest({key: value for key, value in result.items() if key != "proposal_sha256"})


@pytest.mark.asyncio
async def test_rejected_structured_response_is_preserved(inputs):  # noqa: F811
    request, plan, raw = case(inputs)
    raw["edits"][0]["after"] = "档案已打开。"
    record = {}
    with pytest.raises(ValueError, match="NON_PAUSE_CHANGE_FORBIDDEN"):
        await propose_pauses(MockProvider({"PROPOSE_DIALOGUE_PAUSES": raw}), request, plan, record=record)
    assert record["structured_response"] == raw


@pytest.mark.parametrize("mutation", ["word", "negation", "digit", "question", "space", "owner", "before", "extra", "noop", "many", "stale"])
def test_reject_unsafe_edit(inputs, mutation):  # noqa: F811
    request, plan, raw = case(inputs)
    edit = raw["edits"][0]
    if mutation == "word": edit["after"] = "核对完了。"
    if mutation == "negation": edit["after"] = "第1号档案室登记没核对完。"
    if mutation == "digit": edit["after"] = "第2号档案室登记核对完了。"
    if mutation == "question": edit["after"] = "第1号档案室登记核对完了？"
    if mutation == "space": edit["after"] = "第1号档案室 登记核对完了。"
    if mutation == "owner": edit["line_id"] = "another"
    if mutation == "before": edit["before"] = "不匹配的原稿"
    if mutation == "extra": edit["speaker_id"] = "char:other"
    if mutation == "noop": edit["after"] = edit["before"]
    if mutation == "many": raw["edits"].append(deepcopy(edit))
    if mutation == "stale": plan.input_sha256 = "old"
    with pytest.raises(ValueError):
        validate_proposal(request, plan, RawPauseProposal.model_validate(raw))


@pytest.mark.asyncio
async def test_stale_plan_fails_before_provider(inputs):  # noqa: F811
    request, plan, _ = case(inputs)
    plan.input_sha256 = "old"
    class Forbidden:
        async def generate_json(self, **kwargs):
            raise AssertionError("Network must not be used")
    with pytest.raises(ValueError, match="PROPOSAL_INPUT_MISMATCH"):
        await propose_pauses(Forbidden(), request, plan, record={})
