"""Bounded normalization feedback: no network and no automatic relabeling."""
import asyncio
import json

import pytest

from packages.agent.quote_repair import CALL_VERSION
from packages.agent.single_scene_execution import _BoundedInvocation
from packages.agent.vs1b import VS1BExecutionError, run_vs1b_one_scene
from tests.agent.test_vs1b import RecordingFakeProvider, _inputs, _raw, _run


class SequenceProvider(RecordingFakeProvider):
    def __init__(self, *outcomes):
        super().__init__(outcomes[0])
        self.outcomes = outcomes

    async def generate_json(self, **kwargs):
        self.outcome = self.outcomes[len(self.calls)]
        return await super().generate_json(**kwargs)


def damaged():
    raw = _raw()
    raw.blocks[0].transformation_type = "QUOTE"  # No such heading in source.
    raw.blocks[1].text = "Rewritten private dialogue"
    return raw


def repaired():
    return _raw()  # Heading PARAPHRASE and exact original dialogue.


def test_two_quote_issues_corrected_once_without_changing_inputs():
    state, structure, spans = _inputs()
    first = damaged()
    before = first.model_dump_json()
    provider = SequenceProvider(first, repaired())
    result = _run(provider, state, structure, spans)
    assert result.task_status == "SUCCEEDED" and result.logical_calls == 2
    assert first.model_dump_json() == before
    assert result.state.prompt_versions["screenplay_quote_repair"] == "v0.1"
    call = provider.calls[1]
    assert call.prompt_version == CALL_VERSION
    assert len(provider.calls) == 2
    feedback = json.loads(call.messages[-1]["content"].split("\n")[-1])
    assert feedback["quote_errors"] == [
        {"block": 1, "rule": "UNBOUND_QUOTE_NOT_CONTIGUOUS"},
        {"block": 2, "rule": "BOUND_QUOTE_NOT_EXACT"},
    ]
    assert "Rewritten private dialogue" not in call.messages[-1]["content"]


@pytest.mark.parametrize("damage", [
    "repeat", "delete", "reorder", "evidence", "confidence", "other_text", "scene",
    "raw_error", "provider_error", "bound_label",
])
def test_failed_or_out_of_scope_correction_has_no_third_call(damage):
    state, structure, spans = _inputs()
    second = repaired()
    code = "VS1B_NORMALIZATION_FAILED"
    if damage == "repeat":
        second = damaged()
    elif damage == "delete":
        second.blocks.pop()
    elif damage == "reorder":
        second.blocks.reverse()
    elif damage == "evidence":
        second.blocks[1].source_span_ids = []
    elif damage == "confidence":
        second.blocks[1].confidence = 0.1
    elif damage == "other_text":
        second.blocks[0].text = "A different valid heading"
    elif damage == "scene":
        second.source_scene_id = "scene:other:0001"
    elif damage == "bound_label":
        second.blocks[1].transformation_type = "PARAPHRASE"
    elif damage == "raw_error":
        second = ValueError("SECRET_PROVIDER_ERROR")
        code = "VS1B_RAW_VALIDATION_FAILED"
    else:
        second = RuntimeError("SECRET_PROVIDER_ERROR")
        code = "VS1B_PROVIDER_FAILED"
    provider = SequenceProvider(damaged(), second)
    with pytest.raises(VS1BExecutionError) as caught:
        _run(provider, state, structure, spans)
    assert caught.value.code == code and caught.value.logical_calls == 2
    assert len(provider.calls) == 2
    assert "SECRET_PROVIDER_ERROR" not in str(caught.value)


def test_invocation_budget_forbids_third_call_even_with_repair_marker():
    async def scenario():
        provider = SequenceProvider(repaired(), repaired())
        bounded = _BoundedInvocation(provider)
        kwargs = {
            "stage": "ADAPT_SCENE", "messages": [], "response_model": type(repaired()),
            "model_tier": "quality", "prompt_version": "screenplay_generate@v0.1.6", "trace": [],
        }
        await bounded.generate_json(**kwargs)
        kwargs["prompt_version"] = CALL_VERSION
        await bounded.generate_json(**kwargs)
        with pytest.raises(RuntimeError, match="one quote correction"):
            await bounded.generate_json(**kwargs)
        assert bounded.logical_calls == len(provider.calls) == 2
    asyncio.run(scenario())


def test_cancellation_during_correction_propagates_without_third_call():
    state, structure, spans = _inputs()
    provider = SequenceProvider(damaged(), asyncio.CancelledError())
    with pytest.raises(asyncio.CancelledError):
        _run(provider, state, structure, spans)
    assert len(provider.calls) == 2


@pytest.mark.parametrize('bound', [False, True])
def test_disabled_quote_repair_preserves_first_error_and_never_dispatches_again(bound, monkeypatch):
    from packages.agent import quote_repair

    def forbidden(*args, **kwargs):
        raise AssertionError('NO_REPAIR_FEEDBACK_SHOULD_BE_BUILT')

    monkeypatch.setattr(quote_repair, 'repair_messages', forbidden)
    state, structure, spans = _inputs()
    raw = repaired()
    if bound:
        raw.blocks[1].text = 'PRIVATE_MISMATCH'
    else:
        raw.blocks[0].transformation_type = 'QUOTE'
    before = raw.model_dump_json()
    provider = SequenceProvider(raw)  # A second dispatch would fail this fake too.
    with pytest.raises(VS1BExecutionError) as caught:
        asyncio.run(run_vs1b_one_scene(provider, structure, spans,
            scene_id=structure.scenes[0].id, state=state, target_format='short_drama',
            allow_quote_repair=False))
    error = caught.value
    assert error.code == 'VS1B_QUOTE_FIDELITY_FAILED'
    assert error.logical_calls == len(provider.calls) == 1
    assert error.cause_type == 'QuoteFidelityError'
    assert error.block_ordinal == (2 if bound else 1)
    assert error.quote_rule == ('BOUND_QUOTE_NOT_EXACT' if bound else 'UNBOUND_QUOTE_NOT_CONTIGUOUS')
    assert 'PRIVATE_MISMATCH' not in str(error)
    assert raw.model_dump_json() == before


@pytest.mark.parametrize('policy', [None, 0, 1, 'false', []])
def test_invalid_quote_repair_policy_is_rejected_before_dispatch(policy):
    state, structure, spans = _inputs()
    provider = SequenceProvider(repaired())
    with pytest.raises(VS1BExecutionError) as caught:
        asyncio.run(run_vs1b_one_scene(provider, structure, spans,
            scene_id=structure.scenes[0].id, state=state, target_format='short_drama',
            allow_quote_repair=policy))
    assert caught.value.code == 'VS1B_CONTEXT_INVALID'
    assert caught.value.logical_calls == 0 and provider.calls == []


def test_disabled_invocation_budget_denies_second_dispatch_even_with_repair_marker():
    async def scenario():
        provider = SequenceProvider(repaired())
        bounded = _BoundedInvocation(provider, allow_quote_repair=False)
        kwargs = {'stage': 'ADAPT_SCENE', 'messages': [], 'response_model': type(repaired()),
                  'model_tier': 'quality', 'prompt_version': 'screenplay_generate@v0.1.16', 'trace': []}
        await bounded.generate_json(**kwargs)
        kwargs['prompt_version'] = CALL_VERSION
        with pytest.raises(RuntimeError):
            await bounded.generate_json(**kwargs)
        assert len(provider.calls) == bounded.logical_calls == 1
    asyncio.run(scenario())
