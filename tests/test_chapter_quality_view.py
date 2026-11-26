import os
from copy import deepcopy
from types import SimpleNamespace

import httpx
import pytest

from apps.api.chapter_experiment import create_chapter_experiment_app
from apps.api.chapter_quality_view import read_quality_view
from packages.agent.human_dialogue_review import digest
from tests.test_chapter_quality import saved  # noqa: F401


async def test_findings_bound_and_not_overwriting(saved):  # noqa: F811
    store, session, revision, rubric, bundle, _ = saved
    r = bundle["reports"][0]
    target, item = next(iter(r["assessment"]["constraints"].items()))
    f = {"report_sha256": digest(r), "reviewer": "test", "reviewer_kind": "AGENT",
         "target_kind": "constraint", "target": target, "code": "CONCLUSION_REASON_CONFLICT",
         "severity": "REVIEW", "report_quote": item["reason"], "explanation": "synthetic reservation"}
    before = store.path.read_bytes(), deepcopy(bundle)
    result = await read_quality_view(session, revision, bundle, rubric=rubric, findings=[f])
    assert result["reports"] == bundle["reports"] and result["review_findings"][0]["findings"] == [f]
    assert result["no_dialogue_scene_ids"] == [] and not result["suggestions_actionable"]
    assert before == (store.path.read_bytes(), bundle)
    for bad in ([{**f, "report_sha256": "0" * 64}], [{**f, "report_quote": "forged"}], [f, f]):
        with pytest.raises(ValueError):
            await read_quality_view(session, revision, bundle, rubric=rubric, findings=bad)


@pytest.mark.parametrize("all_empty", [False, True])
async def test_empty_scene_distinguished_from_missing_score(saved, all_empty):  # noqa: F811
    _, session, revision, rubric, _, _ = saved
    result = deepcopy(session.generation_result())
    scenes = result["candidate"]["screenplay"]["scenes"]
    for scene in (scenes if all_empty else scenes[:1]):
        scene["blocks"] = [b for b in scene["blocks"] if b["block_type"] != "DIALOGUE"]
    fake = SimpleNamespace(generation_result=lambda: result, snapshot=session.snapshot, checkpoint=session.checkpoint)
    data = await read_quality_view(fake, revision, None, rubric=rubric)
    assert data["status"] == ("NOT_APPLICABLE" if all_empty else "NOT_ASSESSED")
    assert len(data["no_dialogue_scene_ids"]) == (2 if all_empty else 1)
    assert len(data["unassessed_scene_ids"]) == (0 if all_empty else 1)
    assert data["reports"] == [] and data["model_calls"] == 0


@pytest.mark.skipif(os.environ.get("LIVE_BROWSER_EVIDENCE") != "1", reason="private real score required")
async def test_real_readonly_http_three_scores_one_na_three_findings():
    from scripts import review_fresh_quality as review
    await review.execute()
    trial = review.trial
    record = trial.read(trial.OUTPUT / "result.json")["report"]
    binding = {k: record["binding"][k] for k in ("project_id", "run_id", "source_sha256", "revision", "candidate_sha256")}
    findings = [f for g in review.review({"report": record})["gates"] for f in g["findings"]]
    store = trial.ChapterCheckpointStore(trial.parent.DIRECTORY / "chapters.sqlite", read_only=True)
    before = trial.sha(store.path), trial.sha(trial.OUTPUT / "budget.sqlite")
    token = "test-only-read-quality-token-32-characters"
    app = create_chapter_experiment_app(enabled=True, store=store, access_token=token,
        quality_bundle={**binding, "reports": record["reports"]}, quality_review_findings=findings)
    findings.clear()  # API must isolate supplied data.
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        url = f"/experimental/chapters/{binding['project_id']}/{binding['run_id']}/quality"
        assert (await client.get(url, params={"source_sha256": binding["source_sha256"]})).status_code == 401
        response = await client.get(url, params={"source_sha256": binding["source_sha256"]}, headers={"X-Chapter-Token": token})
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ASSESSED" and len(data["reports"]) == 3
        assert len(data["no_dialogue_scene_ids"]) == 1 and data["unassessed_scene_ids"] == []
        assert sum(len(r["findings"]) for r in data["review_findings"]) == 3
        assert data["review_gates"][0]["state"] == "NEEDS_REVIEW"
        assert data["reports"] == record["reports"] and data["model_calls"] == 0
    assert before == (trial.sha(store.path), trial.sha(trial.OUTPUT / "budget.sqlite"))


@pytest.mark.skipif(os.environ.get("LIVE_BROWSER_EVIDENCE") != "1", reason="private real score required")
async def test_readonly_launcher_rejects_writes():
    from scripts.serve_fresh_quality import create_app
    app = await create_app("test-only-read-quality-token-32-characters")
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        for method in ("POST", "PUT", "DELETE", "PATCH"):
            response = await client.request(method, "/experimental/chapters/fresh-archive/run/command")
            assert response.status_code == 403 and response.json() == {"detail": "READ_ONLY_ACCEPTANCE"}
