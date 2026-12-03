"""Structure-first is an opt-in call boundary, not a semantic-quality certificate."""
from copy import deepcopy

import pytest

from packages.agent.chapter_analysis import ChapterAnalysisSession, fingerprint
from packages.agent.chapter_runtime import ChapterRuntime
from packages.agent.state import AgentState
from packages.agent.structure_normalization import RawStoryStructure, normalize_structure_core
from packages.agent.vs1a import VS1AExecutionError, run_vs1a
from packages.domain import SourceSpan
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from tests.agent.test_chapter_analysis import ChapterProvider, session, spans
from tests.agent.test_scene_partition_review import inputs


@pytest.mark.parametrize("bad", [None, 0, 1, "true", [], {}])
def test_policy_requires_literal_bool(bad):
    with pytest.raises(ValueError, match="INVALID_STRUCTURE_REVIEW_POLICY"):
        session(require_structure_review=bad)


@pytest.mark.asyncio
@pytest.mark.parametrize("policy", [None, False, True])
async def test_high_confidence_only_pauses_when_requested(policy):
    run = session(**({} if policy is None else {"require_structure_review": policy}))
    provider = ChapterProvider()
    before = run.snapshot()
    assert ("require_structure_review" in before) is (policy is True)
    result = await run.analyze_next(provider)
    candidate = result["candidate"]
    assert len(provider.calls) == (1 if policy else 2)
    assert (candidate["structure_review_snapshot"] is not None) is (policy is True)
    assert not candidate["pending_review_ids"]  # No artificial low confidence or review IDs.
    assert not result["publication_allowed"]
    assert candidate["structure_core"]["structure"]["characters"][0]["canonical_name"] == "苏晚"
    restored = ChapterAnalysisSession.from_checkpoint(run.checkpoint())
    assert restored.snapshot() == result
    if policy:
        assert candidate["structure_review_snapshot"]["raw"]["characters"][0]["confidence"] == 0.95
        assert candidate["dialogue_results"] == []
        with pytest.raises(ValueError, match="LOCAL_REVIEW_REQUIRED"):
            restored.accept_current({"char:book:0001": None}, expected_fingerprint=result["fingerprint"])
        with pytest.raises(ValueError, match="STALE"):
            await restored.continue_current(provider, expected_fingerprint=before["fingerprint"])
        assert len(provider.calls) == 1
        result = await restored.continue_current(provider, expected_fingerprint=result["fingerprint"])
        assert [c["stage"] for c in provider.calls] == ["EXTRACT_STRUCTURE", "ATTRIBUTE_DIALOGUE"]
    accepted = restored.accept_current({"char:book:0001": None}, expected_fingerprint=result["fingerprint"])
    assert accepted["accepted_chapters"] == 1
    restored = ChapterAnalysisSession.from_checkpoint(restored.checkpoint())
    assert restored.snapshot() == accepted
    calls = len(provider.calls)
    next_unit = await restored.analyze_next(provider)
    assert len(provider.calls) == calls + (1 if policy else 2)
    assert (next_unit["candidate"]["structure_review_snapshot"] is not None) is (policy is True)


@pytest.mark.asyncio
async def test_low_confidence_still_requires_item_review_before_continue():
    run = session(require_structure_review=True)
    provider = ChapterProvider(low=True)
    paused = await run.analyze_next(provider)
    with pytest.raises(ValueError):
        await run.continue_current(provider, expected_fingerprint=paused["fingerprint"])
    assert len(provider.calls) == 1
    reviewed = run.review_structure(expected_fingerprint=paused["fingerprint"],
                                   review_id=paused["candidate"]["pending_review_ids"][0])
    restored = ChapterAnalysisSession.from_checkpoint(run.checkpoint())
    assert restored.snapshot() == reviewed
    ready = await restored.continue_current(provider, expected_fingerprint=reviewed["fingerprint"])
    assert len(provider.calls) == 2 and not ready["candidate"]["pending_review_ids"]


@pytest.mark.asyncio
@pytest.mark.parametrize("policy", [False, True])
async def test_invalid_interval_still_fails_without_attribution_or_candidate(policy):
    class Invalid(ChapterProvider):
        async def generate_json(self, **kwargs):
            raw = await super().generate_json(**kwargs)
            raw.scenes[0].end_span_id = "src:book:0:99"
            return raw

    run, provider = session(require_structure_review=policy), Invalid()
    with pytest.raises(VS1AExecutionError, match="VS1A_STRUCTURE_NORMALIZATION_FAILED"):
        await run.analyze_next(provider)
    failed = run.snapshot()
    assert len(provider.calls) == 1 and failed["candidate"] is None
    assert failed["status"] == "FAILED" and failed["accepted_chapters"] == 0
    assert ChapterAnalysisSession.from_checkpoint(run.checkpoint()).snapshot() == failed


