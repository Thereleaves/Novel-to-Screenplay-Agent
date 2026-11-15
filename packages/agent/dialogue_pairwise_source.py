"""Program-owned source references for a read-only judge, not semantic proof.

Source chunks partition the exact input string (including serialized JSON syntax).
No decoding, whitespace normalization, oracle hints or candidate text enters them.
"""
from __future__ import annotations

import hashlib
import re
from typing import Literal

from pydantic import Field

from packages.agent import dialogue_pairwise_flat as flat
from packages.agent import dialogue_pairwise_v2 as semantic
from packages.agent.dialogue_pairwise import validate_pair
from packages.agent.dialogue_quality import StrictModel, Text, serialized
from packages.agent.human_dialogue_review import digest

PROMPT_VERSION = "dialogue-pairwise-0.2.2"
PROTOCOL = "dialogue-pairwise-source-ids-1"
CHUNK_CHARS = 240


class Check(StrictModel):
    variant: flat.Variant
    check: flat.CheckName
    result: Literal["PASS", "FAIL", "UNCERTAIN", "NOT_APPLICABLE"]
    reason: Text
    source_evidence_ids: list[Text]
    evidence_ids: list[Text] = Field(min_length=1)


class RawSourceOpinion(StrictModel):
    preference: Literal["A", "B", "TIE", "UNCERTAIN"]
    preference_reason: Text
    evidence: list[flat.Evidence] = Field(min_length=2)
    checks: list[Check] = Field(min_length=14, max_length=14)
    language: list[flat.Language] = Field(min_length=2, max_length=2)


def source_bank(source: str):
    """Lossless ordered partition, Unicode code points and exclusive end offsets."""
    if not isinstance(source, str) or not source.strip():
        raise ValueError("NONEMPTY_SOURCE_REQUIRED")
    segments, start = [], 0
    for end, char in enumerate(source, 1):
        if char in "。！？\n" or end - start == CHUNK_CHARS or end == len(source):
            segments.append({"id": f"S{len(segments) + 1:04d}", "start": start,
                             "end": end, "text": source[start:end]})
            start = end
    return {"sha256": hashlib.sha256(source.encode("utf-8")).hexdigest(),
            "offset_unit": "UNICODE_CODE_POINT_END_EXCLUSIVE", "segments": segments}


def judge_payload(original, proposed, *, first):
    payload, mapping = semantic.judge_payload(original, proposed, first=first)
    payload["source_bank"] = source_bank(payload.pop("source_context"))
    return payload, mapping


def resolve_opinion(raw, source: str):
    """Resolve known IDs only; never replace a wrong quote or alter a verdict."""
    wire = RawSourceOpinion.model_validate(raw.model_dump() if isinstance(raw, RawSourceOpinion) else raw)
    bank = {s["id"]: s["text"] for s in source_bank(source)["segments"]}
    for e in wire.evidence:
        if not re.fullmatch(e.variant + r"[0-9]+", e.id):
            raise ValueError("CANDIDATE_EVIDENCE_NAMESPACE_REQUIRED")
    expanded = wire.model_dump()
    for row in expanded["checks"]:
        ids = row.pop("source_evidence_ids")
        if len(ids) != len(set(ids)):
            raise ValueError("SOURCE_REFERENCE_DUPLICATE")
        if any(key not in bank for key in ids):
            raise ValueError("SOURCE_REFERENCE_UNKNOWN")
        row["source_quotes"] = [bank[key] for key in ids]
    # All old grid, coverage, hard-constraint and literal citation checks remain.
    return flat.RawFlatOpinion.model_validate(expanded)


def build_pairwise_report(raw, original, proposed, *, rubric, first):
    before, _ = validate_pair(original, proposed)
    wire = RawSourceOpinion.model_validate(raw.model_dump() if isinstance(raw, RawSourceOpinion) else raw)
    resolved = resolve_opinion(wire, before.source_context)
    base = flat.build_pairwise_report(resolved, original, proposed, rubric=rubric, first=first)
    payload, _ = judge_payload(original, proposed, first=first)
    return {**base, "protocol": PROTOCOL, "prompt_version": PROMPT_VERSION,
            "semantic_input_sha256": base["input_sha256"], "input_sha256": digest(payload),
            "source_bank": payload["source_bank"], "source_support_certified": False,
            "wire_response": wire.model_dump(), "wire_sha256": digest(wire.model_dump())}


def messages_for(original, proposed, *, rubric, first):
    # Reuse the frozen semantic instructions. These explicit substitutions change
    # the reference protocol only; an upstream instruction change fails closed.
    system = flat.messages_for(original, proposed, rubric=rubric, first=first)[0]["content"]
    old = "后两项PASS/FAIL必须给source_context中精确连续原文引用"
    if system.count(old) != 1:
        raise ValueError("FROZEN_SOURCE_INSTRUCTION_CHANGED")
    system = system.replace(old, "后两项PASS/FAIL必须选择source_bank里已有的S编号作为原文依据")
    system = system.replace("source_quotes", "source_evidence_ids").replace("source_context", "source_bank")
    system += (
        "source_bank由程序从共同原文完整分段生成，按segments顺序连接text即全部原文；"
        "它可能保留JSON包装、引号和转义字符，偏移按Unicode代码点且右端不包含。"
        "S编号只属于原文；A/B候选的evidence.id必须为本版字母加数字（A1/B1等）。"
        "source_evidence_ids只写已存在的S编号，不写候选引文、不创造编号、不重复编号；"
        "evidence_ids只能引用本版A/B引文，不能放S编号。前五项source_evidence_ids仍为空。"
        "原文可能跨多个片段，可同时选多个S编号；必须阅读上下文，不把切分当语义边界。"
        "选择真实编号只证明来自原文，不证明该片段支持你的结论；仍须具体解释依据和差异。"
    )
    payload, _ = judge_payload(original, proposed, first=first)
    return [{"role": "system", "content": system}, {"role": "user", "content": serialized(payload)}]


async def assess_pair(provider, original, proposed, *, rubric, first):
    raw = await provider.generate_json(stage="COMPARE_DIALOGUE_PAIR_SOURCE_IDS", model_tier="quality",
        prompt_version=PROMPT_VERSION, response_model=RawSourceOpinion,
        messages=messages_for(original, proposed, rubric=rubric, first=first))
    return build_pairwise_report(raw, original, proposed, rubric=rubric, first=first)
