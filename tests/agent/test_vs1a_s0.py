from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

import pytest
from pydantic import BaseModel

from packages.agent import (
    AgentState,
    RawCharacter,
    RawScene,
    RawStoryStructure,
    RunLifecycleStatus,
    run_vs1a_s0,
)
from packages.agent.dialogue_normalization import RawDialogueLine, RawDialogueSet
from packages.agent.vs1a_s0 import _scene_inputs
from packages.domain import Character, Phase, Scene, SourceSpan, Task
from packages.infra.llm import ModelTier

PROJECT_ID = "proj_s0"
CHAPTER_ID = "chapter:proj_s0:0001"
ALICE_ID = "char:proj_s0:0001"
BOB_ID = "char:proj_s0:0002"


@dataclass(frozen=True)
class RecordedCall:
    stage: str
    messages: list[dict[str, str]]
    response_model: type[BaseModel]
    model_tier: ModelTier
    prompt_version: str
    trace: Any


class RecordingFakeProvider:
    """Test-only provider spy returning a deterministic response sequence."""

    def __init__(self, responses: list[BaseModel]) -> None:
        self._responses = list(responses)
        self.calls: list[RecordedCall] = []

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
            RecordedCall(
                stage=stage,
                messages=messages,
                response_model=response_model,
                model_tier=model_tier,
                prompt_version=prompt_version,
                trace=trace,
            )
        )
        if not self._responses:
            raise AssertionError("fake response sequence exhausted")
        return self._responses.pop(0)

    async def generate_text(
        self,
        *,
        stage: str,
        messages: list[dict[str, str]],
        model_tier: ModelTier = "fast",
        prompt_version: str = "",
        trace: Any = None,
    ) -> str:
        raise AssertionError("VS1A-S0 must call generate_json only")


def _span(index: int) -> SourceSpan:
    return SourceSpan(
        id=f"src:doc_s0:0:{index}",
        document_id="doc_s0",
        chapter_index=0,
        paragraph_index=index,
        original_text=f"original {index}",
        normalized_text=f"paragraph {index}",
    )


def _spans() -> list[SourceSpan]:
    return [_span(0), _span(1)]


def _state() -> AgentState:
    return AgentState(
        run_id="run_s0",
        project_id=PROJECT_ID,
        source_artifact_id="source_s0",
    )


def _raw_structure(*, low_confidence: bool = False) -> RawStoryStructure:
    return RawStoryStructure(
        characters=[
            RawCharacter(
                mention="Alice",
                aliases=[],
                role_type="lead",
                traits=[],
                confidence=0.69 if low_confidence else 0.95,
                evidence_span_ids=[_span(0).id],
            ),
            RawCharacter(
                mention="Bob",
                aliases=[],
                role_type="support",
                traits=[],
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
                summary="Alice arrives.",
                beats=[],
                boundary_reason="location",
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
                beats=[],
                boundary_reason="location",
                cast_mentions=["Alice", "Bob"],
                confidence=0.95,
                evidence_span_ids=[_span(1).id],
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
                reasoning="Synthetic explicit evidence.",
            )
        ]
    )


def _resolved_responses() -> list[BaseModel]:
    return [
        _raw_structure(),
        _dialogue(0, speaker_id=ALICE_ID),
        _dialogue(1, speaker_id=BOB_ID),
    ]


def _payload(call: RecordedCall) -> dict[str, Any]:
    return json.loads(call.messages[1]["content"])


@pytest.mark.asyncio
async def test_s0_happy_path_uses_one_structure_call_and_one_call_per_scene() -> None:
    provider = RecordingFakeProvider(_resolved_responses())

    result = await run_vs1a_s0(
        provider,
        _spans(),
        chapter_id=CHAPTER_ID,
        state=_state(),
    )

    scene_count = len(result.structure_core.structure.scenes)
    assert len(provider.calls) == 1 + scene_count
    assert [call.stage for call in provider.calls] == [
        Task.EXTRACT_STRUCTURE.value,
        *([Task.ATTRIBUTE_DIALOGUE.value] * scene_count),
    ]
    assert [call.prompt_version for call in provider.calls] == [
        "structure_extract@v0.1",
        *(["dialogue_attribute@v0.1"] * scene_count),
    ]
    assert all(call.model_tier == "fast" for call in provider.calls)
    assert provider.calls[0].response_model is RawStoryStructure
    assert all(call.response_model is RawDialogueSet for call in provider.calls[1:])
    assert result.story_structure.characters == result.structure_core.structure.characters
    assert result.story_structure.scenes == result.structure_core.structure.scenes
    assert len(result.story_structure.dialogues) == scene_count
    assert result.pending_review_ids == []
    assert result.final_phase is Phase.ADAPT
    assert result.state.lifecycle_status is RunLifecycleStatus.RUNNING


