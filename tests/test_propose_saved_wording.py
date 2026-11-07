import json
from copy import deepcopy
from types import SimpleNamespace

import httpx
import pytest

from apps.api.chapter_experiment import create_chapter_experiment_app
from packages.agent.chapter_quality import candidate_quality_inputs
from packages.agent.dialogue_proposal import digest
from packages.agent.proposal_assessment import proposal_assessment_inputs
from scripts import propose_saved_wording as cli
from scripts import score_saved_proposal as score_cli
from tests.test_chapter_quality import saved  # noqa: F401
from tests.test_proposal_assessment import AssessmentProvider


def inputs(values, tmp_path, monkeypatch, *, execute=False):
    store, session, revision, rubric, quality, _ = values
    request = candidate_quality_inputs(session)[1][0]
    binding = {key: value for key, value in quality.items() if key != "reports"}
    assert revision == binding["revision"]
    plan = {"binding": binding, "scene_id": request.scene_id, "prompt_version": cli.PROMPT_VERSION,
            "quality_bundle_sha256": digest(quality), "expected_before": request.lines[0].text,
            "plan": {"input_sha256": digest(request.model_dump()), "target_line_id": request.lines[0].line_id,
                     "objective": "模拟测试，保留原句", "protected_in_order": [request.lines[0].text],
                     "occurrence_overrides": {}}}
    plan_path, quality_path = tmp_path / "plan.json", tmp_path / "quality.json"
    plan_path.write_text(json.dumps(plan), encoding="utf-8")
    quality_path.write_text(json.dumps(quality), encoding="utf-8")
    rubric_path = tmp_path / "notes/fixtures/dialogue_quality_rubric_v0.1.json"
    rubric_path.parent.mkdir(parents=True)
    rubric_path.write_text(json.dumps(rubric), encoding="utf-8")
    (tmp_path / "data/real_acceptance").mkdir(parents=True)
    monkeypatch.setattr(cli, "ROOT", tmp_path)
    args = SimpleNamespace(database=store.path, quality_bundle=quality_path, scene_id=request.scene_id,
                           plan=plan_path, workdir=tmp_path / "data/real_acceptance/wording", execute=execute)
    return args, plan, request


class WordingProvider:
    def __init__(self, budget, request, callback=None, no_change=False):
        self.budget, self.request, self.callback, self.no_change = budget, request, callback, no_change
        self.calls, self.closed = [], False
        self.logger = SimpleNamespace(records=[])

    async def generate_json(self, **kwargs):
        assert kwargs["stage"] == "PROPOSE_DIALOGUE_WORDING"
        assert kwargs["prompt_version"] == "dialogue-wording-proposal-0.2"
        self.budget.reserve(kwargs["messages"])
        self.calls.append(kwargs)
        line = self.request.lines[0]
        raw = {"edits": [] if self.no_change else [{"line_id": line.line_id, "before": line.text,
                                                  "after": "嗯，" + line.text, "reason": "TEST_ONLY"}]}
        if self.callback:
            self.callback(raw)
        return kwargs["response_model"].model_validate(raw)

    async def close(self):
        self.closed = True


def mock_provider(monkeypatch, request, **settings):
    providers = []
    def factory(**kwargs):
        provider = WordingProvider(kwargs["budget"], request, **settings)
        providers.append(provider)
        return provider
    monkeypatch.setattr(cli, "BoundedDeepSeekProvider", factory)
    monkeypatch.setenv("DEEPSEEK_API_KEY", "test-fake-key-not-production")
    return providers


@pytest.mark.asyncio
@pytest.mark.parametrize("with_plan", [False, True])
async def test_inspection_and_plan_check_no_provider_or_writes(saved, tmp_path, monkeypatch, with_plan):  # noqa: F811
    args, plan, request = inputs(saved, tmp_path, monkeypatch)
    if not with_plan:
        args.plan = None
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    def forbidden(**kwargs):
        raise AssertionError("Dry run constructed a provider")
    monkeypatch.setattr(cli, "BoundedDeepSeekProvider", forbidden)
    before = saved[0].path.read_bytes()
    result = await cli.execute(args)
    assert result["status"] == "DRY_RUN" and result["model_calls"] == 0
    assert result["input_sha256"] == plan["plan"]["input_sha256"]
    assert result["lines"] == [line.model_dump() for line in request.lines]
    assert (result["validated_plan"] is not None) == with_plan
    assert not args.workdir.exists() and saved[0].path.read_bytes() == before


@pytest.mark.asyncio
@pytest.mark.parametrize("mutation", ["revision", "quality_hash", "input_hash", "before", "target", "scene",
                                     "anchor", "count", "old_prompt", "extra"])
async def test_invalid_plan_rejected_before_model_or_output(saved, tmp_path, monkeypatch, mutation):  # noqa: F811
    args, plan, request = inputs(saved, tmp_path, monkeypatch, execute=True)
    providers = mock_provider(monkeypatch, request)
    if mutation == "revision": plan["binding"]["revision"] += 1
    if mutation == "quality_hash": plan["quality_bundle_sha256"] = "0" * 64
    if mutation == "input_hash": plan["plan"]["input_sha256"] = "0" * 64
    if mutation == "before": plan["expected_before"] = "fake"
    if mutation == "target": plan["plan"]["target_line_id"] = "fake"
    if mutation == "scene": plan["scene_id"] = "fake"
    if mutation == "anchor": plan["plan"]["protected_in_order"] = ["missing"]
    if mutation == "count": plan["plan"]["occurrence_overrides"] = {request.lines[0].text: True}
    if mutation == "old_prompt": plan["prompt_version"] = "dialogue-wording-proposal-0.1"
    if mutation == "extra": plan["apply"] = True
    args.plan.write_text(json.dumps(plan), encoding="utf-8")
    with pytest.raises(ValueError):
        await cli.execute(args)
    assert not providers and not args.workdir.exists()


