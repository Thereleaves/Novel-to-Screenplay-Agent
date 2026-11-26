from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from pydantic import BaseModel

from packages.agent import (
    AgentState,
    RawCharacter,
    RawScene,
    RawStoryStructure,
    RunLifecycleStatus,
    VS1AExecutionError,
    VS1AMode,
    run_vs1a,
)
from packages.agent.dialogue_normalization import RawDialogueLine, RawDialogueSet
from packages.domain import Phase, SourceSpan, Task
from packages.infra.llm import LLMCallRecord, ModelTier

PROJECT_ID = "proj_test"
CHAPTER_ID = "chapter:proj_test:0001"
ALICE_ID = "char:proj_test:0001"
BOB_ID = "char:proj_test:0002"


@dataclass(frozen=True)
class RecordedProviderCall:
    stage: str
    messages: list[dict[str, str]]
    response_model: type[BaseModel]
    model_tier: ModelTier
    prompt_version: str
    trace: Any


class RecordingFakeProvider:
    """Test-only LLMProvider implementation with deterministic queued outcomes."""

    def __init__(self, outcomes: list[BaseModel | BaseException]) -> None:
        self._outcomes = list(outcomes)
        self.calls: list[RecordedProviderCall] = []

    async def generate_json(
        self,
        *,
        stage: str,
        messages: list[dict[str, str]],
        response_model: type[BaseModel],
        model_tier: ModelTier = "fast",
        prompt_version: str = "",
        trace: Any = None,
    ) -> BaseModel:
        self.calls.append(
            RecordedProviderCall(
                stage=stage,
                messages=messages,
                response_model=response_model,
                model_tier=model_tier,
                prompt_version=prompt_version,
                trace=trace,
            )
        )
        if not self._outcomes:
            raise AssertionError("RecordingFakeProvider response sequence exhausted")
        outcome = self._outcomes.pop(0)
        if isinstance(outcome, BaseException):
            raise outcome
        if isinstance(trace, list):
            trace.append(
                LLMCallRecord(
                    stage=stage,
                    model="recording-fake",
                    model_tier=model_tier,
                    prompt_version=prompt_version,
                    prompt_tokens=11,
                    completion_tokens=7,
                    total_tokens=18,
                    latency_ms=3,
                )
            )
        return outcome

    async def generate_text(
        self,
        *,
        stage: str,
        messages: list[dict[str, str]],
        model_tier: ModelTier = "fast",
        prompt_version: str = "",
        trace: Any = None,
    ) -> str:
        raise AssertionError("VS1A must use generate_json, not generate_text")


def _span(index: int) -> SourceSpan:
    return SourceSpan(
        id=f"src:doc_test:0:{index}",
        document_id="doc_test",
        chapter_index=0,
        paragraph_index=index,
        original_text=f"original paragraph {index}",
        normalized_text=f"paragraph {index}",
    )


def _spans() -> list[SourceSpan]:
    return [_span(index) for index in range(3)]


def _state() -> AgentState:
    return AgentState(
        run_id="run_vs1a_test",
        project_id=PROJECT_ID,
        source_artifact_id="artifact_source_test",
    )


@pytest.mark.asyncio
async def test_opt_in_structure_pause_keeps_raw_and_stops_before_dialogue():
    raw = _raw_structure(low_character_confidence=True)
    provider = RecordingFakeProvider([raw])
    result = await run_vs1a(provider, _spans(), chapter_id=CHAPTER_ID,
                            state=_state(), pause_structure_review=True)
    assert len(provider.calls) == 1
    assert result.final_phase == Phase.REVIEW
    assert result.state.lifecycle_status == RunLifecycleStatus.WAITING_REVIEW
    assert result.pending_review_ids
    assert result.dialogue_results == []
    assert result.story_structure.dialogues == []
    assert result.structure_review_snapshot.raw == raw
    assert result.structure_review_snapshot.raw is not raw
    assert result.state.screenplay_artifact_id is None


