"""Offline structured responses for scoped diagnostics; never a release gate.

Full-text receipts prove mechanical coverage, not that a model understood/read
the text. Historical prompts, responses and candidate artifacts are untouched.
"""
from __future__ import annotations

from typing import Literal

from pydantic import Field

from packages.agent.dialogue_quality import StrictModel, Text, serialized
from packages.agent.human_dialogue_review import digest
from scripts.prepare_presentation_scope import (
    CANDIDATE_RULES,
    SOURCE_RULES,
    prepare,
    require,
    validate_observation_quote,
)

VERSION = "presentation-scope-response-0.1.0-offline"
Check = Literal["delegated_message", "narrative_repetition"]
CHECKS = {"delegated_message", "narrative_repetition"}
BlockType = Literal["ACTION", "DIALOGUE", "SCENE_HEADING", "PARENTHETICAL", "TRANSITION"]


class SourceQuote(StrictModel):
    source_span_id: Text
    start: int = Field(ge=0)
    end: int = Field(gt=0)
    quote: Text


class CandidateQuote(StrictModel):
    block_id: Text
    block_type: BlockType
    start: int = Field(ge=0)
    end: int = Field(gt=0)
    quote: Text


class Requirement(StrictModel):
    check: Check
    requirement: Literal["REQUIRED", "NOT_REQUIRED", "UNCERTAIN"]
    presentation_scope: Literal["DIALOGUE_REQUIRED", "ACTION_REQUIRED", "EITHER_ALLOWED", "UNCERTAIN"]
    claim: Text
    reason: Text
    evidence: list[SourceQuote] = Field(min_length=1)


class SourceResponse(StrictModel):
    input_sha256: Text
    requirements: list[Requirement] = Field(min_length=2, max_length=2)


class BlockReceipt(StrictModel):
    evidence: CandidateQuote
    checked_for: list[Check] = Field(min_length=2, max_length=2)


class Observation(StrictModel):
    check: Check
    observation: Literal["OBSERVED", "NOT_OBSERVED", "UNCERTAIN"]
    claim: Text
    reason: Text
    evidence: list[CandidateQuote]


class CandidateResponse(StrictModel):
    input_sha256: Text
    coverage: list[BlockReceipt]
    observations: list[Observation] = Field(min_length=2, max_length=2)


def unique_checks(rows):
    require(len(rows) == 2 and {row.check for row in rows} == CHECKS, "UNIQUE_CHECKS_REQUIRED")


def unique_quotes(quotes):
    keys = [digest(q.model_dump()) for q in quotes]
    require(len(keys) == len(set(keys)), "DUPLICATE_QUOTE")


def source_quote(payload, quote):
    spans = payload["source"]["source_spans"]
    matches = [s for s in spans if s["id"] == quote.source_span_id]
    require(len(matches) == 1, "SOURCE_REFERENCE_UNKNOWN_OR_DUPLICATE")
    text = matches[0]["normalized_text"]
    require(0 <= quote.start < quote.end <= len(text), "SOURCE_QUOTE_OFFSETS_INVALID")
    require(text[quote.start:quote.end] == quote.quote, "SOURCE_QUOTE_TEXT_MISMATCH")


def validated_source(raw, payload):
    wire = SourceResponse.model_validate(raw)
    require(wire.input_sha256 == digest(payload), "SOURCE_INPUT_BINDING_MISMATCH")
    unique_checks(wire.requirements)
    for row in wire.requirements:
        # A modality choice must not turn uncertain/nonexistent obligations into requirements.
        if row.requirement != "REQUIRED":
            require(row.presentation_scope == "UNCERTAIN", "NONREQUIRED_MODALITY_MUST_BE_UNCERTAIN")
        unique_quotes(row.evidence)
        for quote in row.evidence:
            source_quote(payload, quote)
    return wire


