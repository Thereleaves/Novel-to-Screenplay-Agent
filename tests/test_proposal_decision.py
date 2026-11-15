"""Synthetic operator declarations, never evidence of real human acceptance."""
import json
from copy import deepcopy

import httpx
import pytest

from apps.api.chapter_experiment import create_chapter_experiment_app
from packages.agent.dialogue_proposal import digest
from packages.agent.dialogue_quality import RawQualityAssessment, build_quality_report
from packages.agent.proposal_assessment import proposal_assessment_inputs
from packages.agent.proposal_decision import build_decision, review_context
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from packages.storage.proposal_decisions import ProposalDecisionStore
from tests.test_chapter_quality import saved  # noqa: F401
from tests.test_proposal_assessment import pair_for


async def prepared(values, result="PASS"):
    _, session, revision, rubric, _, _ = values
    proposal, pair, _ = await pair_for(values)
    _, original, proposed = proposal_assessment_inputs(session, revision, proposal)
    for key, request in (("original_report", original), ("proposed_report", proposed)):
        raw = deepcopy(pair[key]["assessment"])
        for item in raw["constraints"].values():
            item["result"] = result
        for item in raw["dimensions"].values():
            item["score"] = 3
        pair[key] = build_quality_report(RawQualityAssessment.model_validate(raw), request,
            rubric=rubric, prompt_version=pair[key]["prompt_version"]).model_dump()
    evidence = {"proposal": proposal, "assessment": pair, "rubric": rubric, "findings": []}
    context = await review_context(session, revision, evidence)
    request = {"request_id": "synthetic-test-not-human", "source_sha256": context["binding"]["source_sha256"],
        "expected_revision": revision, "context_sha256": context["context_sha256"], "decision": "CONFIRM",
        "reviewer": "SYNTHETIC TEST OPERATOR", "reason": "Synthetic fixture only; not human acceptance",
        "checks": {i["key"]: True for i in context["checklist"]},
        "resolutions": {r["id"]: "Synthetic test risk note" for r in context["risks"] if r["severity"] == "REVIEW"}}
    return evidence, context, request


def base_rows(store):
    with store._connect() as db:
        return db.execute("SELECT * FROM chapter_checkpoints").fetchall()


@pytest.mark.asyncio
async def test_confirm_creates_distinct_revalidated_version_with_original_unchanged(saved):  # noqa: F811
    store, session, revision, _, _, provider = saved
    evidence, context, request = await prepared(saved)
    decisions = ProposalDecisionStore(store)
    before, calls, frozen = base_rows(store), len(provider.calls), session.checkpoint()
    record = await build_decision(session, revision, evidence, request)
    receipt = decisions.save(record)
    assert receipt["decision"] == "CONFIRM" and receipt["version_id"].startswith("reviewed:")
    assert not receipt["published"] and not receipt["human_identity_verified"] and receipt["model_calls"] == 0
    original = session.generation_result()["candidate"]
    candidate, edit = receipt["candidate"], evidence["proposal"]["proposal"]["edits"][0]
    for old_scene, new_scene in zip(original["screenplay"]["scenes"], candidate["screenplay"]["scenes"], strict=True):
        for before_block, after in zip(old_scene["blocks"], new_scene["blocks"], strict=True):
            expected = deepcopy(before_block)
            if before_block.get("line_id") == edit["line_id"]:
                expected.update(text=edit["after"], transformation_type="PARAPHRASE",
                    rationale="Explicitly reviewed dialogue proposal; not a verbatim quotation.")
            assert expected == after
    assert candidate["validation"]["passed"]
    assert any(line["line_id"] == edit["line_id"] and line["text"] == edit["after"]
        for book in candidate["rolebooks"] for scene in book["scenes"] for line in scene["core"]["lines"])
    assert decisions.save(record) == receipt
    readback = await decisions.existing(binding=context["binding"], proposal_sha256=context["proposal_sha256"])
    assert readback == receipt and base_rows(store) == before and session.checkpoint() == frozen
    assert len(provider.calls) == calls
    other = {**request, "request_id": "different"}
    with pytest.raises(ValueError, match="ALREADY_DECIDED"):
        decisions.save(await build_decision(session, revision, evidence, other))


