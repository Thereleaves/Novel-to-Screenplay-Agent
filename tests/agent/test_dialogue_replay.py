"""Offline mixed-version attribution import, provenance and durable review gates."""
import hashlib
import json
from copy import deepcopy

import pytest

from packages.agent.chapter_analysis import ChapterAnalysisSession, fingerprint
from packages.agent.dialogue_replay import AttributionReplay, scene_context_sha256
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from tests.agent.test_chapter_dialogue_source_form import fixture
from tests.agent.test_vs1a import ALICE_ID, BOB_ID, RecordingFakeProvider, _raw_structure


async def prepared(*, uncertain=False, cut_subject=False):
    run, responses = fixture(cut_subject=cut_subject)
    raw = _raw_structure(low_character_confidence=True)
    provider = RecordingFakeProvider([raw])
    await run.analyze_next(provider)
    run.review_structure(expected_fingerprint=run.snapshot()['fingerprint'], review_id=ALICE_ID)
    core = run._candidate.structure_core
    records = []
    for i, (scene, dialogue) in enumerate(zip(core.structure.scenes, responses._outcomes[1:], strict=True)):
        if not uncertain and i == 1:
            dialogue.lines[0].evidence_level = 'E1'
        capture = json.dumps({'status': 'UNNORMALIZED_MODEL_OUTPUT', 'stage': 'ATTRIBUTE_DIALOGUE',
            'prompt_version': 'dialogue_attribute@v0.1.4' if i < 2 else 'dialogue_attribute@v0.1.3',
            'response': dialogue.model_dump(mode='json'), 'published': False}, ensure_ascii=False)
        records.append({'scene_id': scene.id, 'capture_name': f'fixture-{i}.json',
            'capture_sha256': hashlib.sha256(capture.encode()).hexdigest(), 'capture_json': capture,
            'context_sha256': scene_context_sha256(core, run._spans, scene.id)})
    return run, {'records': records}, provider


def replay(run, receipt):
    return run.replay_saved_attribution(expected_fingerprint=run.snapshot()['fingerprint'], replay=receipt)


def reopen(run):
    restored = ChapterAnalysisSession.from_checkpoint(run.checkpoint())
    assert restored.snapshot() == run.snapshot()
    return restored


@pytest.mark.asyncio
async def test_mixed_versions_are_offline_not_live_and_survive_metadata_acceptance(tmp_path):
    run, receipt, provider = await prepared()
    before = run.snapshot()
    result = replay(run, receipt)
    assert len(provider.calls) == 1  # Only the synthetic extraction, no replay Provider.
    candidate = result['candidate']
    versions = [r.captured().prompt_version for r in AttributionReplay.model_validate(
        candidate['attribution_replay']).records]
    assert versions == ['dialogue_attribute@v0.1.4'] * 2 + ['dialogue_attribute@v0.1.3']
    assert 'dialogue_attribute' not in candidate['state']['prompt_versions']
    assert candidate['call_traces'] == before['candidate']['call_traces']
    assert not candidate['pending_review_ids'] and result['accepted_chapters'] == 0
    assert run.generation_result() is None and not result['publication_allowed']
    run = reopen(run)
    span = run._spans[0]
    run.review_scene_metadata(expected_fingerprint=run.snapshot()['fingerprint'], decision={
        'scene_id': candidate['story_structure']['scenes'][0]['id'], 'field': 'summary',
        'value': span.normalized_text, 'reason': '合成测试，保留源段',
        'citations': [{'span_id': span.id, 'quote': span.normalized_text}]})
    run = reopen(run)
    store = ChapterCheckpointStore(tmp_path / 'replay.sqlite')
    assert store.save(run, expected_revision=0, request_id='import') == 1
    view = run.snapshot()
    loaded, revision = ChapterCheckpointStore(store.path, read_only=True).load(
        project_id=view['project_id'], run_id=view['run_id'], expected_source_sha256=view['source_sha256'])
    assert revision == 1 and loaded.snapshot() == view
    # Explicit acceptance only in this synthetic test; the real evidence stays unaccepted.
    loaded.accept_current({ALICE_ID: None, BOB_ID: None}, expected_fingerprint=view['fingerprint'])
    loaded = reopen(loaded)
    assert loaded.snapshot()['accepted_chapters'] == 1 and loaded.generation_result() is None


