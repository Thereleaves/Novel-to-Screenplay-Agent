import pytest

from packages.agent.scene_metadata_review import apply_metadata_decision, parse_metadata_decision
from packages.domain import Scene, SourceSpan, StoryStructure


def inputs():
    text = '我到现在终于没有见——大约孔乙己的确死了。'
    span = SourceSpan(id='src:d:0:0', document_id='d', chapter_index=0, paragraph_index=0,
                      original_text=text, normalized_text=text)
    story = StoryStructure(characters=[], dialogues=[], scenes=[Scene(id='scene:p:0001',
        chapter_id='chapter:p:0001', source_span_ids=[span.id], summary='断定死亡', confidence=0.8)])
    decision = {'scene_id': story.scenes[0].id, 'field': 'summary', 'value': text,
                'citations': [{'span_id': span.id, 'quote': text}], 'reason': '恢复原文的不确定结尾'}
    return story, span, decision


def test_exact_summary_source_preserves_uncertainty_and_original():
    story, span, raw = inputs()
    revised, before = apply_metadata_decision(story, parse_metadata_decision(raw),
        current_spans=[span], all_spans=[span], previous=None)
    assert before == story.scenes[0].summary == '断定死亡'
    assert revised.scenes[0].summary == span.normalized_text


@pytest.mark.parametrize('change', ['paraphrase', 'excerpt', 'foreign', 'continuation'])
def test_reject_unbound_summary(change):
    story, span, raw = inputs()
    if change == 'paraphrase':
        raw['value'] = '孔乙己死了。'
    elif change == 'excerpt':
        raw['value'] = raw['citations'][0]['quote'] = '孔乙己的确死了。'
    elif change == 'foreign':
        raw['citations'][0]['span_id'] = 'src:other:0:0'
    else:
        raw['continuation_scene_id'] = 'scene:p:0000'
    with pytest.raises(ValueError):
        apply_metadata_decision(story, parse_metadata_decision(raw),
            current_spans=[span], all_spans=[span], previous=None)


@pytest.mark.asyncio
async def test_summary_runtime_persistence_and_tamper_rejection(tmp_path):
    from copy import deepcopy

    from packages.agent.chapter_analysis import ChapterAnalysisSession, fingerprint
    from packages.agent.chapter_runtime import ChapterRuntime
    from packages.storage.chapter_checkpoints import ChapterCheckpointStore
    from tests.agent.test_scene_metadata_review import ChapterProvider, session

    run = session()
    await run.analyze_next(ChapterProvider())
    snapshot = run.snapshot()
    span = run.checkpoint()['payload']['spans'][0]
    decision = {'scene_id': snapshot['candidate']['story_structure']['scenes'][0]['id'],
        'field': 'summary', 'value': span['normalized_text'],
        'citations': [{'span_id': span['id'], 'quote': span['normalized_text']}],
        'reason': '合成接口测试：恢复完整来源段落，不代表文学签收'}
    store = ChapterCheckpointStore(tmp_path / 'summary.sqlite')
    store.save(run, expected_revision=0, request_id='import')
    result = await ChapterRuntime(store).execute(project_id='book', run_id='run:book',
        source_sha256=snapshot['source_sha256'], expected_revision=1, request_id='summary',
        action='review_scene_metadata', arguments={'decision': decision})
    assert result['status'] == 'SUCCEEDED'
    loaded, revision = store.load(project_id='book', run_id='run:book',
        expected_source_sha256=snapshot['source_sha256'])
    assert revision == 2 and loaded.snapshot() == result['snapshot']
    assert loaded.snapshot()['candidate']['story_structure']['dialogues'] == snapshot['candidate']['story_structure']['dialogues']
    saved = loaded.checkpoint()
    tampered = deepcopy(saved)
    tampered['payload']['snapshot']['scene_metadata_reviews'][0]['before_value'] = '伪造旧值'
    tampered['sha256'] = fingerprint(tampered['payload'])
    with pytest.raises(ValueError):
        ChapterAnalysisSession.from_checkpoint(tampered)
    loaded.accept_current({'char:book:0001': None}, expected_fingerprint=loaded.snapshot()['fingerprint'])
    reopened = ChapterAnalysisSession.from_checkpoint(loaded.checkpoint())
    assert reopened.snapshot()['accepted_structure']['scenes'][0]['summary'] == span['normalized_text']