@pytest.mark.asyncio
@pytest.mark.parametrize("mutation", ["missing_checks", "false_check", "empty_reason", "missing_risk", "extra_risk",
    "stale_context", "stale_revision", "stale_source", "raw_fail", "no_assessment", "finding", "bad_finding"])
async def test_unsafe_confirmation_has_no_saved_candidate(saved, mutation):  # noqa: F811
    store, session, revision, _, _, _ = saved
    evidence, _, request = await prepared(saved, "UNCERTAIN")
    decisions = ProposalDecisionStore(store)
    before = store.path.read_bytes()
    if mutation == "missing_checks": request["checks"] = {}
    if mutation == "false_check": request["checks"]["facts"] = False
    if mutation == "empty_reason": request["reason"] = " "
    if mutation == "missing_risk": request["resolutions"] = {}
    if mutation == "extra_risk": request["resolutions"]["0" * 64] = "fake"
    if mutation == "stale_context": request["context_sha256"] = "0" * 64
    if mutation == "stale_revision": request["expected_revision"] += 1
    if mutation == "stale_source": request["source_sha256"] = "0" * 64
    if mutation == "raw_fail": evidence, _, request = await prepared(saved, "FAIL")
    if mutation == "no_assessment":
        evidence["assessment"] = None
        request["context_sha256"] = (await review_context(session, revision, evidence))["context_sha256"]
    if mutation in {"finding", "bad_finding"}:
        report = evidence["assessment"]["proposed_report"]
        target, item = next(iter(report["assessment"]["constraints"].items()))
        evidence["findings"] = [{"report_sha256": digest(report) if mutation == "finding" else "0" * 64,
            "reviewer": "AGENT test", "reviewer_kind": "AGENT", "target_kind": "constraint", "target": target,
            "code": "CONCLUSION_REASON_CONFLICT", "severity": "BLOCK", "report_quote": item["reason"],
            "explanation": "synthetic explicit bound conflict"}]
        if mutation == "finding":
            request["context_sha256"] = (await review_context(session, revision, evidence))["context_sha256"]
    with pytest.raises(ValueError):
        decisions.save(await build_decision(session, revision, evidence, request))
    assert store.path.read_bytes() == before


@pytest.mark.asyncio
async def test_rejection_records_no_candidate_even_when_model_failed(saved):  # noqa: F811
    store, session, revision, _, _, _ = saved
    evidence, context, request = await prepared(saved, "FAIL")
    request.update(decision="REJECT", checks={}, resolutions={})
    decisions = ProposalDecisionStore(store)
    before = base_rows(store)
    receipt = decisions.save(await build_decision(session, revision, evidence, request))
    assert receipt["candidate"] is None and receipt["version_id"] is None
    assert await decisions.existing(binding=context["binding"], proposal_sha256=context["proposal_sha256"]) == receipt
    assert base_rows(store) == before


@pytest.mark.asyncio
async def test_changed_base_and_active_generation_fence_decision(saved):  # noqa: F811
    store, session, revision, _, _, _ = saved
    evidence, _, request = await prepared(saved)
    decisions = ProposalDecisionStore(store)
    record = await build_decision(session, revision, evidence, request)
    store.claim(project_id="book", run_id="run:book", expected_source_sha256=request["source_sha256"],
        expected_revision=revision, request_id="busy", command={"action": "test"})
    with pytest.raises(ValueError, match="BUSY"):
        decisions.save(record)


