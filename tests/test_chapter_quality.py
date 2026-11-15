import hashlib
import json
from copy import deepcopy
from pathlib import Path

import httpx
import pytest

from apps.api.chapter_experiment import create_chapter_experiment_app
from packages.agent.chapter_quality import candidate_quality_inputs, read_candidate_quality
from packages.agent.dialogue_quality import (
    PROMPT_VERSION,
    RawQualityAssessment,
    assess_dialogue,
    build_quality_report,
    serialized,
)
from packages.infra.llm import MockProvider
from tests.agent.test_chapter_generation_storage import setup
from tests.agent.test_multi_scene_execution import Provider


@pytest.fixture
async def saved(tmp_path):
    store, runtime, common = await setup(tmp_path)
    provider = Provider()
    await runtime.execute(**common, action="generate", expected_revision=1, request_id="quality",
        arguments={"target_format": "short_drama"}, provider=provider)
    session, revision = store.load(project_id=common["project_id"], run_id=common["run_id"],
                                  expected_source_sha256=common["source_sha256"])
    rubric = json.loads((Path(__file__).resolve().parents[1]
                        / "notes/fixtures/dialogue_quality_rubric_v0.1.json").read_text())
    candidate, requests = candidate_quality_inputs(session)
    reports = []
    for request in requests:
        evidence = [{"line_id": line.line_id, "quote": line.text} for line in request.lines]
        raw = {"dimensions": {name: {"score": None, "reason": "测试缺少依据", "suggestion": "人工复核",
            "evidence": evidence} for name in rubric["dimensions"]},
            "constraints": {name: {"result": "UNCERTAIN", "reason": "测试意见", "evidence": evidence}
                            for name in rubric["hard_constraints"]}}
        report = await assess_dialogue(MockProvider({"ASSESS_DIALOGUE_QUALITY": raw}), request, rubric=rubric)
        reports.append(report.model_dump())
    bundle = {**common, "revision": revision,
              "candidate_sha256": hashlib.sha256(serialized(candidate).encode()).hexdigest(), "reports": reports}
    return store, session, revision, rubric, bundle, provider


@pytest.mark.asyncio
async def test_read_complete_partial_absent_and_unchanged(saved):
    store, session, revision, rubric, bundle, provider = saved
    before = store.path.read_bytes()
    calls = len(provider.calls)
    for payload, status in [(bundle, "ASSESSED"), ({**bundle, "reports": bundle["reports"][:1]},
                                                 "PARTIALLY_ASSESSED"), (None, "NOT_ASSESSED")]:
        result = await read_candidate_quality(session, revision, payload, rubric=rubric)
        assert result["status"] == status
        assert result["model_calls"] == 0 and not result["suggestions_actionable"]
        assert not result["automatic_publication_allowed"]
    assert store.path.read_bytes() == before and len(provider.calls) == calls


@pytest.mark.asyncio
async def test_legacy_reports_are_validated_without_running_current_prompt(saved, monkeypatch):
    store, session, revision, rubric, bundle, _ = saved
    for report in bundle["reports"]:
        report["prompt_version"] = "dialogue-quality-0.1.2"
    before, frozen = store.path.read_bytes(), deepcopy(bundle)

    async def forbidden(*args, **kwargs):
        pytest.fail("Readback must not execute any assessment prompt")

    monkeypatch.setattr("packages.agent.dialogue_quality.assess_dialogue", forbidden)
    result = await read_candidate_quality(session, revision, bundle, rubric=rubric)
    assert result["reports"] == frozen["reports"] and result["model_calls"] == 0
    assert bundle == frozen and store.path.read_bytes() == before


@pytest.mark.asyncio
async def test_unfinished_candidate_cannot_be_scored(tmp_path):
    store, _, common = await setup(tmp_path)
    session, revision = store.load(project_id=common["project_id"], run_id=common["run_id"],
                                  expected_source_sha256=common["source_sha256"])
    with pytest.raises(ValueError, match="COMPLETE_SAVED_CANDIDATE_REQUIRED"):
        await read_candidate_quality(session, revision, None, rubric={})


@pytest.mark.asyncio
async def test_http_rejects_stale_bundle_without_leaking_contents(saved):
    store, _, _, _, bundle, _ = saved
    bundle["revision"] += 1
    token = "test-only-quality-access-token-32-characters"
    app = create_chapter_experiment_app(enabled=True, store=store, access_token=token, quality_bundle=bundle)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/experimental/chapters/book/run:book/quality",
            params={"source_sha256": bundle["source_sha256"]}, headers={"X-Chapter-Token": token})
        assert response.status_code == 422
        assert response.json() == {"detail": "INVALID_EXPERIMENT_STATE"}