@pytest.mark.asyncio
async def test_each_dialogue_call_receives_only_exact_scene_spans_and_cast() -> None:
    provider = RecordingFakeProvider(_resolved_responses())
    result = await run_vs1a_s0(
        provider,
        _spans(),
        chapter_id=CHAPTER_ID,
        state=_state(),
    )

    for scene, call in zip(
        result.structure_core.structure.scenes,
        provider.calls[1:],
        strict=True,
    ):
        payload = _payload(call)
        assert [item["id"] for item in payload["source_spans"]] == scene.source_span_ids
        assert {item["character_id"] for item in payload["cast"]} == set(scene.cast_ids)
        assert len(payload["cast"]) == len(scene.cast_ids)


@pytest.mark.asyncio
async def test_structure_and_dialogue_pending_use_canonical_ids_and_route_review() -> None:
    provider = RecordingFakeProvider(
        [
            _raw_structure(low_confidence=True),
            _dialogue(
                0,
                speaker_id=None,
                speaker_type="UNKNOWN",
                confidence=0.20,
            ),
            _dialogue(1, speaker_id=BOB_ID, confidence=0.69),
        ]
    )

    result = await run_vs1a_s0(
        provider,
        _spans(),
        chapter_id=CHAPTER_ID,
        state=_state(),
    )

    assert result.pending_review_ids == [
        ALICE_ID,
        "line:scene:proj_s0:0001:0001",
        "line:scene:proj_s0:0002:0001",
    ]
    assert result.state.pending_review_ids == result.pending_review_ids
    assert result.final_phase is Phase.REVIEW
    assert result.state.lifecycle_status is RunLifecycleStatus.WAITING_REVIEW


@pytest.mark.asyncio
async def test_same_input_is_fully_deterministic() -> None:
    first_provider = RecordingFakeProvider(_resolved_responses())
    second_provider = RecordingFakeProvider(_resolved_responses())

    first = await run_vs1a_s0(
        first_provider,
        _spans(),
        chapter_id=CHAPTER_ID,
        state=_state(),
    )
    second = await run_vs1a_s0(
        second_provider,
        _spans(),
        chapter_id=CHAPTER_ID,
        state=_state(),
    )

    assert first.model_dump(mode="json") == second.model_dump(mode="json")
    assert first_provider.calls == second_provider.calls


def test_missing_scene_span_or_character_and_duplicate_context_hard_fail() -> None:
    characters = [Character(id=ALICE_ID, canonical_name="Alice")]
    spans = _spans()
    scene = Scene(
        id="scene:proj_s0:0001",
        chapter_id=CHAPTER_ID,
        source_span_ids=[_span(0).id],
        cast_ids=[ALICE_ID],
        summary="test",
        confidence=0.95,
    )

    missing_span = scene.model_copy(update={"source_span_ids": ["src:doc_s0:0:99"]})
    with pytest.raises(ValueError, match="unknown SourceSpan"):
        _scene_inputs(missing_span, characters=characters, source_spans=spans)

    missing_character = scene.model_copy(update={"cast_ids": [BOB_ID]})
    with pytest.raises(ValueError, match="unknown Character"):
        _scene_inputs(missing_character, characters=characters, source_spans=spans)

    duplicate_cast = scene.model_copy(update={"cast_ids": [ALICE_ID, ALICE_ID]})
    with pytest.raises(ValueError, match="cast_ids must be unique"):
        _scene_inputs(duplicate_cast, characters=characters, source_spans=spans)


def test_s0_module_has_no_real_provider_or_screenplay_dependency(monkeypatch) -> None:
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    source = __import__("inspect").getsource(__import__("packages.agent.vs1a_s0", fromlist=["*"]))

    assert "DeepSeekProvider" not in source
    assert "screenplay_generate" not in source
    assert "Task.ADAPT_SCENE" not in source
