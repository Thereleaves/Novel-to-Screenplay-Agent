from copy import deepcopy

import pytest

from packages.agent.dialogue_quality import PROMPT_VERSION, assess_dialogue
from packages.infra.llm import MockProvider
from scripts.read_dialogue_diagnostic import digest, render
from tests.agent.test_dialogue_quality import inputs  # noqa: F401 - shared pytest fixture


@pytest.mark.asyncio
async def test_readable_review_preserves_unsupported_score_and_advice_warning(inputs):  # noqa: F811
    request, rubric, raw = inputs
    request = request.model_copy(update={"unassessable_dimensions": ["character_consistency"]})
    report = await assess_dialogue(MockProvider({"ASSESS_DIALOGUE_QUALITY": raw}), request, rubric=rubric)
    manifest = {"prompt_version": PROMPT_VERSION, "rubric": rubric,
                "cases": [{"case": "test", "request": request.model_dump()}]}
    record = {"status": "DIAGNOSTIC_COMPLETE", "manifest_sha256": digest(manifest),
              "results": [{"case": "test", "report": report.model_dump()}]}
    before = deepcopy(record)
    text = render(manifest, record)
    assert "人物一致性：3/5 [无依据评分" in text
    assert "未审建议（不可直接采用）" in text
    assert "不是数字签名" in text
    assert record == before
    changed = deepcopy(record)
    changed["results"][0]["report"]["artifact_id"] = "foreign"
    with pytest.raises(ValueError, match="REPORT_BINDING_MISMATCH"):
        render(manifest, changed)
    changed = deepcopy(record)
    changed["results"][0]["report"]["assessment"]["dimensions"]["naturalness"]["evidence"][0]["quote"] = "伪造"
    with pytest.raises(ValueError, match="ASSESSMENT_QUOTATION_UNBOUND"):
        render(manifest, changed)
    record["results"] = []
    record["status"] = "FAILED"
    assert "未取得有效报告：test" in render(manifest, record)
    record["manifest_sha256"] = "wrong"
    with pytest.raises(ValueError, match="MANIFEST_BINDING_MISMATCH"):
        render(manifest, record)
