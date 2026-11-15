import json
from copy import deepcopy
from pathlib import Path

import httpx
import pytest

from apps.api.chapter_experiment import create_chapter_experiment_app
from packages.agent.dialogue_quality import (
    PROMPT_VERSION,
    RawQualityAssessment,
    build_quality_report,
)
from packages.agent.proposal_assessment import (
    assess_proposal_pair,
    proposal_assessment_inputs,
    read_proposal_assessment,
)
from tests.test_chapter_proposal import bundle_for
from tests.test_chapter_quality import saved  # noqa: F401


class AssessmentProvider:
    """Deliberate high-score/FAIL fixture; no network calls or quality claim."""
    def __init__(self, requests, rubric):
        self.requests, self.rubric, self.calls = requests, rubric, []

    async def generate_json(self, **kwargs):
        request = self.requests[len(self.calls)]
        self.calls.append(kwargs)
        evidence = [{"line_id": line.line_id, "quote": line.text} for line in request.lines]
        return RawQualityAssessment.model_validate({
            "dimensions": {name: {"score": 5, "reason": "测试模型意见", "suggestion": "人工复核",
                                  "evidence": evidence} for name in self.rubric["dimensions"]},
            "constraints": {name: {"result": "FAIL", "reason": "测试约束失败", "evidence": evidence}
                            for name in self.rubric["hard_constraints"]}})


async def pair_for(values):
    _, session, revision, rubric, _, _ = values
    proposal = bundle_for(values, True)
    _, original, proposed = proposal_assessment_inputs(session, revision, proposal)
    provider = AssessmentProvider([original, proposed], rubric)
    assessment = await assess_proposal_pair(provider, session, revision, proposal, rubric=rubric)
    return proposal, assessment, provider


@pytest.mark.asyncio
async def test_separate_calls_exact_inputs_and_readback_without_writes(saved):  # noqa: F811
    store, session, revision, rubric, _, _ = saved
    before = store.path.read_bytes()
    proposal, assessment, provider = await pair_for(saved)
    assert len(provider.calls) == 2
    _, original, proposed = proposal_assessment_inputs(session, revision, proposal)
    assert original.model_dump(exclude={"lines"}) == proposed.model_dump(exclude={"lines"})
    assert original.lines[0].text != proposed.lines[0].text
    assert assessment["original_report"]["input_sha256"] != assessment["proposed_report"]["input_sha256"]
    result = await read_proposal_assessment(session, revision, proposal, assessment, rubric=rubric)
    assert result["proposed_text_assessment"] == "ASSESSED_MODEL_OPINION"
    assert result["model_calls"] == 0 and result["applied"] is False
    assert result["automatic_publication_allowed"] is False
    assert result["assessment"]["proposed_report"]["requires_human_review"] is True
    assert store.path.read_bytes() == before and len(provider.calls) == 2


@pytest.mark.asyncio
@pytest.mark.parametrize("mutation", ["revision", "proposal_hash", "swap", "reuse_original", "quote", "rubric",
                                     "prompt", "mixed_prompt", "scope", "review_flag", "independence", "protocol", "missing", "extra"])
async def test_reject_misbound_or_tampered_assessment(saved, mutation):  # noqa: F811
    _, session, revision, rubric, _, _ = saved
    proposal, assessment, _ = await pair_for(saved)
    pair = deepcopy(assessment)
    if mutation == "revision": pair["binding"]["revision"] += 1
    if mutation == "proposal_hash": pair["proposal_sha256"] = "0" * 64
    if mutation == "swap": pair["original_report"], pair["proposed_report"] = pair["proposed_report"], pair["original_report"]
    if mutation == "reuse_original": pair["proposed_report"] = pair["original_report"]
    if mutation == "quote": pair["proposed_report"]["assessment"]["dimensions"]["naturalness"]["evidence"][0]["quote"] = "FAKE"
    if mutation == "rubric": pair["proposed_report"]["rubric_sha256"] = "0" * 64
    if mutation == "prompt": pair["proposed_report"]["prompt_version"] = "old"
    if mutation == "mixed_prompt": pair["proposed_report"]["prompt_version"] = "dialogue-quality-0.1.2"
    if mutation == "scope": pair["proposed_report"]["evaluation_scope"] = "EXCERPT"
    if mutation == "review_flag": pair["proposed_report"]["requires_human_review"] = False
    if mutation == "independence": pair["evaluator_independence"] = "INDEPENDENT"
    if mutation == "protocol": pair["protocol"] = "BLINDED"
    if mutation == "missing": del pair["original_report"]
    if mutation == "extra": pair["automatic_apply"] = True
    with pytest.raises(ValueError):
        await read_proposal_assessment(session, revision, proposal, pair, rubric=rubric)


@pytest.mark.asyncio
@pytest.mark.parametrize("proposal_exists", [False, True])
async def test_no_change_or_missing_proposal_cannot_be_scored(saved, proposal_exists):  # noqa: F811
    _, session, revision, rubric, _, _ = saved
    proposal = bundle_for(saved) if proposal_exists else None
    provider = AssessmentProvider([], rubric)
    with pytest.raises(ValueError, match="CHANGED_PROPOSAL_REQUIRED"):
        await assess_proposal_pair(provider, session, revision, proposal, rubric=rubric)
    assert not provider.calls


@pytest.mark.asyncio
async def test_absent_assessment_remains_explicit(saved):  # noqa: F811
    _, session, revision, rubric, _, _ = saved
    result = await read_proposal_assessment(session, revision, bundle_for(saved, True), None, rubric=rubric)
    assert result["assessment"] is None and result["proposed_text_assessment"] == "NOT_PROVIDED"