@pytest.mark.asyncio
@pytest.mark.parametrize("other", ["reject_structure_review", "single_scene_only"])
async def test_mutually_exclusive_policy_rejected_before_call(other):
    provider = ChapterProvider()
    with pytest.raises(ValueError, match="mutually exclusive"):
        await run_vs1a(provider, spans()[:1], chapter_id="chapter:book:0001",
                       state=session()._state, require_structure_review=True, **{other: True})
    assert provider.calls == []


@pytest.mark.parametrize("mutation", ["remove", "false", "int", "snapshot", "version"])
def test_policy_is_bound_to_checkpoint_and_snapshot(mutation):
    run = session(require_structure_review=True)
    saved = run.checkpoint()
    assert saved["payload"]["version"] == 10
    assert ChapterAnalysisSession.from_checkpoint(saved).snapshot() == run.snapshot()
    payload = saved["payload"]
    if mutation == "remove":
        del payload["require_structure_review"]
    elif mutation in ("false", "int"):
        payload["require_structure_review"] = False if mutation == "false" else 1
    elif mutation == "snapshot":
        del payload["snapshot"]["require_structure_review"]
    else:
        payload["version"] = 2
    saved["sha256"] = fingerprint(payload)
    with pytest.raises(ValueError):
        ChapterAnalysisSession.from_checkpoint(saved)


@pytest.mark.asyncio
async def test_high_confidence_temporal_partition_can_be_reviewed_before_attribution():
    review, source, decision = inputs()  # A valid interval with an explicit three-month jump.

    class SavedCore:
        calls = 0

        async def generate_json(self, **kwargs):
            self.calls += 1
            assert kwargs["stage"] == "EXTRACT_STRUCTURE"
            return review.raw.model_copy(deep=True)

    run = ChapterAnalysisSession(source, state=AgentState(project_id="p", run_id="run:p",
        source_artifact_id="source:p:1"), require_structure_review=True, split_long_chapters=True)
    provider = SavedCore()
    paused = await run.analyze_next(provider)
    assert not paused["candidate"]["pending_review_ids"]
    before_raw = deepcopy(paused["candidate"]["structure_review_snapshot"]["raw"])
    reviewed = run.review_scene_partition(expected_fingerprint=paused["fingerprint"],
                                          decision=decision.model_dump(mode="json"))
    assert len(reviewed["candidate"]["story_structure"]["scenes"]) == 2
    assert provider.calls == 1
    assert reviewed["scene_partition_reviews"][0]["receipt"]["before"]["raw"] == before_raw
    restored = ChapterAnalysisSession.from_checkpoint(run.checkpoint())
    assert restored.snapshot() == reviewed
    assert restored.checkpoint()["payload"]["version"] == 10


@pytest.mark.asyncio
async def test_runtime_restart_and_request_replay_preserve_gate(tmp_path):
    run = session(require_structure_review=True)
    store = ChapterCheckpointStore(tmp_path / "review.sqlite")
    store.save(run, expected_revision=0, request_id="import")
    common = {"project_id": "book", "run_id": "run:book", "source_sha256": run.snapshot()["source_sha256"]}
    provider = ChapterProvider()
    runtime = ChapterRuntime(store)
    paused = await runtime.execute(**common, expected_revision=1, request_id="structure",
                                   action="analyze", provider=provider)
    assert paused["status"] == "SUCCEEDED" and len(provider.calls) == 1
    runtime = ChapterRuntime(ChapterCheckpointStore(store.path))
    replayed = await runtime.execute(**common, expected_revision=1, request_id="structure",
                                     action="analyze", provider=provider)
    assert replayed == paused and len(provider.calls) == 1
    continued = await runtime.execute(**common, expected_revision=2, request_id="dialogue",
                                      action="continue", provider=provider)
    assert continued["status"] == "SUCCEEDED" and len(provider.calls) == 2
    loaded, revision = store.load(project_id="book", run_id="run:book",
                                  expected_source_sha256=common["source_sha256"])
    assert revision == 3 and loaded.snapshot() == continued["snapshot"]