@pytest.mark.asyncio
@pytest.mark.parametrize("field", ["project_id", "run_id", "source_sha256", "candidate_sha256", "revision",
    "scene_id", "input_sha256", "rubric_sha256", "prompt_version", "quote", "duplicate", "review_flag"])
async def test_reject_stale_or_forged_report(saved, field):
    _, session, revision, rubric, bundle, _ = saved
    bundle = deepcopy(bundle)
    if field in {"project_id", "run_id", "source_sha256", "candidate_sha256"}:
        bundle[field] = "foreign"
    elif field == "revision":
        bundle[field] += 1
    elif field == "duplicate":
        bundle["reports"].append(deepcopy(bundle["reports"][0]))
    elif field == "quote":
        bundle["reports"][0]["assessment"]["dimensions"]["naturalness"]["evidence"][0]["quote"] = "虚构引用"
    elif field == "review_flag":
        bundle["reports"][0]["requires_human_review"] = False
    else:
        bundle["reports"][0][field] = "foreign"
    with pytest.raises(ValueError):
        await read_candidate_quality(session, revision, bundle, rubric=rubric)


@pytest.mark.asyncio
async def test_http_auth_isolation_and_no_provider_calls(saved):
    store, _, _, _, bundle, provider = saved
    token = "test-only-quality-access-token-32-characters"
    app = create_chapter_experiment_app(enabled=True, store=store, provider=provider,
                                       access_token=token, quality_bundle=bundle)
    bundle["reports"].clear()  # Factory must isolate caller mutation.
    before = store.path.read_bytes()
    calls = len(provider.calls)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        url = "/experimental/chapters/book/run:book/quality"
        params = {"source_sha256": bundle["source_sha256"]}
        assert (await client.get(url, params=params)).status_code == 401
        response = await client.get(url, params=params, headers={"X-Chapter-Token": token})
        assert response.status_code == 200 and response.json()["status"] == "ASSESSED"
        stale = await client.get(url, params={"source_sha256": "0" * 64}, headers={"X-Chapter-Token": token})
        assert stale.status_code == 409
    assert store.path.read_bytes() == before and len(provider.calls) == calls


@pytest.mark.asyncio
@pytest.mark.parametrize("mutation", [None, "mixed", "unknown", "hash", "legacy_prompt", "placeholder"])
async def test_http_versioned_rubric_readback_and_rejection(saved, mutation):
    store, session, _, _, bundle, provider = saved
    rubric = json.loads((Path(__file__).resolve().parents[1]
                        / "notes/fixtures/dialogue_quality_rubric_v0.2.json").read_text())
    requests = candidate_quality_inputs(session)[1]
    bundle["reports"] = [build_quality_report(RawQualityAssessment.model_validate(report["assessment"]),
                         request, rubric=rubric, prompt_version=PROMPT_VERSION).model_dump()
                         for report, request in zip(bundle["reports"], requests, strict=True)]
    report = bundle["reports"][0]
    if mutation == "mixed": bundle["reports"][-1]["rubric_version"] = "dialogue-quality-0.1"
    if mutation == "unknown": report["rubric_version"] = "untrusted"
    if mutation == "hash": report["rubric_sha256"] = "0" * 64
    if mutation == "legacy_prompt": report["prompt_version"] = "dialogue-quality-0.1.3"
    if mutation == "placeholder": report["assessment"]["dimensions"]["naturalness"]["reason"] = "无"
    token = "test-only-quality-v2-access-token-32-characters"
    app = create_chapter_experiment_app(enabled=True, store=store, provider=provider,
                                       access_token=token, quality_bundle=bundle)
    before, frozen, calls = store.path.read_bytes(), deepcopy(bundle), len(provider.calls)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/experimental/chapters/book/run:book/quality",
            params={"source_sha256": bundle["source_sha256"]}, headers={"X-Chapter-Token": token})
    assert response.status_code == (422 if mutation else 200)
    if mutation:
        assert response.json() == {"detail": "INVALID_EXPERIMENT_STATE"}
    else:
        assert response.json()["reports"] == frozen["reports"]
        assert response.json()["model_calls"] == 0
    assert store.path.read_bytes() == before and bundle == frozen and len(provider.calls) == calls
