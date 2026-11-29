"""Source/prompt preparation checks, NOT generated-text semantic acceptance."""
import json
import os
from copy import deepcopy
from types import SimpleNamespace

import pytest

from packages.agent.narrative_layer_review import validate_narrative_review
from packages.infra.llm import DeepSeekProvider
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts import prepare_kong_yiji_generation as preparation
from tests.agent.test_vs1a import RecordingFakeProvider

private_evidence = pytest.mark.skipif(os.environ.get('KONG_ASSEMBLY_EVIDENCE') != '1',
                                      reason='private captured seven-scene analysis opt-in')


def test_split_offsets_are_unicode_codepoints_and_preserve_source():
    span = SimpleNamespace(id='src:example:0:0', normalized_text='我😀想起以前。随后走开。')
    result = preparation.split_paragraph(span, [('BACKGROUND', ''), ('CURRENT_EVENT', '随后')])
    assert result['fragments'][1]['start'] == 7  # Not 8 UTF-16 units or UTF-8 byte offset.
    assert ''.join(f['quote'] for f in result['fragments']) == span.normalized_text
    assert result['fragments'][0]['end'] == result['fragments'][1]['start']


@pytest.mark.parametrize('parts', [[], [('BACKGROUND', '甲')],
    [('BACKGROUND', ''), ('CURRENT_EVENT', '不在原文')],
    [('BACKGROUND', ''), ('CURRENT_EVENT', '')],
    [('BACKGROUND', ''), ('CURRENT_EVENT', '乙'), ('MEMORY', '甲')],
    [('BACKGROUND', ''), ('CURRENT_EVENT', '甲'), ('MEMORY', '甲')]])
def test_invalid_editorial_marker_does_not_silently_choose_an_offset(parts):
    span = SimpleNamespace(id='s', normalized_text='前文甲文乙文')
    with pytest.raises(ValueError):
        preparation.split_paragraph(span, parts)


def test_repeated_marker_is_not_resolved_by_first_match():
    span = SimpleNamespace(id='s', normalized_text='前文我说。我说。')
    with pytest.raises(ValueError, match='NARRATIVE_MARKER_NOT_UNIQUE'):
        preparation.split_paragraph(span, [('BACKGROUND', ''), ('CURRENT_EVENT', '我说')])


