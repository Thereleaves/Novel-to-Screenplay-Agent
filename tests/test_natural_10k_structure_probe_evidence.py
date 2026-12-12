"""Read-only real-response evidence, opt-in; no providers, writes, or acceptance."""
import os
from copy import deepcopy

import pytest

from packages.agent.scene_partition_review import (
    ScenePartitionDecision,
    partition_scene,
    replay_scene_partition,
)
from packages.agent.structure_normalization import RawStoryStructure, normalize_structure_core
from packages.agent.structure_review import StructureReviewSnapshot
from packages.infra.llm import DeepSeekProvider
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts import run_natural_10k_structure_probe as probe

pytestmark = pytest.mark.skipif(os.environ.get('NATURAL_10K_STRUCTURE_PROBE_EVIDENCE') != '1',
                               reason='private one-structure-probe evidence opt-in')


@pytest.fixture
def saved(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError('SAVED_STRUCTURE_PROBE_MUST_NOT_CONSTRUCT_REAL_PROVIDER')
    monkeypatch.setattr(DeepSeekProvider, '__init__', forbidden)
    report = probe.read(probe.ROOT / 'notes/reviews/A_NATURAL_10K_STRUCTURE_PROBE_2026-11-29.json')
    directory = probe.ROOT / report['evidence_directory']
    protected = {directory / name: digest for name, digest in report['evidence_sha256'].items()}
    protected[probe.ROOT / report['source_file']] = report['source_file_sha256']
    frozen = probe.read(directory / 'plan.json')
    protected.update({probe.ROOT / name: digest
                      for name, digest in frozen['preparation']['guarded_sha256'].items()})
    assert all(probe.sha(path) == digest for path, digest in protected.items())
    run, revision = ChapterCheckpointStore(directory / 'chapters.sqlite', read_only=True).load(
        project_id=probe.PROJECT, run_id=probe.RUN, expected_source_sha256=report['runtime_source_sha256'])
    raw = RawStoryStructure.model_validate(probe.read(directory / 'structured-structure-probe-001.json')['response'])
    yield report, directory, frozen, run, revision, raw
    assert all(probe.sha(path) == digest for path, digest in protected.items())


def test_one_settled_request_is_stopped_unaccepted_and_not_generated(saved):
    report, directory, _, run, revision, _ = saved
    snapshot = run.snapshot()
    assert revision == 2 and snapshot['status'] == 'WAITING_REVIEW'
    assert snapshot['require_structure_review'] is True
    assert snapshot['analysis_units']['accepted_units'] == 0
    assert snapshot['accepted_structure']['scenes'] == []
    assert run.generation_result() is None and not snapshot['publication_allowed']
    assert snapshot['candidate']['structure_review_snapshot'] is not None
    assert snapshot['candidate']['dialogue_results'] == []
    assert len(list(directory.glob('structured-*.json'))) == 1
    assert probe.read(directory / 'STOP.json')['retry_allowed'] is False
    assert probe.read(directory / 'FINISHED.json')['status'] == 'STRUCTURE_ONLY_REQUIRES_CONTENT_REVIEW'
    config, rows = probe.ledger_rows(directory / 'budget.sqlite')
    assert config[0] == report['accounting']['prior_accounted_micro_cny'] == 5768870
    assert rows == [(1, 147356, 21466, 40910, 1)]
    assert config[0] + rows[0][2] == report['accounting']['current_accounted_micro_cny'] == 5790336
    trace, = snapshot['candidate']['call_traces']
    assert trace['task'] == 'EXTRACT_STRUCTURE' and trace['prompt_version'] == 'structure_extract@v0.1.8'
    assert all(trace[k] is None for k in ('model', 'input_tokens', 'output_tokens', 'latency_ms'))


def test_valid_coverage_does_not_certify_temporal_partition_or_a_heading_scene(saved):
    _, _, _, run, _, raw = saved
    source, chapter_id = run._current_source()
    core = normalize_structure_core(raw, source, project_id=probe.PROJECT, chapter_id=chapter_id)
    assert [sid for scene in core.structure.scenes for sid in scene.source_span_ids] == [s.id for s in source]
    assert [s.paragraph_index for s in source] == list(range(19))
    assert raw.scenes[0].start_span_id == source[0].id and raw.scenes[0].end_span_id == source[17].id
    assert '隔了两日' in source[15].normalized_text
    assert raw.scenes[1].start_span_id == raw.scenes[1].end_span_id == source[18].id
    assert source[18].normalized_text == '二' and not raw.scenes[1].cast_mentions
    assert '归入前一场景' in raw.scenes[1].boundary_reason
    assert '连殳哭罢径自回家躺下。' in raw.scenes[0].beats
    assert '窥探的人来报告' in source[14].normalized_text and '似乎就睡熟了' in source[14].normalized_text


def test_existing_partition_can_split_but_not_consume_adjacent_heading(saved):
    _, _, _, run, _, _ = saved
    source, _ = run._current_source()
    snapshot = StructureReviewSnapshot.model_validate(run.snapshot()['candidate']['structure_review_snapshot'])
    before = snapshot.model_dump(mode='json')
    parts = []
    for first, last in [(0, 14), (15, 17)]:
        parts.append({'start_span_id': source[first].id, 'end_span_id': source[last].id,
            'summary': '仅验证复核接口的区间能力，不是完整内容修正或场景签收。',
            'boundary_reason': '检查隔了两日处能否拆分；本测试不确认人物、内容或其他边界。',
            'citations': [{'span_id': source[first].id, 'quote': source[first].normalized_text}], 'cast': []})
    decision = ScenePartitionDecision.model_validate({'scene_index': 0, 'parts': parts,
        'reviewer': 'AGENT', 'reason': '内存中的接口能力检查，不修改保存响应或接受场景。'})
    after, receipt = partition_scene(snapshot, source_spans=source, decision=decision,
                                     expected_fingerprint=snapshot.fingerprint())
    assert replay_scene_partition(snapshot, source_spans=source, receipt=receipt) == after
    assert after.raw.scenes[-1] == snapshot.raw.scenes[-1]  # Heading-only scene remains unresolved.
    assert after.normalized().pending_review_ids
    decision.parts[-1].end_span_id = source[18].id
    with pytest.raises(ValueError, match='PARTITION_EXACT_COVERAGE_REQUIRED'):
        partition_scene(snapshot, source_spans=source, decision=decision,
                        expected_fingerprint=snapshot.fingerprint())
    assert snapshot.model_dump(mode='json') == before


@pytest.mark.asyncio
async def test_frozen_call_code_and_stop_are_preserved_after_offline_fixes(saved):
    _, directory, frozen, _, _, _ = saved
    old = frozen['preparation']['implementation']
    # A new prompt does not reauthorize this archived one-shot trial.
    with pytest.raises(ValueError, match='PROBE_PROMPT_VERSION_CHANGED'):
        probe.prepare()
    current = deepcopy(frozen['preparation'])
    current['implementation'] = {name: probe.sha(probe.ROOT / name) for name in old}
    changes = [name for name, digest in old.items() if current['implementation'][name] != digest]
    # Further offline source changes are expected. The immutable call-era runner
    # and plan remain bound to their ORIGINAL hashes, not to today's source tree.
    runner = 'scripts/run_natural_10k_structure_probe.py'
    assert runner in changes
    assert probe.sha(directory / 'runner-at-call.py') == old[runner]

    def forbidden(*args):
        raise AssertionError('MUST_NOT_RETRY_STOPPED_PROBE')

    with pytest.raises(ValueError, match='FROZEN_STRUCTURE_PROBE_CHANGED'):
        await probe.analyze(directory, current, factory=forbidden)
    # Even a caller supplying the original packet cannot bypass the permanent STOP.
    with pytest.raises(ValueError, match='STRUCTURE_PROBE_SINGLE_USE'):
        await probe.analyze(directory, frozen['preparation'], factory=forbidden)
