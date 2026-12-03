"""Profile removal, v11 replay and real generation wiring with test-only models."""
import json
from copy import deepcopy

import pytest

from packages.agent.chapter_analysis import ChapterAnalysisSession, fingerprint
from packages.agent.chapter_runtime import ChapterRuntime
from packages.agent.character_profile_review import apply_profile_review, profile_context
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from tests.agent.test_chapter_analysis import ChapterProvider, session
from tests.agent.test_multi_scene_execution import Provider


class TaggedProvider(ChapterProvider):
    async def generate_json(self, **kwargs):
        value = await super().generate_json(**kwargs)
        if kwargs['stage'] == 'EXTRACT_STRUCTURE':
            value.characters[0].traits = ['冷漠', '谨慎']
        return value


def review_for(run):
    story = run._candidate.story_structure
    source = run._current_source()[0]
    return {'context_fingerprint': profile_context(story, source), 'decisions': [{
        'character_id': story.characters[0].id, 'expected_trait': '冷漠',
        'action': 'REMOVE_FROM_GLOBAL_PROFILE', 'reviewer': 'AGENT',
        'reason': '合成测试：一处回应不足以判断稳定性格，删除此全局标签，不删除原文。',
        'citations': [{'span_id': source[0].id, 'quote': source[0].normalized_text}]}]}


def change(run, review=None):
    return run.review_character_profiles(expected_fingerprint=run.snapshot()['fingerprint'],
                                         review=review if review is not None else review_for(run))


def reopen(run):
    saved = run.checkpoint()
    restored = ChapterAnalysisSession.from_checkpoint(saved)
    assert restored.checkpoint() == saved
    return restored


def accept(run, reuse=False):
    return run.accept_current({'char:book:0001': 'char:book:0001' if reuse else None},
                              expected_fingerprint=run.snapshot()['fingerprint'])