@pytest.mark.asyncio
async def test_execute_requires_plan_and_scored_scene(saved, tmp_path, monkeypatch):  # noqa: F811
    args, _, request = inputs(saved, tmp_path, monkeypatch, execute=True)
    providers = mock_provider(monkeypatch, request)
    args.plan = None
    with pytest.raises(ValueError, match="EXPLICIT_SAVED_WORDING_PLAN_REQUIRED"):
        await cli.execute(args)
    quality = deepcopy(saved[4])
    quality["reports"] = quality["reports"][1:]
    args.quality_bundle.write_text(json.dumps(quality), encoding="utf-8")
    with pytest.raises(ValueError, match="SCORED_SCENE_REQUIRED"):
        await cli.execute(args)
    assert not providers and not args.workdir.exists()


@pytest.mark.asyncio
@pytest.mark.parametrize("case", ["changed", "no_change", "revision", "plan_file", "quality_file", "before",
                                 "anchor", "second_line", "provider_error", "constructor_error"])
async def test_bounded_execution_and_failure_no_publication(saved, tmp_path, monkeypatch, case):  # noqa: F811
    store, session, revision, _, _, _ = saved
    args, _, request = inputs(saved, tmp_path, monkeypatch, execute=True)
    before = store.path.read_bytes()
    def mutate(raw):
        if case == "revision": store.save(session, expected_revision=revision, request_id="changed")
        if case == "plan_file": args.plan.write_text('{}', encoding="utf-8")
        if case == "quality_file": args.quality_bundle.write_text('{}', encoding="utf-8")
        if case == "before": raw["edits"][0]["before"] = "fake"
        if case == "anchor": raw["edits"][0]["after"] = "完全替换"
        if case == "second_line": raw["edits"].append(deepcopy(raw["edits"][0]))
        if case == "provider_error": raise RuntimeError("Private information should not escape")
    providers = mock_provider(monkeypatch, request, callback=mutate, no_change=case == "no_change")
    if case == "constructor_error":
        def failing(**kwargs):
            raise RuntimeError("Private constructor information")
        monkeypatch.setattr(cli, "BoundedDeepSeekProvider", failing)
    result = await cli.execute(args)
    expected = "PROPOSED" if case == "changed" else "NO_CHANGE" if case == "no_change" else "FAILED"
    assert result["status"] == expected and result["applied"] is False
    assert result["budget"]["max_requests"] == 2 and result["budget"]["max_output_tokens"] == 4096
    assert result["budget"]["reserved_requests"] == (0 if case == "constructor_error" else 1)
    record = json.loads((args.workdir / "result.json").read_text())
    assert "Private" not in json.dumps(record)
    assert not record["published"] and not record["automatic_assessment"]
    assert (args.workdir / "proposal.json").exists() == (expected != "FAILED")
    if providers:
        assert providers[0].closed and len(providers[0].calls) == 1
    if case != "revision":
        assert store.path.read_bytes() == before
    if case == "changed":
        with pytest.raises(FileExistsError):
            await cli.execute(args)
        assert len(providers) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("no_change", [False, True])
async def test_saved_wording_cli_to_pair_cli_to_authenticated_readback(saved, tmp_path, monkeypatch, no_change):  # noqa: F811
    store, session, revision, rubric, quality, _ = saved
    args, _, request = inputs(saved, tmp_path, monkeypatch, execute=True)
    providers = mock_provider(monkeypatch, request, no_change=no_change)
    before = store.path.read_bytes()
    assert (await cli.execute(args))["status"] == ("NO_CHANGE" if no_change else "PROPOSED")
    proposal_path = args.workdir / "proposal.json"
    proposal = json.loads(proposal_path.read_text())
    score_args = SimpleNamespace(database=store.path, proposal_bundle=proposal_path,
        execute=True, workdir=tmp_path / "data/real_acceptance/pair")
    if no_change:
        def forbidden(**kwargs):
            raise AssertionError("NO_CHANGE must not be scored")
        monkeypatch.setattr(score_cli, "BoundedDeepSeekProvider", forbidden)
        result = await score_cli.execute(score_args)
        assert result["status"] == "NO_CHANGE" and result["model_calls"] == 0
        assert not score_args.workdir.exists() and store.path.read_bytes() == before
        assert len(providers[0].calls) == 1
        return
    _, original, proposed = proposal_assessment_inputs(session, revision, proposal)
    score_provider = AssessmentProvider([original, proposed], rubric)
    score_provider.logger = SimpleNamespace(records=[])
    async def close():
        pass
    score_provider.close = close
    monkeypatch.setattr(score_cli, "ROOT", tmp_path)
    monkeypatch.setattr(score_cli, "BoundedDeepSeekProvider", lambda **kwargs: score_provider)
    assert (await score_cli.execute(score_args))["status"] == "REPORTS_SAVED"
    pair = json.loads((score_args.workdir / "proposal-assessment.json").read_text())
    token = "test-saved-wording-only-token-not-production"
    app = create_chapter_experiment_app(enabled=True, store=store, access_token=token,
        proposal_bundle=proposal, proposal_assessment_bundle=pair)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/experimental/chapters/book/run:book/proposal",
            params={"source_sha256": quality["source_sha256"]}, headers={"X-Chapter-Token": token})
        assert response.status_code == 200
        assert response.json()["proposed_text_assessment"] == "ASSESSED_MODEL_OPINION"
        assert response.json()["proposal"]["prompt_version"] == "dialogue-wording-proposal-0.2"
    assert len(providers[0].calls) == 1 and len(score_provider.calls) == 2
    assert store.path.read_bytes() == before
