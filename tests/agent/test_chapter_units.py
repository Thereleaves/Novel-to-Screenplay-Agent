"""Paragraph batching is not proof of model capacity or semantic continuity."""
import json
from copy import deepcopy

import pytest

from packages.agent.chapter_analysis import ChapterAnalysisSession, fingerprint
from packages.agent.chapter_context import build_chapter_context
from packages.agent.chapter_runtime import ChapterRuntime
from packages.agent.chapter_units import plan_chapter_units
from packages.agent.state import AgentState
from packages.domain import SourceSpan
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from tests.agent.test_chapter_analysis import ChapterProvider
from tests.agent.test_chapter_scene_resume import ResumableProvider


def spans(texts=None):
    return [SourceSpan(id=f"src:book:0:{i}", document_id="book", chapter_index=0, paragraph_index=i,
                       original_text=text, normalized_text=text)
            for i, text in enumerate(texts or ['苏晚说：“我记住了。”'] * 3)]


def session(source=None, **kwargs):
    return ChapterAnalysisSession(source or spans(), state=AgentState(
        run_id="run:book", project_id="book", source_artifact_id="source:book"),
        max_chapter_chars=20, split_long_chapters=True, **kwargs)


def test_split_is_explicit_exact_coverage_and_does_not_modify_source():
    source = spans()
    before = deepcopy(source)
    with pytest.raises(ValueError, match="CHAPTER_TOO_LARGE"):
        plan_chapter_units(source, max_chars=20)
    units = plan_chapter_units(source, max_chars=20, split_long_chapters=True)
    assert len(units) == 3
    assert [sid for u in units for sid in u.source_span_ids] == [s.id for s in source]
    assert [u.chapter_id("book") for u in units] == [f"chapter:book:0001:part:{i:04d}" for i in range(1, 4)]
    assert all(u.normalized_chars <= 20 and u.chapter_index == 0 and u.part_count == 3 for u in units)
    assert source == before
    assert plan_chapter_units(source, max_chars=20, split_long_chapters=True) == units
    whole = plan_chapter_units(source, max_chars=100, split_long_chapters=True)
    assert len(whole) == 1 and whole[0].chapter_id("book") == "chapter:book:0001"


@pytest.mark.parametrize("quote", [('“', '”'), ('「', '」'), ('『', '』'), ('"', '"'), ('＂', '＂')])
def test_cross_paragraph_quotation_is_atomic(quote):
    source = spans(["前文" * 5, quote[0] + "第一行", "第二行" + quote[1], "后文" * 5])
    units = plan_chapter_units(source, max_chars=12, split_long_chapters=True)
    assert [u.source_span_ids for u in units] == [(source[0].id,), (source[1].id, source[2].id), (source[3].id,)]


def test_nested_and_escaped_quotes_keep_group_intact():
    source = spans(['“她说‘等等', '再走’。”', '"他说\\"等', '等\\"。"', "后文" * 8])
    units = plan_chapter_units(source, max_chars=18, split_long_chapters=True)
    assert units[0].source_span_ids == (source[0].id, source[1].id)
    assert units[1].source_span_ids == (source[2].id, source[3].id)


@pytest.mark.parametrize('opening,closing', [('“', '”'), ('「', '」'), ('『', '』'), ('‘', '’')])
def test_literary_continuation_kept_atomic(opening, closing):
    source = spans(['前' * 15, opening + '第一段', '  ' + opening + '第二段',
                    opening + '末段' + closing, '后' * 15])
    before = deepcopy(source)
    units = plan_chapter_units(source, max_chars=22, split_long_chapters=True)
    assert [u.source_span_ids for u in units] == [
        (source[0].id,), tuple(s.id for s in source[1:4]), (source[4].id,)]
    assert source == before


@pytest.mark.parametrize('texts', [
    ['“第一段', '“仍然没有结尾'],
    ['“第一段', '“错配结尾』'],
    ['“外层‘内层', '‘不能在嵌套层续段’。”'],
    ['“第一段', '旁白“不能在段中当续段”'],
])
def test_continuation_does_not_repair_malformed_or_nested_quotes(texts):
    source = spans([*texts, '后文' * 20])
    with pytest.raises(ValueError, match='QUOTE_BOUNDARY_AMBIGUOUS'):
        plan_chapter_units(source, max_chars=30, split_long_chapters=True)


