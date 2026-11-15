"""Next independent wire version: program-located exact quote occurrences.

Never replay older failed offsets as accepted new observations. No fuzzy matching,
normalization, invented text or automatic change to the model's classifications.
"""
from __future__ import annotations

from typing import Literal

from pydantic import Field

from packages.agent import dialogue_obligations as base
from packages.agent.dialogue_quality import StrictModel, Text
from packages.agent.human_dialogue_review import digest

PROTOCOL = "dialogue-obligations-quote-occurrences-1"
PROMPT_VERSION = "dialogue-obligations-0.1.1"


class Quote(StrictModel):
    line_id: Text
    quote: Text
    occurrence: int = Field(ge=0)


class Observation(StrictModel):
    check: base.CheckName
    observation: Literal["DELEGATION_EXPRESSED", "REPORT_ONLY", "DELEGATION_DENIED",
                         "REPEATED_UTTERANCE", "SINGLE_UTTERANCE", "NOT_OBSERVED", "UNCERTAIN"]
    claim: Text
    reason: Text
    evidence: list[Quote] = Field(min_length=1)


class RawObservations(StrictModel):
    observations: list[Observation] = Field(min_length=2, max_length=2)


def exact_occurrences(text, quote):
    """All exact occurrences, including overlaps, in Unicode code-point order."""
    if not isinstance(quote, str) or not quote.strip():
        raise ValueError("NONEMPTY_EXACT_QUOTE_REQUIRED")
    positions, start = [], 0
    while True:
        found = text.find(quote, start)
        if found < 0:
            return positions
        positions.append((found, found + len(quote)))
        start = found + 1


def resolve_quotes(raw, candidate):
    wire = RawObservations.model_validate(raw.model_dump() if isinstance(raw, RawObservations) else raw)
    lines = {v["line_id"]: v["text"] for v in base.candidate_payload(candidate)["lines"]}
    expanded = wire.model_dump()
    for row in expanded["observations"]:
        for e in row["evidence"]:
            if e["line_id"] not in lines:
                raise ValueError("QUOTE_LINE_UNKNOWN")
            spans = exact_occurrences(lines[e["line_id"]], e["quote"])
            occurrence = e.pop("occurrence")
            if occurrence >= len(spans):
                raise ValueError("EXACT_QUOTE_OCCURRENCE_NOT_FOUND")
            e["start"], e["end"] = spans[occurrence]
    return base.RawObservations.model_validate(expanded)


def build_observations(raw, candidate):
    wire = RawObservations.model_validate(raw.model_dump() if isinstance(raw, RawObservations) else raw)
    located = base.build_observations(resolve_quotes(wire, candidate), candidate)
    return {"protocol": PROTOCOL, "prompt_version": PROMPT_VERSION, "wire_response": wire.model_dump(),
            "wire_sha256": digest(wire.model_dump()), "located_observations": located,
            "semantic_support_certified": False, "automatic_publication_allowed": False}


def compare_records(requirements, original_observations, proposed_observations, original, proposed):
    for record, candidate in ((original_observations, original), (proposed_observations, proposed)):
        if record != build_observations(record["wire_response"], candidate):
            raise ValueError("QUOTE_OBSERVATION_BINDING_MISMATCH")
    compared = base.compare_records(requirements, original_observations["located_observations"],
                                    proposed_observations["located_observations"], original, proposed)
    return {**compared, "protocol": PROTOCOL, "prompt_version": PROMPT_VERSION,
            "quote_observations": {"original": original_observations, "proposed": proposed_observations}}


def messages_for_candidate(candidate):
    messages = base.messages_for_candidate(candidate)
    old = "每项evidence非空，每条为本请求line_id、start、end、quote，Unicode代码点偏移，右端不含；quote必须与精确位置一致。"
    if messages[0]["content"].count(old) != 1:
        raise ValueError("FROZEN_QUOTE_INSTRUCTION_CHANGED")
    messages[0]["content"] = messages[0]["content"].replace(old,
        "每项evidence非空，每条为本请求line_id、quote、occurrence。quote原字原标点连续引用；"
        "occurrence为该完整quote在本行从左到右第几次出现，从0开始，包括重叠出现。"
        "不要输出或计算start/end，程序负责精确定位；同一quote两次发言要选择不同occurrence。")
    messages[0]["content"] += (
        "受托传话必须涉及一条消息传递关系：委托者让转告者把某话传给接收者；身份没明说不猜。"
        "当面命令对方执行操作、要求交东西、普通嘱咐，不等于委托对方替自己传话。"
        "‘交代’‘嘱托’等字出现不能直接判DELEGATION_EXPRESSED；须看是否有代为传话行为。"
        "只有直接操作指令且无传话时用NOT_OBSERVED，仅引用某人说过的话用REPORT_ONLY；"
        "否定传话用DELEGATION_DENIED，关系不明确用UNCERTAIN。允许保意换词，不要求固定短语。"
    )
    return messages
