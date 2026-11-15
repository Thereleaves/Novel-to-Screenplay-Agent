"""Identical citation IDs are metadata duplicates, never duplicate dialogue events."""
import asyncio

import pytest

from packages.agent.screenplay_normalization import normalize_duplicate_evidence
from packages.agent.single_scene_execution import execute_single_scene
from packages.agent.vs1b import VS1BExecutionError
from tests.agent.test_vs1b import RecordingFakeProvider, _inputs, _raw, _run


def test_stable_exact_only_copy_and_safe_audit():
    raw = _raw()
    raw.blocks[1].source_span_ids = ["a", "b", "a", " a", "b", "A"]
    before = raw.model_dump()
    normalized, receipts = normalize_duplicate_evidence(raw)
    assert normalized.blocks[1].source_span_ids == ["a", "b", " a", "A"]
    assert [r.model_dump() for r in receipts] == [{"response_call": 1, "block_ordinal": 2, "removed_count": 2}]
    assert raw.model_dump() == before
    expected = raw.model_copy(deep=True)
    expected.blocks[1].source_span_ids = ["a", "b", " a", "A"]
    assert normalized == expected
    again, changes = normalize_duplicate_evidence(normalized)
    assert again == normalized and changes == []


def test_real_pipeline_no_extra_call_and_records_applied_policy():
    state, story, spans = _inputs()
    raw = _raw()
    raw.blocks[1].source_span_ids *= 2
    provider = RecordingFakeProvider(raw)
    result = _run(provider, state, story, spans)
    assert result.logical_calls == len(provider.calls) == 1
    assert result.screenplay_scene.blocks[1].source_span_ids == [spans[0].id]
    assert len(raw.blocks[1].source_span_ids) == 2
    assert result.normalization_repairs[0].removed_count == 1
    assert result.state.prompt_versions["screenplay_evidence_normalization"] == "v1"
    assert state.prompt_versions == {}


@pytest.mark.parametrize("bad", ["unknown", "outside", "missing", "duplicate_line", "speaker", "text", "confidence"])
def test_metadata_cleanup_does_not_relax_other_guards(bad):
    state, story, spans = _inputs()
    raw = _raw()
    raw.blocks[1].source_span_ids *= 2
    if bad == "unknown":
        raw.blocks[1].source_span_ids += ["private-invalid-id"] * 2
    elif bad == "outside":
        extra = spans[0].model_copy(deep=True, update={"id": "src:doc_demo:0:9", "paragraph_index": 9})
        spans.append(extra)
        raw.blocks[1].source_span_ids += [extra.id] * 2
    elif bad == "missing":
        raw.blocks[0].source_span_ids = []
    elif bad == "duplicate_line":
        raw.blocks.append(raw.blocks[1].model_copy(deep=True))
    elif bad == "speaker":
        raw.blocks[1].speaker_id = None
    elif bad == "text":
        raw.blocks[1].text = "wrong quote"
    else:
        raw.blocks[1].confidence = 0.1
    with pytest.raises(VS1BExecutionError):
        _run(RecordingFakeProvider(raw), state, story, spans)


def test_same_text_two_distinct_dialogue_events_are_not_collapsed():
    state, story, spans = _inputs()
    first = story.dialogues[0]
    second = first.model_copy(deep=True, update={"id": first.id[:-4] + "0002"})
    story.dialogues.append(second)
    raw = _raw()
    raw.blocks[1].source_span_ids *= 2
    raw.blocks.append(raw.blocks[1].model_copy(deep=True, update={"line_id": second.id}))
    result = _run(RecordingFakeProvider(raw), state, story, spans)
    assert [b.line_id for b in result.screenplay_scene.blocks[1:]] == [first.id, second.id]
    assert [b.text for b in result.screenplay_scene.blocks[1:]] == [first.text, first.text]


def test_derive_verify_and_candidate_keep_canonical_unique_references():
    state, story, spans = _inputs()
    state.structure_artifact_id = "structure:demo:1"
    raw = _raw()
    raw.blocks[1].source_span_ids *= 2
    provider = RecordingFakeProvider(raw)
    result = asyncio.run(execute_single_scene(provider, story, spans, state=state,
        structure_artifact_id=state.structure_artifact_id, scene_id=story.scenes[0].id, target_format="short_drama"))
    assert result.outcome == "READY_TO_PUBLISH" and result.candidate.validation.passed
    assert result.logical_calls == len(provider.calls) == 1
    assert len(result.candidate.rolebooks) == 1
    assert result.state.screenplay_artifact_id is None


def test_quote_repair_cannot_hide_an_out_of_scope_reference_change():
    from tests.agent.test_quote_repair import SequenceProvider, damaged, repaired
    state, story, spans = _inputs()
    second = repaired()
    second.blocks[1].source_span_ids *= 2
    provider = SequenceProvider(damaged(), second)
    with pytest.raises(VS1BExecutionError):
        _run(provider, state, story, spans)
    assert len(provider.calls) == 2
