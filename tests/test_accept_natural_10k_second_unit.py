"""Offline narrative scope and one-unit authorization; never a live Provider."""
import asyncio
import json
import os
import sqlite3
from copy import deepcopy

import pytest

from packages.agent.chapter_analysis import ChapterAnalysisSession
from packages.agent.narrative_layer_review import validate_narrative_review
from packages.domain import Character, DialogueLine, Scene, SourceSpan, StoryStructure
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts import accept_natural_10k_second_unit as subject


@pytest.fixture(autouse=True)
def no_live(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError('NO_LIVE_MODEL_IN_OFFLINE_SECOND_UNIT_ACCEPTANCE')
    monkeypatch.setattr('packages.infra.llm.DeepSeekProvider.__init__', forbidden)


def source_fixture():
    # Deliberately synthetic marker-bearing prose tests coordinates, not semantics.
    spans = []
    for i, parts in subject.SEGMENTS.items():
        text = '合成开头😀。' + ''.join(marker + '合成片段。' for _, marker in parts[1:])
        if i == 20:
            text = '苏晚说：“等。”'
        spans.append(SourceSpan(id=f'src:synthetic:0:{i}', document_id='synthetic', chapter_index=0,
            paragraph_index=i, original_text=text, normalized_text=text))
    char = Character(id='char:p:0001', canonical_name='苏晚')
    scenes = [Scene(id=f'scene:p:{i:04d}', chapter_id='chapter:p:0001:part:0002',
        source_span_ids=[s.id for s in spans if low <= s.paragraph_index <= high],
        cast_ids=[char.id] if i == 2 else [], location=None, time_of_day='UNKNOWN',
        summary='合成来源区间', beats=[], boundary_reason='合成边界', confidence=0.9)
        for i, (low, high) in enumerate([(19, 19), (20, 29), (30, 30), (31, 35), (36, 50)], start=1)]
    dialogue = DialogueLine(id='line:scene:p:0002:0001', scene_id=scenes[1].id,
        speaker_id=char.id, speaker_type='CHARACTER', text='等。', source_span_ids=[spans[1].id],
        confidence=0.95, evidence_level='E1', review_status='NOT_REQUIRED')
    return StoryStructure(characters=[char], scenes=scenes, dialogues=[dialogue]), spans


def test_all_offsets_cover_every_source_character_without_rewriting():
    story, spans = source_fixture()
    before = deepcopy((story, spans))
    reviews = subject.build_reviews(story, spans)
    paragraphs = [p for review in reviews.values() for p in review['paragraphs']]
    assert [p['span_id'] for p in paragraphs] == [s.id for s in spans]
    assert sum(len(p['fragments']) for p in paragraphs) == 63
    for span, paragraph in zip(spans, paragraphs, strict=True):
        assert ''.join(f['quote'] for f in paragraph['fragments']) == span.normalized_text
        assert all(f['layer'] != 'UNRESOLVED' for f in paragraph['fragments'])
    for scene in story.scenes:
        assert validate_narrative_review(scene, [s for s in spans if s.id in scene.source_span_ids],
            reviews[scene.id])['coverage'] == 'FULL_SCENE'
    requests = subject.inventory(story, spans, reviews)
    assert [len(r['line_ids']) for r in requests] == [0, 1, 0, 0, 0]
    payload = json.loads(requests[1]['messages'][1]['content'])
    assert payload['dialogues'][0]['text'] == '等。'
    assert 'narrative_presentation' not in payload
    assert (story, spans) == before


@pytest.mark.parametrize('damage', ['missing_span', 'scene_count', 'coverage', 'missing_marker', 'duplicate_marker'])
def test_source_scope_and_nonunique_markers_fail_closed(damage):
    story, spans = source_fixture()
    if damage == 'missing_span':
        spans.pop()
    elif damage == 'scene_count':
        story.scenes.pop()
    elif damage == 'coverage':
        story.scenes[-1].source_span_ids.pop()
    elif damage == 'missing_marker':
        spans[0].normalized_text = '合成原文缺少编辑锚点。'
    else:
        spans[0].normalized_text += subject.SEGMENTS[19][1][1]
    with pytest.raises(ValueError):
        subject.build_reviews(story, spans)


@pytest.mark.parametrize('damage', ['missing_scene', 'missing_paragraph', 'quote', 'stale', 'unresolved'])
def test_partial_or_changed_reviews_cannot_prepare_generation_inputs(damage):
    story, spans = source_fixture()
    reviews = subject.build_reviews(story, spans)
    last = reviews[story.scenes[-1].id]
    if damage == 'missing_scene':
        reviews.pop(story.scenes[-1].id)
    elif damage == 'missing_paragraph':
        last['paragraphs'].pop()
    elif damage == 'quote':
        last['paragraphs'][0]['fragments'][0]['quote'] = 'changed'
    elif damage == 'stale':
        last['context_fingerprint'] = '0' * 64
    else:
        last['paragraphs'][0]['fragments'][0]['layer'] = 'UNRESOLVED'
    with pytest.raises(ValueError):
        subject.inventory(story, spans, reviews)


@pytest.mark.parametrize('damage', [None, 'duplicate_target', 'missing_map', 'changed_source', 'stale_local'])
def test_canonical_rebinding_changes_only_context_fingerprint(damage):
    story, spans = source_fixture()
    reviews = subject.build_reviews(story, spans)
    maps = {s.id: f'scene:p:{i:04d}' for i, s in enumerate(story.scenes, start=8)}
    after = story.model_copy(deep=True)
    for scene in after.scenes:
        scene.id = maps[scene.id]
    if damage == 'duplicate_target':
        maps[story.scenes[-1].id] = maps[story.scenes[0].id]
    elif damage == 'missing_map':
        maps.pop(story.scenes[-1].id)
    elif damage == 'changed_source':
        after.scenes[-1].source_span_ids.reverse()
    elif damage == 'stale_local':
        story.scenes[-1].summary += 'changed'
    if damage:
        with pytest.raises(ValueError):
            subject.rebind_reviews(story, after, spans, reviews, maps)
    else:
        rebased = subject.rebind_reviews(story, after, spans, reviews, maps)
        assert list(rebased) == list(maps.values())
        for before, new in zip(reviews.values(), rebased.values(), strict=True):
            assert before['context_fingerprint'] != new['context_fingerprint']
            assert {k: v for k, v in before.items() if k != 'context_fingerprint'} == {
                k: v for k, v in new.items() if k != 'context_fingerprint'}


def authority(**updates):
    return {'version': 1, 'scope': 'NATURAL_10K_SECOND_UNIT_OFFLINE_ACCEPTANCE_20261130',
        'granted': True, 'parent_checkpoint_sha256': subject.PARENT_CHECKPOINT,
        'unit_index': 1, 'accepted_units_before': 1, 'accepted_units_after': 2,
        'max_new_model_calls': 0, 'max_new_generation_calls': 0, 'publication_allowed': False,
        'approval_text': 'SYNTHETIC TEST ONLY, not human authority', **updates}


@pytest.mark.parametrize('change', [None, {'granted': False}, {'version': True}, {'unit_index': 2},
    {'accepted_units_after': 3}, {'max_new_model_calls': 1}, {'max_new_generation_calls': 1},
    {'publication_allowed': True}, {'parent_checkpoint_sha256': 'wrong'}, {'approval_text': ''}, {'extra': True}])
async def test_invalid_authority_rejected_before_prepare_or_directory(tmp_path, monkeypatch, change):
    def forbidden():
        raise AssertionError('INVALID_AUTHORITY_MUST_NOT_PREPARE')
    monkeypatch.setattr(subject, 'prepare', forbidden)
    with pytest.raises(ValueError, match='AUTHORIZATION_REQUIRED'):
        await subject.save(tmp_path / 'absent', None if change is None else authority(**change))
    assert not (tmp_path / 'absent').exists()


@pytest.mark.parametrize('flag', ['--allow-real', '--budget', '--retry', '--generate'])
def test_cli_has_no_paid_generation_or_retry_options(flag):
    with pytest.raises(SystemExit) as result:
        subject.main([flag])
    assert result.value.code == 2


@pytest.fixture(scope='module')
def real():
    if os.environ.get('SECOND_UNIT_NARRATIVE_EVIDENCE') != '1':
        pytest.skip('private second-unit source and captures opt-in')
    return subject.prepare()


def test_real_source_layers_identity_mapping_and_old_requests_unchanged(real):
    original, accepted, packet = real
    assert len(original.snapshot()['receipts']) == 1 and len(accepted.snapshot()['receipts']) == 2
    assert original._candidate is not None and accepted._candidate is None
    assert len(packet['guarded_sha256']) == 145
    assert packet['summary']['second_unit_narrative_fragments'] == 63
    assert [len(r['line_ids']) for r in packet['local_generation_previews']] == [0, 7, 0, 4, 14]
    assert len(packet['all_accepted_generation_previews']) == 12
    source = original._current_source()[0]
    assert [s.paragraph_index for s in source] == list(range(19, 51))
    annotations = {p['span_id']: p for review in packet['local_narrative_reviews'].values() for p in review['paragraphs']}
    for span in source:
        assert ''.join(f['quote'] for f in annotations[span.id]['fragments']) == span.normalized_text
    for i, expected in [(19, 'MEMORY'), (26, 'REPORTED_EVENT'), (29, 'INTENTION'), (30, 'BACKGROUND'),
                         (37, 'MEMORY'), (43, 'REPORTED_EVENT'), (45, 'REPORTED_EVENT'), (47, 'REPORTED_EVENT'), (50, 'MEMORY')]:
        span = next(s for s in source if s.paragraph_index == i)
        assert annotations[span.id]['fragments'][0]['layer'] == expected
    maps = packet['id_maps']
    project = original.snapshot()['project_id']
    assert maps['characters'][f'char:{project}:0001'] == f'char:{project}:0002'
    assert maps['characters'][f'char:{project}:0002'] == f'char:{project}:0001'
    assert [maps['characters'][f'char:{project}:{i:04d}'] for i in range(3, 8)] == [
        f'char:{project}:{i:04d}' for i in range(6, 11)]
    accepted_lines = {d.id: d for d in accepted._accepted.dialogues}
    for line in original._candidate.story_structure.dialogues:
        new = accepted_lines[maps['dialogues'][line.id]]
        assert new.text == line.text and new.source_span_ids == line.source_span_ids
        assert new.speaker_id == maps['characters'][line.speaker_id]
    assert len(accepted_lines) == 30 and len(accepted._accepted.characters) == 10
    assert all(c.traits == [] for c in accepted._accepted.characters)
    assert ChapterAnalysisSession.from_checkpoint(accepted.checkpoint()).checkpoint() == accepted.checkpoint()
    assert not accepted._generation_attempted and accepted.generation_result() is None
    subject.parent.check_guards(packet['guarded_sha256'])


async def test_real_runtime_save_restore_replay_and_no_overwrite(real, tmp_path):
    directory = tmp_path / 'accepted'
    result = await subject.save(directory, authority())
    assert result['accepted_units'] == 2 and result['saved_revision'] == 2
    assert result['model_calls'] == 0 and not result['generated'] and not result['published']
    before = {p.name: p.read_bytes() for p in directory.iterdir()}
    assert subject.verify_saved(directory) == result
    assert {p.name: p.read_bytes() for p in directory.iterdir()} == before
    original = real[0]
    loaded, revision = ChapterCheckpointStore(directory / 'chapters.sqlite', read_only=True).load(
        project_id=original.snapshot()['project_id'], run_id=original.snapshot()['run_id'],
        expected_source_sha256=original.snapshot()['source_sha256'])
    assert revision == 2 and len(loaded.snapshot()['receipts']) == 2
    with pytest.raises(FileExistsError):
        await subject.save(directory, authority())
    subject.parent.check_guards(real[2]['guarded_sha256'])


@pytest.mark.parametrize('damage', ['annotation', 'mapping', 'authority', 'command', 'database', 'permissions', 'extra'])
async def test_real_saved_tamper_rejected_without_changes(real, tmp_path, damage):
    directory = tmp_path / 'accepted'
    await subject.save(directory, authority())
    if damage in ('annotation', 'mapping', 'authority'):
        path = directory / 'preparation.json'
        value = subject.read(path)
        if damage == 'annotation':
            first = next(iter(value['canonical_second_unit_reviews'].values()))
            first['paragraphs'][0]['fragments'][0]['quote'] += 'changed'
        elif damage == 'mapping':
            key = next(iter(value['identity_decisions']))
            value['identity_decisions'][key] = key
        else:
            value['authority']['accepted_units_after'] = 3
        path.write_text(json.dumps(value))
    elif damage == 'command':
        with sqlite3.connect(directory / 'chapters.sqlite') as db:
            db.execute("UPDATE chapter_commands SET status='FAILED'")
    elif damage == 'database':
        with sqlite3.connect(directory / 'chapters.sqlite') as db:
            db.execute('UPDATE chapter_checkpoints SET revision=99')
    elif damage == 'permissions':
        (directory / 'preparation.json').chmod(0o644)
    else:
        (directory / 'extra').touch()
    if damage in ('annotation', 'mapping', 'command', 'database'):
        receipt = subject.read(directory / 'receipt.json')
        receipt['files_sha256'] = {n: subject.sha(directory / n) for n in ('preparation.json', 'chapters.sqlite')}
        (directory / 'receipt.json').write_text(json.dumps(receipt))
    before = {p.name: p.read_bytes() for p in directory.iterdir()}
    with pytest.raises(ValueError):
        subject.verify_saved(directory)
    assert {p.name: p.read_bytes() for p in directory.iterdir()} == before
    subject.parent.check_guards(real[2]['guarded_sha256'])


def test_full_analysis_gate_still_blocks_generation_after_only_two_units(real):
    class Forbidden:
        async def generate_json(self, **kwargs):
            raise AssertionError('MUST_BLOCK_BEFORE_PROVIDER')
    run = real[1]
    before = run.checkpoint()
    with pytest.raises(ValueError):
        asyncio.run(run.generate_candidate(Forbidden(), expected_fingerprint=run.snapshot()['fingerprint'],
                                          target_format='screenplay'))
    assert run.checkpoint() == before
