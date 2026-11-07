from copy import deepcopy

import httpx
import pytest

from apps.api.chapter_experiment import create_chapter_experiment_app
from packages.agent.chapter_proposal import read_candidate_proposal
from packages.agent.chapter_quality import candidate_quality_inputs
from packages.agent.dialogue_proposal import PausePlan, RawPauseProposal, digest, validate_proposal
from packages.agent.dialogue_wording import RawWordingProposal, WordingPlan, validate_wording
from tests.test_chapter_quality import saved  # noqa: F401


def bundle_for(values, changed=False):
    _, session, _, _, quality, _ = values
    request = candidate_quality_inputs(session)[1][0]
    plan = PausePlan(input_sha256=digest(request.model_dump()), target_line_id=request.lines[0].line_id, objective="测试停顿")
    edits = [{"line_id": request.lines[0].line_id, "before": request.lines[0].text,
              "after": "，" + request.lines[0].text, "reason": "测试用"}] if changed else []
    return {"binding": {k: v for k, v in quality.items() if k != "reports"},
            "proposal": validate_proposal(request, plan, RawPauseProposal.model_validate({"edits": edits}))}


@pytest.mark.asyncio
@pytest.mark.parametrize("changed", [False, True])
async def test_proposal_readback_without_writes_or_calls(saved, changed):  # noqa: F811
    store, session, revision, _, _, provider = saved
    before, calls = store.path.read_bytes(), len(provider.calls)
    bundle = bundle_for(saved, changed)
    result = read_candidate_proposal(session, revision, bundle)
    assert result["status"] == ("PROPOSED" if changed else "NO_CHANGE")
    assert result["proposal"] == bundle["proposal"] and result["model_calls"] == 0
    assert read_candidate_proposal(session, revision, None)["status"] == "NO_PROPOSAL"
    assert store.path.read_bytes() == before and len(provider.calls) == calls


@pytest.mark.asyncio
@pytest.mark.parametrize("mutation", ["revision", "run", "candidate", "after", "scene", "version", "applied", "hash"])
async def test_reject_stale_or_tampered_proposals(saved, mutation):  # noqa: F811
    _, session, revision, _, _, _ = saved
    bundle = deepcopy(bundle_for(saved, True))
    if mutation == "revision": bundle["binding"]["revision"] += 1
    if mutation == "run": bundle["binding"]["run_id"] = "foreign"
    if mutation == "candidate": bundle["binding"]["candidate_sha256"] = "old"
    if mutation == "after": bundle["proposal"]["proposed_lines"][0]["text"] = "替换内容"
    if mutation == "scene": bundle["proposal"]["scene_id"] = "foreign"
    if mutation == "version": bundle["proposal"]["prompt_version"] = "old"
    if mutation == "applied": bundle["proposal"]["applied"] = True
    if mutation == "hash": bundle["proposal"]["proposal_sha256"] = "fake"
    with pytest.raises(ValueError):
        read_candidate_proposal(session, revision, bundle)


@pytest.mark.asyncio
async def test_endpoint_auth_and_caller_isolation(saved):  # noqa: F811
    store, _, _, _, quality, _ = saved
    bundle = bundle_for(saved)
    token = "test-only-proposal-token-not-production"
    app = create_chapter_experiment_app(enabled=True, store=store, access_token=token, proposal_bundle=bundle)
    bundle["proposal"]["applied"] = True
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        url = "/experimental/chapters/book/run:book/proposal"
        params = {"source_sha256": quality["source_sha256"]}
        assert (await client.get(url, params=params)).status_code == 401
        response = await client.get(url, params=params, headers={"X-Chapter-Token": token})
        assert response.status_code == 200 and response.json()["status"] == "NO_CHANGE"


@pytest.mark.asyncio
async def test_current_wording_proposal_revalidated(saved):  # noqa: F811
    _, session, revision, _, _, _ = saved
    bundle = bundle_for(saved)
    request = candidate_quality_inputs(session)[1][0]
    plan = WordingPlan(input_sha256=digest(request.model_dump()), target_line_id=request.lines[0].line_id,
                       objective="测试不改", protected_in_order=[request.lines[0].text])
    bundle["proposal"] = validate_wording(request, plan, RawWordingProposal(edits=[]))
    assert read_candidate_proposal(session, revision, bundle)["status"] == "NO_CHANGE"
    bundle["proposal"]["plan"]["occurrence_overrides"] = {"fake": 1}
    with pytest.raises(ValueError):
        read_candidate_proposal(session, revision, bundle)