@pytest.mark.parametrize("include_heading_evidence", [False, True])
def test_trailing_heading_remains_required_even_without_narrative_content(include_heading_evidence):
    source = [SourceSpan(id=f"src:heading:0:{i}", document_id="heading", chapter_index=0,
        paragraph_index=i, original_text=t, normalized_text=t)
        for i, t in enumerate(["他当夜离开了院子。", "隔了两日，他回到院中。", "二"])]
    raw = RawStoryStructure.model_validate({"characters": [], "scenes": [
        {"start_span_id": source[i].id, "end_span_id": source[i].id, "summary": s.normalized_text,
         "confidence": 0.95, "evidence_span_ids": [s.id]} for i, s in enumerate(source[:2])]})
    if include_heading_evidence:
        raw.scenes[-1].evidence_span_ids.append(source[-1].id)
    before = raw.model_dump()
    expected = "outside the scene boundary" if include_heading_evidence else "cover every provided SourceSpan"
    with pytest.raises(ValueError, match=expected):
        normalize_structure_core(raw, source, project_id="p", chapter_id="chapter:p:0001")
    assert raw.model_dump() == before  # Neither omission nor an automatic interval repair is accepted.


@pytest.mark.asyncio
@pytest.mark.parametrize("fail_scene", [None, 2])
async def test_10k_high_confidence_gate_survives_every_command_and_generation(tmp_path, fail_scene):
    # Deliberately simple synthetic text: engineering coverage, not novel-quality evidence.
    from scripts.prepare_natural_10k_successor import fresh
    from tests.test_run_natural_10k_successor import FakeProvider, workflow_source

    class HighConfidence(FakeProvider):
        async def generate_json(self, **kwargs):
            raw = await super().generate_json(**kwargs)
            if kwargs["stage"] == "EXTRACT_STRUCTURE":
                for character in raw.characters:
                    character.confidence = 0.95
            return raw

    source = workflow_source()
    assert sum(not c.isspace() for c in source) >= 10000
    base = fresh(source)
    run = ChapterAnalysisSession(base._spans, state=base._state, max_chapter_chars=2000,
                                split_long_chapters=True, require_structure_review=True)
    path = tmp_path / "synthetic-10k.sqlite"
    store = ChapterCheckpointStore(path)
    revision = store.save(run, expected_revision=0, request_id="import")
    common = {"project_id": run._state.project_id, "run_id": run._state.run_id,
              "source_sha256": run.snapshot()["source_sha256"]}
    provider = HighConfidence(fail_scene=fail_scene)

    async def issue(action, arguments=None):
        nonlocal revision
        result = await ChapterRuntime(ChapterCheckpointStore(path)).execute(
            **common, expected_revision=revision, request_id=f"step-{revision}-{action}",
            action=action, arguments=arguments or {}, provider=provider)
        revision = result["revision"]
        restored, current = ChapterCheckpointStore(path, read_only=True).load(
            project_id=common["project_id"], run_id=common["run_id"],
            expected_source_sha256=common["source_sha256"])
        assert current == revision and restored.snapshot() == result["snapshot"]
        assert restored.checkpoint()["payload"]["version"] == 10
        return result, restored

    for index, _ in enumerate(run._units):
        result, restored = await issue("analyze")
        assert result["status"] == "SUCCEEDED"
        candidate = result["snapshot"]["candidate"]
        assert candidate["structure_review_snapshot"] and not candidate["pending_review_ids"]
        assert len(provider.calls) == 2 * index + 1 and not candidate["dialogue_results"]
        result, restored = await issue("continue")
        assert result["status"] == "SUCCEEDED" and len(provider.calls) == 2 * index + 2
        cid = result["snapshot"]["candidate"]["story_structure"]["characters"][0]["id"]
        result, restored = await issue("accept", {"decisions": {cid: None if index == 0 else cid}})
        assert result["status"] == "SUCCEEDED"
    story = restored.snapshot()["accepted_structure"]
    assert len(story["characters"]) == 1 and len(story["dialogues"]) == 100
    assert [sid for scene in story["scenes"] for sid in scene["source_span_ids"]] == [s.id for s in run._spans]
    result, restored = await issue("generate", {"target_format": "short_drama"})
    generated = restored.generation_result()
    assert not restored.snapshot()["publication_allowed"]
    if fail_scene is None:
        assert result["status"] == "SUCCEEDED" and generated["outcome"] == "READY_CANDIDATE"
        assert generated["candidate"]["validation"]["passed"]
        assert len(generated["candidate"]["screenplay"]["scenes"]) == len(run._units)
        assert len(provider.calls) == 3 * len(run._units)
    else:
        assert result["status"] == "FAILED" and generated["candidate"] is None
        assert len(provider.calls) == 2 * len(run._units) + 2
