"""Saved-response regression only: no paid requests or full-text acceptance."""
import json
import os

import pytest

from packages.agent.screenplay_normalization import (
    QuoteFidelityError,
    RawScreenplayScene,
    normalize_screenplay_scene,
)
from packages.agent.single_scene_execution import execute_single_scene
from packages.agent.state import RunLifecycleStatus
from packages.domain import Phase, StoryStructure
from packages.infra.llm import DeepSeekProvider
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts import run_kong_yiji_generation as live
from scripts.serve_fresh_workflow import ledger_rows
from tests.agent.test_vs1b import RecordingFakeProvider

pytestmark = pytest.mark.skipif(os.environ.get('KONG_ASSEMBLY_EVIDENCE') != '1',
                               reason='private saved seven-scene trial opt-in')
REPORT = live.ROOT / 'notes/reviews/A_KONG_YIJI_GENERATION_TRIAL_2026-11-29.json'


@pytest.fixture
def evidence(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError('SAVED_RESPONSE_TEST_MUST_NOT_CONSTRUCT_REAL_PROVIDER')
    monkeypatch.setattr(DeepSeekProvider, '__init__', forbidden)
    report = json.loads(REPORT.read_text())
    directory = live.ROOT / report['evidence_directory']
    paths = {directory / name: digest for name, digest in report['frozen_sha256'].items()}
    paths.update({live.preparation.OUTPUT / name: digest
                  for name, digest in live.PREPARED_HASHES.items()})
    assert {p: live.sha(p) for p in paths} == paths
    run, revision = ChapterCheckpointStore(directory / 'chapters.sqlite', read_only=True).load(
        project_id=live.PROJECT, run_id=live.RUN,
        expected_source_sha256=live.preparation.RUNTIME_SOURCE_HASH)
    assert revision == 1 and run.generation_result() is None
    packet = json.loads((live.preparation.OUTPUT / 'preparation.json').read_text())
    plan = json.loads((directory / 'plan.json').read_text())
    yield directory, run, packet, plan
    assert {p: live.sha(p) for p in paths} == paths


def context(evidence, index):
    directory, run, _, plan = evidence
    scene = run._accepted.scenes[index - 1]
    structure = StoryStructure(characters=run._accepted.characters, scenes=[scene],
        dialogues=[d for d in run._accepted.dialogues if d.scene_id == scene.id])
    spans = [s for s in run._spans if s.id in scene.source_span_ids]
    state = run._state.model_copy(deep=True, update={'phase': Phase.ADAPT,
        'lifecycle_status': RunLifecycleStatus.RUNNING, 'task': None,
        'structure_artifact_id': plan['structure_artifact_id']})
    raw = RawScreenplayScene.model_validate(json.loads(
        (directory / f'structured-scene-{index}-001.json').read_text())['response'])
    return structure, spans, state, raw


def test_original_stop_and_paid_count_remain_truthful(evidence):
    directory, run, _, _ = evidence
    config, rows = ledger_rows(directory / 'budget.sqlite')
    assert config[0] == 5556864 and len(rows) == 5 and all(r[4] == 1 for r in rows)
    assert sum(r[2] for r in rows) == 118734
    assert config[0] + sum(r[2] for r in rows) == 5675598
    assert run.snapshot()['accepted_chapters'] == 1 and run.generation_result() is None
    failure = json.loads((directory / 'result-scene-5.json').read_text())
    assert failure['status'] == 'FAILED' and failure['execution']['candidate'] is None
    # Historical observer counted the rejected repair dispatch, NOT another HTTP call.
    assert failure['execution']['logical_calls'] == 2
    assert json.loads((directory / 'structured-scene-5-002.json').read_text())['status'] == 'NO_STRUCTURED_RESPONSE'
    assert json.loads((directory / 'STOP.json').read_text())['scene_index'] == 5
    assert not any((directory / name).exists() for name in
        ['COMPLETE.json', 'assembled-result.json', 'result-scene-6.json', 'result-scene-7.json'])
    for index in range(1, 5):
        review = json.loads((directory / f'review-scene-{index}.json').read_text())
        assert review['status'] == 'PASS' and review['reviewer'] == 'AGENT'
        assert review['result_sha256'] == live.sha(directory / f'result-scene-{index}.json')
        assert review['human_signoff'] is review['publication_allowed'] is False


def test_raw_error_is_exact_punctuation_mismatch_not_token_or_capacity(evidence):
    structure, spans, state, raw = context(evidence, 5)
    assert raw.blocks[4].text == '一个喝酒的人说道：'
    assert '一个喝酒的人说道，' in spans[0].normalized_text
    with pytest.raises(QuoteFidelityError) as caught:
        normalize_screenplay_scene(raw, scene=structure.scenes[0], structure=structure,
            source_spans=spans, project_id=state.project_id,
            target_format=live.preparation.TARGET_FORMAT)
    assert caught.value.rule == 'UNBOUND_QUOTE_NOT_CONTIGUOUS'
    assert caught.value.block_ordinal == 5


@pytest.mark.parametrize('index', [1, 2, 3, 4, 5])
@pytest.mark.asyncio
async def test_current_no_repair_path_with_saved_responses_is_not_new_generation(evidence, index):
    _, _, packet, plan = evidence
    structure, spans, state, raw = context(evidence, index)
    provider = RecordingFakeProvider(raw)
    result = await execute_single_scene(provider, structure, spans, state=state,
        structure_artifact_id=plan['structure_artifact_id'], scene_id=structure.scenes[0].id,
        target_format=live.preparation.TARGET_FORMAT, allow_quote_repair=False,
        narrative_review=packet['narrative_reviews'][structure.scenes[0].id])
    assert result.logical_calls == len(provider.calls) == 1  # Fake dispatch, zero network calls.
    assert result.state.screenplay_artifact_id is None
    # Current prompt is different; this replay is NOT v0.1.16 model-quality evidence.
    assert provider.calls[0].messages != packet['requests'][index - 1]['messages']
    if index < 5:
        assert result.outcome == 'READY_TO_PUBLISH'
    else:
        assert result.outcome == 'FAILED' and result.candidate is None
        error = result.state.errors[-1]
        assert error.code == 'VS1B_QUOTE_FIDELITY_FAILED'
        assert error.detail['block_ordinal'] == 5
        assert error.detail['quote_rule'] == 'UNBOUND_QUOTE_NOT_CONTIGUOUS'
        assert raw.blocks[4].text not in result.model_dump_json()


def test_new_prompt_cannot_silently_reuse_frozen_trial_preparation(evidence):
    with pytest.raises(ValueError, match='PREPARED_REQUESTS_CHANGED'):
        live.inputs()
    with pytest.raises(ValueError, match='TRIAL_STOPPED'):
        live.ensure_open(evidence[0])
