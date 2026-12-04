"""Review authoring checks, request fencing and opt-in real-source replay; no paid calls."""
import os
from copy import deepcopy

import pytest

from packages.agent.narrative_layer_review import PROMPT_VERSION, request_fingerprint
from scripts import review_holdout_generation_layers as subject
from scripts.run_holdout_generation import GenerationOnly


def test_explicit_paragraph_plan_has_no_defaults_or_holes():
    whole = [i for indices in subject.WHOLE.values() for i in indices]
    assert len(whole) == len(set(whole))
    assert not set(whole) & set(subject.PARTS)
    assert set(whole) | set(subject.PARTS) | {1, 99, 100, 101, 105, 106} == set(range(109))
    assert set(subject.REASONS) | {2, 27, 30} == set(range(1, 33))


def test_explicit_fragment_offsets_and_time_anchors():
    text = '昨日下雪。次日她想离开。'
    result = subject.fragments(text, [(None, 'MEMORY'), ('次日', 'INTENTION')], ['次日'])
    assert ''.join(f['quote'] for f in result) == text
    assert result[1]['time_anchor'] == {'start': 5, 'end': 7, 'quote': '次日'}


@pytest.mark.parametrize('text,parts,anchors', [
    ('次日次日', [(None, 'BACKGROUND'), ('次日', 'MEMORY')], []),
    ('先后', [('先', 'BACKGROUND')], []),
    ('先后', [(None, 'BACKGROUND')], ['不存在']),
    ('先中后', [(None, 'BACKGROUND'), ('后', 'MEMORY'), ('中', 'MEMORY')], []),
    ('次日次日', [(None, 'BACKGROUND')], ['次日']),
])
def test_ambiguous_or_stale_annotation_is_rejected(text, parts, anchors):
    with pytest.raises(ValueError):
        subject.fragments(text, parts, anchors)


@pytest.mark.parametrize('damage', ['stage', 'prompt', 'messages', 'count'])
async def test_dispatch_guard_rejects_unfrozen_or_repair_requests(tmp_path, damage):
    class NoCalls:
        async def generate_json(self, **kwargs):
            raise AssertionError('GUARD_MUST_PRECEDE_PROVIDER')
    messages = [{'role': 'user', 'content': 'frozen'}]
    provider = GenerationOnly(NoCalls(), tmp_path, [request_fingerprint(messages)])
    args = {'stage': 'ADAPT_SCENE', 'prompt_version': PROMPT_VERSION, 'messages': messages}
    if damage == 'stage': args['stage'] = 'ATTRIBUTE_DIALOGUE'
    if damage == 'prompt': args['prompt_version'] = 'screenplay_quote_repair@v1'
    if damage == 'messages': args['messages'] = [{'role': 'user', 'content': 'changed'}]
    if damage == 'count': provider.calls = 1
    with pytest.raises(ValueError):
        await provider.generate_json(**args)
    assert not list(tmp_path.iterdir())


def test_real_all_layers_cover_exact_source_and_preserve_required_conditions():
    if os.environ.get('HOLDOUT_GENERATION_REAL_EVIDENCE') != '1':
        pytest.skip('opt-in ignored private real-source evidence, no model')
    run, required, _ = subject.load_parent()
    original = deepcopy(run.checkpoint())
    reviews, report, _ = subject.build(run, required)
    assert all(reviews[k] == v for k, v in required.items())
    assert report['fully_annotated_scenes'] == 32 and report['model_calls'] == 0
    assert run.checkpoint() == original
    annotated = [p for review in reviews.values() for p in review['paragraphs']]
    assert len(annotated) == 109
    assert all('UNRESOLVED' != f['layer'] for p in annotated for f in p['fragments'])


def test_explicit_reorder_preserves_every_block_and_rejects_changed_scope():
    from scripts.recover_holdout_generation_order import ORDER, reorder

    blocks = [{'text': f'block-{i}', 'block_type': 'ACTION', 'source_span_ids': ['source'],
               'extra_preserved': {'index': i}} for i in range(22)]
    blocks[0]['block_type'] = 'SCENE_HEADING'
    for action, dialogue, paragraph in ((2, 3, 86), (4, 5, 87), (7, 8, 88), (17, 18, 96)):
        blocks[action]['source_span_ids'] = blocks[dialogue]['source_span_ids'] = [
            f'src:chapter_experiment_txt_3278f42c:0:{paragraph}']
        blocks[dialogue]['block_type'] = 'DIALOGUE'
    raw = {'blocks': blocks, 'source_scene_id': 'scene', 'preserved': True}
    before = deepcopy(raw)
    result = reorder(raw)
    assert raw == before and result['blocks'] == [blocks[i] for i in ORDER]
    assert result['blocks'][0] == blocks[0] and result['preserved']
    wrong = deepcopy(raw)
    wrong['blocks'][3]['source_span_ids'] = ['different']
    with pytest.raises(ValueError, match='REVIEWED_SPEECH_CUE_PAIR_CHANGED'):
        reorder(wrong)
    with pytest.raises(ValueError, match='REVIEWED_BLOCK_SCOPE_CHANGED'):
        reorder({**raw, 'blocks': blocks[:-1]})


async def test_real_order_successor_preflight_has_no_model_calls():
    if os.environ.get('HOLDOUT_GENERATION_REAL_EVIDENCE') != '1':
        pytest.skip('opt-in frozen failure evidence, no model')
    from scripts.recover_holdout_generation_order import execute
    result = await execute()
    assert result['status'] == 'OFFLINE_REORDER_VERIFIED'
    assert result['reusable_prefix'] == 25 and result['maximum_new_requests'] == 6