def test_continuation_larger_than_budget_is_not_split():
    source = spans(['“' + '甲' * 20, '“' + '乙' * 20 + '”'])
    with pytest.raises(ValueError, match='ATOMIC_GROUP_TOO_LARGE'):
        plan_chapter_units(source, max_chars=30, split_long_chapters=True)


def test_previously_balanced_same_mark_nesting_stays_unchanged():
    source = spans(['前' * 20, '“外层', '“内层”', '结束”', '后' * 20])
    units = plan_chapter_units(source, max_chars=20, split_long_chapters=True)
    assert units[1].source_span_ids == tuple(s.id for s in source[1:4])


def test_continuation_checkpoint_roundtrip_before_model_call(tmp_path):
    source = spans(['前' * 15, '“第一段', '“第二段', '“末段”', '后' * 15])
    original = session(source)
    store = ChapterCheckpointStore(tmp_path / 'chapters.sqlite')
    store.save(original, expected_revision=0, request_id='continuation-import')
    restored, revision = ChapterCheckpointStore(tmp_path / 'chapters.sqlite', read_only=True).load(
        project_id='book', run_id='run:book', expected_source_sha256=original.snapshot()['source_sha256'])
    assert revision == 1
    assert restored.snapshot() == original.snapshot()
    assert restored.snapshot()['attempts'] == []


@pytest.mark.parametrize("texts,code", [
    (["长段" * 20], "ATOMIC_GROUP_TOO_LARGE"),
    (["“" + "长话" * 6, "长话" * 6 + "”"], "ATOMIC_GROUP_TOO_LARGE"),
    (["“未结束", "后文" * 20], "QUOTE_BOUNDARY_AMBIGUOUS"),
    (["错误”", "后文" * 20], "QUOTE_BOUNDARY_AMBIGUOUS"),
    (["“错配』", "后文" * 20], "QUOTE_BOUNDARY_AMBIGUOUS"),
])
def test_unsafe_cut_rejected_before_any_session_or_model(texts, code):
    with pytest.raises(ValueError, match=code):
        session(spans(texts))


@pytest.mark.parametrize("flag", [1, "true", None])
def test_flag_must_be_strict_boolean(flag):
    with pytest.raises(ValueError, match="SPLIT_FLAG"):
        plan_chapter_units(spans(), max_chars=20, split_long_chapters=flag)


def test_separator_budget_and_original_chapter_boundaries():
    source = spans(["文" * 9, "文" * 9, "文" * 9])
    source[-1] = source[-1].model_copy(update={"id": "src:book:2:2", "chapter_index": 2})
    units = plan_chapter_units(source, max_chars=20, split_long_chapters=True)
    assert [u.normalized_chars for u in units] == [20, 9]
    assert [u.chapter_index for u in units] == [0, 2]
    assert all(u.part_count == 1 for u in units)
    tighter = plan_chapter_units(source, max_chars=19, split_long_chapters=True)
    assert len(tighter) == 3 and [u.part_count for u in tighter] == [2, 2, 1]


@pytest.mark.asyncio
async def test_later_unit_analysis_failure_keeps_accepted_source_and_requires_retry(tmp_path):
    run = session()
    first = await run.analyze_next(ChapterProvider())
    before = run.accept_current({"char:book:0001": None}, expected_fingerprint=first["fingerprint"])
    store = ChapterCheckpointStore(tmp_path / "chapters.sqlite")
    store.save(run, expected_revision=0, request_id="initial")
    common = {"project_id": "book", "run_id": "run:book", "source_sha256": before["source_sha256"]}
    result = await ChapterRuntime(store).execute(**common, expected_revision=1, request_id="fail",
        action="analyze", provider=ChapterProvider(fail=True))
    assert result["status"] == "FAILED"
    restored, revision = ChapterCheckpointStore(store.path).load(project_id="book", run_id="run:book",
        expected_source_sha256=common["source_sha256"])
    assert restored.snapshot()["analysis_units"]["accepted_units"] == 1
    assert restored.snapshot()["accepted_structure"] == before["accepted_structure"]
    good = ChapterProvider()
    blocked = await ChapterRuntime(store).execute(**common, expected_revision=revision, request_id="blocked",
        action="analyze", provider=good)
    assert blocked["status"] == "FAILED" and not good.calls
    passed = await ChapterRuntime(store).execute(**common, expected_revision=blocked["revision"], request_id="retry",
        action="analyze", arguments={"retry": True}, provider=good)
    assert passed["status"] == "SUCCEEDED"
    assert len(good.calls) == 2
    assert json.loads(good.calls[0]["messages"][1]["content"])["source_spans"][0]["id"] == spans()[1].id


