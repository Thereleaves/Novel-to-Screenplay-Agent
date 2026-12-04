from copy import deepcopy

import pytest

from packages.agent.narrative_layer_review import narrative_context_fingerprint
from packages.agent.structure_source_review import enforce_narrative_requirements
from tests.agent.test_structure_source_runtime import Provider, accept, packet, reopen, session


async def setup_review():
    run, provider = session(texts=['林夏在书房等候。第二天林夏仍在书房等候。']), Provider(vocative=False)
    await run.analyze_next(provider)
    scene = run._candidate.structure_core.structure.scenes[0]
    spans = run._current_source()[0]
    text = spans[0].normalized_text
    start = text.index('第二天')
    annotation = {'context_fingerprint': narrative_context_fingerprint(scene, spans),
        'paragraphs': [{'span_id': spans[0].id, 'fragments': [{'start': 0, 'end': len(text),
            'quote': text, 'layer': 'BACKGROUND',
            'time_anchor': {'start': start, 'end': start + 3, 'quote': '第二天'}}]}],
        'reviewer': 'AGENT', 'reason': '作为跨日概述保留，不解释为同一时段现场。'}
    review = packet(run)
    review['decisions'][0]['reason'] = '保留跨日概述，但要求生成必须携带相同的完整来源分层。'
    review['decisions'][0]['required_narrative_review'] = annotation
    return run, provider, annotation, review


async def test_conditional_review_survives_checkpoint_and_requires_exact_annotation():
    run, provider, annotation, review = await setup_review()
    run.review_source_checks(expected_fingerprint=run.snapshot()['fingerprint'], review=review)
    run = reopen(run)
    records = run.snapshot()['structure_source_reviews']
    assert records[0]['receipt']['version'] == 2
    structure = run._candidate.structure_core.structure
    sid = structure.scenes[0].id
    enforce_narrative_requirements(records, structure, {sid: annotation})
    for value in [None, {}, {sid: {**annotation, 'reason': 'changed'}}]:
        with pytest.raises(ValueError, match='REQUIRED_NARRATIVE_REVIEW_MISSING_OR_CHANGED'):
            enforce_narrative_requirements(records, structure, value)
    remapped = structure.model_copy(deep=True)
    remapped.scenes[0].id = 'scene:remapped:0001'
    enforce_narrative_requirements(records, remapped,
        {'scene:remapped:0001': {**annotation, 'context_fingerprint': '0' * 64}})
    # Context is independently checked by prepare_reviews in the generation path.
    assert len(provider.calls) == 1


@pytest.mark.parametrize('change', ['anchor', 'unresolved', 'quote', 'context', 'coverage'])
async def test_invalid_condition_is_atomic(change):
    run, provider, annotation, review = await setup_review()
    before = run.checkpoint()
    fragment = annotation['paragraphs'][0]['fragments'][0]
    if change == 'anchor':
        fragment.pop('time_anchor')
    elif change == 'unresolved':
        fragment['layer'] = 'UNRESOLVED'
    elif change == 'quote':
        fragment['time_anchor']['quote'] = '第三天'
    elif change == 'context':
        annotation['context_fingerprint'] = '0' * 64
    elif change == 'coverage':
        annotation['paragraphs'] = []
    with pytest.raises(ValueError):
        run.review_source_checks(expected_fingerprint=run.snapshot()['fingerprint'], review=review)
    assert run.checkpoint() == before and len(provider.calls) == 1


async def test_changed_accepted_source_range_cannot_drop_condition():
    run, _, _annotation, review = await setup_review()
    run.review_source_checks(expected_fingerprint=run.snapshot()['fingerprint'], review=review)
    structure = deepcopy(run._candidate.structure_core.structure)
    structure.scenes = []
    with pytest.raises(ValueError, match='REQUIRED_NARRATIVE_SCENE_CHANGED'):
        enforce_narrative_requirements(run.snapshot()['structure_source_reviews'], structure, {})


async def test_generation_and_cache_key_fail_before_calls_when_condition_is_omitted():
    run, provider, annotation, review = await setup_review()
    run.review_source_checks(expected_fingerprint=run.snapshot()['fingerprint'], review=review)
    await run.continue_current(provider, expected_fingerprint=run.snapshot()['fingerprint'])
    accept(run)
    run = reopen(run)
    before, calls = run.checkpoint(), len(provider.calls)
    with pytest.raises(ValueError, match='REQUIRED_NARRATIVE_REVIEW_MISSING_OR_CHANGED'):
        await run.generate_candidate(provider, expected_fingerprint=run.snapshot()['fingerprint'],
                                     target_format='stage')
    with pytest.raises(ValueError, match='REQUIRED_NARRATIVE_REVIEW_MISSING_OR_CHANGED'):
        run.generation_key('stage', {})
    assert run.checkpoint() == before and len(provider.calls) == calls
    scene = run._accepted.scenes[0]
    annotation['context_fingerprint'] = narrative_context_fingerprint(scene, run._spans)
    assert run.generation_key('stage', {}, {scene.id: annotation})
    binding = {'structure_artifact_id': 'experimental-structure:checks:test', 'target_format': 'stage'}
    with pytest.raises(ValueError, match='REQUIRED_NARRATIVE_REVIEW_MISSING_OR_CHANGED'):
        run._restore_generation({'binding': binding, 'result': None})
    assert run.checkpoint() == before