@pytest.mark.asyncio
async def test_pending_replay_cannot_skip_review_after_restart():
    run, receipt, _ = await prepared(uncertain=True)
    result = replay(run, receipt)
    pending = result['candidate']['pending_review_ids']
    assert pending == ['line:scene:proj_test:0002:0001']
    run = reopen(run)
    with pytest.raises(ValueError, match='LOCAL_REVIEW_REQUIRED'):
        run.accept_current({ALICE_ID: None, BOB_ID: None}, expected_fingerprint=run.snapshot()['fingerprint'])
    unused = RecordingFakeProvider([])
    with pytest.raises(ValueError):
        await run.generate_candidate(unused, expected_fingerprint=run.snapshot()['fingerprint'],
                                      target_format='screenplay')
    assert unused.calls == []
    run.review_dialogue(expected_fingerprint=run.snapshot()['fingerprint'], review_id=pending[0],
        decision_id='decision:offline-thought', expected_speaker_id=None)
    run = reopen(run)
    assert not run.snapshot()['candidate']['pending_review_ids']
    assert run.snapshot()['candidate']['dialogue_results'][1]['pending_review_ids'] == pending


@pytest.mark.asyncio
@pytest.mark.parametrize('damage', ['order', 'missing', 'duplicate', 'hash', 'context', 'version', 'stage', 'source'])
async def test_bad_capture_rejected_atomically(damage):
    run, receipt, provider = await prepared()
    if damage == 'order':
        receipt['records'].reverse()
    elif damage == 'missing':
        receipt['records'].pop()
    elif damage == 'duplicate':
        receipt['records'][1] = deepcopy(receipt['records'][0])
    elif damage in {'hash', 'context'}:
        receipt['records'][0]['capture_sha256' if damage == 'hash' else 'context_sha256'] = '0' * 64
    else:
        entry = receipt['records'][0]
        captured = json.loads(entry['capture_json'])
        if damage == 'version':
            captured['prompt_version'] = 'scene_adapt@v0.1.4'
        elif damage == 'stage':
            captured['stage'] = 'ADAPT_SCENE'
        else:
            captured['response']['lines'][0]['span_ids'] = ['src:other:0:0']
        entry['capture_json'] = json.dumps(captured, ensure_ascii=False)
        entry['capture_sha256'] = hashlib.sha256(entry['capture_json'].encode()).hexdigest()
    before = run.snapshot()
    with pytest.raises(ValueError):
        replay(run, receipt)
    assert run.snapshot() == before and len(provider.calls) == 1


@pytest.mark.asyncio
async def test_stale_repeated_failed_and_invalid_source_form_imports_do_not_reset_state():
    run, receipt, _ = await prepared(cut_subject=True)
    before = run.snapshot()
    with pytest.raises(ValueError, match='REPORTED_SPEECH_SUBJECT_TRUNCATED'):
        replay(run, receipt)
    assert run.snapshot() == before
    run, receipt, _ = await prepared()
    with pytest.raises(ValueError, match='STALE'):
        run.replay_saved_attribution(expected_fingerprint='stale', replay=receipt)
    run._error = 'CHAPTER_ATTRIBUTION_FAILED'
    before = run.snapshot()
    with pytest.raises(ValueError, match='FRESH_FIRST_UNIT'):
        replay(run, receipt)
    assert run.snapshot() == before
    run._error = None
    replay(run, receipt)
    before = run.snapshot()
    with pytest.raises(ValueError, match='PRE_ATTRIBUTION'):
        replay(run, receipt)
    assert run.snapshot() == before


@pytest.mark.asyncio
@pytest.mark.parametrize('accepted', [False, True])
@pytest.mark.parametrize('damage', ['capture', 'context', 'normalized', 'fake_live_version', 'fake_live_trace'])
async def test_checkpoint_rechecks_capture_and_normalization_even_with_new_checksum(accepted, damage):
    run, receipt, _ = await prepared()
    replay(run, receipt)
    if accepted:
        run.accept_current({ALICE_ID: None, BOB_ID: None}, expected_fingerprint=run.snapshot()['fingerprint'])
    saved = run.checkpoint()
    base = saved['payload']['accepted_candidates'][0] if accepted else saved['payload']['candidate_base']
    if damage == 'capture':
        base['attribution_replay']['records'][0]['capture_json'] += ' '
    elif damage == 'context':
        base['attribution_replay']['records'][0]['context_sha256'] = '0' * 64
    elif damage == 'normalized':
        base['dialogue_results'][0]['dialogue_lines'][0]['text'] = '篡改'
    elif damage == 'fake_live_version':
        base['state']['prompt_versions']['dialogue_attribute'] = 'v0.1.4'
    else:
        base['call_traces'][0]['task'] = 'ATTRIBUTE_DIALOGUE'
    saved['sha256'] = fingerprint(saved['payload'])
    with pytest.raises(ValueError):
        ChapterAnalysisSession.from_checkpoint(saved)


@pytest.mark.asyncio
async def test_non_replay_checkpoint_encoding_is_unchanged():
    run, _, _ = await prepared()
    assert 'attribution_replay' not in run.snapshot()['candidate']
    assert 'attribution_replay' not in run.checkpoint()['payload']['candidate_base']
    reopen(run)
