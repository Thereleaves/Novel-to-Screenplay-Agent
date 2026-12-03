from copy import deepcopy

import pytest

from packages.agent.chapter_analysis import ChapterAnalysisSession
from packages.agent.scene_partition_review import parse_partition_decision, replay_scene_partition
from packages.agent.state import AgentState
from packages.agent.structure_normalization import RawCharacter, RawUnresolved
from tests.agent.test_chapter_scene_partition import partition
from tests.agent.test_scene_partition_review import resolve
from tests.agent.test_scene_repartition_review import adjacent, confirmation


def inputs():
    snapshot, spans, decision = adjacent()
    snapshot.raw.characters.append(RawCharacter(mention='未出场的舅舅', confidence=0.9,
                                               evidence_span_ids=[spans[0].id]))
    snapshot.raw.unresolved.append(RawUnresolved(kind='ENTITY_UNSURE', mention='未出场的舅舅',
        candidates=[], span_ids=[spans[0].id], reason='只来自前文'))
    data = decision.model_dump(mode='json')
    data['excluded_characters'] = [{'character_index': 1, 'expected_name': '未出场的舅舅',
        'citations': [{'span_id': s.id, 'quote': s.normalized_text} for s in spans],
        'reason': '逐段复核当前单元，没有该人物或其代指，不把前文名单当成本单元出现。'}]
    data['scene_confirmations'] = [confirmation(spans)]
    return snapshot, spans, data


def test_explicit_exclusion_preserves_original_and_replays():
    snapshot, spans, data = inputs()
    before = deepcopy(snapshot)
    after, receipt = resolve(snapshot, spans, parse_partition_decision(data))
    assert snapshot == before and receipt['version'] == 4
    assert len(after.raw.characters) == 1 and after.raw.unresolved == []
    assert after.source_spans == snapshot.source_spans
    assert after.normalized().pending_review_ids == []
    assert replay_scene_partition(snapshot, source_spans=spans, receipt=receipt) == after
    receipt['decision']['excluded_characters'][0]['reason'] += '改'
    with pytest.raises(ValueError, match='RECEIPT_MISMATCH'):
        replay_scene_partition(snapshot, source_spans=spans, receipt=receipt)


@pytest.mark.parametrize('change', ['name', 'index', 'duplicate', 'quote', 'partial', 'mentioned',
                                   'cast', 'alias_owner', 'issue_candidates', 'new_cast'])
def test_rejects_unsafe_exclusions(change):
    snapshot, spans, data = inputs()
    item = data['excluded_characters'][0]
    if change == 'name':
        item['expected_name'] = '别人'
    elif change == 'index':
        item['character_index'] = 8
    elif change == 'duplicate':
        data['excluded_characters'] *= 2
    elif change == 'quote':
        item['citations'][0]['quote'] = '编造'
    elif change == 'partial':
        item['citations'].pop()
    elif change == 'mentioned':
        spans[0].normalized_text += '未出场的舅舅'
        snapshot.source_spans = deepcopy(spans)
    elif change == 'cast':
        snapshot.raw.scenes[0].cast_mentions.append('未出场的舅舅')
    elif change == 'alias_owner':
        snapshot.raw.characters[0].aliases.append('未出场的舅舅')
    elif change == 'issue_candidates':
        snapshot.raw.unresolved[0].candidates = ['林青']
    else:
        data['parts'][0]['cast'][0]['name'] = '未出场的舅舅'
    before = deepcopy(snapshot)
    with pytest.raises(ValueError):
        resolve(snapshot, spans, parse_partition_decision(data))
    assert snapshot == before


@pytest.mark.asyncio
async def test_session_restore_before_after_attribution_and_acceptance():
    snapshot, spans, data = inputs()
    class Provider:
        async def generate_json(self, **kwargs):
            return kwargs['response_model'].model_validate(
                snapshot.raw.model_dump(mode='json') if kwargs['stage'] == 'EXTRACT_STRUCTURE' else {'lines': []})
    run = ChapterAnalysisSession(spans, state=AgentState(project_id='p', run_id='run:p',
        source_artifact_id='source:p'), require_structure_review=True)
    provider = Provider()
    await run.analyze_next(provider)
    partition(run, data)
    run = ChapterAnalysisSession.from_checkpoint(run.checkpoint())
    await run.continue_current(provider, expected_fingerprint=run.snapshot()['fingerprint'])
    run = ChapterAnalysisSession.from_checkpoint(run.checkpoint())
    run.accept_current({'char:p:0001': None}, expected_fingerprint=run.snapshot()['fingerprint'])
    assert ChapterAnalysisSession.from_checkpoint(run.checkpoint()).snapshot() == run.snapshot()
