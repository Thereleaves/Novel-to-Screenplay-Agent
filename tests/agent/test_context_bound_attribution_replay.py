"""Synthetic later-unit replay provenance, no model calls or sample-specific rules."""
import hashlib
import json
from copy import deepcopy

import pytest

from packages.agent.chapter_analysis import ChapterAnalysisSession, fingerprint
from packages.agent.chapter_runtime import ChapterRuntime
from packages.agent.dialogue_normalization import RawDialogueSet
from packages.agent.dialogue_replay import scene_context_sha256
from packages.agent.state import AgentState
from packages.agent.structure_normalization import RawStoryStructure
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from tests.agent.test_chapter_units import session, spans


@pytest.fixture(autouse=True)
def no_live(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError('NO_LIVE_MODELS_FOR_OFFLINE_CONTEXT_REPLAY')
    monkeypatch.setattr('packages.infra.llm.DeepSeekProvider.__init__', forbidden)


class Structure:
    async def generate_json(self, **kwargs):
        assert kwargs['stage'] == 'EXTRACT_STRUCTURE'
        source = json.loads(kwargs['messages'][1]['content'])['source_spans']
        return RawStoryStructure.model_validate({'characters': [{'mention': '苏晚', 'confidence': 0.95,
            'evidence_span_ids': [source[0]['id']]}], 'scenes': [{
            'start_span_id': source[0]['id'], 'end_span_id': source[-1]['id'],
            'location': None, 'time_of_day': 'UNKNOWN', 'summary': '苏晚说话。',
            'cast_mentions': ['苏晚'], 'confidence': 0.95, 'evidence_span_ids': [source[0]['id']]}],
            'unresolved': []})


async def captured(run, *, pending=False):
    original = run.checkpoint()
    records = []

    class Capture:
        async def generate_json(self, **kwargs):
            payload = json.loads(kwargs['messages'][1]['content'])
            scene_id = payload['scene']['scene_id']
            raw = RawDialogueSet.model_validate({'lines': [{'text': '我记住了。',
                'span_ids': [payload['source_spans'][0]['id']], 'speaker_id': payload['cast'][0]['character_id'],
                'speaker_type': 'CHARACTER', 'evidence_level': 'E1', 'confidence': 0.5 if pending else 0.95,
                'reasoning': 'SYNTHETIC source contains an explicit named speaker.'}]})
            request = {'scene_id': scene_id, 'prompt_version': kwargs['prompt_version'], 'messages': kwargs['messages']}
            capture = json.dumps({'status': 'UNNORMALIZED_MODEL_OUTPUT', 'stage': 'ATTRIBUTE_DIALOGUE',
                'prompt_version': kwargs['prompt_version'], 'response': raw.model_dump(mode='json'), 'published': False},
                ensure_ascii=False)
            records.append({'scene_id': scene_id, 'capture_name': 'opaque-synthetic-capture',
                'capture_json': capture, 'capture_sha256': hashlib.sha256(capture.encode()).hexdigest(),
                'context_sha256': scene_context_sha256(run._candidate.structure_core, run._current_source()[0], scene_id),
                'request': request, 'request_sha256': fingerprint(request)})
            return raw

    clone = ChapterAnalysisSession.from_checkpoint(original)
    await clone.continue_current(Capture(), expected_fingerprint=clone.snapshot()['fingerprint'])
    assert run.checkpoint() == original
    return {'records': records, 'unit_context': run.saved_attribution_unit_context()}


async def prepared(*, split=True):
    source = spans()
    if not split:
        source = [s.model_copy(update={'id': f'src:book:{i}:0', 'chapter_index': i, 'paragraph_index': 0})
                  for i, s in enumerate(source)]
    run = (session(source, require_structure_review=True, require_source_checks=True) if split else
           ChapterAnalysisSession(source, state=AgentState(project_id='book', run_id='run:book',
               source_artifact_id='source:book'), max_chapter_chars=20,
               require_structure_review=True, require_source_checks=True))
    await run.analyze_next(Structure())
    first = await captured(run)
    # First-unit mode deliberately has no request/context fields, for legacy compatibility.
    for record in first['records']:
        record.pop('request')
        record.pop('request_sha256')
    run.replay_saved_attribution(expected_fingerprint=run.snapshot()['fingerprint'], replay=first)
    run.accept_current({'char:book:0001': None}, expected_fingerprint=run.snapshot()['fingerprint'])
    await run.analyze_next(Structure())
    return run, await captured(run)


def replay(run, value):
    return run.replay_saved_attribution(expected_fingerprint=run.snapshot()['fingerprint'], replay=value)


def reopen(run):
    restored = ChapterAnalysisSession.from_checkpoint(run.checkpoint())
    assert restored.checkpoint() == run.checkpoint()
    return restored


@pytest.mark.parametrize('split', [False, True])
async def test_later_capacity_unit_and_chapter_replay_preserve_prefix_and_capture_versions(split):
    run, value = await prepared(split=split)
    prefix = deepcopy(run.snapshot()['accepted_structure'])
    traces = deepcopy(run.snapshot()['candidate']['call_traces'])
    result = replay(run, value)
    assert len(result['receipts']) == 1 and result['accepted_structure'] == prefix
    assert result['candidate']['call_traces'] == traces
    assert 'dialogue_attribute' not in result['candidate']['state']['prompt_versions']
    assert result['candidate']['attribution_replay']['unit_context'] == value['unit_context']
    assert len(result['candidate']['dialogue_results']) == 1
    run = reopen(run)
    # Acceptance only in synthetic tests verifies historical per-prefix recovery.
    run.accept_current({'char:book:0001': 'char:book:0001'}, expected_fingerprint=run.snapshot()['fingerprint'])
    run = reopen(run)
    assert len(run.snapshot()['receipts']) == 2
    assert not run.snapshot()['publication_allowed'] and run.generation_result() is None


@pytest.mark.parametrize('damage', ['missing_context', 'missing_request', 'missing_request_hash', 'request_hash',
    'unit', 'bool_unit', 'bool_version', 'run', 'project', 'source', 'artifact', 'prefix', 'prior_context',
    'scene', 'cast', 'spans', 'prior_payload', 'message_order', 'extra_message_key', 'request_version',
    'capture_version', 'capture_hash', 'scene_order'])
async def test_bad_bindings_rejected_atomically_even_if_request_hash_recomputed(damage):
    run, value = await prepared()
    record = value['records'][0]
    if damage == 'missing_context':
        value.pop('unit_context')
    elif damage == 'missing_request':
        record.pop('request')
    elif damage == 'missing_request_hash':
        record.pop('request_sha256')
    elif damage == 'request_hash':
        record['request_sha256'] = '0' * 64
    elif damage in {'unit', 'bool_unit', 'bool_version', 'run', 'project', 'source', 'artifact', 'prefix', 'prior_context'}:
        fields = {'unit': ('unit_index', 2), 'bool_unit': ('unit_index', True), 'bool_version': ('version', True),
            'run': ('run_id', 'foreign'), 'project': ('project_id', 'foreign'), 'source': ('source_sha256', '0' * 64),
            'artifact': ('source_artifact_id', 'foreign'), 'prefix': ('accepted_structure_sha256', '0' * 64),
            'prior_context': ('prior_chapter_context', {})}
        key, new = fields[damage]
        value['unit_context'][key] = new
    elif damage in {'scene', 'cast', 'spans', 'prior_payload'}:
        payload = json.loads(record['request']['messages'][1]['content'])
        key = {'scene': 'scene', 'cast': 'cast', 'spans': 'source_spans', 'prior_payload': 'prior_chapter_context'}[damage]
        payload[key] = {} if isinstance(payload[key], dict) else []
        record['request']['messages'][1]['content'] = json.dumps(payload)
        record['request_sha256'] = fingerprint(record['request'])
    elif damage == 'message_order':
        record['request']['messages'].reverse()
        record['request_sha256'] = fingerprint(record['request'])
    elif damage == 'extra_message_key':
        record['request']['messages'][0]['extra'] = 'oracle'
        record['request_sha256'] = fingerprint(record['request'])
    elif damage == 'request_version':
        record['request']['prompt_version'] = 'dialogue_attribute@v0.1.3+chapter-context@v0.3-units'
        record['request_sha256'] = fingerprint(record['request'])
    elif damage == 'capture_version':
        raw = json.loads(record['capture_json'])
        raw['prompt_version'] = 'dialogue_attribute@v0.1.4'
        record['capture_json'] = json.dumps(raw)
        record['capture_sha256'] = hashlib.sha256(record['capture_json'].encode()).hexdigest()
    elif damage == 'capture_hash':
        record['capture_json'] += ' '
    else:
        record['scene_id'] = 'scene:book:9999'
    before = run.checkpoint()
    with pytest.raises(ValueError):
        replay(run, value)
    assert run.checkpoint() == before


async def test_full_prefix_changes_rejected_even_if_bounded_prompt_context_stays_identical():
    run, value = await prepared()
    old_context = deepcopy(value['unit_context']['prior_chapter_context'])
    run._accepted.characters[0].traits.append('changed off-prompt trait')
    assert run.saved_attribution_unit_context()['prior_chapter_context'] == old_context
    with pytest.raises(ValueError, match='ACCEPTED_PREFIX'):
        replay(run, value)


@pytest.mark.parametrize('accepted', [False, True])
@pytest.mark.parametrize('damage', ['prefix', 'context', 'capture', 'request', 'normalization', 'drop_context'])
async def test_restore_rechecks_context_and_requests_with_new_outer_checksum(accepted, damage):
    run, value = await prepared()
    replay(run, value)
    if accepted:
        run.accept_current({'char:book:0001': 'char:book:0001'}, expected_fingerprint=run.snapshot()['fingerprint'])
    saved = run.checkpoint()
    target = saved['payload']['accepted_candidates'][1] if accepted else saved['payload']['candidate_base']
    receipt = target['attribution_replay']
    if damage == 'prefix':
        receipt['unit_context']['accepted_structure_sha256'] = '0' * 64
    elif damage == 'context':
        receipt['unit_context']['prior_chapter_context'] = {}
    elif damage == 'capture':
        receipt['records'][0]['capture_json'] += ' '
    elif damage == 'request':
        entry = receipt['records'][0]
        entry['request']['messages'][1]['content'] = '{}'
        entry['request_sha256'] = fingerprint(entry['request'])
    elif damage == 'drop_context':
        receipt.pop('unit_context')
    else:
        target['dialogue_results'][0]['dialogue_lines'][0]['text'] = 'forged'
    saved['sha256'] = fingerprint(saved['payload'])
    with pytest.raises(ValueError):
        ChapterAnalysisSession.from_checkpoint(saved)


async def test_pending_failure_stale_repeated_and_source_gate_cannot_be_bypassed():
    run, _ = await prepared()
    value = await captured(run, pending=True)
    with pytest.raises(ValueError, match='STALE'):
        run.replay_saved_attribution(expected_fingerprint='stale', replay=value)
    run._error = 'CHAPTER_ATTRIBUTION_FAILED'
    before = run.checkpoint()
    with pytest.raises(ValueError, match='FRESH_FIRST_UNIT_BOUNDARY'):
        replay(run, value)
    assert run.checkpoint() == before
    run._error = None
    replay(run, value)
    run = reopen(run)
    assert run.snapshot()['candidate']['pending_review_ids']
    with pytest.raises(ValueError, match='LOCAL_REVIEW_REQUIRED'):
        run.accept_current({'char:book:0001': 'char:book:0001'}, expected_fingerprint=run.snapshot()['fingerprint'])
    with pytest.raises(ValueError, match='PRE_ATTRIBUTION'):
        replay(run, value)
    # An unresolved source gate cannot be bypassed with a correctly bound capture.
    run, value = await prepared()
    run._candidate.structure_review_snapshot.raw.scenes[0].location = 'unsupported location'
    before = run.checkpoint()
    with pytest.raises(ValueError):
        replay(run, value)
    assert run.checkpoint() == before


async def test_runtime_command_is_offline_saved_and_idempotent(tmp_path):
    run, value = await prepared()
    store = ChapterCheckpointStore(tmp_path / 'trial.sqlite')
    store.save(run, expected_revision=0, request_id='synthetic-parent-import')
    snapshot = run.snapshot()
    args = {k: snapshot[k] for k in ('project_id', 'run_id', 'source_sha256')}
    args.update(expected_revision=1, request_id='offline-replay', action='replay_saved_attribution', arguments={'replay': value})
    runtime = ChapterRuntime(store)
    result = await runtime.execute(**args)
    assert result['status'] == 'SUCCEEDED' and result['revision'] == 2
    before = store.path.read_bytes()
    assert await runtime.execute(**args) == result and store.path.read_bytes() == before
    loaded, revision = ChapterCheckpointStore(store.path, read_only=True).load(
        project_id=snapshot['project_id'], run_id=snapshot['run_id'], expected_source_sha256=snapshot['source_sha256'])
    assert revision == 2 and loaded.snapshot() == result['snapshot']
    assert len(loaded.snapshot()['receipts']) == 1
