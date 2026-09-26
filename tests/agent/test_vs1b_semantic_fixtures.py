"""B-owned semantic acceptance fixtures for the VS1B single-scene pipeline.

每个 fixture 自包含：输入 SourceSpan / canonical 结构 / agent state / 候选模型输出 /
预期行为（确定性结果 + 语义标注）。本测试只做确定性与标注完备性断言；语义判定本身
由 B 按 ``notes/eval/vs1b_scene_acceptance_v0.1.md`` 人工复核后记录。

关键断言：``semantic_verdict == FAIL`` 且无确定性错误码的样例，必须确实被硬门禁放行——
这正是语义验收层存在的理由（详见验收说明 §4）。
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import BaseModel

from packages.agent import (
    AgentState,
    RunLifecycleStatus,
    VS1BExecutionError,
    run_vs1b_one_scene,
)
from packages.domain import (
    Phase,
    ScreenplayBlockType,
    SourceSpan,
    StoryStructure,
)

FIXTURE_DIR = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "vs1b_semantic"

ALLOWED_CATEGORIES = {
    "fidelity",
    "narrator_integrity",
    "narrator_disguise",
    "intent",
    "completeness",
    "omission",
    "addition_guard",
    "unsupported_addition",
    "reassigned_speaker",
    "gate",
}

REQUIRED_CONTENT_FORMS = {
    "character_dialogue",
    "narrator",
    "inner_voice",
    "action",
    "reassigned_speaker",
}

REQUIRED_CASES = {
    "unknown_blocked",
    "reassigned_speaker",
    "narrator_disguise",
    "omitted_key_action",
    "unsupported_addition",
}


class _RecordingFakeProvider:
    """Minimal frozen-Provider stand-in; records calls, never touches a network."""

    def __init__(self, outcome: BaseModel | None) -> None:
        self.outcome = outcome
        self.calls: list[dict[str, Any]] = []

    async def generate_json(self, *, stage, messages, response_model, model_tier,
                            prompt_version, trace) -> BaseModel:
        self.calls.append(
            {
                "stage": stage,
                "messages": messages,
                "response_model": response_model,
                "model_tier": model_tier,
                "prompt_version": prompt_version,
                "trace": trace,
            }
        )
        if self.outcome is None:
            raise AssertionError("fixture forbids any Provider call")
        return self.outcome

    async def generate_text(self, **kwargs: Any) -> str:
        raise AssertionError("VS1B must use generate_json")


def _fixture_paths() -> list[Path]:
    return sorted(FIXTURE_DIR.glob("vs1b-sem-*.json"))


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


FIXTURES = [_load(path) for path in _fixture_paths()]
FIXTURE_IDS = [item["fixture_id"] for item in FIXTURES]


@pytest.fixture(params=FIXTURES, ids=FIXTURE_IDS)
def fixture(request) -> dict:
    return request.param


def _build(fixture: dict):
    spans = [SourceSpan.model_validate(item) for item in fixture["source_spans"]]
    structure = StoryStructure.model_validate(
        {
            "characters": fixture["structure"]["characters"],
            "scenes": fixture["structure"]["scenes"],
            "dialogues": fixture["structure"]["dialogues"],
            "schema_version": fixture["structure"].get("schema_version", "0.1"),
        }
    )
    state = AgentState.model_validate(fixture["agent_state"])
    return state, structure, spans


def _run(fixture: dict, provider: _RecordingFakeProvider):
    state, structure, spans = _build(fixture)
    scene_id = fixture["structure"]["scenes"][0]["id"]
    return asyncio.run(
        run_vs1b_one_scene(
            provider,
            structure,
            spans,
            scene_id=scene_id,
            state=state,
            target_format=fixture["target_format"],
        )
    )


def _provider_for(fixture: dict) -> _RecordingFakeProvider:
    candidate = fixture["provider_candidate"]
    if candidate is None:
        return _RecordingFakeProvider(None)
    from packages.agent import RawScreenplayScene

    return _RecordingFakeProvider(RawScreenplayScene.model_validate(candidate))


# --- 确定性重放 ---------------------------------------------------------------


def test_fixture_replays_to_expected_deterministic_outcome(fixture: dict) -> None:
    expected = fixture["expected"]
    provider = _provider_for(fixture)
    code = expected["deterministic_error_code"]

    if code is not None:
        with pytest.raises(VS1BExecutionError) as excinfo:
            _run(fixture, provider)
        assert excinfo.value.code == code, fixture["fixture_id"]
        assert excinfo.value.logical_calls == expected["logical_calls"]
    else:
        result = _run(fixture, provider)
        assert result.task_status == expected["task_status"], fixture["fixture_id"]
        assert result.logical_calls == expected["logical_calls"]
        if expected["task_status"] == "NOT_RUN":
            assert result.screenplay_scene is None
            assert result.state.phase is Phase.REVIEW
            assert result.state.lifecycle_status is RunLifecycleStatus.WAITING_REVIEW
            assert result.state.pending_review_ids
        else:
            assert result.screenplay_scene is not None

    assert len(provider.calls) == expected["logical_calls"], fixture["fixture_id"]
    if expected["logical_calls"] == 0:
        assert provider.calls == []


def test_successful_fixtures_satisfy_canonical_invariants(fixture: dict) -> None:
    """SUCCEEDED 的样例必须满足 A 的 canonical 不变量（此处独立复述一遍）。"""
    if fixture["expected"]["task_status"] != "SUCCEEDED":
        pytest.skip("only successful fixtures produce a screenplay scene")
    result = _run(fixture, _provider_for(fixture))
    scene = result.screenplay_scene
    assert scene is not None
    assert scene.blocks[0].block_type is ScreenplayBlockType.SCENE_HEADING
    input_line_ids = {item["id"] for item in fixture["structure"]["dialogues"]}
    emitted = [block.line_id for block in scene.blocks if block.line_id]
    assert sorted(emitted) == sorted(input_line_ids), "exactly-once line coverage"
    assert len(emitted) == len(set(emitted))


def test_error_fixtures_do_not_leak_source_text(fixture: dict) -> None:
    if fixture["expected"]["deterministic_error_code"] is None:
        pytest.skip("only rejection fixtures raise")
    with pytest.raises(VS1BExecutionError) as excinfo:
        _run(fixture, _provider_for(fixture))
    message = str(excinfo.value)
    for span in fixture["source_spans"]:
        assert span["normalized_text"] not in message
    for dialogue in fixture["structure"]["dialogues"]:
        assert dialogue["text"] not in message


# --- 语义层存在的理由：违规样例穿过硬门禁 --------------------------------------


def test_semantic_failures_pass_the_deterministic_gate(fixture: dict) -> None:
    """语义判 FAIL 的样例不得被确定性门禁捕获——否则说明分类边界标错了。"""
    expected = fixture["expected"]
    if expected["error_class"] != "semantic":
        pytest.skip("only semantic-class fixtures assert the gap")
    assert expected["semantic_verdict"] == "FAIL"
    assert expected["deterministic_error_code"] is None
    result = _run(fixture, _provider_for(fixture))
    assert result.task_status == "SUCCEEDED", (
        f"{fixture['fixture_id']} 语义失败样例未被硬门禁拒绝（预期如此），"
        "但也不应出现其它失败"
    )


def test_error_classification_is_consistent(fixture: dict) -> None:
    """确定性错误 / 语义错误 / 无错误 三类必须自洽（A 需求清单 §三 B1 第 4 项）。"""
    expected = fixture["expected"]
    error_class = expected["error_class"]
    assert error_class in {"none", "deterministic", "semantic"}, fixture["fixture_id"]
    if error_class == "deterministic":
        assert expected["semantic_verdict"] is None, (
            "确定性错误不得同时标成语义判定结论"
        )
    elif error_class == "none":
        assert expected["deterministic_error_code"] is None
        assert expected["semantic_verdict"] == "PASS"
    else:
        assert expected["deterministic_error_code"] is None, (
            "语义错误必须由硬门禁放行，否则分类错误"
        )
        assert expected["semantic_verdict"] == "FAIL"


# --- 标注完备性：每个判断可追溯到原文证据 --------------------------------------


def test_semantic_checks_are_well_formed(fixture: dict) -> None:
    checks = fixture["expected"]["semantic_checks"]
    assert checks, f"{fixture['fixture_id']} 缺少语义检查项"
    known_span_ids = {item["id"] for item in fixture["source_spans"]}
    for item in checks:
        assert item["category"] in ALLOWED_CATEGORIES, item["id"]
        assert item["requirement"].strip()
        assert item["expected_behavior"].strip()
        assert item["evidence_spans"], f"{item['id']} 必须给出证据 span"
        assert set(item["evidence_spans"]) <= known_span_ids, (
            f"{item['id']} 引用了不存在的 span"
        )


def test_fixture_provenance_and_state_are_declared(fixture: dict) -> None:
    assert fixture["provenance"]["rights"], "fixture 必须声明素材来源/权利状态"
    assert fixture["provenance"]["author"] == "B"
    assert fixture["covers"]
    state = fixture["agent_state"]
    assert state["project_id"] == fixture["project_id"]


# --- 覆盖矩阵：A 点名的内容形态与用例 ------------------------------------------


def test_fixture_set_covers_required_content_forms() -> None:
    covered = {form for item in FIXTURES for form in item["covers"]}
    assert REQUIRED_CONTENT_FORMS <= covered, REQUIRED_CONTENT_FORMS - covered


def test_fixture_set_covers_required_cases() -> None:
    covered = {case for item in FIXTURES for case in item["required_cases"]}
    assert REQUIRED_CASES <= covered, REQUIRED_CASES - covered


def test_fixture_ids_and_files_are_consistent() -> None:
    assert len(FIXTURES) == len(FIXTURE_IDS) == len(set(FIXTURE_IDS))
    assert len(FIXTURES) >= 6, "语义验收集不应少于 6 个样例"


def test_fixture_set_separates_deterministic_and_semantic_errors() -> None:
    classes = {item["expected"]["error_class"] for item in FIXTURES}
    assert {"none", "deterministic", "semantic"} <= classes
    assert len([item for item in FIXTURES if item["expected"]["error_class"] == "semantic"]) >= 4