@pytest.fixture
def offline(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError('PREPARATION_CANNOT_CONSTRUCT_A_REAL_PROVIDER')
    monkeypatch.setattr(DeepSeekProvider, '__init__', forbidden)
    return preparation.prepare()


@private_evidence
def test_full_source_reviews_are_passed_to_actual_prompts_without_deleting_lines(offline):
    run, packet = offline
    story = run._accepted
    assert run.snapshot()['status'] == 'COMPLETE_ANALYSIS'
    assert run.snapshot()['accepted_chapters'] == 1
    assert not run._generation_attempted and run.generation_result() is None
    assert packet['model_calls'] == packet['new_accounted_cny'] == 0
    assert not packet['generation_authorized'] and not packet['publication_allowed']
    assert [len(r['line_ids']) for r in packet['requests']] == [0, 8, 7, 2, 10, 8, 2]
    observed = []
    all_lines = []
    fragments = []
    for scene, request in zip(story.scenes, packet['requests'], strict=True):
        payload = json.loads(request['messages'][1]['content'])
        lines = [d for d in story.dialogues if d.scene_id == scene.id]
        assert [(d['line_id'], d['speaker_id'], d['text']) for d in payload['dialogues']] == [
            (d.id, d.speaker_id, d.text) for d in lines]
        all_lines.extend(d['line_id'] for d in payload['dialogues'])
        assert payload['scene']['time_of_day'] == 'UNKNOWN'
        for span in payload['source_spans']:
            source = next(s for s in run._spans if s.id == span['id'])
            assert span['normalized_text'] == source.normalized_text
            observed.append(span['id'])
        annotation = payload['narrative_layer_review']
        assert annotation['coverage'] == 'FULL_SCENE' and annotation['unreviewed_span_ids'] == []
        assert annotation['review'] == packet['narrative_reviews'][scene.id]
        fragments.extend(f for p in annotation['review']['paragraphs'] for f in p['fragments'])
        assert ('narrative_presentation' in payload) == (scene == story.scenes[0])
        if 'narrative_presentation' in payload:
            assert len(payload['narrative_presentation']) == 3
            assert all(p['prefix'].startswith('【背景说明·非口播') for p in payload['narrative_presentation'])
        assert preparation.request_fingerprint(request['messages']) == packet['request_bindings'][scene.id]
    assert observed == [s.id for s in run._spans]
    assert all_lines == [d.id for d in story.dialogues] and len(set(all_lines)) == 37
    assert len(fragments) == 30
    assert all(f['layer'] != 'UNRESOLVED' for f in fragments)
    assert next(f for f in fragments if f['layer'] == 'INTENTION')['quote'] == '想在柜上写字'


@private_evidence
def test_performance_plan_retains_thought_sources_and_uncertain_coda_without_fake_output_binding(offline):
    run, packet = offline
    plan = packet['performance_plan']
    assert plan['status'] == 'SOURCE_BOUND_PLAN_NOT_OUTPUT_REVIEW'
    assert plan['roles'][0]['source_name'] == '我' and plan['roles'][0]['performance_name'] == '小伙计'
    assert not plan['performance_export_allowed'] and not plan['voiceover_selected']
    assert 'actions' not in plan and '"block_id":' not in json.dumps(plan)
    lines = {d.id: d for d in run._accepted.dialogues}
    for item in plan['inner_thoughts']:
        assert item['canonical_line_retained'] and item['meaning_not_fully_visualized']
        assert item['source_text'] == lines[item['line_id']].text
        assert lines[item['line_id']].speaker_type.value == 'INNER_VOICE'
        for key in ('source_citation', 'action_citation'):
            cite = item[key]
            span = next(s for s in run._spans if s.id == cite['span_id'])
            assert span.normalized_text.count(cite['quote']) == 1
    assert [t['label'] for t in plan['time_montage']] == ['年关', '第二年端午', '此后未再见']
    first, second = plan['time_montage'][:2]
    assert first['line_id'] != second['line_id']
    assert lines[first['line_id']].text == lines[second['line_id']].text
    assert '大约' in plan['uncertain_coda']['citation']['quote']
    assert not plan['uncertain_coda']['death_confirmed'] and not plan['uncertain_coda']['spoken']
    assert plan['scenes'][3]['mode'] == 'REPEATED_EVENT_REPRESENTATION'
    assert len([d for d in lines.values() if d.text == '温一碗酒。']) == 2


@private_evidence
@pytest.mark.parametrize('damage', ['quote', 'stale', 'unresolved'])
@pytest.mark.asyncio
async def test_last_scene_annotation_damage_stops_before_first_model_call(offline, damage):
    run, packet = offline
    reviews = deepcopy(packet['narrative_reviews'])
    last = reviews[run._accepted.scenes[-1].id]
    if damage == 'quote':
        last['paragraphs'][-1]['fragments'][0]['quote'] = '孔乙己确实死了。'
    elif damage == 'stale':
        last['context_fingerprint'] = '0' * 64
    else:
        last['paragraphs'][-1]['fragments'][0]['layer'] = 'UNRESOLVED'
    before = run.snapshot()
    unused = RecordingFakeProvider([])
    with pytest.raises(ValueError):
        await run.generate_candidate(unused, expected_fingerprint=before['fingerprint'],
            target_format=preparation.TARGET_FORMAT, narrative_reviews=reviews)
    assert unused.calls == [] and run.snapshot() == before
    assert not run._generation_attempted


@private_evidence
@pytest.mark.parametrize('damage', ['missing_scene', 'missing_paragraph', 'new_scene_metadata'])
def test_preparation_rejects_partial_scope_or_changed_scene(offline, damage):
    run, packet = offline
    reviews = deepcopy(packet['narrative_reviews'])
    scene = run._accepted.scenes[-1]
    if damage == 'missing_scene':
        del reviews[scene.id]
    elif damage == 'missing_paragraph':
        reviews[scene.id]['paragraphs'].pop()
    else:
        scene.summary = '确认死亡'
    with pytest.raises(ValueError):
        preparation.request_inventory(run._accepted, run._spans, reviews)


@private_evidence
def test_acceptance_saved_to_new_store_reopens_and_never_overwrites_old_evidence(offline, tmp_path, monkeypatch):
    _, packet = offline
    originals = [preparation.SOURCE, *(preparation.PARENT / name for name in preparation.PARENT_HASHES)]
    before = {p: preparation.sha(p) for p in originals}
    monkeypatch.setattr(preparation, 'OUTPUT', tmp_path / 'prepared')
    report = preparation.execute()
    assert report['saved'] is False and not preparation.OUTPUT.exists()
    saved = preparation.execute(save=True)
    assert saved['accepted_chapters'] == 1 and saved['fragments'] == 30
    assert saved['request_bindings'] == packet['request_bindings']
    restored, revision = ChapterCheckpointStore(preparation.OUTPUT / 'chapters.sqlite', read_only=True).load(
        project_id=preparation.PROJECT, run_id=preparation.RUN,
        expected_source_sha256=preparation.RUNTIME_SOURCE_HASH)
    assert revision == 1 and restored.snapshot()['accepted_chapters'] == 1
    persisted = json.loads((preparation.OUTPUT / 'preparation.json').read_text())
    assert persisted == packet
    assert preparation.request_inventory(restored._accepted, restored._spans, persisted['narrative_reviews']) == packet['requests']
    with pytest.raises(FileExistsError):
        preparation.execute(save=True)
    assert saved['files_sha256'] == {name: preparation.sha(preparation.OUTPUT / name) for name in saved['files_sha256']}
    assert {p: preparation.sha(p) for p in originals} == before
    assert sorted(p.name for p in preparation.OUTPUT.iterdir()) == ['chapters.sqlite', 'preparation.json']
    original = preparation.load_parent()
    assert original.snapshot()['accepted_chapters'] == 0  # Old boundary remains frozen.
    for scene in restored._accepted.scenes:
        assert validate_narrative_review(scene, [s for s in restored._spans if s.id in scene.source_span_ids],
            persisted['narrative_reviews'][scene.id])['coverage'] == 'FULL_SCENE'


@private_evidence
@pytest.mark.parametrize('damage', ['source', 'checkpoint'])
def test_changed_frozen_parent_prevents_acceptance_and_output_creation(tmp_path, monkeypatch, damage):
    monkeypatch.setattr(preparation, 'OUTPUT', tmp_path / 'not-created')
    if damage == 'source':
        monkeypatch.setattr(preparation, 'SOURCE_HASH', '0' * 64)
    else:
        monkeypatch.setattr(preparation, 'PARENT_HASHES', {'chapters.sqlite': '0' * 64})
    with pytest.raises(ValueError, match='PREPARATION_(SOURCE|PARENT)_CHANGED'):
        preparation.execute(save=True)
    assert not preparation.OUTPUT.exists()