@pytest.mark.asyncio
async def test_conflicting_structure_policy_rejected_without_provider_call():
    provider = RecordingFakeProvider([])
    with pytest.raises(ValueError, match="mutually exclusive"):
        await run_vs1a(provider, _spans(), chapter_id=CHAPTER_ID, state=_state(),
                       pause_structure_review=True, reject_structure_review=True)
    assert provider.calls == []


def _raw_structure(*, low_character_confidence: bool = False) -> RawStoryStructure:
    return RawStoryStructure(
        characters=[
            RawCharacter(
                mention="Alice",
                aliases=["Al"],
                role_type="lead",
                traits=["direct"],
                confidence=0.69 if low_character_confidence else 0.95,
                evidence_span_ids=[_span(0).id],
            ),
            RawCharacter(
                mention="Bob",
                aliases=[],
                role_type="support",
                traits=["calm"],
                confidence=0.95,
                evidence_span_ids=[_span(1).id],
            ),
        ],
        scenes=[
            RawScene(
                start_span_id=_span(0).id,
                end_span_id=_span(0).id,
                location="hall",
                time_of_day="DAY",
                summary="Alice enters.",
                beats=["entry"],
                boundary_reason="location established",
                cast_mentions=["Alice"],
                confidence=0.95,
                evidence_span_ids=[_span(0).id],
            ),
            RawScene(
                start_span_id=_span(1).id,
                end_span_id=_span(1).id,
                location="room",
                time_of_day="DAY",
                summary="Alice meets Bob.",
                beats=["meeting"],
                boundary_reason="location changed",
                cast_mentions=["Alice", "Bob"],
                confidence=0.95,
                evidence_span_ids=[_span(1).id],
            ),
            RawScene(
                start_span_id=_span(2).id,
                end_span_id=_span(2).id,
                location="street",
                time_of_day="NIGHT",
                summary="Bob leaves.",
                beats=["departure"],
                boundary_reason="time changed",
                cast_mentions=["Bob"],
                confidence=0.95,
                evidence_span_ids=[_span(2).id],
            ),
        ],
    )


def _dialogue(
    scene_index: int,
    *,
    speaker_id: str | None,
    speaker_type: str = "CHARACTER",
    confidence: float = 0.95,
) -> RawDialogueSet:
    return RawDialogueSet(
        lines=[
            RawDialogueLine(
                text=f"line {scene_index}",
                span_ids=[_span(scene_index).id],
                speaker_id=speaker_id,
                speaker_type=speaker_type,
                evidence_level="E1",
                confidence=confidence,
                cue_before=None,
                emotion=None,
                reasoning="Explicit synthetic test evidence.",
                alternative_speakers=[],
                review_reason=(
                    "Synthetic attribution remains unresolved."
                    if speaker_type == "UNKNOWN"
                    else None
                ),
            )
        ]
    )


def _resolved_dialogues() -> list[RawDialogueSet]:
    return [
        _dialogue(0, speaker_id=ALICE_ID),
        _dialogue(1, speaker_id=BOB_ID),
        _dialogue(2, speaker_id=None, speaker_type="NARRATOR", confidence=0.30),
    ]


def _user_payload(call: RecordedProviderCall) -> dict[str, Any]:
    return json.loads(call.messages[1]["content"])


def _assert_no_screenplay_calls(provider: RecordingFakeProvider) -> None:
    assert Task.ADAPT_SCENE.value not in [call.stage for call in provider.calls]
    assert all("screenplay" not in call.prompt_version for call in provider.calls)


