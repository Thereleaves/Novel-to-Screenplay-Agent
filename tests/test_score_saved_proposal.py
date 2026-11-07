import json
from types import SimpleNamespace

import pytest

from packages.agent.proposal_assessment import proposal_assessment_inputs
from scripts import score_saved_proposal as cli
from tests.test_chapter_proposal import bundle_for
from tests.test_chapter_quality import saved  # noqa: F401
from tests.test_proposal_assessment import AssessmentProvider


def arguments(values, tmp_path, *, execute=False, changed=True):
    proposal = tmp_path / "proposal.json"
    proposal.write_text(json.dumps(bundle_for(values, changed)), encoding="utf-8")
    return SimpleNamespace(database=values[0].path, proposal_bundle=proposal,
                           workdir=tmp_path / "data/real_acceptance/pair", execute=execute)


@pytest.mark.asyncio
@pytest.mark.parametrize("changed,execute", [(True, False), (False, False), (False, True)])
async def test_dry_and_no_change_never_construct_provider(saved, tmp_path, monkeypatch, changed, execute):  # noqa: F811
    args = arguments(saved, tmp_path, execute=execute, changed=changed)
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    def forbidden(**kwargs):
        raise AssertionError("No network provider allowed")
    monkeypatch.setattr(cli, "BoundedDeepSeekProvider", forbidden)
    result = await cli.execute(args)
    assert result["status"] == ("DRY_RUN" if changed else "NO_CHANGE")
    assert result["model_calls"] == 0 and not args.workdir.exists()


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", [None, "first_call", "second_call", "source_revision", "proposal_change"])
async def test_explicit_execution_saves_only_complete_current_pair(saved, tmp_path, monkeypatch, failure):  # noqa: F811
    store, session, revision, rubric, _, _ = saved
    args = arguments(saved, tmp_path, execute=True)
    args.workdir.parent.mkdir(parents=True)
    rubric_path = tmp_path / "notes/fixtures/dialogue_quality_rubric_v0.1.json"
    rubric_path.parent.mkdir(parents=True)
    rubric_path.write_text(json.dumps(rubric), encoding="utf-8")
    monkeypatch.setattr(cli, "ROOT", tmp_path)
    monkeypatch.setenv("DEEPSEEK_API_KEY", "fake-test-key-not-production")
    bundle = json.loads(args.proposal_bundle.read_text())
    _, original, proposed = proposal_assessment_inputs(session, revision, bundle)
    fake = AssessmentProvider([original, proposed], rubric)
    fake.logger = SimpleNamespace(records=[])
    closed = []
    async def close():
        closed.append(True)
    fake.close = close
    generate = fake.generate_json
    async def generate_with_failure(**kwargs):
        if failure == "first_call":
            raise ValueError("Private failure details must not escape")
        if len(fake.calls) == 1:
            if failure == "second_call":
                raise ValueError("Private failure details must not escape")
            if failure == "source_revision":
                store.save(session, expected_revision=revision, request_id="concurrent-change")
            if failure == "proposal_change":
                args.proposal_bundle.write_text('{}', encoding="utf-8")
        return await generate(**kwargs)
    fake.generate_json = generate_with_failure
    monkeypatch.setattr(cli, "BoundedDeepSeekProvider", lambda **kwargs: fake)
    result = await cli.execute(args)
    assert result["status"] == ("FAILED" if failure else "REPORTS_SAVED")
    assert closed == [True]
    assert (args.workdir / "proposal-assessment.json").exists() is (failure is None)
    record = json.loads((args.workdir / "result.json").read_text())
    assert record["applied"] is False and record["published"] is False
    assert len(record["structured_responses"]) == (0 if failure == "first_call" else 1 if failure == "second_call" else 2)
    assert "Private failure" not in json.dumps(record)
    if failure is None:
        assert len(fake.calls) == 2
        with pytest.raises(FileExistsError):
            await cli.execute(args)
        assert len(fake.calls) == 2


@pytest.mark.asyncio
async def test_invalid_binding_before_any_output_or_provider(saved, tmp_path, monkeypatch):  # noqa: F811
    args = arguments(saved, tmp_path, execute=True)
    bundle = json.loads(args.proposal_bundle.read_text())
    bundle["binding"]["revision"] += 1
    args.proposal_bundle.write_text(json.dumps(bundle), encoding="utf-8")
    def forbidden(**kwargs):
        raise AssertionError("Provider must not be created")
    monkeypatch.setattr(cli, "BoundedDeepSeekProvider", forbidden)
    with pytest.raises(ValueError, match="PROPOSAL_BINDING_MISMATCH"):
        await cli.execute(args)
    assert not args.workdir.exists()
