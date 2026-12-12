"""Source-bound corrections preserve originals and cannot imply acceptance."""
from copy import deepcopy

import pytest

from packages.agent.chapter_analysis import ChapterAnalysisSession
from packages.agent.scene_partition_review import parse_partition_decision, replay_scene_partition
from packages.agent.state import AgentState
from packages.agent.structure_review import StructureReviewSnapshot
from packages.domain import SourceSpan
from tests.agent.test_scene_partition_review import resolve


def inputs(project='p'):
    texts = ['阿青在书店等候。医生把药方交给阿青。', '店主在书店递来茶杯。',
             '阿青来到院子，医生说：“先休息。”', '店主随后走进院子，关上门。']
    spans = [SourceSpan(id=f'src:d:0:{i}', document_id='d', chapter_index=0, paragraph_index=i,
                       original_text=t, normalized_text=t) for i, t in enumerate(texts)]
    cites = [{'span_id': s.id, 'quote': s.normalized_text} for s in spans]
    raw = {'characters': [
        {'mention': '阿青', 'aliases': ['他'], 'role_type': '医生的助手', 'confidence': 0.9,
         'evidence_span_ids': [spans[0].id]},
        {'mention': '医生', 'aliases': [], 'confidence': 0.9, 'evidence_span_ids': [spans[0].id]}],
        'scenes': [{'start_span_id': spans[a].id, 'end_span_id': spans[b].id,
                    'location': loc, 'summary': '会面', 'time_of_day': 'DAY', 'confidence': 0.9,
                    'evidence_span_ids': [spans[a].id], 'cast_mentions': ['阿青', '医生', '店主']}
                   for a, b, loc in [(0, 1, '书店'), (2, 3, '院子')]],
        'unresolved': [{'kind': 'ENTITY_UNSURE', 'mention': '店主', 'candidates': [],
                        'span_ids': [spans[1].id], 'reason': '未明确身份'}]}
    snapshot = StructureReviewSnapshot(project_id=project, chapter_id=f'chapter:{project}:0001',
                                      source_spans=spans, raw=raw)
    data = {'revision_kind': 'CORRECT_STRUCTURE', 'scene_index': 0, 'end_scene_index': 1,
        'reviewer': 'AGENT', 'reason': '原文明确店主，不推断助手关系；不是用户作品签收。',
        'character_corrections': [{'character_index': 0, 'expected_name': '阿青',
            'remove_aliases': ['他'], 'clear_role_type': True, 'citations': cites,
            'reason': '代词不是唯一身份；递药方不能证明助手关系。'}],
        'missing_cast': [{'name': '店主', 'entity_kind': 'INDIVIDUAL', 'unresolved_index': 0,
                         'citations': [cites[1]], 'reason': '原文明确店主递茶，与医生没有合并依据。'}],
        'character_confirmations': [{'character_id': f'char:{project}:0003', 'citations': [cites[1]],
                                    'reason': '明确确认店主独立身份，不提高模型置信度。'}], 'parts': []}
    for a, b, loc in [(0, 1, '书店'), (2, 3, '院子')]:
        data['parts'].append({'start_span_id': spans[a].id, 'end_span_id': spans[b].id,
            'summary': texts[a], 'location': loc, 'boundary_reason': '按来源地点划分，保留全部段落。',
            'citations': cites[a:b + 1],
            'cast': [{'name': name, 'citations': [cites[a if name != '店主' else b]],
                      'reason': '原文明确人物动作。'} for name in ['阿青', '医生', '店主']]})
    return snapshot, spans, data


def test_correction_chains_original_without_confidence_laundering():
    snapshot, spans, data = inputs()
    original = deepcopy(snapshot)
    after, receipt = resolve(snapshot, spans, parse_partition_decision(data))
    assert snapshot == original and receipt['before'] == original.model_dump(mode='json')
    assert receipt['version'] == 7
    assert after.version == original.version + 1 and after.source_spans == spans
    assert after.raw.characters[0].aliases == [] and after.raw.characters[0].role_type is None
    assert [c.confidence for c in after.raw.characters] == [0.9, 0.9, 0.0]
    assert [c.mention for c in after.raw.characters] == ['阿青', '医生', '店主']
    assert not after.normalized().pending_review_ids
    assert not after.normalized().unresolved
    assert all(s.time_of_day == 'UNKNOWN' for s in after.raw.scenes)
    assert replay_scene_partition(snapshot, source_spans=spans, receipt=receipt) == after