@pytest.mark.asyncio
async def test_s0_runs_only_structure_and_returns_canonical_core() -> None:
    provider = RecordingFakeProvider([_raw_structure()])

    result = await run_vs1a(
        provider,
        _spans(),
        chapter_id=CHAPTER_ID,
        state=_state(),
        mode=VS1AMode.STRUCTURE,
    )

    assert [call.stage for call in provider.calls] == [Task.EXTRACT_STRUCTURE.value]
    assert provider.calls[0].response_model is RawStoryStructure
    assert result.story_structure is None
    assert result.dialogue_results == []
    assert len(result.structure_core.structure.characters) == 2
    assert len(result.structure_core.structure.scenes) == 3
    assert result.final_phase is Phase.ANALYZE
    assert result.state.phase is Phase.ANALYZE
    assert result.state.task is Task.EXTRACT_STRUCTURE
    assert result.call_traces[0].model == "recording-fake"
    assert result.call_traces[0].latency_ms == 3
    assert result.call_traces[0].input_tokens == 11
    assert result.call_traces[0].output_tokens == 7
    assert result.call_traces[0].repaired is False
    assert result.call_traces[0].retry_count is None
    _assert_no_screenplay_calls(provider)


@pytest.mark.asyncio
async def test_s1_selects_first_multi_cast_scene_with_full_context() -> None:
    provider = RecordingFakeProvider(
        [_raw_structure(), _dialogue(1, speaker_id=BOB_ID)]
    )

    result = await run_vs1a(
        provider,
        _spans(),
        chapter_id=CHAPTER_ID,
        state=_state(),
        mode=VS1AMode.ONE_SCENE,
    )

    assert [call.stage for call in provider.calls] == [
        Task.EXTRACT_STRUCTURE.value,
        Task.ATTRIBUTE_DIALOGUE.value,
    ]
    assert provider.calls[1].response_model is RawDialogueSet
    payload = _user_payload(provider.calls[1])
    assert payload["scene"]["scene_id"] == "scene:proj_test:0002"
    assert [item["id"] for item in payload["source_spans"]] == [_span(1).id]
    assert [item["character_id"] for item in payload["cast"]] == [ALICE_ID, BOB_ID]
    assert result.dialogue_results[0].scene_id == "scene:proj_test:0002"
    assert result.story_structure is None
    assert result.final_phase is Phase.ANALYZE
    _assert_no_screenplay_calls(provider)


@pytest.mark.asyncio
async def test_full_calls_each_scene_and_assembles_unchanged_structure_core() -> None:
    raw = _raw_structure()
    provider = RecordingFakeProvider([raw, *_resolved_dialogues()])

    result = await run_vs1a(
        provider,
        _spans(),
        chapter_id=CHAPTER_ID,
        state=_state(),
        mode=VS1AMode.FULL,
    )

    scene_count = len(result.structure_core.structure.scenes)
    assert len(provider.calls) == 1 + scene_count
    assert [call.stage for call in provider.calls] == [
        Task.EXTRACT_STRUCTURE.value,
        *([Task.ATTRIBUTE_DIALOGUE.value] * scene_count),
    ]
    for scene, call in zip(
        result.structure_core.structure.scenes,
        provider.calls[1:],
        strict=True,
    ):
        payload = _user_payload(call)
        assert [item["id"] for item in payload["source_spans"]] == scene.source_span_ids
        assert {item["character_id"] for item in payload["cast"]} == set(scene.cast_ids)
        assert len(payload["cast"]) == len(scene.cast_ids)

    assert result.story_structure is not None
    assert result.story_structure.characters == result.structure_core.structure.characters
    assert result.story_structure.scenes == result.structure_core.structure.scenes
    assert len(result.story_structure.dialogues) == scene_count
    assert len({line.id for line in result.story_structure.dialogues}) == scene_count
    assert result.pending_review_ids == []
    assert result.final_phase is Phase.ADAPT
    assert result.state.phase is Phase.ADAPT
    assert result.state.task is None
    assert result.state.lifecycle_status is RunLifecycleStatus.RUNNING
    assert result.state.prompt_versions == {
        "structure_extract": "v0.1.6",
        "dialogue_attribute": "v0.1.3",
    }
    _assert_no_screenplay_calls(provider)