@pytest.fixture(autouse=True)
def no_paid_provider(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError('NO_PAID_MODEL_IN_TEST')
    monkeypatch.setattr('packages.infra.llm.DeepSeekProvider.__init__', forbidden)


@pytest.mark.asyncio
async def test_selected_removal_keeps_source_core_names_lines_and_legacy_encoding():
    run = session()
    provider = TaggedProvider()
    before = await run.analyze_next(provider)
    old = run.checkpoint()
    assert old['payload']['version'] == 2
    assert reopen(run).checkpoint() == old
    changed = change(run)
    assert len(provider.calls) == 2
    candidate = changed['candidate']
    assert candidate['story_structure']['characters'][0]['traits'] == ['谨慎']
    for key in ('structure_core', 'dialogue_results', 'state', 'call_traces'):
        assert candidate[key] == before['candidate'][key]
    original = deepcopy(before['candidate']['story_structure'])
    original['characters'][0]['traits'] = ['谨慎']
    assert candidate['story_structure'] == original
    saved = run.checkpoint()
    assert saved['payload']['version'] == 11
    assert saved['payload']['candidate_base'] == old['payload']['candidate_base']
    assert saved['payload']['spans'] == old['payload']['spans']
    assert saved['payload']['require_structure_review'] is False
    run = reopen(run)
    accept(run)
    run = reopen(run)
    assert run.snapshot()['accepted_structure']['characters'][0]['traits'] == ['谨慎']


@pytest.mark.asyncio
@pytest.mark.parametrize('damage', ['stale', 'missing', 'duplicate', 'unknown', 'old', 'quote',
    'short_quote', 'future', 'duplicate_citation', 'empty_reason', 'action', 'extra', 'bool', 'reviewer'])
async def test_invalid_decisions_leave_candidate_and_history_unchanged(damage):
    run = session()
    await run.analyze_next(TaggedProvider())
    review = review_for(run)
    item = review['decisions'][0]
    if damage == 'stale':
        review['context_fingerprint'] = '0' * 64
    elif damage == 'missing':
        review['decisions'] = []
    elif damage == 'duplicate':
        review['decisions'].append(deepcopy(item))
    elif damage == 'unknown':
        item['character_id'] = 'char:foreign:0001'
    elif damage == 'old':
        item['expected_trait'] = '热情'
    elif damage == 'quote':
        item['citations'][0]['quote'] = '并不存在'
    elif damage == 'short_quote':
        item['citations'][0]['quote'] = '苏晚'
    elif damage == 'future':
        item['citations'][0]['span_id'] = run._spans[1].id
    elif damage == 'duplicate_citation':
        item['citations'] *= 2
    elif damage == 'empty_reason':
        item['reason'] = '  '
    elif damage == 'action':
        item['action'] = 'REWRITE_PERSONALITY'
    elif damage == 'extra':
        item['new_trait'] = '热情'
    elif damage == 'bool':
        item['expected_trait'] = True
    else:
        item['reviewer'] = 'AUTOMATIC_CERTIFICATION'
    before = run.checkpoint()
    with pytest.raises(ValueError):
        change(run, review)
    assert run.checkpoint() == before


@pytest.mark.asyncio
@pytest.mark.parametrize('blocked', ['structure', 'dialogue', 'failed', 'busy', 'accepted', 'repeated'])
async def test_profile_edit_does_not_skip_pending_failure_or_acceptance(blocked):
    run = session()
    await run.analyze_next(TaggedProvider(low=blocked == 'structure', low_dialogue=blocked == 'dialogue'))
    review = {'context_fingerprint': '0' * 64, 'decisions': []} if blocked == 'structure' else review_for(run)
    if blocked == 'failed':
        run._error = 'CHAPTER_ATTRIBUTION_FAILED'
    elif blocked == 'busy':
        run._busy = True
    elif blocked == 'accepted':
        accept(run)
    elif blocked == 'repeated':
        change(run)
    before = run.snapshot()
    with pytest.raises(ValueError):
        change(run, review)
    assert run.snapshot() == before


@pytest.mark.asyncio
@pytest.mark.parametrize('accepted', [False, True])
@pytest.mark.parametrize('damage', ['quote', 'old', 'before', 'after', 'missing', 'duplicate',
                                   'index', 'traits', 'name', 'version', 'downgrade'])
async def test_recomputed_checksum_cannot_bypass_review_replay(accepted, damage):
    run = session()
    await run.analyze_next(TaggedProvider())
    change(run)
    if accepted:
        accept(run)
    saved = run.checkpoint()
    payload = saved['payload']
    snapshot = payload['snapshot']
    records = snapshot['character_profile_reviews']
    receipt = records[0]['receipt']
    if damage == 'quote':
        receipt['review']['decisions'][0]['citations'][0]['quote'] = '假证据'
    elif damage == 'old':
        receipt['review']['decisions'][0]['expected_trait'] = '热情'
    elif damage in {'before', 'after'}:
        receipt[f'{damage}_structure_sha256'] = '0' * 64
    elif damage == 'missing':
        records.clear()
    elif damage == 'duplicate':
        records.append(deepcopy(records[0]))
    elif damage == 'index':
        records[0]['unit_index'] = 1
    elif damage in {'traits', 'name'}:
        raw = payload['accepted_candidates'][0] if accepted else snapshot['candidate']
        raw['story_structure']['characters'][0]['traits' if damage == 'traits' else 'canonical_name'] = (
            [] if damage == 'traits' else '陌生人')
    else:
        payload['version'] = 2
        del payload['segmentation'], payload['generation'], payload['require_structure_review']
        if damage == 'downgrade':
            del snapshot['character_profile_reviews']
    snapshot['fingerprint'] = fingerprint({k: v for k, v in snapshot.items() if k != 'fingerprint'})
    saved['sha256'] = fingerprint(payload)
    with pytest.raises(ValueError):
        ChapterAnalysisSession.from_checkpoint(saved)


@pytest.mark.asyncio
async def test_metadata_then_profiles_restores_and_blocks_reordering():
    run = session()
    await run.analyze_next(TaggedProvider())
    decision = {'scene_id': 'scene:book:0001', 'field': 'location', 'value': None,
                'reason': '合成复核：地点暂不确认', 'citations': []}
    run.review_scene_metadata(expected_fingerprint=run.snapshot()['fingerprint'], decision=decision)
    change(run)
    run = reopen(run)
    before = run.checkpoint()
    with pytest.raises(ValueError, match='MUST_BE_LAST'):
        run.review_scene_metadata(expected_fingerprint=run.snapshot()['fingerprint'], decision=decision)
    assert run.checkpoint() == before
    accept(run)
    run = reopen(run)
    assert run.snapshot()['accepted_structure']['scenes'][0]['location'] is None


@pytest.mark.asyncio
async def test_structure_review_policy_preserved_in_v11():
    run = session(require_structure_review=True)
    provider = TaggedProvider()
    view = await run.analyze_next(provider)
    assert run.checkpoint()['payload']['version'] == 10
    for review_id in view['candidate']['pending_review_ids']:
        run.review_structure(expected_fingerprint=run.snapshot()['fingerprint'], review_id=review_id)
    await run.continue_current(provider, expected_fingerprint=run.snapshot()['fingerprint'])
    change(run)
    run = reopen(run)
    assert run.snapshot()['require_structure_review'] is True
    accept(run)
    run = reopen(run)
    assert run.checkpoint()['payload']['require_structure_review'] is True


@pytest.mark.asyncio
async def test_two_units_runtime_idempotency_reuse_and_generation_consume_revised_traits(tmp_path):
    run = session()
    await run.analyze_next(TaggedProvider())
    untouched = ChapterAnalysisSession.from_checkpoint(run.checkpoint())
    store = ChapterCheckpointStore(tmp_path / 'profiles.sqlite')
    store.save(run, expected_revision=0, request_id='initial')
    common = {k: run.snapshot()[k] for k in ('project_id', 'run_id', 'source_sha256')}
    args = dict(**common, action='review_character_profiles', arguments={'review': review_for(run)},
                expected_revision=1, request_id='profile')
    result = await ChapterRuntime(store).execute(**args)
    assert result['status'] == 'SUCCEEDED' and result['revision'] == 2
    assert await ChapterRuntime(ChapterCheckpointStore(store.path)).execute(**args) == result
    with pytest.raises(ValueError, match='REVISION_CONFLICT'):
        await ChapterRuntime(store).execute(**{**args, 'request_id': 'stale'})
    run, revision = ChapterCheckpointStore(store.path, read_only=True).load(
        project_id=common['project_id'], run_id=common['run_id'], expected_source_sha256=common['source_sha256'])
    assert revision == 2
    for branch in (run, untouched):
        accept(branch)
        await branch.analyze_next(TaggedProvider())
        if branch is run:
            change(branch)
        accept(branch, reuse=True)
    run = reopen(run)
    assert len(run.snapshot()['character_profile_reviews']) == 2
    assert run.generation_key('screenplay', {'model': 'same'}) != untouched.generation_key('screenplay', {'model': 'same'})

    class Inspect(Provider):
        async def generate_json(self, **kwargs):
            payload = json.loads(kwargs['messages'][1]['content'])
            assert all(c['traits'] == ['谨慎'] for c in payload['cast'])
            return await super().generate_json(**kwargs)
    provider = Inspect()
    result = await run.generate_candidate(provider, expected_fingerprint=run.snapshot()['fingerprint'], target_format='screenplay')
    assert result.outcome == 'READY_CANDIDATE' and len(provider.calls) == 2
    assert reopen(run).generation_result() == run.generation_result()
    assert not run.snapshot()['publication_allowed']


@pytest.mark.asyncio
async def test_unrecorded_character_mutation_cannot_be_accepted():
    run = session()
    await run.analyze_next(TaggedProvider())
    run._candidate.story_structure.characters[0].traits.clear()
    with pytest.raises(ValueError, match='UNRECORDED_CHARACTER'):
        accept(run)


@pytest.mark.asyncio
async def test_pure_application_is_detached_and_atomic_for_multiple_decisions():
    run = session()
    await run.analyze_next(TaggedProvider())
    story = run._candidate.story_structure
    review = review_for(run)
    review['decisions'].append({**deepcopy(review['decisions'][0]), 'expected_trait': '不存在'})
    before = story.model_dump(mode='json')
    with pytest.raises(ValueError):
        apply_profile_review(story, run._current_source()[0], review)
    assert story.model_dump(mode='json') == before
