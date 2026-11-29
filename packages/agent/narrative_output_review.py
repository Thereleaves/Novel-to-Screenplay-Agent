"""Deterministic review packet; paragraph references are not semantic coverage."""
from __future__ import annotations

import hashlib
import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from packages.agent.narrative_layer_review import validate_narrative_review
from packages.domain import Scene, ScreenplayScene, SourceSpan

VERSION = "narrative-output-review@v0.1"


class FragmentDecision(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    span_id: str = Field(min_length=1)
    start: int = Field(ge=0)
    end: int = Field(gt=0)
    verdict: Literal["ACCEPT", "REJECT"]
    block_ids: list[str]
    reason: str = Field(min_length=1, max_length=2000, pattern=r"\S")
    attribution_checked: bool
    chronology_checked: bool
    uncertainty_preserved: bool


class ContentDecision(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    binding: str = Field(pattern=r"^[0-9a-f]{64}$")
    reviewer: Literal["AGENT", "HUMAN"]
    decisions: list[FragmentDecision] = Field(min_length=1, max_length=20000)


def review_output(scene, spans, review, output, decision: dict) -> dict:
    """Validate explicit judgments against rebuilt evidence; never infer approval.

    reviewer is declared provenance, not authentication. No HTTP/storage mutation.
    """
    packet = build_output_review(scene, spans, review, output)
    parsed = ContentDecision.model_validate(decision)
    if parsed.binding != packet["binding"]:
        raise ValueError("STALE_NARRATIVE_OUTPUT_DECISION")
    expected = [(i["span_id"], i["start"], i["end"]) for i in packet["items"]]
    if [(d.span_id, d.start, d.end) for d in parsed.decisions] != expected:
        raise ValueError("NARRATIVE_DECISION_EXACT_SCOPE_REQUIRED")
    for item, judgment in zip(packet["items"], parsed.decisions, strict=True):
        if (len(judgment.block_ids) != len(set(judgment.block_ids))
                or not set(judgment.block_ids) <= set(item["non_heading_block_ids"])):
            raise ValueError("NARRATIVE_DECISION_BLOCK_SCOPE_MISMATCH")
        if judgment.verdict == "ACCEPT" and (
                item["layer"] == "UNRESOLVED" or not judgment.block_ids
                or not judgment.attribution_checked or not judgment.chronology_checked
                or not judgment.uncertainty_preserved):
            raise ValueError("NARRATIVE_CONTENT_NOT_ACCEPTABLE")
    status = "REJECTED" if any(d.verdict == "REJECT" for d in parsed.decisions) else "ANNOTATED_SCOPE_ACCEPTED"
    return {"version": "narrative-content-receipt@v0.1", "binding": packet["binding"],
        "status": status, "decision": parsed.model_dump(mode="json"),
        "annotation_coverage": packet["annotation_coverage"],
        "unreviewed_span_ids": packet["unreviewed_span_ids"],
        "semantic_verification": "EXPLICIT_REVIEWER_JUDGMENT",
        "whole_scene_approved": False, "publication_allowed": False}


def replay_content_receipt(scene, spans, review, output, receipt: dict) -> dict:
    """Recompute a serialized receipt; do not trust stored approval booleans."""
    if not isinstance(receipt, dict) or not isinstance(receipt.get("decision"), dict):
        raise TypeError("INVALID_NARRATIVE_CONTENT_RECEIPT")
    rebuilt = review_output(scene, spans, review, output, receipt["decision"])
    if rebuilt != receipt:
        raise ValueError("NARRATIVE_CONTENT_RECEIPT_MISMATCH")
    return rebuilt


def build_output_review(scene: Scene, spans: list[SourceSpan], review: dict,
                        output: ScreenplayScene) -> dict:
    annotation = validate_narrative_review(scene, spans, review)
    output = ScreenplayScene.model_validate(output.model_dump(mode="json"))
    known = set(scene.source_span_ids)
    ids = [b.id for b in output.blocks]
    if (output.source_scene_id != scene.id or len(ids) != len(set(ids))
            or any(b.scene_id != output.id or not set(b.source_span_ids) <= known for b in output.blocks)):
        raise ValueError("NARRATIVE_OUTPUT_SCOPE_MISMATCH")
    items = []
    for paragraph in annotation["review"]["paragraphs"]:
        blocks = [b for b in output.blocks if paragraph["span_id"] in b.source_span_ids]
        substantive = [b for b in blocks if b.block_type.value != "SCENE_HEADING"]
        for fragment in paragraph["fragments"]:
            concerns = []
            if not substantive:
                concerns.append("NO_NON_HEADING_REFERENCE")
            if fragment["layer"] != "CURRENT_EVENT":
                concerns.append("NON_CURRENT_EVENT_REPRESENTATION_REVIEW")
            if fragment["layer"] == "UNRESOLVED":
                concerns.append("UNRESOLVED_SOURCE_LAYER")
            items.append({"span_id": paragraph["span_id"], **fragment,
                "referencing_block_ids": [b.id for b in blocks],
                "non_heading_block_ids": [b.id for b in substantive],
                "review_concerns": concerns,
                "coverage_verified": False})
    payload = {"version": VERSION, "scene": scene.model_dump(mode="json"),
        "source": [s.model_dump(mode="json") for s in spans],
        "annotation": annotation, "output": output.model_dump(mode="json")}
    binding = hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False,
        separators=(",", ":")).encode()).hexdigest()
    return {"version": VERSION, "status": "REQUIRES_CONTENT_REVIEW", "binding": binding,
        "semantic_approval": False, "publication_allowed": False,
        "source_scene_id": scene.id, "output_scene_id": output.id,
        "annotation_coverage": annotation["coverage"],
        "unreviewed_span_ids": annotation["unreviewed_span_ids"],
        "items": items, "output_blocks": output.model_dump(mode="json")["blocks"],
        "limitation": "段级引用不证明片段已表达；无引用不等于已证明遗漏。须核对说话人、时序、推测与事实，不能仅凭此表签收。"}
