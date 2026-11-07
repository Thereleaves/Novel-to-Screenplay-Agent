"""Revalidate isolated proposals against saved candidates; no provider or writes."""
from packages.agent.chapter_quality import candidate_quality_inputs
from packages.agent.dialogue_proposal import (
    PROMPT_VERSION as PAUSE_VERSION,
)
from packages.agent.dialogue_proposal import PausePlan, RawPauseProposal, digest, validate_proposal
from packages.agent.dialogue_wording import (
    PROMPT_VERSION as WORDING_VERSION,
)
from packages.agent.dialogue_wording import RawWordingProposal, WordingPlan, validate_wording


def read_candidate_proposal(session, revision, bundle):
    candidate, requests = candidate_quality_inputs(session)
    snapshot = session.snapshot()
    binding = {key: snapshot[key] for key in ("project_id", "run_id", "source_sha256")}
    binding.update(revision=revision, candidate_sha256=digest(candidate))
    verified = None
    if bundle is not None:
        if set(bundle) != {"binding", "proposal"} or bundle["binding"] != binding:
            raise ValueError("PROPOSAL_BINDING_MISMATCH")
        proposal = bundle["proposal"]
        matches = [request for request in requests if request.scene_id == proposal["scene_id"]]
        if len(matches) != 1:
            raise ValueError("PROPOSAL_SCENE_MISMATCH")
        if proposal["prompt_version"] == PAUSE_VERSION:
            verified = validate_proposal(matches[0], PausePlan.model_validate(proposal["plan"]),
                                        RawPauseProposal.model_validate({"edits": proposal["edits"]}))
        elif proposal["prompt_version"] == WORDING_VERSION:
            verified = validate_wording(matches[0], WordingPlan.model_validate(proposal["plan"]),
                                       RawWordingProposal.model_validate({"edits": proposal["edits"]}))
        else:
            raise ValueError("PROPOSAL_VERSION_UNSUPPORTED")
        if verified != proposal:
            raise ValueError("PROPOSAL_CONTENT_MISMATCH")
    return {**binding, "status": verified["status"] if verified else "NO_PROPOSAL",
            "proposal": verified, "model_calls": 0, "applied": False,
            "automatic_publication_allowed": False, "proposed_text_assessment": "NOT_PROVIDED",
            "assessment": None}
