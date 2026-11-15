"""Bind separate original/proposed assessments to an unapplied saved proposal.

Readback accepts no network provider. Separate inputs/calls do not establish
independent judges, a blinded experiment, semantic certification, or improvement.
"""
from copy import deepcopy
from typing import Literal

from pydantic import Field

from packages.agent.chapter_proposal import read_candidate_proposal
from packages.agent.chapter_quality import (
    SavedCandidateBinding,
    candidate_quality_inputs,
    validate_saved_quality_report,
)
from packages.agent.dialogue_quality import (
    QualityInput,
    QualityReport,
    StrictModel,
    assess_dialogue,
)
from packages.agent.quality_review_gate import quality_review_gate

PROTOCOL = "SEPARATE_CALLS_ORIGINAL_THEN_PROPOSED_V1"


class SavedProposalAssessment(StrictModel):
    binding: SavedCandidateBinding
    proposal_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    protocol: Literal["SEPARATE_CALLS_ORIGINAL_THEN_PROPOSED_V1"] = PROTOCOL
    evaluator_independence: Literal["NOT_ESTABLISHED"] = "NOT_ESTABLISHED"
    original_report: QualityReport
    proposed_report: QualityReport


def proposal_assessment_inputs(session, revision, proposal_bundle):
    verified = read_candidate_proposal(session, revision, proposal_bundle)
    if verified["status"] != "PROPOSED":
        raise ValueError("CHANGED_PROPOSAL_REQUIRED")
    proposal = verified["proposal"]
    original = next(request for request in candidate_quality_inputs(session)[1]
                    if request.scene_id == proposal["scene_id"])
    # Preserve source, rules, characters, scope, identities and ordering exactly.
    proposed = QualityInput.model_validate({**original.model_dump(), "lines": proposal["proposed_lines"]})
    return verified, original, proposed


async def assess_proposal_pair(provider, session, revision, proposal_bundle, *, rubric):
    """Explicit caller-owned execution; two fresh calls, no reuse of old scores."""
    proposal_bundle, rubric = deepcopy(proposal_bundle), deepcopy(rubric)
    verified, original, proposed = proposal_assessment_inputs(session, revision, proposal_bundle)
    before = await assess_dialogue(provider, original, rubric=rubric)
    after = await assess_dialogue(provider, proposed, rubric=rubric)
    return SavedProposalAssessment(
        binding=SavedCandidateBinding.model_validate(proposal_bundle["binding"]),
        proposal_sha256=verified["proposal"]["proposal_sha256"],
        original_report=before, proposed_report=after,
    ).model_dump()


async def read_proposal_assessment(session, revision, proposal_bundle, assessment_bundle, *, rubric):
    rubric = deepcopy(rubric)
    response = read_candidate_proposal(session, revision, proposal_bundle)
    if assessment_bundle is None:
        return response
    saved = SavedProposalAssessment.model_validate(assessment_bundle)
    _, original, proposed = proposal_assessment_inputs(session, revision, proposal_bundle)
    if (saved.binding.model_dump() != proposal_bundle["binding"]
            or saved.proposal_sha256 != response["proposal"]["proposal_sha256"]
            or saved.original_report.prompt_version != saved.proposed_report.prompt_version
            or saved.original_report.rubric_sha256 != saved.proposed_report.rubric_sha256):
        raise ValueError("PROPOSAL_ASSESSMENT_BINDING_MISMATCH")
    await validate_saved_quality_report(saved.original_report, original, rubric=rubric)
    await validate_saved_quality_report(saved.proposed_report, proposed, rubric=rubric)
    response.update(proposed_text_assessment="ASSESSED_MODEL_OPINION", assessment=saved.model_dump(),
                    review_gates={"original": quality_review_gate(saved.original_report),
                                  "proposed": quality_review_gate(saved.proposed_report)})
    return response
