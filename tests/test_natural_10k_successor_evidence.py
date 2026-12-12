"""Read-only regression for the first stopped natural-10k successor response."""
import os

import pytest

from packages.agent.structure_normalization import RawStoryStructure, normalize_structure_core
from packages.agent.vs1a import VS1AExecutionError, run_vs1a
from packages.infra.llm import DeepSeekProvider
from packages.prompts import structure_extract_v0_1 as current_prompt
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts import prepare_natural_10k_successor as prep
from scripts.serve_fresh_workflow import ledger_rows

pytestmark = pytest.mark.skipif(os.environ.get('NATURAL_10K_SUCCESSOR_STOP_EVIDENCE') != '1',
                               reason='private stopped natural-10k response opt-in')


@pytest.fixture
def saved(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError('READ_ONLY_SAVED_RESPONSE_MUST_NOT_CONSTRUCT_REAL_PROVIDER')
    monkeypatch.setattr(DeepSeekProvider, '__init__', forbidden)
    report = prep.read(prep.ROOT / 'notes/reviews/A_NATURAL_10K_SUCCESSOR_STOP_2026-11-29.json')
    base = prep.ROOT / report['evidence_directory']
    paths = {base / name: digest for name, digest in report['evidence_sha256'].items()}
    paths[prep.ROOT / report['source_file']] = report['source_file_sha256']
    assert {path: prep.sha(path) for path in paths} == paths
    run, revision = ChapterCheckpointStore(base / 'chapters.sqlite', read_only=True).load(
        project_id=prep.PROJECT, run_id=prep.RUN,
        expected_source_sha256=prep.read(base / 'plan.json')['preparation']['source_sha256'])
    raw = RawStoryStructure.model_validate(prep.read(base / 'structured-step-1-analyze-001.json')['response'])
    yield report, base, run, revision, raw
    assert {path: prep.sha(path) for path in paths} == paths


def test_actual_trial_stopped_after_one_call_without_accepted_candidate(saved):
    report, base, run, revision, _ = saved
    assert revision == 2 and run.snapshot()['status'] == 'FAILED'
    assert run.snapshot()['candidate'] is None and run.generation_result() is None
    assert run.snapshot()['analysis_units']['accepted_units'] == 0
    assert not run.snapshot()['accepted_structure']['scenes']
    assert len(list(base.glob('structured-*.json'))) == 1
    assert prep.read(base / 'STOP.json')['retry_allowed'] is False
    config, rows = ledger_rows(base / 'budget.sqlite')
    assert config[0] == 5744232 and len(rows) == 1 and rows[0][4] == 1
    assert rows[0][2] == report['accounting']['new_accounted_micro_cny'] == 24638
    assert config[0] + rows[0][2] == report['accounting']['current_accounted_micro_cny'] == 5768870


def test_saved_interval_failure_and_gap_remain_rejected(saved):
    report, _, run, _, raw = saved
    source, chapter_id = run._current_source()
    assert source[-1].paragraph_index == 18 and source[-1].normalized_text == '二'
    before = raw.model_dump()
    with pytest.raises(ValueError) as exc:
        normalize_structure_core(raw, source, project_id=prep.PROJECT, chapter_id=chapter_id)
    assert str(exc.value) == report['findings'][0]['error']
    probe = raw.model_copy(deep=True)
    probe.scenes[-1].evidence_span_ids.remove(source[-1].id)
    with pytest.raises(ValueError, match='cover every provided SourceSpan exactly once'):
        normalize_structure_core(probe, source, project_id=prep.PROJECT, chapter_id=chapter_id)
    assert raw.model_dump() == before


@pytest.mark.asyncio
async def test_new_review_gate_does_not_relabel_invalid_old_response_as_accepted(saved):
    _, _, run, _, raw = saved

    class SavedResponseOnly:
        calls = 0

        async def generate_json(self, **kwargs):
            self.calls += 1
            assert kwargs['stage'] == 'EXTRACT_STRUCTURE'
            # This fake dispatch exercises TODAY'S runner against OLD output;
            # it must not relabel the saved historical response/version.
            assert kwargs['prompt_version'] == f'structure_extract@{current_prompt.PROMPT_VERSION}'
            return raw.model_copy(deep=True)

    provider = SavedResponseOnly()
    source, chapter_id = run._current_source()
    with pytest.raises(VS1AExecutionError, match='VS1A_STRUCTURE_NORMALIZATION_FAILED'):
        await run_vs1a(provider, source, chapter_id=chapter_id, state=run._state,
                       require_structure_review=True)
    assert provider.calls == 1  # Fake dispatch, zero network requests, no attribution.
