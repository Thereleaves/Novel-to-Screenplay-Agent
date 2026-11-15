"""Explicit operator decisions create isolated versions, never publish or rescore.

The operator's identity and content approval are self-declared, not authenticated
by this local experiment. Digests bind evidence, not semantic truth or identity.
"""
from copy import deepcopy
from typing import Annotated, Literal

from pydantic import Field, StrictBool, StrictInt, StringConstraints

from packages.agent.chapter_quality import candidate_quality_inputs
from packages.agent.dialogue_proposal import digest
from packages.agent.dialogue_quality import StrictModel
from packages.agent.proposal_assessment import read_proposal_assessment
from packages.agent.quality_review_gate import ReviewFinding, quality_review_gate
from packages.agent.screenplay_normalization import (
    RawBlock,
    RawScreenplayScene,
    normalize_screenplay_scene,
)
from packages.agent.single_scene_execution import _validate
from packages.agent.validation import derive_rolebook
from packages.domain import CanonicalScreenplay, ScreenplayBlockType, SourceSpan, StoryStructure

Text = Annotated[str, StringConstraints(strict=True, strip_whitespace=True, min_length=1, max_length=4000)]
Hash = Annotated[str, StringConstraints(strict=True, pattern=r"^[a-f0-9]{64}$")]
CHECKLIST = [
    {"key": "facts", "label": "已逐句核对事实、知情范围和指代"},
    {"key": "speaker", "label": "已核对说话人、角色口吻和原文依据"},
    {"key": "negation_order", "label": "已核对否定范围、条件和动作先后"},
    {"key": "coverage_repetition", "label": "已核对关键发言与有叙事用途的重复没有遗漏"},
    {"key": "score_reasons", "label": "已核对原稿和提案评分理由，确认无未解决矛盾"},
    {"key": "isolated_version", "label": "理解仅生成独立候选，不覆盖原稿、不正式发布"},
]
RATIONALE = "Explicitly reviewed dialogue proposal; not a verbatim quotation."


class ProposalDecision(StrictModel):
    request_id: Text = Field(max_length=200)
    source_sha256: Hash
    expected_revision: StrictInt = Field(ge=1)
    context_sha256: Hash
    decision: Literal["CONFIRM", "REJECT"]
    reviewer: Text = Field(max_length=200)
    reason: Text
    checks: dict[str, StrictBool] = Field(default_factory=dict, max_length=20)
    resolutions: dict[Hash, Text] = Field(default_factory=dict, max_length=200)


async def review_context(session, revision, evidence):
    proposal, pair, rubric = evidence["proposal"], evidence["assessment"], evidence["rubric"]
    verified = await read_proposal_assessment(session, revision, proposal, pair, rubric=rubric)
    if verified["status"] != "PROPOSED":
        raise ValueError("CHANGED_PROPOSAL_REQUIRED")
    findings = [ReviewFinding.model_validate(f).model_dump() for f in evidence["findings"]]
    risks, matched = [], set()
    if pair is None:
        if findings:
            raise ValueError("REVIEW_FINDING_BINDING_MISMATCH")
        risks.append({"side": "proposed", "code": "BOUND_ASSESSMENT_REQUIRED", "target": "assessment", "severity": "BLOCK"})
    else:
        for side in ("original", "proposed"):
            report = pair[f"{side}_report"]
            bound = [f for f in findings if f["report_sha256"] == digest(report)]
            matched.update(digest(f) for f in bound)
            gate = quality_review_gate(report, findings=bound)
            risks.extend({"side": side, **r} for r in gate["risks"])
        if matched != {digest(f) for f in findings}:
            raise ValueError("REVIEW_FINDING_BINDING_MISMATCH")
    risks = [{**r, "id": digest(r)} for r in risks]
    binding = deepcopy(proposal["binding"])
    context = {"policy": "explicit-proposal-decision-1", "binding": binding,
        "proposal_sha256": verified["proposal"]["proposal_sha256"], "evidence_sha256": digest(evidence),
        "state": "BLOCKED" if any(r["severity"] == "BLOCK" for r in risks) else (
            "NEEDS_REVIEW" if risks else "AWAITING_HUMAN_CONFIRMATION"),
        "risks": risks, "checklist": deepcopy(CHECKLIST),
        "automatic_publication_allowed": False, "human_identity_verified": False}
    return {**context, "context_sha256": digest(context)}


