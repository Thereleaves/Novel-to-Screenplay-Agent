"""Prompt consistency tests are not model semantic accuracy measurements."""
import json
from copy import deepcopy

from packages.agent import dialogue_obligation_definitions as definitions
from packages.agent import dialogue_obligations as base
from packages.agent import dialogue_obligations_quotes as quotes
from scripts.inspect_dialogue_changes import development_cases


def test_shared_definitions_preserve_payloads_and_frozen_prompts():
    candidate = development_cases()[0]["original"]
    source_before = base.messages_for_source(candidate)
    candidate_before = quotes.messages_for_candidate(candidate)
    for messages, previous in (
        (definitions.messages_for_source(candidate), source_before),
        (definitions.messages_for_candidate(candidate), candidate_before),
    ):
        assert messages[1:] == previous[1:]
        assert definitions.RELATION_DEFINITION in messages[0]["content"]
        assert definitions.REPETITION_DEFINITION in messages[0]["content"]
        assert "不要求整句逐字一致" in messages[0]["content"]
    assert base.messages_for_source(candidate) == source_before
    assert quotes.messages_for_candidate(candidate) == candidate_before


def test_candidate_stays_isolated_from_source_and_rules():
    candidate = deepcopy(development_cases()[0]["original"])
    before = definitions.messages_for_candidate(candidate)
    for field in ("source_context", "character_context", "adaptation_rules"):
        candidate[field] = "DO_NOT_LEAK_THIS_SOURCE_SENTINEL"
    assert definitions.messages_for_candidate(candidate) == before
    assert set(json.loads(before[-1]["content"])) == {"lines", "evaluation_scope"}


def test_source_stays_isolated_from_candidate():
    candidate = deepcopy(development_cases()[0]["original"])
    before = definitions.messages_for_source(candidate)
    candidate["lines"][0]["text"] = "DO_NOT_LEAK_CANDIDATE_SENTINEL"
    assert definitions.messages_for_source(candidate) == before
    assert "NOT_REQUIRED" in before[0]["content"]
    assert "不是说操作内容可以删除" in before[0]["content"]