@pytest.mark.parametrize('change', ['duplicate_edit', 'bad_index', 'rename', 'short_source', 'bad_quote',
    'alias_not_owned', 'duplicate_alias', 'cast_alias', 'issue_alias', 'empty_edit', 'empty_role',
    'duplicate_add', 'known_name', 'uncast_name', 'unused_add', 'wrong_issue', 'multiple_issues',
    'ambiguous_issue', 'wrong_kind', 'missing_issue', 'uncited_issue', 'fake_citation', 'unanchored_name',
    'new_role', 'confidence', 'partial_range', 'gap', 'bad_location', 'no_edits', 'extra', 'bool_index'])
def test_bad_corrections_are_atomic(change):
    snapshot, spans, data = inputs()
    edit, addition = data['character_corrections'][0], data['missing_cast'][0]
    if change == 'duplicate_edit': data['character_corrections'] *= 2
    elif change == 'bad_index': edit['character_index'] = 999
    elif change == 'rename': edit['expected_name'] = '小青'
    elif change == 'short_source': edit['citations'] = edit['citations'][:1]
    elif change == 'bad_quote': edit['citations'][0]['quote'] = '伪造'
    elif change == 'alias_not_owned': edit['remove_aliases'] = ['她']
    elif change == 'duplicate_alias': edit['remove_aliases'] *= 2
    elif change == 'cast_alias': snapshot.raw.scenes[0].cast_mentions.append('他')
    elif change == 'issue_alias': snapshot.raw.unresolved[0].candidates = ['他']
    elif change == 'empty_edit': edit.update(remove_aliases=[], clear_role_type=False)
    elif change == 'empty_role': snapshot.raw.characters[0].role_type = None
    elif change == 'duplicate_add': data['missing_cast'] *= 2
    elif change == 'known_name': addition['name'] = '医生'
    elif change == 'uncast_name':
        for s in snapshot.raw.scenes: s.cast_mentions.remove('店主')
    elif change == 'unused_add':
        for p in data['parts']: p['cast'] = p['cast'][:2]
    elif change == 'wrong_issue': addition['unresolved_index'] = 99
    elif change == 'multiple_issues': snapshot.raw.unresolved.append(snapshot.raw.unresolved[0].model_copy(deep=True))
    elif change == 'ambiguous_issue': snapshot.raw.unresolved[0].candidates = ['医生']
    elif change == 'wrong_kind': snapshot.raw.unresolved[0].kind = 'ALIAS_CONFLICT'
    elif change == 'missing_issue': addition['unresolved_index'] = None
    elif change == 'uncited_issue': snapshot.raw.unresolved[0].span_ids.append(spans[3].id)
    elif change == 'fake_citation': addition['citations'] = [{'span_id': 'foreign', 'quote': '店主'}]
    elif change == 'unanchored_name': addition['citations'][0]['quote'] = '书店'
    elif change == 'new_role': edit['role_type'] = '老板'
    elif change == 'confidence': addition['confidence'] = 1.0
    elif change == 'partial_range': data['scene_index'] = 1
    elif change == 'gap': data['parts'][0]['end_span_id'] = spans[0].id
    elif change == 'bad_location': data['parts'][0]['location'] = '机场'
    elif change == 'no_edits': data.update(character_corrections=[], missing_cast=[])
    elif change == 'extra': data['auto_accept'] = True
    else: edit['character_index'] = True
    before = deepcopy(snapshot)
    with pytest.raises(ValueError):
        resolve(snapshot, spans, parse_partition_decision(data))
    assert snapshot == before