@pytest.mark.asyncio
@pytest.mark.parametrize("paragraph_count", [33, 97])
async def test_large_single_chapter_mock_pipeline_preserves_every_span(tmp_path, paragraph_count):
    # ~33k/~97k normalized characters; not a real-model capacity/quality claim.
    source = spans([f"段落{i:04d}。苏晚说：“我记住了。”" + "窗外亮着灯。" * 165 for i in range(paragraph_count)])
    assert len("\n\n".join(s.normalized_text for s in source)) > paragraph_count * 1000
    run = ChapterAnalysisSession(source, state=AgentState(run_id="run:book", project_id="book",
        source_artifact_id="source:large"), split_long_chapters=True)
    store = ChapterCheckpointStore(tmp_path / "chapters.sqlite")
    revision = store.save(run, expected_revision=0, request_id="initial")
    provider = ChapterProvider()
    count = len(run.snapshot()["analysis_units"]["units"])
    for i in range(count):
        ready = await run.analyze_next(provider)
        run.accept_current({"char:book:0001": "char:book:0001" if i else None}, expected_fingerprint=ready["fingerprint"])
        revision = store.save(run, expected_revision=revision, request_id=f"unit-{i}")
        run, _ = ChapterCheckpointStore(store.path).load(project_id="book", run_id="run:book",
            expected_source_sha256=run.snapshot()["source_sha256"])
    structure = run.snapshot()["accepted_structure"]
    assert len(provider.calls) == 2 * count
    assert [sid for scene in structure["scenes"] for sid in scene["source_span_ids"]] == [s.id for s in source]
    for call in provider.calls:
        prompt = json.loads(call["messages"][1]["content"])
        assert len("\n\n".join(s["normalized_text"] for s in prompt["source_spans"])) <= 6000
    generated = await ChapterRuntime(store).execute(project_id="book", run_id="run:book",
        source_sha256=run.snapshot()["source_sha256"], expected_revision=revision, request_id="generate",
        action="generate", arguments={"target_format": "short_drama"}, provider=ResumableProvider())
    assert generated["status"] == "SUCCEEDED" and generated["snapshot"]["accepted_chapters"] == 1
    run, _ = ChapterCheckpointStore(store.path).load(project_id="book", run_id="run:book",
        expected_source_sha256=run.snapshot()["source_sha256"])
    assert run.checkpoint()["payload"]["spans"] == [s.model_dump(mode="json") for s in source]
    assert len(run.generation_result()["candidate"]["screenplay"]["scenes"]) == count


