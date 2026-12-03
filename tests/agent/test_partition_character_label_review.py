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
    snap, spans, decision = adjacent()
    snap.raw.characters.extend([
        RawCharacter(mention='祖母甲', aliases=['她'], confidence=0.6, evidence_span_ids=[spans[0].id]),
        RawCharacter(mention='祖母乙', aliases=['她'], confidence=0.6, evidence_span_ids=[spans[0].id])])
    snap.raw.unresolved = [RawUnresolved(kind='ENTITY_UNSURE', mention='祖母甲',
        span_ids=[spans[0].id], reason='需要明确两位祖母')]
    data = decision.model_dump(mode='json')
    data['scene_confirmations'] = [confirmation(spans)]
    data['character_reviews'] = [{'character_index': i, 'expected_name': name, 'remove_aliases': ['她'],
        'resolve_entity_issue': i == 1, 'confirm_low_confidence': True,
        'citations': [{'span_id': s.id, 'quote': s.normalized_text} for s in spans],
        'reason': '显式来源语义复核，两个不同实体不共用代词全局别名；不增加人物到当前场景。'}
        for i, name in [(1, '祖母甲'), (2, '祖母乙')]]
    return snap, spans, data


def test_labels_keep_confidence_and_raw_history():
    snap, spans, data = inputs()
    before = deepcopy(snap)
    after, receipt = resolve(snap, spans, parse_partition_decision(data))
    assert snap == before and receipt['before'] == before.model_dump(mode='json')
    assert receipt['version'] == 5
    assert [c.confidence for c in after.raw.characters] == [c.confidence for c in before.raw.characters]
    assert after.normalized().pending_review_ids == []
    assert after.raw.characters[1].aliases == after.raw.characters[2].aliases == []
    assert replay_scene_partition(snap, source_spans=spans, receipt=receipt) == after


@pytest.mark.parametrize('change', ['duplicate', 'name', 'source', 'alias', 'cast', 'issue', 'confidence', 'index'])
def test_invalid_label_reviews_fail_atomically(change):
    snap, spans, data = inputs()
    item = data['character_reviews'][0]
    if change == 'duplicate':
        data['character_reviews'].append(deepcopy(item))
    elif change == 'name':
        item['expected_name'] = '第三人'
    elif change == 'source':
        item['citations'].pop()
    elif change == 'alias':
        item['remove_aliases'] = ['不存在']
    elif change == 'cast':
        snap.raw.scenes[0].cast_mentions.append('她')
    elif change == 'issue':
        snap.raw.unresolved.clear()
    elif change == 'confidence':
        item['confidence'] = 1.0
    else:
        item['character_index'] = 10
    before = deepcopy(snap)
    with pytest.raises(ValueError):
        resolve(snap, spans, parse_partition_decision(data))
    assert snap == before


@pytest.mark.asyncio
async def test_composite_label_review_restore_through_acceptance():
    snap, spans, data = inputs()
    class Provider:
        async def generate_json(self, **kw):
            return kw['response_model'].model_validate(snap.raw.model_dump(mode='json')
                if kw['stage'] == 'EXTRACT_STRUCTURE' else {'lines': []})
    run = ChapterAnalysisSession(spans, state=AgentState(project_id='p', run_id='run:p',
        source_artifact_id='source:p'), require_structure_review=True)
    provider = Provider()
    await run.analyze_next(provider)
    partition(run, data)
    run = ChapterAnalysisSession.from_checkpoint(run.checkpoint())
    await run.continue_current(provider, expected_fingerprint=run.snapshot()['fingerprint'])
    run.accept_current({c.id: None for c in run._candidate.story_structure.characters},
                       expected_fingerprint=run.snapshot()['fingerprint'])
    assert ChapterAnalysisSession.from_checkpoint(run.checkpoint()).snapshot() == run.snapshot()