@pytest.mark.parametrize('change', ['reason', 'kind', 'digest', 'before', 'version', 'remove', 'after'])
def test_receipt_tampering_rejected(change):
    snapshot, spans, data = inputs()
    _, receipt = resolve(snapshot, spans, parse_partition_decision(data))
    if change == 'reason': receipt['decision']['reason'] = 'changed'
    elif change == 'kind': receipt['decision']['missing_cast'][0]['entity_kind'] = 'GROUP'
    elif change == 'digest': receipt['decision_fingerprint'] = '0' * 64
    elif change == 'before': receipt['before']['version'] = 99
    elif change == 'version': receipt['version'] = 2
    elif change == 'remove': receipt.pop('decision_fingerprint')
    else: receipt['after_fingerprint'] = '0' * 64
    with pytest.raises(ValueError):
        replay_scene_partition(snapshot, source_spans=spans, receipt=receipt)


def test_missing_confirmation_stays_pending_and_generated_issue_is_supported():
    snapshot, spans, data = inputs()
    snapshot.raw.unresolved = []
    data['missing_cast'][0]['unresolved_index'] = None
    data['character_confirmations'] = []
    after, _ = resolve(snapshot, spans, parse_partition_decision(data))
    assert after.normalized().pending_review_ids == ['char:p:0003']


class SavedProvider:
    def __init__(self, raw):
        self.raw, self.calls = raw, 0

    async def generate_json(self, **kwargs):
        self.calls += 1
        assert kwargs['stage'] == 'EXTRACT_STRUCTURE'
        return kwargs['response_model'].model_validate(self.raw.model_dump(mode='json'))


@pytest.mark.asyncio
async def test_runtime_correction_restore_and_source_gate():
    snapshot, spans, data = inputs()
    # A separate unreviewed risk must survive this correction.
    snapshot.raw.characters[1].role_type = '阿青的邻居'
    provider = SavedProvider(snapshot.raw)
    run = ChapterAnalysisSession(spans, state=AgentState(project_id='p', run_id='run:p',
        source_artifact_id='source:p'), require_source_checks=True)
    await run.analyze_next(provider)
    run.review_scene_partition(expected_fingerprint=run.snapshot()['fingerprint'], decision=data)
    assert ChapterAnalysisSession.from_checkpoint(run.checkpoint()).snapshot() == run.snapshot()
    assert run.snapshot()['accepted_chapters'] == 0 and not run.snapshot()['publication_allowed']
    assert run.snapshot()['candidate']['dialogue_results'] == [] and run.generation_result() is None
    with pytest.raises(ValueError, match='SOURCE'):
        await run.continue_current(provider, expected_fingerprint=run.snapshot()['fingerprint'])
    assert provider.calls == 1


def test_http_correction_is_idempotent_and_persistent(tmp_path):
    from tests.test_chapter_experiment_api import URL, client, command
    snapshot, spans, data = inputs('book')
    provider = SavedProvider(snapshot.raw)
    http, store = client(tmp_path, provider)
    initial = http.put(URL, json={'request_id': 'init', 'source_artifact_id': 'source:book',
        'spans': [s.model_dump(mode='json') for s in spans]})
    assert initial.status_code == 200, initial.text
    source = initial.json()['snapshot']['source_sha256']
    assert command(http, source, 1, 'enable', 'enable_source_checks').json()['status'] == 'SUCCEEDED'
    assert command(http, source, 2, 'analyze', 'analyze').json()['status'] == 'SUCCEEDED'
    reply = command(http, source, 3, 'correct', 'review_scene_partition', {'decision': data})
    assert reply.status_code == 200, reply.text
    result = reply.json()
    assert result['status'] == 'SUCCEEDED', result
    assert command(http, source, 3, 'correct', 'review_scene_partition', {'decision': data}).json() == result
    restored, revision = store.load(project_id='book', run_id='run:book', expected_source_sha256=source)
    assert revision == 4 and restored.snapshot() == result['snapshot']
    assert provider.calls == 1 and result['snapshot']['accepted_chapters'] == 0