def validated_candidate(raw, payload):
    wire = CandidateResponse.model_validate(raw)
    require(wire.input_sha256 == digest(payload), "CANDIDATE_INPUT_BINDING_MISMATCH")
    require(payload["observation_scope"] == "ALL_SAVED_SCENE_BLOCKS", "FULL_SAVED_SCOPE_REQUIRED")
    blocks = payload["blocks"]
    ids = [b["block_id"] for b in blocks]
    require(len(ids) == len(set(ids)), "DUPLICATE_INPUT_BLOCK")
    receipts = [r.evidence.block_id for r in wire.coverage]
    require(receipts == ids, "FULL_ORDERED_BLOCK_RECEIPTS_REQUIRED")
    for receipt, block in zip(wire.coverage, blocks, strict=True):
        quote = receipt.evidence
        validate_observation_quote(payload, quote.model_dump())
        require(quote.start == 0 and quote.end == len(block["text"]), "WHOLE_BLOCK_RECEIPT_REQUIRED")
        require(set(receipt.checked_for) == CHECKS, "BOTH_CHECKS_RECEIPT_REQUIRED")
    unique_checks(wire.observations)
    for row in wire.observations:
        unique_quotes(row.evidence)
        if row.observation == "OBSERVED":
            require(bool(row.evidence), "OBSERVED_EVIDENCE_REQUIRED")
        for quote in row.evidence:
            validate_observation_quote(payload, quote.model_dump())
    return wire


def messages(row, stream):
    """No full row/mapping/source payload is ever sent to the candidate stream."""
    require(stream in {"source", "candidate"}, "UNKNOWN_STREAM")
    payload = row[f"{stream}_payload"]
    schema = SourceResponse if stream == "source" else CandidateResponse
    instruction = SOURCE_RULES if stream == "source" else CANDIDATE_RULES
    instruction += (
        "只输出符合所给JSON Schema的JSON，input_sha256必须回显所给输入摘要。"
        "两个check各出现一次。每项claim和reason必须有具体说明；不确定时保留UNCERTAIN。"
    )
    if stream == "source":
        instruction += "非REQUIRED项的presentation_scope必须UNCERTAIN；每项必须引用实际原文，引用并不证明语义判断正确。"
    else:
        instruction += (
            "coverage按输入顺序逐块回显完整文本、类型和0到文本长度的偏移，checked_for包含两个check且不重复。"
            "不能省略标题、动作或无台词场景，不能合并重复块。完整回执不是理解或语义完整性的证明。"
            "observations只报告两个属性的观察，OBSERVED须精确引用；NOT_OBSERVED只代表本输入未观察到，"
            "不是原文义务缺失，不输出PASS/FAIL或改稿。"
        )
    return [{"role": "system", "content": instruction}, {"role": "user", "content": serialized({
        "protocol": VERSION, "input_sha256": digest(payload), "input": payload,
        "response_schema": schema.model_json_schema()})}]


def build_report(row, raw_source, raw_candidate):
    """All or nothing: no accepted report on either stream's validation failure."""
    for stream in ("source", "candidate"):
        require(digest(row[f"{stream}_payload"]) == row[f"{stream}_payload_sha256"],
                "PREPARED_PAYLOAD_HASH_MISMATCH")
    source = validated_source(raw_source, row["source_payload"])
    candidate = validated_candidate(raw_candidate, row["candidate_payload"])
    return {"protocol": VERSION, "status": "STRUCTURE_AND_QUOTES_VALIDATED_NOT_SEMANTICALLY_ASSESSED",
            "source": source.model_dump(), "candidate": candidate.model_dump(),
            "prepared_row_sha256": digest(row), "source_response_sha256": digest(raw_source),
            "candidate_response_sha256": digest(raw_candidate),
            "mechanical_block_coverage_complete": True, "semantic_coverage_certified": False,
            "actual_model_attention_certified": False, "source_obligations_exhaustive": False,
            "automatic_rewrite_allowed": False, "automatic_publication_allowed": False,
            "applied": False, "published": False}


def verify_saved_responses(session, revision, manifest, scene_id, raw_source, raw_candidate):
    """Rebuild the supplied manifest from the caller's current read-only checkpoint.

    As with the old diagnostic API, callers must reload after model calls and
    before persistence. An internally rehashed external manifest is not enough.
    """
    expected = prepare(session, revision)
    require(expected == manifest and digest(expected) == digest(manifest), "SAVED_SCOPE_BINDING_MISMATCH")
    rows = [row for row in expected["scenes"] if row["scene_id"] == scene_id]
    require(len(rows) == 1, "UNIQUE_SAVED_SCENE_REQUIRED")
    report = build_report(rows[0], raw_source, raw_candidate)
    return {**report, "binding": expected["binding"], "scene_id": scene_id,
            "prepared_manifest_sha256": expected["manifest_sha256"]}
