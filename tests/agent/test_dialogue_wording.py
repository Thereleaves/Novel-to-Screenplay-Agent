import json
from copy import deepcopy
from pathlib import Path

import pytest

from packages.agent.dialogue_proposal import digest
from packages.agent.dialogue_wording import RawWordingProposal, validate_wording
from scripts.check_wording_trial import fixture, trial


def proposal():
    request, plan, _ = fixture()
    raw = {"edits": [{"line_id": "line:1", "before": request.lines[0].text,
                      "after": "先核对，再登记。不要拆文件袋。", "reason": "删除套话"}]}
    return request, plan, raw


def test_guard_preserves_other_lines_and_does_not_certify_semantics():
    request, plan, raw = proposal()
    before = request.model_dump()
    result = validate_wording(request, plan, RawWordingProposal.model_validate(raw))
    assert request.model_dump() == before
    assert result["proposed_lines"][1] == before["lines"][1]
    assert result["proposed_lines"][0]["speaker_id"] == before["lines"][0]["speaker_id"]
    assert not result["applied"] and not result["automatic_publication_allowed"]
    assert result["requires_human_review"] and result["semantic_fidelity"] == "NOT_CERTIFIED"
    # Anchors alone cannot detect contradictory framing; never call this a fidelity pass.
    raw["edits"][0]["after"] = "别先核对，再登记；我没说不要拆文件袋。"
    result = validate_wording(request, plan, RawWordingProposal.model_validate(raw))
    assert result["semantic_fidelity"] == "NOT_CERTIFIED" and result["requires_human_review"]


@pytest.mark.parametrize("mutation", ["stale", "target", "before", "omission", "negation", "order", "two", "speaker"])
def test_reject_mechanical_violations(mutation):
    request, plan, raw = proposal()
    edit = raw["edits"][0]
    if mutation == "stale": plan.input_sha256 = "old"
    if mutation == "target": edit["line_id"] = "line:2"
    if mutation == "before": edit["before"] = "old"
    if mutation == "omission": edit["after"] = "不要拆文件袋。"
    if mutation == "negation": edit["after"] = "先核对，再登记。拆文件袋。"
    if mutation == "order": edit["after"] = "不要拆文件袋。先核对，再登记。"
    if mutation == "two": raw["edits"].append(deepcopy(edit))
    if mutation == "speaker": edit["speaker_id"] = "unknown"
    with pytest.raises(ValueError):
        validate_wording(request, plan, RawWordingProposal.model_validate(raw))


class Fake:
    def __init__(self, rubric, no_change=False):
        self.calls = []
        self.rubric = rubric
        self.no_change = no_change

    async def generate_json(self, **kwargs):
        self.calls.append(kwargs)
        if kwargs["stage"] == "PROPOSE_DIALOGUE_WORDING":
            raw = {"edits": []} if self.no_change else proposal()[2]
        else:
            request = json.loads(kwargs["messages"][-1]["content"])
            evidence = [{"line_id": line["line_id"], "quote": line["text"]} for line in request["lines"]]
            raw = {"dimensions": {name: {"score": None, "reason": "测试", "suggestion": "复核", "evidence": evidence}
                                  for name in self.rubric["dimensions"]},
                   "constraints": {name: {"result": "UNCERTAIN", "reason": "测试", "evidence": evidence}
                                   for name in self.rubric["hard_constraints"]}}
        return kwargs["response_model"].model_validate(raw)


@pytest.mark.asyncio
@pytest.mark.parametrize("no_change", [False, True])
async def test_trial_blinding_and_no_change_stop(no_change):
    rubric = json.loads((Path(__file__).resolve().parents[2] / "notes/fixtures/dialogue_quality_rubric_v0.1.json").read_text())
    provider, record = Fake(rubric, no_change), {}
    await trial(provider, rubric, record)
    if no_change:
        assert len(provider.calls) == 1 and record["status"] == "NO_CHANGE"
        assert "reports" not in record
        return
    assert len(provider.calls) == 3 and not record["automatic_acceptance"]
    payloads = [json.loads(call["messages"][-1]["content"]) for call in provider.calls[1:]]
    assert payloads[0]["run_id"] == payloads[1]["run_id"]
    assert payloads[0]["artifact_id"] == payloads[1]["artifact_id"]
    assert {**payloads[0], "lines": []} == {**payloads[1], "lines": []}
    assert "plan" not in payloads[0] and "variant" not in payloads[0]
    assert record["reports"]["original"]["input_sha256"] == digest(fixture()[0].model_dump())
    assert record["reports"]["proposal"]["input_sha256"] != record["reports"]["original"]["input_sha256"]
