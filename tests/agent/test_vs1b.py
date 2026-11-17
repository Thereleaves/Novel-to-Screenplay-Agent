"""Bounded fake-first VS1B integration; no real Provider is constructed."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any

import pytest
from pydantic import BaseModel

from packages.agent import (
    AgentState,
    RawBlock,
    RawScreenplayScene,
    RunLifecycleStatus,
    VS1BExecutionError,
    run_vs1b_one_scene,
)
from packages.domain import (
    Character,
    DialogueLine,
    EvidenceLevel,
    Phase,
    ReviewStatus,
    Scene,
    SourceSpan,
    SpeakerType,
    StoryStructure,
)
from packages.infra.llm import LLMOutputTruncatedError

SCENE_ID = "scene:demo:0001"
CHAR_ID = "char:demo:0001"
LINE_ID = f"line:{SCENE_ID}:0001"
SPAN_ID = "src:doc_demo:0:0"


@dataclass(frozen=True)
class RecordedCall:
    stage: str
    messages: list[dict[str, str]]
    response_model: type[BaseModel]
    model_tier: str
    prompt_version: str
    trace: Any


class RecordingFakeProvider:
    def __init__(self, outcome: BaseModel | BaseException) -> None:
        self.outcome = outcome
        self.calls: list[RecordedCall] = []

    async def generate_json(
        self,
        *,
        stage: str,
        messages: list[dict[str, str]],
        response_model: type[BaseModel],
        model_tier: str,
        prompt_version: str,
        trace: Any,
    ) -> BaseModel:
        self.calls.append(
            RecordedCall(
                stage, messages, response_model, model_tier, prompt_version, trace
            )
        )
        if isinstance(self.outcome, BaseException):
            raise self.outcome
        return self.outcome

    async def generate_text(self, **kwargs: Any) -> str:
        raise AssertionError("VS1B must use generate_json")


def _inputs() -> tuple[AgentState, StoryStructure, list[SourceSpan]]:
    span = SourceSpan(
        id=SPAN_ID,
        document_id="doc_demo",
        chapter_index=0,
        paragraph_index=0,
        original_text="private source",
        normalized_text="private source",
    )
    scene = Scene(
        id=SCENE_ID,
        chapter_id="chapter:demo:0001",
        source_span_ids=[SPAN_ID],
        cast_ids=[CHAR_ID],
        summary="One scene",
        location="ROOM", time_of_day="DAY",
        confidence=0.9,
    )
    structure = StoryStructure(
        characters=[Character(id=CHAR_ID, canonical_name="A")],
        scenes=[scene],
        dialogues=[
            DialogueLine(
                id=LINE_ID,
                scene_id=SCENE_ID,
                speaker_id=CHAR_ID,
                speaker_type=SpeakerType.CHARACTER,
                text="Hello",
                source_span_ids=[SPAN_ID],
                evidence_level=EvidenceLevel.E1,
                confidence=0.9,
                review_status=ReviewStatus.APPROVED,
            )
        ],
    )
    state = AgentState(
        run_id="run:demo:0001",
        project_id="demo",
        source_artifact_id="source:demo:0001",
        phase=Phase.ADAPT,
        lifecycle_status=RunLifecycleStatus.RUNNING,
    )
    return state, structure, [span]


def _raw(*, source_scene_id: str = SCENE_ID) -> RawScreenplayScene:
    return RawScreenplayScene(
        source_scene_id=source_scene_id,
        blocks=[
            RawBlock(
                block_type="SCENE_HEADING",
                text="INT. ROOM - DAY",
                source_span_ids=[SPAN_ID],
                transformation_type="PARAPHRASE",
            ),
            RawBlock(
                block_type="DIALOGUE",
                line_id=LINE_ID,
                speaker_id=CHAR_ID,
                text="Hello",
                source_span_ids=[SPAN_ID],
                transformation_type="QUOTE",
                confidence=0.9,
            ),
        ],
    )


def _run(
    provider: RecordingFakeProvider,
    state: AgentState,
    structure: StoryStructure,
    spans: list[SourceSpan],
):
    return asyncio.run(
        run_vs1b_one_scene(
            provider, structure, spans, scene_id=SCENE_ID,
            state=state, target_format="short_drama",
        )
    )


def test_one_scene_success_uses_exactly_one_quality_call() -> None:
    state, structure, spans = _inputs()
    before_state = state.model_dump(mode="json")
    before_structure = structure.model_dump(mode="json")
    provider = RecordingFakeProvider(_raw())
    result = _run(provider, state, structure, spans)
    assert result.task_status == "SUCCEEDED"
    assert result.logical_calls == 1
    assert result.screenplay_scene is not None
    assert result.screenplay_scene.id == "screenplay-scene:demo:0001"
    assert [block.line_id for block in result.screenplay_scene.blocks] == [None, LINE_ID]
    assert result.state.phase is Phase.ADAPT
    assert result.state.task is None
    assert result.state.screenplay_artifact_id is None
    assert len(provider.calls) == 1
    call = provider.calls[0]
    assert call.stage == "ADAPT_SCENE"
    assert call.response_model is RawScreenplayScene
    assert call.model_tier == "quality"
    assert call.prompt_version == "screenplay_generate@v0.1.15"
    assert [message["role"] for message in call.messages] == ["system", "user"]
    assert state.model_dump(mode="json") == before_state
    assert structure.model_dump(mode="json") == before_structure


def test_pending_review_has_no_provider_call() -> None:
    state, structure, spans = _inputs()
    structure.dialogues[0].review_status = ReviewStatus.PENDING
    provider = RecordingFakeProvider(AssertionError("must not call Provider"))
    result = _run(provider, state, structure, spans)
    assert result.task_status == "NOT_RUN"
    assert result.logical_calls == 0
    assert result.screenplay_scene is None
    assert result.state.phase is Phase.REVIEW
    assert result.state.lifecycle_status is RunLifecycleStatus.WAITING_REVIEW
    assert result.state.pending_review_ids == [LINE_ID]
    assert provider.calls == []


def test_existing_pending_state_has_no_provider_call() -> None:
    state, structure, spans = _inputs()
    state.pending_review_ids = [CHAR_ID]
    provider = RecordingFakeProvider(AssertionError("must not call Provider"))
    result = _run(provider, state, structure, spans)
    assert result.task_status == "NOT_RUN"
    assert result.logical_calls == 0
    assert provider.calls == []


@pytest.mark.parametrize("outcome,code", [
    (RuntimeError("transport failed"), "VS1B_PROVIDER_FAILED"),
    (LLMOutputTruncatedError(), "VS1B_OUTPUT_TRUNCATED"),
    (ValueError("malformed private raw output"), "VS1B_RAW_VALIDATION_FAILED"),
    (_raw(source_scene_id="scene:demo:9999"), "VS1B_NORMALIZATION_FAILED"),
])
def test_first_error_is_classified_without_raw_text(
    outcome: BaseModel | BaseException, code: str
) -> None:
    state, structure, spans = _inputs()
    provider = RecordingFakeProvider(outcome)
    with pytest.raises(VS1BExecutionError) as excinfo:
        _run(provider, state, structure, spans)
    error = excinfo.value
    assert error.code == code
    assert error.logical_calls == 1
    assert len(provider.calls) == 1
    assert "private" not in str(error)


def test_non_raw_provider_model_fails_strict_response_validation() -> None:
    class LooseResult(BaseModel):
        source_scene_id: str
        blocks: list[dict[str, object]]

    state, structure, spans = _inputs()
    provider = RecordingFakeProvider(
        LooseResult(source_scene_id=SCENE_ID, blocks=[{"block_type": "INVALID"}])
    )
    with pytest.raises(VS1BExecutionError) as excinfo:
        _run(provider, state, structure, spans)
    assert excinfo.value.code == "VS1B_RAW_VALIDATION_FAILED"
    assert len(provider.calls) == 1


@pytest.mark.parametrize("block_index", [0, 1])
def test_missing_block_evidence_has_safe_diagnostic_and_never_calls_repair(block_index):
    state, structure, spans = _inputs()
    raw = _raw()
    raw.blocks[block_index].source_span_ids = []
    provider = RecordingFakeProvider(raw)
    with pytest.raises(VS1BExecutionError) as failure:
        _run(provider, state, structure, spans)
    assert failure.value.code == "VS1B_BLOCK_EVIDENCE_REQUIRED"
    assert failure.value.block_ordinal == block_index + 1
    assert len(provider.calls) == 1 and "private" not in str(failure.value)


@pytest.mark.parametrize("time", ["DAY", "UNKNOWN"])
def test_continuation_title_can_format_accepted_metadata_with_justified_addition(time):
    from packages.domain import TimeOfDay
    state, structure, spans = _inputs()
    structure.scenes[0].time_of_day = TimeOfDay(time)
    raw = _raw()
    heading = raw.blocks[0]
    heading.text = f"内景 - ROOM - {time}"
    heading.source_span_ids = []
    heading.transformation_type = "ADDITION"
    heading.rationale = "仅格式化已确认场景元数据，当前分段无直接标题依据，不新增地点或时间事实"
    provider = RecordingFakeProvider(raw)
    result = _run(provider, state, structure, spans)
    assert result.task_status == "SUCCEEDED" and len(provider.calls) == 1
    assert result.screenplay_scene.blocks[0].source_span_ids == []
    assert result.screenplay_scene.blocks[0].transformation_type.value == "ADDITION"
    assert spans[0].normalized_text == "private source"
    heading.text = "内景 - ROOM - NIGHT"
    with pytest.raises(VS1BExecutionError) as failure:
        _run(RecordingFakeProvider(raw), state, structure, spans)
    assert failure.value.code == "VS1B_SCENE_HEADING_TIME_MISMATCH"


def test_invalid_context_fails_before_provider() -> None:
    state, structure, spans = _inputs()
    provider = RecordingFakeProvider(AssertionError("must not call Provider"))
    with pytest.raises(VS1BExecutionError) as excinfo:
        asyncio.run(
            run_vs1b_one_scene(
                provider, structure, spans, scene_id="scene:demo:9999",
                state=state, target_format="short_drama",
            )
        )
    assert excinfo.value.code == "VS1B_CONTEXT_INVALID"
    assert excinfo.value.logical_calls == 0
    assert provider.calls == []
