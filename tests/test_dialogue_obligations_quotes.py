"""Synthetic next-version tests, not a repair or adoption of old model output."""
import json
from copy import deepcopy

import pytest

from packages.agent import dialogue_obligations as base
from packages.agent import dialogue_obligations_quotes as quotes
from scripts.inspect_dialogue_changes import development_cases


@pytest.fixture
def candidate():
    value = deepcopy(development_cases()[0]["original"])
    value["lines"][0]["text"] = "😀先断电。😀先断电。"
    return value


def raw():
    return {"observations": [
        {"check": "delegated_message", "observation": "NOT_OBSERVED", "claim": "SYNTHETIC direct instruction",
         "reason": "SYNTHETIC no message delivery", "evidence": [{"line_id": "L0001", "quote": "先断电", "occurrence": 0}]},
        {"check": "narrative_repetition", "observation": "REPEATED_UTTERANCE", "claim": "SYNTHETIC two occurrences",
         "reason": "SYNTHETIC repeated instruction", "evidence": [{"line_id": "L0001", "quote": "先断电", "occurrence": i}
                                                               for i in (0, 1)]}]}


def test_exact_quote_positions_without_model_arithmetic(candidate):
    wire = raw()
    before = deepcopy(wire)
    report = quotes.build_observations(wire, candidate)
    located = report["located_observations"]["wire_response"]["observations"][1]["evidence"]
    assert [(v["start"], v["end"]) for v in located] == [(1, 4), (6, 9)]
    assert wire == before == report["wire_response"]
    assert not report["semantic_support_certified"]


@pytest.mark.parametrize("text,quote,positions", [("aaa", "aa", [(0, 2), (1, 3)]),
    ("甲\r\n甲", "甲", [(0, 1), (3, 4)]), ("你 好", "你好", []), ("你好。", "你好!", [])])
def test_no_normalization_or_fuzzy_matching(text, quote, positions):
    assert quotes.exact_occurrences(text, quote) == positions


@pytest.mark.parametrize("mutation", ["index", "negative", "bool", "quote", "line", "duplicate", "old_offset"])
def test_invalid_or_reused_occurrences_rejected(candidate, mutation):
    wire = raw()
    e = wire["observations"][1]["evidence"][1]
    if mutation == "index":
        e["occurrence"] = 2
    elif mutation == "negative":
        e["occurrence"] = -1
    elif mutation == "bool":
        e["occurrence"] = True
    elif mutation == "quote":
        e["quote"] = "不存在的引文"
    elif mutation == "line":
        e["line_id"] = "S0001"
    elif mutation == "duplicate":
        e["occurrence"] = 0
    else:
        e["start"] = 0
    with pytest.raises(ValueError):
        quotes.build_observations(wire, candidate)


def test_overlapping_repetitions_rejected(candidate):
    candidate["lines"][0]["text"] = "aaa"
    wire = raw()
    for row in wire["observations"]:
        for e in row["evidence"]:
            e["quote"] = "aa"
    with pytest.raises(ValueError, match="OVERLAP"):
        quotes.build_observations(wire, candidate)


def test_prompt_keeps_candidate_isolation_and_direct_instruction_definition(candidate):
    messages = quotes.messages_for_candidate(candidate)
    assert json.loads(messages[-1]["content"]) == base.candidate_payload(candidate)
    assert "普通嘱咐，不等于委托对方替自己传话" in messages[0]["content"]
    changed = deepcopy(candidate)
    changed["source_context"] = "UNIQUE_SOURCE_SENTINEL"
    changed["character_context"] = "UNIQUE_CHARACTER_SENTINEL"
    assert quotes.messages_for_candidate(changed) == messages


def test_comparison_preserves_reports_and_rejects_tampering(candidate):
    requirements = base.build_requirements({"requirements": [
        {"check": check, "requirement": "NOT_REQUIRED", "claim": "SYNTHETIC",
         "reason": "SYNTHETIC", "source_evidence_ids": []}
        for check in sorted(base.CHECKS)]}, candidate)
    report = quotes.build_observations(raw(), candidate)
    result = quotes.compare_records(requirements, report, report, candidate, candidate)
    assert result["decision"] == "KEEP_ORIGINAL"
    assert not result["automatic_publication_allowed"]
    assert not result["semantic_fidelity_certified"]
    assert result["quote_observations"]["original"] == report
    corrupted = deepcopy(report)
    corrupted["located_observations"]["wire_response"]["observations"][0]["evidence"][0]["start"] = 0
    with pytest.raises(ValueError, match="BINDING_MISMATCH"):
        quotes.compare_records(requirements, corrupted, report, candidate, candidate)
