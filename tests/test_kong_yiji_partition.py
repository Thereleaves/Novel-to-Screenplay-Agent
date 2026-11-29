import os
from copy import deepcopy

import pytest

from packages.agent.scene_partition_review import replay_scene_partition
from scripts.check_kong_yiji_partition import verify


@pytest.mark.skipif(os.environ.get('KONG_FULL_EVIDENCE') != '1', reason='private saved candidate')
def test_full_saved_partition_is_not_acceptance():
    result = verify()
    assert result['proposed_scenes'] == 7
    assert result['exact_ordered_coverage'] and result['receipt_json_replay']
    assert not result['accepted'] and result['model_calls'] == 0
    assert result['pending_review_ids'] == ['char:full-kong-yiji:0007']


@pytest.mark.asyncio
async def test_partition_receipt_cannot_hide_changed_summary():
    from packages.agent.scene_partition_review import ScenePartitionDecision, partition_scene
    from tests.agent.test_chapter_scene_partition import pending

    run, _, first, _ = await pending()
    before = run._candidate.structure_review_snapshot
    _, receipt = partition_scene(before, source_spans=before.source_spans,
        decision=ScenePartitionDecision.model_validate(first), expected_fingerprint=before.fingerprint())
    changed = deepcopy(receipt)
    changed['decision']['parts'][0]['summary'] = '未经确认的新摘要'
    with pytest.raises(ValueError, match='MISMATCH'):
        replay_scene_partition(before, source_spans=before.source_spans, receipt=changed)


@pytest.mark.skipif(os.environ.get('KONG_FULL_EVIDENCE') != '1', reason='private saved candidate')
@pytest.mark.asyncio
async def test_real_partition_confirmation_runtime_and_sqlite_reopen(tmp_path):
    import hashlib
    import json

    from packages.agent.chapter_analysis import ChapterAnalysisSession, fingerprint
    from packages.agent.chapter_runtime import ChapterRuntime
    from packages.storage.chapter_checkpoints import ChapterCheckpointStore
    from scripts.check_kong_yiji_partition import EVIDENCE, proposal
    from scripts.run_kong_yiji_full import PROJECT, RUN, fresh

    path = EVIDENCE / 'chapters.sqlite'
    before_hash = hashlib.sha256(path.read_bytes()).hexdigest()
    source_sha = fresh().snapshot()['source_sha256']
    session, _ = ChapterCheckpointStore(path, read_only=True).load(
        project_id=PROJECT, run_id=RUN, expected_source_sha256=source_sha)
    review = session._candidate.structure_review_snapshot
    decision = proposal(review).model_dump(mode='json')
    span = review.source_spans[9]
    decision['character_confirmations'] = [{'character_id': 'char:full-kong-yiji:0007',
        'citations': [{'span_id': span.id, 'quote': span.normalized_text}],
        'reason': '原文明确命名丁举人，确认是被提及人物；不确认其在酒店现场'}]
    store = ChapterCheckpointStore(tmp_path / 'isolated.sqlite')
    store.save(session, expected_revision=0, request_id='import')
    result = await ChapterRuntime(store).execute(project_id=PROJECT, run_id=RUN,
        source_sha256=source_sha, expected_revision=1, request_id='partition',
        action='review_scene_partition', arguments={'decision': decision})
    assert result['status'] == 'SUCCEEDED'
    loaded, revision = store.load(project_id=PROJECT, run_id=RUN, expected_source_sha256=source_sha)
    assert revision == 2 and loaded.snapshot() == result['snapshot']
    assert len(loaded.snapshot()['candidate']['story_structure']['scenes']) == 7
    assert not loaded.snapshot()['publication_allowed']
    assert loaded.snapshot()['accepted_chapters'] == 0
    checkpoint = json.loads(json.dumps(loaded.checkpoint()))
    checkpoint['payload']['snapshot']['scene_partition_reviews'][0]['receipt']['decision']['character_confirmations'][0]['citations'][0]['quote'] = '编造'
    checkpoint['sha256'] = fingerprint(checkpoint['payload'])
    with pytest.raises(ValueError):
        ChapterAnalysisSession.from_checkpoint(checkpoint)
    assert hashlib.sha256(path.read_bytes()).hexdigest() == before_hash
