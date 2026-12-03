"""Offline replay and detached profile decisions: no paid calls or acceptance."""
import json
import os
from copy import deepcopy

import pytest

from packages.agent.chapter_analysis import ChapterAnalysisSession, fingerprint
from packages.agent.dialogue_replay import AttributionReplay, normalize_saved_attribution
from packages.agent.narrative_layer_review import (
    narrative_context_fingerprint,
    validate_narrative_review,
)
from packages.domain import DialogueLine, StoryStructure
from packages.infra.llm import DeepSeekProvider
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts import prepare_natural_10k_unit_review as review
from tests.agent.test_dialogue_replay import prepared
from tests.agent.test_scene_partition_review import inputs


@pytest.fixture(autouse=True)
def no_real_provider(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError('OFFLINE_UNIT_REVIEW_MUST_NOT_CONSTRUCT_PROVIDER')
    monkeypatch.setattr(DeepSeekProvider, '__init__', forbidden)


def profiles():
    snapshot, spans, _ = inputs()
    story = snapshot.normalized().structure
    for i, character in enumerate(story.characters):
        character.traits = [f'未经复核的标签{i}']
    value = {'context_fingerprint': review.profile_context(story, spans), 'decisions': [
        {'character_id': c.id, 'expected_trait': c.traits[0], 'action': 'REMOVE_FROM_GLOBAL_PROFILE',
         'reviewer': 'AGENT', 'reason': '合成测试，不认可为全局人格；仍保留原文行动。',
         'citations': [{'span_id': spans[0].id, 'quote': spans[0].normalized_text}]} for c in story.characters]}
    return story, spans, value


def annotations(story, spans):
    result = {}
    for scene in story.scenes:
        source = [s for s in spans if s.id in scene.source_span_ids]
        value = {'context_fingerprint': narrative_context_fingerprint(scene, source), 'reviewer': 'AGENT',
            'reason': '合成来源分层，不是模型效果证明。', 'paragraphs': [
                {'span_id': s.id, 'fragments': [{'start': 0, 'end': len(s.normalized_text),
                    'quote': s.normalized_text, 'layer': 'CURRENT_EVENT'}]} for s in source]}
        result[scene.id] = validate_narrative_review(scene, source, value)
    return result


def test_profile_projection_is_explicit_replayable_and_does_not_change_source_or_story():
    story, spans, value = profiles()
    before = deepcopy((story, spans, value))
    projected, receipt = review.project_profiles(story, spans, value)
    assert (story, spans, value) == before
    assert all(not c.traits for c in projected.characters)
    expected = story.model_dump(mode='json')
    for c in expected['characters']:
        c['traits'] = []
    assert projected.model_dump(mode='json') == expected
    assert review.replay_profile_proposal(story, spans, receipt) == projected
    assert receipt['applied_to_session'] is False and receipt['source_events_removed'] is False
    assert receipt['semantic_verification'] == 'EXPLICIT_REVIEWER_JUDGMENT'


@pytest.mark.parametrize('damage', ['stale', 'missing', 'duplicate', 'reordered', 'trait', 'character',
    'foreign', 'short_quote', 'duplicate_citation', 'empty_reason', 'action', 'extra'])
def test_profile_proposal_rejects_invalid_old_values_scope_and_citations(damage):
    story, spans, value = profiles()
    item = value['decisions'][0]
    if damage == 'stale':
        story.characters[0].aliases.append('新别名')
    elif damage == 'missing':
        value['decisions'].pop()
    elif damage == 'duplicate':
        value['decisions'].append(deepcopy(item))
    elif damage == 'reordered':
        value['decisions'].reverse()
    elif damage == 'trait':
        item['expected_trait'] = '其他标签'
    elif damage == 'character':
        item['character_id'] = 'char:foreign:0001'
    elif damage == 'foreign':
        item['citations'][0]['span_id'] = 'src:foreign:0:0'
    elif damage == 'short_quote':
        item['citations'][0]['quote'] = item['citations'][0]['quote'][:-1]
    elif damage == 'duplicate_citation':
        item['citations'] *= 2
    elif damage == 'empty_reason':
        item['reason'] = ' '
    elif damage == 'action':
        item['action'] = 'ADD_TRAIT'
    else:
        item['new_trait'] = '添加新人格'
    before = deepcopy((story, spans))
    with pytest.raises(ValueError):
        review.project_profiles(story, spans, value)
    assert (story, spans) == before


@pytest.mark.parametrize('field', ['before_structure_sha256', 'after_structure_sha256', 'applied_to_session'])
def test_profile_receipt_cannot_relabel_projection_as_applied(field):
    story, spans, value = profiles()
    _, receipt = review.project_profiles(story, spans, value)
    receipt[field] = True if field == 'applied_to_session' else '0' * 64
    with pytest.raises(ValueError, match='RECEIPT_CHANGED'):
        review.replay_profile_proposal(story, spans, receipt)


def test_actual_builder_previews_remove_tags_only_from_projection_and_keep_full_source():
    story, spans, value = profiles()
    projected, _ = review.project_profiles(story, spans, value)
    packet = review.previews(projected, spans, annotations(projected, spans))
    payload = json.loads(packet['requests'][0]['messages'][1]['content'])
    assert all(not c['traits'] for c in payload['cast'])
    assert payload['narrative_layer_review']['coverage'] == 'FULL_SCENE'
    assert payload['narrative_layer_review']['review']['presentation'] == 'LABELED_PROSE_V1'
    assert [s['id'] for s in payload['source_spans']] == [s.id for s in spans]
    assert all(c.traits for c in story.characters)
    assert packet['applied_to_session'] is False and packet['paid_execution_authorized'] is False


def test_narrator_source_is_split_by_existing_layers_without_new_actions_or_output_ids():
    story, spans, _ = profiles()
    span, scene = spans[0], story.scenes[0]
    line = DialogueLine(id=f'line:{scene.id}:0001', scene_id=scene.id, speaker_type='NARRATOR',
        text=span.normalized_text, source_span_ids=[span.id], evidence_level='E4',
        confidence=0.8, review_status='NOT_REQUIRED')
    story.dialogues = [line]
    review_map = annotations(story, spans)
    paragraph = review_map[scene.id]['review']['paragraphs'][0]
    paragraph['fragments'] = [
        {'start': 0, 'end': 2, 'quote': span.normalized_text[:2], 'layer': 'BACKGROUND'},
        {'start': 2, 'end': len(span.normalized_text), 'quote': span.normalized_text[2:], 'layer': 'CURRENT_EVENT'}]
    before = story.model_copy(deep=True)
    result = review.previews(story, spans, review_map)
    item, = result['narrator_plan']['items']
    assert ''.join(p['quote'] for p in item['parts']) == line.text
    assert [p['presentation'] for p in item['parts']] == [
        'NON_SPOKEN_SOURCE_NOTE', 'KEEP_EXISTING_EVENT_AT_ORIGINAL_POSITION']
    assert item['voiceover_selected'] is item['performance_export_allowed'] is False
    assert not item['output_block_ids_available'] and item['canonical_line_retained']
    assert 'presentation' not in result['reviews'][scene.id]
    assert story == before
    paragraph['fragments'][0]['layer'] = 'UNRESOLVED'
    with pytest.raises(ValueError, match='UNRESOLVED_NARRATIVE_LAYER'):
        review.previews(story, spans, review_map)


@pytest.mark.asyncio
async def test_import_uses_saved_responses_without_mutating_boundary_or_adding_live_traces():
    run, packet, provider = await prepared()
    before = run.checkpoint()
    expected = normalize_saved_attribution(run._candidate.structure_core, run._spans,
        AttributionReplay.model_validate(packet))
    imported = review.import_captures(run, packet['records'], [v.model_dump(mode='json') for v in expected])
    assert run.checkpoint() == before and len(provider.calls) == 1
    assert imported.snapshot()['receipts'] == [] and imported.generation_result() is None
    assert imported.snapshot()['candidate']['call_traces'] == before['payload']['snapshot']['candidate']['call_traces']
    assert 'dialogue_attribute' not in imported._candidate.state.prompt_versions
    assert ChapterAnalysisSession.from_checkpoint(imported.checkpoint()).snapshot() == imported.snapshot()


@pytest.mark.parametrize('damage', ['order', 'hash', 'context', 'expected', 'pending'])
@pytest.mark.asyncio
async def test_failed_import_is_atomic_and_not_accepted(damage):
    run, packet, _ = await prepared(uncertain=damage == 'pending')
    before = run.checkpoint()
    expected = [v.model_dump(mode='json') for v in normalize_saved_attribution(
        run._candidate.structure_core, run._spans, AttributionReplay.model_validate(packet))]
    if damage == 'order':
        packet['records'].reverse()
    elif damage == 'hash':
        packet['records'][0]['capture_sha256'] = '0' * 64
    elif damage == 'context':
        packet['records'][0]['context_sha256'] = '0' * 64
    elif damage == 'expected':
        expected[0]['dialogue_lines'][0]['text'] = '篡改'
    with pytest.raises(ValueError):
        review.import_captures(run, packet['records'], expected)
    assert run.checkpoint() == before


@pytest.mark.parametrize('argument', ['--accept', '--generate', '--allow-real', '--budget'])
def test_cli_cannot_turn_readback_into_execution(monkeypatch, argument):
    def forbidden():
        raise AssertionError('INVALID_ARGUMENT_MUST_NOT_PREPARE')
    monkeypatch.setattr(review, 'prepare', forbidden)
    with pytest.raises(SystemExit) as exc:
        review.main([argument])
    assert exc.value.code == 2


@pytest.fixture
def real_saved():
    if os.environ.get('NATURAL_10K_UNIT_REVIEW_EVIDENCE') != '1':
        pytest.skip('private saved first-unit attribution evidence opt-in')
    run, packet = review.prepare()
    guards = packet['manifest']['guarded_sha256']
    yield run, packet
    review.trial.check_guards(guards)


def test_real_profile_and_narrator_proposals_are_bound_but_not_applied(real_saved):
    run, packet = real_saved
    m = packet['manifest']
    assert m['source_paragraphs'] == 19 and m['source_ranges'] == m['total_capacity_units'] == 7
    assert m['accepted_units'] == 0 and len(m['guarded_sha256']) == 88
    assert m['character_lines'] == 4 and m['narrator_lines'] == 1
    assert m['original_trait_count'] == m['profile_decisions'] == 9 and m['projected_trait_count'] == 0
    assert m['profiles_applied_to_session'] is False and m['accounted_micro_cny'] == 5829156
    before = run._candidate.story_structure
    projected = StoryStructure.model_validate(packet['projected_structure'])
    assert review.replay_profile_proposal(before, run._current_source()[0], packet['profile_proposal']) == projected
    assert projected.dialogues == before.dialogues and projected.scenes == before.scenes
    assert len(before.characters[1].traits) == 6
    preview = packet['generation_previews']
    assert [i + 1 for i, request in enumerate(preview['requests'])
        if 'presentation' in preview['reviews'][request['scene_id']]] == [1, 3, 5, 6]
    item, = preview['narrator_plan']['items']
    assert item['parts'][0]['quote'] == '都可以就是照旧，本来是无足观了，但他们也还要看，'
    assert item['parts'][1]['quote'] == '黄昏之后，便欣欣然聚满了一堂前。'
    assert sum(len(p['fragments']) for r in preview['reviews'].values() for p in r['paragraphs']) == 45
    for req in preview['requests']:
        payload = json.loads(req['messages'][1]['content'])
        assert all(not c['traits'] for c in payload['cast'])
        assert [line['line_id'] for line in payload['dialogues']] == req['line_ids']


@pytest.mark.asyncio
async def test_real_checkpoint_save_reopen_and_no_overwrite(tmp_path, real_saved):
    _, packet = real_saved
    directory = tmp_path / 'reviewed-unit'
    result = review.save(directory)
    assert result['readback'] == 'PASS_NO_CALLS_NO_DATABASE_MUTATION' and result['revision'] == 1
    before = {p: review.trial.sha(p) for p in directory.iterdir()}
    assert review.verify_saved(directory) == result
    m = packet['manifest']
    loaded, revision = ChapterCheckpointStore(directory / 'chapters.sqlite', read_only=True).load(
        project_id=m['project_id'], run_id=m['run_id'], expected_source_sha256=m['source_sha256'])
    assert revision == 1 and fingerprint(loaded.checkpoint()) == m['checkpoint_fingerprint']
    assert loaded.snapshot()['analysis_units']['accepted_units'] == 0
    with pytest.raises(ValueError, match='ALL_CHAPTERS_MUST_BE_ACCEPTED'):
        await loaded.generate_candidate(None, expected_fingerprint=loaded.snapshot()['fingerprint'], target_format='screenplay')
    with pytest.raises(FileExistsError):
        review.save(directory)
    assert {p: review.trial.sha(p) for p in directory.iterdir()} == before


@pytest.mark.parametrize('damage', ['profile', 'preview', 'receipt'])
def test_real_saved_sidecars_cannot_self_approve_or_change_requests(tmp_path, real_saved, damage):
    directory = tmp_path / damage
    review.save(directory)
    path = directory / ('receipt.json' if damage == 'receipt' else 'preparation.json')
    value = review.trial.read(path)
    if damage == 'receipt':
        value['profiles_applied_to_session'] = True
    elif damage == 'profile':
        value['profile_proposal']['review']['decisions'][0]['expected_trait'] = '捏造'
    else:
        value['generation_previews']['requests'][0]['messages'][1]['content'] += '改变'
    path.write_text(json.dumps(value, ensure_ascii=False), encoding='utf-8')
    with pytest.raises(ValueError, match='OFFLINE_PREPARATION_CHANGED|OFFLINE_SAVED_BOUNDARY_CHANGED'):
        review.verify_saved(directory)