@pytest.mark.asyncio
async def test_full_routes_unknown_and_structure_pending_to_review_in_stable_order() -> None:
    provider = RecordingFakeProvider(
        [
            _raw_structure(low_character_confidence=True),
            _dialogue(
                0,
                speaker_id=None,
                speaker_type="UNKNOWN",
                confidence=0.20,
            ),
            *_resolved_dialogues()[1:],
        ]
    )

    result = await run_vs1a(
        provider,
        _spans(),
        chapter_id=CHAPTER_ID,
        state=_state(),
        mode=VS1AMode.FULL,
    )

    assert result.pending_review_ids == [
        ALICE_ID,
        "line:scene:proj_test:0001:0001",
    ]
    assert result.state.pending_review_ids == result.pending_review_ids
    assert result.final_phase is Phase.REVIEW
    assert result.state.phase is Phase.REVIEW
    assert result.state.lifecycle_status is RunLifecycleStatus.WAITING_REVIEW
    assert result.story_structure is not None
    assert result.story_structure.dialogues[0].speaker_id is None


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("outcome", "expected_code"),
    [
        (RuntimeError("transport failed"), "VS1A_STRUCTURE_PROVIDER_FAILED"),
        (
            RawStoryStructure.model_construct(schema_version="0.1", characters=[]),
            "VS1A_STRUCTURE_RAW_VALIDATION_FAILED",
        ),
        (
            RawStoryStructure(
                characters=[],
                scenes=_raw_structure().scenes[:2],
            ),
            "VS1A_STRUCTURE_NORMALIZATION_FAILED",
        ),
    ],
)
async def test_structure_failures_stop_before_dialogue(
    outcome: BaseModel | BaseException,
    expected_code: str,
) -> None:
    provider = RecordingFakeProvider([outcome])

    with pytest.raises(VS1AExecutionError) as caught:
        await run_vs1a(
            provider,
            _spans(),
            chapter_id=CHAPTER_ID,
            state=_state(),
            mode=VS1AMode.FULL,
        )

    assert caught.value.code == expected_code
    assert [call.stage for call in provider.calls] == [Task.EXTRACT_STRUCTURE.value]
    assert "paragraph" not in str(caught.value)
    _assert_no_screenplay_calls(provider)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("dialogue_outcome", "expected_code"),
    [
        (RuntimeError("dialogue transport failed"), "VS1A_DIALOGUE_PROVIDER_FAILED"),
        (
            RawDialogueSet.model_construct(schema_version="0.1"),
            "VS1A_DIALOGUE_RAW_VALIDATION_FAILED",
        ),
        (
            _dialogue(0, speaker_id="char:proj_test:9999"),
            "VS1A_DIALOGUE_NORMALIZATION_FAILED",
        ),
    ],
)
async def test_dialogue_failures_are_fail_fast(
    dialogue_outcome: BaseModel | BaseException,
    expected_code: str,
) -> None:
    provider = RecordingFakeProvider([_raw_structure(), dialogue_outcome])

    with pytest.raises(VS1AExecutionError) as caught:
        await run_vs1a(
            provider,
            _spans(),
            chapter_id=CHAPTER_ID,
            state=_state(),
            mode=VS1AMode.FULL,
        )

    assert caught.value.code == expected_code
    assert [call.stage for call in provider.calls] == [
        Task.EXTRACT_STRUCTURE.value,
        Task.ATTRIBUTE_DIALOGUE.value,
    ]
    assert caught.value.scene_id == "scene:proj_test:0001"
    _assert_no_screenplay_calls(provider)


def test_vs1a_production_module_has_no_screenplay_dependency() -> None:
    source = Path("packages/agent/vs1a.py").read_text(encoding="utf-8")

    assert "screenplay_generate" not in source
    assert "Task.ADAPT_SCENE" not in source
