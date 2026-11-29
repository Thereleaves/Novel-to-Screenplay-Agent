"""Opt-in single-scene dispatch, with recording fakes only; no paid requests."""
import asyncio
import json

import pytest

from packages.agent.narrative_layer_review import PROMPT_VERSION, narrative_context_fingerprint
from packages.agent.vs1b import VS1BExecutionError, run_vs1b_one_scene
from packages.domain import ReviewStatus
from tests.agent.test_vs1b import SCENE_ID, RecordingFakeProvider, _inputs, _raw


def inputs():
    state, structure, spans = _inputs()
    text = spans[0].normalized_text
    review = {"context_fingerprint": narrative_context_fingerprint(structure.scenes[0], spans),
              "reviewer": "AGENT", "reason": "显式复核", "paragraphs": [
                  {"span_id": spans[0].id, "fragments": [
                      {"start": 0, "end": len(text), "quote": text, "layer": "BACKGROUND"}]}]}
    return state, structure, spans, review


def run(provider, state, structure, spans, review):
    return asyncio.run(run_vs1b_one_scene(provider, structure, spans, scene_id=SCENE_ID,
        state=state, target_format="short_drama", narrative_review=review))


def test_review_reaches_provider_and_binds_result_without_changing_dialogue():
    state, structure, spans, review = inputs()
    provider = RecordingFakeProvider(_raw())
    result = run(provider, state, structure, spans, review)
    assert result.task_status == "SUCCEEDED"
    assert len(provider.calls) == 1
    assert provider.calls[0].prompt_version == PROMPT_VERSION
    payload = json.loads(provider.calls[0].messages[1]["content"])
    assert payload["narrative_layer_review"]["review"] == review
    assert result.screenplay_scene.blocks[1].text == "Hello"
    old_binding = result.state.prompt_versions["narrative-request-binding"]
    review["paragraphs"][0]["fragments"][0]["layer"] = "CURRENT_EVENT"
    second = run(provider, state, structure, spans, review)
    assert second.state.prompt_versions["narrative-request-binding"] != old_binding
    assert "narrative-request-binding" not in state.prompt_versions


@pytest.mark.parametrize("change", ["source", "scene", "unresolved", "quote"])
def test_invalid_review_never_calls_provider(change):
    state, structure, spans, review = inputs()
    if change == "source":
        spans[0].normalized_text += "changed"
    elif change == "scene":
        structure.scenes[0].summary += "changed"
    elif change == "unresolved":
        review["paragraphs"][0]["fragments"][0]["layer"] = "UNRESOLVED"
    else:
        review["paragraphs"][0]["fragments"][0]["quote"] = "forged"
    provider = RecordingFakeProvider(_raw())
    with pytest.raises(VS1BExecutionError) as error:
        run(provider, state, structure, spans, review)
    assert error.value.code == "VS1B_CONTEXT_INVALID"
    assert error.value.logical_calls == 0
    assert provider.calls == []


def test_review_cannot_bypass_pending_dialogue():
    state, structure, spans, review = inputs()
    structure.dialogues[0].review_status = ReviewStatus.PENDING
    provider = RecordingFakeProvider(_raw())
    assert run(provider, state, structure, spans, review).task_status == "NOT_RUN"
    assert provider.calls == []


def test_quote_repair_keeps_review_context_and_original_request_binding():
    state, structure, spans, review = inputs()
    bad = _raw()
    bad.blocks[1].text = "wrong quote"

    class RepairProvider(RecordingFakeProvider):
        async def generate_json(self, **kwargs):
            self.outcome = bad if not self.calls else _raw()
            return await super().generate_json(**kwargs)

    provider = RepairProvider(bad)
    result = run(provider, state, structure, spans, review)
    assert result.logical_calls == 2
    assert "narrative_layer_review" in str(provider.calls[1].messages)
    assert "BACKGROUND" in str(provider.calls[1].messages)
    baseline = run(RecordingFakeProvider(_raw()), state, structure, spans, review)
    assert result.state.prompt_versions["narrative-request-binding"] == baseline.state.prompt_versions["narrative-request-binding"]
