from types import SimpleNamespace

import pytest

from packages.agent.dialogue_normalization import RawDialogueSet
from scripts import recover_holdout_third_attribution as recovery
from scripts.accept_holdout_third_unit import SPEAKERS, audit


@pytest.mark.parametrize('damage', ['none', 'messages', 'version', 'stage'])
async def test_recovery_prefix_requires_exact_request(monkeypatch, tmp_path, damage):
    request = {'stage': 'ATTRIBUTE_DIALOGUE', 'prompt_version': 'v1', 'messages': [],
               'response_schema': RawDialogueSet.model_json_schema()}
    capture = {'status': 'UNNORMALIZED_MODEL_OUTPUT', 'stage': 'ATTRIBUTE_DIALOGUE',
               'prompt_version': 'v1', 'response': {'lines': []}}
    monkeypatch.setattr(recovery, 'sha', lambda p: 'digest')
    monkeypatch.setattr(recovery, 'fingerprint', lambda x: recovery.PIN)
    monkeypatch.setattr(recovery, 'read', lambda p: request if p.name.startswith('input-') else capture)
    provider = recovery.PrefixReplay(object(), tmp_path, 'test')
    args = {k: v for k, v in request.items() if k != 'response_schema'}
    args['response_model'] = RawDialogueSet
    if damage == 'messages': args['messages'] = [{'role': 'user', 'content': 'changed'}]
    if damage == 'version': args['prompt_version'] = 'v2'
    if damage == 'stage': args['stage'] = 'ADAPT_SCENE'
    if damage == 'none':
        assert (await provider.generate_json(**args)).lines == []
        assert provider.replayed_calls == 1 and provider.live_calls == 0
    else:
        with pytest.raises(ValueError, match='REPLAY_REQUEST_CHANGED'):
            await provider.generate_json(**args)
        assert not list(tmp_path.iterdir()) and provider.live_calls == 0


@pytest.mark.parametrize('damage', ['none', 'owner', 'extra', 'coverage'])
def test_unit3_exact_utterance_audit(damage):
    spans = [SimpleNamespace(id=str(i), paragraph_index=i,
        normalized_text=('“a”“b”' if i in (47, 53) else '“a”') if i in SPEAKERS else 'narration')
        for i in range(39, 64)]
    chars = [SimpleNamespace(id=n, canonical_name=n) for n in set(SPEAKERS.values())]
    lines = [SimpleNamespace(speaker_id=n, speaker_type=SimpleNamespace(value='CHARACTER'),
        text=t, source_span_ids=[str(i)]) for i, n in SPEAKERS.items()
        for t in (['a', 'b'] if i in (47, 53) else ['a'])]
    story = SimpleNamespace(characters=chars, dialogues=lines,
                            scenes=[SimpleNamespace(source_span_ids=[s.id for s in spans])])
    if damage == 'owner': lines[0].speaker_id = 'other'
    if damage == 'extra': lines.append(lines[-1])
    if damage == 'coverage': story.scenes[0].source_span_ids.reverse()
    if damage == 'none': audit(story, spans)
    else:
        with pytest.raises(ValueError): audit(story, spans)


@pytest.mark.parametrize('damage', ['none', 'owner', 'extra', 'coverage', 'indirect'])
def test_fourth_unit_spoken_and_indirect_audit(damage):
    from scripts.accept_holdout_fourth_unit import SPEAKERS as owners
    from scripts.accept_holdout_fourth_unit import audit as check

    spans = [SimpleNamespace(id=str(i), paragraph_index=i,
        normalized_text=('“a”“b”' if i in (65, 75) else '“a”') if i in owners else
        '暗暗地告诫四婶说，indirect' if i == 68 else 'narration') for i in range(64, 84)]
    chars = [SimpleNamespace(id=n, canonical_name=n) for n in set(owners.values())]
    lines = [SimpleNamespace(speaker_id=n, speaker_type=SimpleNamespace(value='CHARACTER'),
        text=t, source_span_ids=[str(i)]) for i, n in owners.items()
        for t in (['a', 'b'] if i in (65, 75) else ['a'])]
    lines.insert(3, SimpleNamespace(speaker_id=None, speaker_type=SimpleNamespace(value='NARRATOR'),
        text='indirect', source_span_ids=['68']))
    story = SimpleNamespace(characters=chars, dialogues=lines,
        scenes=[SimpleNamespace(source_span_ids=[s.id for s in spans])])
    if damage == 'owner': lines[0].speaker_id = 'other'
    if damage == 'extra': lines.append(lines[-1])
    if damage == 'coverage': story.scenes[0].source_span_ids.reverse()
    if damage == 'indirect': lines[3].text = 'invented'
    if damage == 'none': check(story, spans)
    else:
        with pytest.raises(ValueError): check(story, spans)


