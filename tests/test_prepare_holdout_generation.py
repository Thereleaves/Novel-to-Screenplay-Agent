"""No-network preparation is not whole-script acceptance or budget approval."""
from copy import deepcopy

import pytest

from packages.agent.narrative_layer_review import narrative_context_fingerprint
from scripts.prepare_holdout_generation import prepare
from tests.agent.test_structure_source_runtime import Provider, accept, session


@pytest.fixture(autouse=True)
def no_live_provider(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError('GENERATION_PREFLIGHT_MUST_NOT_CREATE_PROVIDER')
    monkeypatch.setattr('packages.infra.llm.DeepSeekProvider.__init__', forbidden)


async def complete():
    run = session()
    provider = Provider(vocative=False)
    await run.analyze_next(provider)
    await run.continue_current(provider, expected_fingerprint=run.snapshot()['fingerprint'])
    accept(run)
    return run


async def test_preflight_exposes_unreviewed_content_without_editing_or_calling():
    run = await complete()
    before = run.checkpoint()
    report, sheet = prepare(run, {})
    assert report['status'] == 'NARRATIVE_PREPARATION_REQUIRED'
    assert report['scene_count'] == 1 and report['fully_annotated_scenes'] == 0
    assert report['model_calls'] == 0 and not report['generated'] and not report['published']
    assert sheet[0]['unreviewed_span_ids'] == [s.id for s in run._spans]
    assert sheet[0]['existing_narrative_review'] is None
    assert sheet[0]['source'] == [s.model_dump(mode='json') for s in run._spans]
    assert report['all_requests_reservation_micro_cny'] > 8192 * 8
    assert run.checkpoint() == before


async def test_full_review_is_only_input_ready_and_source_bound():
    run = await complete()
    scene, source = run._accepted.scenes[0], run._spans[0]
    annotation = {'context_fingerprint': narrative_context_fingerprint(scene, [source]),
        'reviewer': 'AGENT', 'reason': '测试标注只判断当前来源层次，不代表作品验收。',
        'paragraphs': [{'span_id': source.id, 'fragments': [{'start': 0,
            'end': len(source.normalized_text), 'quote': source.normalized_text, 'layer': 'CURRENT_EVENT'}]}]}
    report, sheet = prepare(run, {scene.id: annotation})
    assert report['status'] == 'INPUT_PREFLIGHT_READY' and report['fully_annotated_scenes'] == 1
    assert not report['human_signoff'] and not report['generated']
    assert sheet[0]['unreviewed_span_ids'] == []
    tampered = deepcopy(annotation)
    tampered['paragraphs'][0]['fragments'][0]['quote'] += '伪造'
    with pytest.raises(ValueError, match='NARRATIVE_EXACT_COVERAGE_REQUIRED'):
        prepare(run, {scene.id: tampered})


async def test_incomplete_analysis_cannot_be_a_generation_preflight():
    run = session()
    with pytest.raises(ValueError, match='COMPLETE_UNGENERATED_ANALYSIS_REQUIRED'):
        prepare(run, {})
