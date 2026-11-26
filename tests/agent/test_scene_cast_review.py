"""Source-bound cast interpretation; never mutate entities, dialogue or raw core."""
from copy import deepcopy

import pytest
from fastapi.testclient import TestClient

from apps.api.chapter_experiment import create_chapter_experiment_app
from packages.agent.chapter_analysis import ChapterAnalysisSession, fingerprint
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from tests.agent.test_chapter_analysis import ChapterProvider
from tests.agent.test_scene_metadata_review import restore, session
from tests.test_chapter_experiment_api import TOKEN, command


class BackgroundProvider(ChapterProvider):
    async def generate_json(self, **kwargs):
        value = await super().generate_json(**kwargs)
        if kwargs['stage'] == 'EXTRACT_STRUCTURE':
            value.characters.append(value.characters[0].model_copy(update={'mention': '背景人物'}))
            value.scenes[0].cast_mentions.append('背景人物')
        return value


def decision():
    return {'scene_id': 'scene:book:0001', 'field': 'cast_ids',
        'expected_cast_ids': ['char:book:0001', 'char:book:0002'],
        'value': ['char:book:0001'], 'reviewer': 'AGENT',
        'citations': [{'span_id': 'src:book:0:0', 'quote': '苏晚说：“我记住了。”'}],
        'reason': '本段只给出苏晚的现场动作，背景人物无当次参与依据；不是认定其绝对不在场。'}


@pytest.mark.asyncio
async def test_cast_review_restore_accept_and_raw_evidence_preserved():
    run = session()
    provider = BackgroundProvider()
    before = await run.analyze_next(provider)
    changed = run.review_scene_metadata(expected_fingerprint=before['fingerprint'], decision=decision())
    assert changed['candidate']['structure_core'] == before['candidate']['structure_core']
    assert changed['candidate']['story_structure']['characters'] == before['candidate']['story_structure']['characters']
    assert changed['candidate']['story_structure']['dialogues'] == before['candidate']['story_structure']['dialogues']
    assert changed['scene_metadata_reviews'][0]['before_value'] == decision()['expected_cast_ids']
    assert len(provider.calls) == 2
    run = restore(run)
    run.accept_current({'char:book:0001': None, 'char:book:0002': None},
                       expected_fingerprint=run.snapshot()['fingerprint'])
    run = restore(run)
    assert run.snapshot()['accepted_structure']['scenes'][0]['cast_ids'] == ['char:book:0001']


@pytest.mark.asyncio
@pytest.mark.parametrize('changes', [
    {'expected_cast_ids': ['char:book:0001']}, {'value': ['char:book:9999']},
    {'value': []}, {'value': ['char:book:0002']}, {'value': ['char:book:0001'] * 2},
    {'value': ['char:book:0001', 'char:book:0002']}, {'value': 'char:book:0001'},
    {'citations': []}, {'reason': ' '}, {'reviewer': 'AUTOMATIC'},
    {'citations': [{'span_id': 'src:book:0:1', 'quote': '苏晚'}]},
    {'citations': [{'span_id': 'src:book:0:0', 'quote': '不存在的原文'}]},
    {'continuation_scene_id': 'scene:book:0001'}, {'scene_id': 'scene:foreign:0001'},
])
async def test_invalid_cast_decision_is_atomic(changes):
    run = session()
    await run.analyze_next(BackgroundProvider())
    before = run.checkpoint()
    with pytest.raises(ValueError):
        run.review_scene_metadata(expected_fingerprint=run.snapshot()['fingerprint'],
                                  decision={**decision(), **changes})
    assert run.checkpoint() == before


@pytest.mark.asyncio
async def test_cast_stale_fingerprint_and_tampered_history_rejected():
    run = session()
    await run.analyze_next(BackgroundProvider())
    with pytest.raises(ValueError, match='STALE'):
        run.review_scene_metadata(expected_fingerprint='stale', decision=decision())
    run.review_scene_metadata(expected_fingerprint=run.snapshot()['fingerprint'], decision=decision())
    saved = deepcopy(run.checkpoint())
    saved['payload']['snapshot']['scene_metadata_reviews'][0]['before_value'] = []
    saved['sha256'] = fingerprint(saved['payload'])
    with pytest.raises(ValueError):
        ChapterAnalysisSession.from_checkpoint(saved)


@pytest.mark.asyncio
async def test_http_cast_review_idempotency_restart_no_provider(tmp_path):
    run = session()
    await run.analyze_next(BackgroundProvider())
    store = ChapterCheckpointStore(tmp_path / 'cast.sqlite')
    store.save(run, expected_revision=0, request_id='seed')
    app = create_chapter_experiment_app(enabled=True, store=store, access_token=TOKEN)
    source = run.snapshot()['source_sha256']
    with TestClient(app, headers={'x-chapter-token': TOKEN}) as http:
        args = {'decision': decision()}
        response = command(http, source, 1, 'cast-review', 'review_scene_metadata', args)
        assert response.status_code == 200 and response.json()['status'] == 'SUCCEEDED'
        assert command(http, source, 1, 'cast-review', 'review_scene_metadata', args).json() == response.json()
        assert command(http, source, 1, 'stale-review', 'review_scene_metadata', args).status_code == 409
    restored, revision = ChapterCheckpointStore(store.path, read_only=True).load(
        project_id='book', run_id='run:book', expected_source_sha256=source)
    assert revision == 2
    assert restored.snapshot() == response.json()['snapshot']