@pytest.mark.parametrize('index,text', [(99, '她当时不答。第二天早上起来的时候，她去了庙里。她久已不和人说话。'),
    (105, '她缩手。这一回她的变化很大，第二天精神更差。不半年，头发白了。')])
def test_final_unit_time_fragments_cover_exact_source_and_bound_time(index, text):
    from packages.agent.narrative_layer_review import validate_narrative_review
    from packages.domain import SourceSpan
    from scripts.review_holdout_fifth_unit import time_layers
    from tests.agent.test_narrative_layer_review import fixture

    scene, _, _, _ = fixture()
    span = SourceSpan(id=f'src:test:0:{index}', document_id='test', chapter_index=0,
        paragraph_index=index, original_text=text, normalized_text=text)
    scene.source_span_ids = [span.id]
    review = time_layers(scene, [span])
    checked = validate_narrative_review(scene, [span], review)
    assert checked['coverage'] == 'FULL_SCENE'
    fragments = review['paragraphs'][0]['fragments']
    assert ''.join(f['quote'] for f in fragments) == text
    assert any(f.get('time_anchor', {}).get('quote', '').startswith('第二天') for f in fragments)
    assert fragments[0]['layer'] == 'CURRENT_EVENT'
    assert fragments[-1]['layer'] == 'BACKGROUND'


@pytest.mark.parametrize('damage', ['none', 'source', 'issue'])
def test_fifth_unit_revision_preserves_source_and_low_confidence(damage):
    from packages.agent.structure_normalization import RawStoryStructure
    from scripts.review_holdout_fifth_unit import PLAN, revise

    spans = [SimpleNamespace(id=str(i), paragraph_index=i, normalized_text=f'原段{i}。')
             for i in range(84, 109)]
    raw = RawStoryStructure.model_validate({'characters': [{'mention': '阿牛', 'confidence': 0.6,
        'evidence_span_ids': ['103']}], 'scenes': [], 'unresolved': [{'kind': 'ENTITY_UNSURE',
        'mention': '阿牛', 'span_ids': ['103'], 'reason': 'identity uncertain'}]})
    original = raw.model_dump(mode='json')
    if damage == 'source': spans.reverse()
    if damage == 'issue': raw.unresolved[0].mention = '另一个问题'
    if damage == 'none':
        reviewed = revise(raw, spans)
        assert raw.model_dump(mode='json') == original
        assert reviewed.characters[0].confidence == 0.6
        assert not reviewed.unresolved
        assert len(reviewed.scenes) == len(PLAN) == 8
        assert ''.join(s.summary for s in reviewed.scenes) == ''.join(s.normalized_text for s in spans)
        assert all(not s.beats and s.time_of_day == 'UNKNOWN' for s in reviewed.scenes)
    else:
        with pytest.raises(ValueError): revise(raw, spans)


@pytest.mark.parametrize('damage', ['none', 'owner', 'text', 'extra', 'coverage', 'spoken_form'])
def test_final_unit_exact_source_order_owner_and_count(damage):
    from scripts.accept_holdout_fifth_unit import SPEAKERS as owners
    from scripts.accept_holdout_fifth_unit import audit as check

    spans = [SimpleNamespace(id=str(i), paragraph_index=i,
        normalized_text=('“a”“b”' if i in (87, 96) else '“a”') if i in owners else 'narration')
        for i in range(84, 109)]
    chars = [SimpleNamespace(id=n, canonical_name=n) for n in set(owners.values())]
    lines = [SimpleNamespace(speaker_id=n, speaker_type=SimpleNamespace(value='CHARACTER'),
        text=t, source_span_ids=[str(i)]) for i, n in owners.items()
        for t in (['a', 'b'] if i in (87, 96) else ['a'])]
    story = SimpleNamespace(characters=chars, dialogues=lines,
        scenes=[SimpleNamespace(source_span_ids=[s.id for s in spans])])
    if damage == 'owner': lines[0].speaker_id = 'other'
    if damage == 'text': lines[0].text = 'changed'
    if damage == 'extra': lines.append(lines[-1])
    if damage == 'coverage': story.scenes[0].source_span_ids.reverse()
    if damage == 'spoken_form': lines[0].speaker_type.value = 'NARRATOR'
    if damage == 'none': check(story, spans)
    else:
        with pytest.raises(ValueError): check(story, spans)


@pytest.mark.parametrize('limit', [0, 11, True, '8'])
async def test_invalid_attribution_cap_fails_before_loading_or_provider(limit, monkeypatch):
    from scripts import run_holdout_third_attribution as runner

    monkeypatch.setattr(runner, 'prepare', lambda: pytest.fail('must not load evidence'))
    with pytest.raises(ValueError, match='INVALID_ATTRIBUTION_REQUEST_CAP'):
        await runner.execute(live=True, maximum_requests=limit)