@pytest.mark.asyncio
async def test_legacy_pair_remains_readable_with_original_error_and_no_reassessment(saved, monkeypatch):  # noqa: F811
    store, session, revision, rubric, _, _ = saved
    proposal, pair, _ = await pair_for(saved)
    for key in ("original_report", "proposed_report"):
        pair[key]["prompt_version"] = "dialogue-quality-0.1.2"
    pair["proposed_report"]["assessment"]["constraints"]["遵守用户确认的改编规则"]["reason"] = "未发生改写。"
    frozen, before = deepcopy(pair), store.path.read_bytes()

    async def forbidden(*args, **kwargs):
        pytest.fail("Historical report must not be rescored or relabeled")

    monkeypatch.setattr("packages.agent.dialogue_quality.assess_dialogue", forbidden)
    result = await read_proposal_assessment(session, revision, proposal, pair, rubric=rubric)
    assert result["assessment"] == frozen and result["model_calls"] == 0
    assert not result["applied"] and not result["automatic_publication_allowed"]
    assert store.path.read_bytes() == before and pair == frozen


@pytest.mark.asyncio
async def test_caller_mutation_during_scoring_does_not_change_binding_or_rubric(saved):  # noqa: F811
    _, session, revision, original_rubric, _, _ = saved
    proposal, rubric = bundle_for(saved, True), deepcopy(original_rubric)
    frozen = deepcopy(proposal)
    _, original, proposed = proposal_assessment_inputs(session, revision, proposal)
    provider = AssessmentProvider([original, proposed], original_rubric)
    generate = provider.generate_json
    async def mutate(**kwargs):
        proposal["binding"]["revision"] += 1
        rubric["extra"] = "caller mutation"
        return await generate(**kwargs)
    provider.generate_json = mutate
    pair = await assess_proposal_pair(provider, session, revision, proposal, rubric=rubric)
    result = await read_proposal_assessment(session, revision, frozen, pair, rubric=original_rubric)
    assert result["proposed_text_assessment"] == "ASSESSED_MODEL_OPINION"


@pytest.mark.asyncio
async def test_assessment_endpoint_auth_isolation_and_safe_rejection(saved):  # noqa: F811
    store, _, _, _, quality, _ = saved
    proposal, assessment, _ = await pair_for(saved)
    token = "test-only-paired-assessment-not-production"
    app = create_chapter_experiment_app(enabled=True, store=store, access_token=token,
        proposal_bundle=proposal, proposal_assessment_bundle=assessment)
    assessment["proposed_report"]["input_sha256"] = "0" * 64
    bad_app = create_chapter_experiment_app(enabled=True, store=store, access_token=token,
        proposal_bundle=proposal, proposal_assessment_bundle=assessment)
    before = store.path.read_bytes()
    for selected, expected in [(app, 200), (bad_app, 422)]:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=selected), base_url="http://test") as client:
            url = "/experimental/chapters/book/run:book/proposal"
            params = {"source_sha256": quality["source_sha256"]}
            assert (await client.get(url, params=params)).status_code == 401
            response = await client.get(url, params=params, headers={"X-Chapter-Token": token})
            assert response.status_code == expected
            if expected == 422:
                assert response.json() == {"detail": "INVALID_EXPERIMENT_STATE"}
            else:
                assert response.json()["proposed_text_assessment"] == "ASSESSED_MODEL_OPINION"
    assert store.path.read_bytes() == before


@pytest.mark.asyncio
@pytest.mark.parametrize("mutation", [None, "mixed", "hash", "legacy_prompt"])
async def test_v2_pair_readback_never_rescores_or_trusts_version_label(saved, mutation):  # noqa: F811
    store, session, revision, _, quality, model = saved
    proposal, pair, _ = await pair_for(saved)
    rubric = json.loads((Path(__file__).resolve().parents[1]
                        / "notes/fixtures/dialogue_quality_rubric_v0.2.json").read_text())
    _, original, proposed = proposal_assessment_inputs(session, revision, proposal)
    for key, request in [("original_report", original), ("proposed_report", proposed)]:
        pair[key] = build_quality_report(RawQualityAssessment.model_validate(pair[key]["assessment"]),
            request, rubric=rubric, prompt_version=PROMPT_VERSION).model_dump()
    if mutation == "mixed": pair["proposed_report"]["rubric_version"] = "dialogue-quality-0.1"
    if mutation == "hash": pair["proposed_report"]["rubric_sha256"] = "0" * 64
    if mutation == "legacy_prompt": pair["proposed_report"]["prompt_version"] = "dialogue-quality-0.1.3"
    token = "test-only-quality-v2-paired-access-token"
    app = create_chapter_experiment_app(enabled=True, store=store, provider=model, access_token=token,
        proposal_bundle=proposal, proposal_assessment_bundle=pair)
    before, frozen, calls = store.path.read_bytes(), deepcopy(pair), len(model.calls)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/experimental/chapters/book/run:book/proposal",
            params={"source_sha256": quality["source_sha256"]}, headers={"X-Chapter-Token": token})
    assert response.status_code == (422 if mutation else 200)
    if mutation:
        assert response.json() == {"detail": "INVALID_EXPERIMENT_STATE"}
    else:
        assert response.json()["assessment"] == frozen
        assert not response.json()["applied"] and response.json()["model_calls"] == 0
    assert store.path.read_bytes() == before and pair == frozen and len(model.calls) == calls