@pytest.mark.asyncio
async def test_revision_changes_between_build_and_save_are_rejected(saved):  # noqa: F811
    store, session, revision, _, _, _ = saved
    evidence, _, request = await prepared(saved)
    decisions = ProposalDecisionStore(store)
    record = await build_decision(session, revision, evidence, request)
    store.save(session, expected_revision=revision, request_id="concurrent-change")
    with pytest.raises(ValueError, match="REVISION_CONFLICT"):
        decisions.save(record)


@pytest.mark.asyncio
async def test_failed_verification_does_not_write(saved, monkeypatch):  # noqa: F811
    store, session, revision, _, _, _ = saved
    evidence, _, request = await prepared(saved)
    decisions = ProposalDecisionStore(store)
    before = store.path.read_bytes()
    def fail(*args, **kwargs):
        raise ValueError("REVISED_CANDIDATE_VERIFY_FAILED")
    monkeypatch.setattr("packages.agent.proposal_decision._validate", fail)
    with pytest.raises(ValueError, match="VERIFY_FAILED"):
        decisions.save(await build_decision(session, revision, evidence, request))
    assert store.path.read_bytes() == before


@pytest.mark.asyncio
@pytest.mark.parametrize("rehash", [False, True])
async def test_read_rebuild_rejects_tampered_candidate_even_with_recomputed_digest(saved, rehash):  # noqa: F811
    store, session, revision, _, _, _ = saved
    evidence, context, request = await prepared(saved)
    decisions = ProposalDecisionStore(store)
    record = await build_decision(session, revision, evidence, request)
    decisions.save(record)
    record["receipt"]["candidate"]["rolebooks"] = []
    with store._connect() as db:
        if rehash:
            db.execute("UPDATE proposal_decisions SET payload=?, digest=?", (json.dumps(record), digest(record)))
        else:
            db.execute("UPDATE proposal_decisions SET payload=?", (json.dumps(record),))
    with pytest.raises(ValueError, match="CORRUPT"):
        await decisions.existing(binding=context["binding"], proposal_sha256=context["proposal_sha256"])


@pytest.mark.asyncio
async def test_http_auth_optin_readonly_replay_and_restart(saved):  # noqa: F811
    store, _, _, _, _, provider = saved
    evidence, _, request = await prepared(saved)
    token = "test-only-explicit-decision-access-token"
    config = {"enabled": True, "store": store, "provider": provider, "access_token": token,
        "proposal_bundle": evidence["proposal"], "proposal_assessment_bundle": evidence["assessment"]}
    disabled = create_chapter_experiment_app(**config)
    app = create_chapter_experiment_app(**config, enable_proposal_decisions=True)
    base, headers = "/experimental/chapters/book/run:book", {"X-Chapter-Token": token}
    calls, before = len(provider.calls), base_rows(store)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=disabled), base_url="http://test") as client:
        assert (await client.post(base + "/proposal/decisions", json=request, headers=headers)).status_code == 404
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        assert (await client.post(base + "/proposal/decisions", json=request)).status_code == 401
        query = {"source_sha256": request["source_sha256"]}
        context = await client.get(base + "/proposal/review-context", params=query, headers=headers)
        assert context.status_code == 200 and context.json()["existing"] is None
        request["context_sha256"] = context.json()["context_sha256"]
        response = await client.post(base + "/proposal/decisions", json=request, headers=headers)
        assert response.status_code == 200, response.text
        assert (await client.post(base + "/proposal/decisions", json=request, headers=headers)).json() == response.json()
        other = {**request, "request_id": "conflict"}
        assert (await client.post(base + "/proposal/decisions", json=other, headers=headers)).status_code == 409
    config["store"] = ChapterCheckpointStore(store.path, read_only=True)
    restart = create_chapter_experiment_app(**config, enable_proposal_decisions=True)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=restart), base_url="http://test") as client:
        restored = await client.get(base + "/proposal/review-context", params=query, headers=headers)
        assert restored.status_code == 200 and restored.json()["existing"] == response.json()
        assert (await client.post(base + "/proposal/decisions", json=request, headers=headers)).status_code == 403
    assert base_rows(store) == before and len(provider.calls) == calls