@pytest.mark.asyncio
async def test_same_chapter_units_review_restore_context_and_complete_generation(tmp_path):
    run = session()
    store = ChapterCheckpointStore(tmp_path / "chapters.sqlite")
    revision = store.save(run, expected_revision=0, request_id="initial")
    provider = ChapterProvider(low=True, low_dialogue=True)
    for index in range(3):
        paused = await run.analyze_next(provider)
        assert paused["chapter_count"] == 1 and paused["accepted_chapters"] == 0
        assert paused["analysis_units"]["accepted_units"] == index
        with pytest.raises(ValueError, match="LOCAL_REVIEW_REQUIRED"):
            run.accept_current({"char:book:0001": None}, expected_fingerprint=paused["fingerprint"])
        revision = store.save(run, expected_revision=revision, request_id=f"paused-{index}")
        run, _ = ChapterCheckpointStore(store.path).load(project_id="book", run_id="run:book",
                                                expected_source_sha256=paused["source_sha256"])
        reviewed = run.review_structure(expected_fingerprint=run.snapshot()["fingerprint"],
                                         review_id=paused["candidate"]["pending_review_ids"][0])
        ready = await run.continue_current(provider, expected_fingerprint=reviewed["fingerprint"])
        line = ready["candidate"]["story_structure"]["dialogues"][0]
        run.review_dialogue(expected_fingerprint=ready["fingerprint"], review_id=line["id"],
                            decision_id=f"confirm-{index}", expected_speaker_id=line["speaker_id"])
        run = ChapterAnalysisSession.from_checkpoint(run.checkpoint())
        accepted = run.accept_current({"char:book:0001": "char:book:0001" if index else None},
                                      expected_fingerprint=run.snapshot()["fingerprint"])
        assert accepted["accepted_chapters"] == (1 if index == 2 else 0)
        assert accepted["analysis_units"]["accepted_units"] == index + 1
        for call in provider.calls[index * 2:index * 2 + 2]:
            payload = json.loads(call["messages"][1]["content"])
            assert [s["id"] for s in payload["source_spans"]] == [spans()[index].id]
            if index:
                context = payload["prior_chapter_context"]
                assert context["before_paragraph_index"] == index
                assert [item["span_id"] for item in context["source_excerpts"]] == [s.id for s in spans()[:index]]
                assert call["prompt_version"].endswith("chapter-context@v0.3-units")
        revision = store.save(run, expected_revision=revision, request_id=f"accepted-{index}")
        run = ChapterAnalysisSession.from_checkpoint(run.checkpoint())
    assert run.snapshot()["status"] == "COMPLETE_ANALYSIS"
    assert len(run.snapshot()["accepted_structure"]["characters"]) == 1
    binding = {"project_id": "book", "run_id": "run:book", "source_sha256": run.snapshot()["source_sha256"]}
    runtime = ChapterRuntime(store)
    failure = await runtime.execute(**binding, expected_revision=revision, request_id="fail",
        action="generate", arguments={"target_format": "short_drama"}, provider=ResumableProvider(fail_at=2))
    assert failure["status"] == "FAILED"
    good = ResumableProvider()
    final = await ChapterRuntime(ChapterCheckpointStore(store.path)).execute(**binding,
        expected_revision=failure["revision"], request_id="retry", action="generate",
        arguments={"target_format": "short_drama", "retry": True}, provider=good)
    assert final["status"] == "SUCCEEDED" and good.calls == ["scene:book:0002", "scene:book:0003"]
    restored, _ = store.load(project_id="book", run_id="run:book", expected_source_sha256=binding["source_sha256"])
    assert restored.checkpoint()["payload"]["version"] == 4
    candidate = restored.generation_result()["candidate"]
    assert len(candidate["screenplay"]["scenes"]) == 3
    assert len(candidate["rolebooks"]) == 1 and len(candidate["rolebooks"][0]["scenes"]) == 3
    assert [s["id"] for s in restored.checkpoint()["payload"]["spans"]] == [s.id for s in spans()]


@pytest.mark.asyncio
async def test_context_rejects_current_or_future_unit_even_in_same_chapter():
    run = session()
    ready = await run.analyze_next(ChapterProvider())
    run.accept_current({"char:book:0001": None}, expected_fingerprint=ready["fingerprint"])
    for boundary in [0, None]:
        with pytest.raises(ValueError, match="current or future"):
            build_chapter_context(run._accepted, spans(), chapter_index=0, before_paragraph_index=boundary)
    assert build_chapter_context(run._accepted, spans(), chapter_index=0, before_paragraph_index=1)


@pytest.mark.parametrize("mutation", ["version", "plan", "budget", "progress"])
def test_checkpoint_rebuild_rejects_changed_plan_with_recomputed_checksum(mutation):
    checkpoint = session().checkpoint()
    payload = checkpoint["payload"]
    if mutation == "version":
        payload["segmentation"] = "unknown"
    elif mutation == "plan":
        payload["snapshot"]["analysis_units"]["units"][0]["source_span_ids"] = [spans()[1].id]
    elif mutation == "budget":
        payload["max_chapter_chars"] = 100
    else:
        payload["snapshot"]["analysis_units"]["accepted_units"] = 1
    checkpoint["sha256"] = fingerprint(payload)
    with pytest.raises(ValueError):
        ChapterAnalysisSession.from_checkpoint(checkpoint)