def revised_candidate(session, proposal):
    """Only the bound dialogue changes. Re-normalize, derive and verify offline."""
    original = candidate_quality_inputs(session)[0]
    result = deepcopy(original)
    story = StoryStructure.model_validate(session.snapshot()["accepted_structure"])
    spans = [SourceSpan.model_validate(s) for s in session.checkpoint()["payload"]["spans"]]
    edits = {e["line_id"]: e for e in proposal["edits"]}
    changed = set()
    for scene in result["screenplay"]["scenes"]:
        for block in scene["blocks"]:
            edit = edits.get(block.get("line_id"))
            if edit is None:
                continue
            if (scene["source_scene_id"] != proposal["scene_id"] or block["block_type"] != "DIALOGUE"
                    or block["text"] != edit["before"] or edit["line_id"] in changed):
                raise ValueError("PROPOSAL_EDIT_SCOPE_MISMATCH")
            block.update(text=edit["after"], transformation_type="PARAPHRASE", rationale=RATIONALE)
            changed.add(edit["line_id"])
    if not changed or changed != edits.keys():
        raise ValueError("PROPOSAL_EDIT_SCOPE_MISMATCH")
    screenplay = CanonicalScreenplay.model_validate(result["screenplay"])
    for scene in screenplay.scenes:
        source_scene = next(s for s in story.scenes if s.id == scene.source_scene_id)
        scoped = StoryStructure(characters=story.characters, scenes=[source_scene],
            dialogues=[d for d in story.dialogues if d.scene_id == source_scene.id])
        raw = RawScreenplayScene(source_scene_id=source_scene.id, blocks=[RawBlock.model_validate({
            k: v for k, v in b.model_dump(mode="json").items() if k in RawBlock.model_fields
        }) for b in scene.blocks])
        rebuilt = normalize_screenplay_scene(raw, scene=source_scene, structure=scoped,
            source_spans=[s for s in spans if s.id in source_scene.source_span_ids],
            project_id=screenplay.project_id, target_format=result["target_format"])
        if rebuilt != scene:
            raise ValueError("REVISED_CANONICAL_SCENE_MISMATCH")
    speakers = dict.fromkeys(b.speaker_id for s in screenplay.scenes for b in s.blocks
                             if b.block_type is ScreenplayBlockType.DIALOGUE)
    books = [derive_rolebook(screenplay, speaker) for speaker in speakers]
    validation = _validate(story, spans, screenplay, books)
    if not validation.passed:
        raise ValueError("REVISED_CANDIDATE_VERIFY_FAILED")
    result.update(screenplay=screenplay.model_dump(mode="json"),
        rolebooks=[b.model_dump(mode="json") for b in books], validation=validation.model_dump(mode="json"))
    return result


async def build_decision(session, revision, evidence, request):
    evidence = deepcopy(evidence)
    request = ProposalDecision.model_validate(request)
    context = await review_context(session, revision, evidence)
    if (request.expected_revision != revision or request.source_sha256 != context["binding"]["source_sha256"]
            or request.context_sha256 != context["context_sha256"]):
        raise ValueError("PROPOSAL_REVIEW_CONTEXT_CONFLICT")
    candidate = None
    if request.decision == "CONFIRM":
        if context["state"] == "BLOCKED":
            raise ValueError("PROPOSAL_REVIEW_BLOCKED")
        if request.checks != {item["key"]: True for item in CHECKLIST}:
            raise ValueError("EXPLICIT_REVIEW_CHECKLIST_REQUIRED")
        required = {r["id"] for r in context["risks"] if r["severity"] == "REVIEW"}
        if set(request.resolutions) != required:
            raise ValueError("EXPLICIT_RISK_RESOLUTION_REQUIRED")
        candidate = revised_candidate(session, evidence["proposal"]["proposal"])
    elif request.checks or request.resolutions:
        raise ValueError("REJECTION_MUST_NOT_CLAIM_ACCEPTANCE")
    decision_id = digest({"request": request.model_dump(), "binding": context["binding"]})
    receipt = {"kind": "PROPOSAL_DECISION", "decision_id": decision_id,
        "context_sha256": context["context_sha256"], "parent_binding": context["binding"],
        "proposal_sha256": context["proposal_sha256"], "decision": request.decision,
        "reviewer": request.reviewer, "reason": request.reason,
        "version_id": f"reviewed:{digest({'decision': decision_id, 'candidate': candidate})}" if candidate else None,
        "candidate": candidate, "published": False, "original_unchanged": True,
        "human_identity_verified": False, "model_calls": 0, "semantic_fidelity": "NOT_CERTIFIED",
        "checks": request.checks, "resolutions": request.resolutions}
    return {"request": request.model_dump(), "evidence": evidence, "receipt": receipt}
