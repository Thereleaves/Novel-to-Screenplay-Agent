"""Generic source-risk gates, explicit dispositions and v12 persistence; no LLM."""
import asyncio
import json
import os
from copy import deepcopy
from pathlib import Path

import pytest

from packages.agent.chapter_analysis import ChapterAnalysisSession, fingerprint
from packages.agent.chapter_runtime import ChapterRuntime
from packages.agent.state import AgentState
from packages.agent.structure_source_checks import inspect_structure
from packages.agent.vs1a import VS1AExecutionError
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from tests.test_structure_source_checks import Responses, source

TEXT = '林夏在书房等候。林夏说：“房东，请坐。”'


@pytest.fixture(autouse=True)
def forbid_live(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError('NO_LIVE_MODEL_IN_SOURCE_RUNTIME_TESTS')
    monkeypatch.setattr('packages.infra.llm.DeepSeekProvider.__init__', forbidden)


class Provider(Responses):
    def __init__(self, *, vocative=True):
        super().__init__(['good'] * 10)
        self.vocative = vocative

    async def generate_json(self, **kwargs):
        result = await super().generate_json(**kwargs)
        if kwargs['stage'] == 'EXTRACT_STRUCTURE' and self.vocative:
            result.scenes[0].cast_mentions = ['林夏', '房东']
        return result


def session(*, policy=True, texts=None, split=False):
    return ChapterAnalysisSession(source(texts or [TEXT]), state=AgentState(
        project_id='checks', run_id='run:checks', source_artifact_id='source:checks:1'),
        require_source_checks=policy, require_structure_review=True,
        split_long_chapters=split, max_chapter_chars=len(TEXT) + 1 if split else 6000)


def packet(run):
    context = run.snapshot()['structure_source_checks']['current']
    spans = {s.id: s for s in run._current_source()[0]}
    return {'context_sha256': context['context_sha256'], 'decisions': [{
        'risk_id': risk['id'], 'action': 'KEEP_WITH_SOURCE', 'reviewer': 'AGENT',
        'reason': '开发正例：此处为向房东当面发出的呼语，不是仅谈及人物。',
        'citations': [{'span_id': span.id, 'start': 0, 'end': len(span.normalized_text),
                       'quote': span.normalized_text}]
    } for risk in context['report']['risks']
      for span in [spans[risk['citations'][0]['span_id']]]]}


def review(run, value=None):
    return run.review_source_checks(expected_fingerprint=run.snapshot()['fingerprint'],
                                    review=packet(run) if value is None else value)


def reopen(run):
    saved = run.checkpoint()
    restored = ChapterAnalysisSession.from_checkpoint(saved)
    assert restored.checkpoint() == saved
    return restored


def accept(run):
    names = run.snapshot()['candidate']['story_structure']['characters']
    return run.accept_current({c['id']: None for c in names}, expected_fingerprint=run.snapshot()['fingerprint'])


@pytest.mark.parametrize('bad', [None, 0, 1, 'true', [], {}])
def test_source_policy_requires_literal_bool(bad):
    with pytest.raises(ValueError, match='INVALID_SOURCE_CHECK_POLICY'):
        ChapterAnalysisSession(source([TEXT]), state=AgentState(project_id='checks', run_id='run:checks',
            source_artifact_id='source:checks:1'), require_source_checks=bad)


async def test_original_continue_is_blocked_then_source_bound_vocative_review_survives_acceptance():
    run, provider = session(), Provider()
    await run.analyze_next(provider)
    before = run.checkpoint()
    assert len(provider.calls) == 1 and before['payload']['version'] == 12
    assert {r['code'] for r in run.snapshot()['structure_source_checks']['current']['report']['risks']} == {'CAST_ONLY_IN_QUOTES'}
    with pytest.raises(ValueError, match='STRUCTURE_SOURCE_REVIEW_REQUIRED'):
        await run.continue_current(provider, expected_fingerprint=run.snapshot()['fingerprint'])
    assert run.checkpoint() == before and len(provider.calls) == 1
    original = deepcopy(run.snapshot()['candidate'])
    review(run)
    assert run.snapshot()['candidate'] == original  # No actor or raw response was deleted.
    run = reopen(run)
    assert not run.snapshot()['structure_source_checks']['current']['remaining_risk_ids']
    await run.continue_current(provider, expected_fingerprint=run.snapshot()['fingerprint'])
    run = reopen(run)
    accept(run)
    run = reopen(run)
    assert len(provider.calls) == 2
    assert len(run.snapshot()['structure_source_reviews']) == 1
    assert not run.snapshot()['publication_allowed']


async def test_no_risks_needs_no_extra_review_command_and_legacy_encoding_stays_unchanged():
    run, provider = session(), Provider(vocative=False)
    await run.analyze_next(provider)
    assert run.snapshot()['structure_source_checks']['current']['report']['risks'] == []
    await run.continue_current(provider, expected_fingerprint=run.snapshot()['fingerprint'])
    assert run.snapshot()['structure_source_reviews'][0]['receipt']['review']['decisions'] == []
    accept(reopen(run))
    legacy = session(policy=False)
    await legacy.analyze_next(Provider())
    saved = legacy.checkpoint()
    assert saved['payload']['version'] == 10
    assert 'structure_source_checks' not in saved['payload']['snapshot']
    assert reopen(legacy).checkpoint() == saved


async def test_day_transition_blocks_attribution_without_automatically_splitting():
    run = session(texts=['林夏在书房等候。第二天林夏仍在书房等候。'])
    provider = Provider(vocative=False)
    await run.analyze_next(provider)
    risks = run.snapshot()['structure_source_checks']['current']['report']['risks']
    assert any(r['code'] == 'SCENE_DAY_TRANSITION_REVIEW' for r in risks)
    before = run.checkpoint()
    assert len(provider.calls) == 1
    with pytest.raises(ValueError, match='STRUCTURE_SOURCE_REVIEW_REQUIRED'):
        await run.continue_current(provider, expected_fingerprint=run.snapshot()['fingerprint'])
    assert len(provider.calls) == 1
    assert run.checkpoint() == before
    assert reopen(run).checkpoint() == before


async def test_pre_attribution_restatement_replays_but_does_not_clear_day_risk():
    text = '林夏在书房等候。第二天林夏仍在书房等候。'
    run, provider = session(texts=[text]), Provider(vocative=False)
    await run.analyze_next(provider)
    span = run._current_source()[0][0]
    cite = {'span_id': span.id, 'quote': text}
    run.review_scene_partition(expected_fingerprint=run.snapshot()['fingerprint'], decision={
        'revision_kind': 'RESTATE_SINGLE_SCENE', 'scene_index': 0,
        'reviewer': 'AGENT', 'reason': '本段跨日，不沿用单一时段；保留来源风险待复核。',
        'parts': [{'start_span_id': span.id, 'end_span_id': span.id,
            'summary': text, 'location': '书房', 'boundary_reason': '完整保留原段范围',
            'citations': [cite], 'cast': [{'name': '林夏', 'citations': [cite],
                                        'reason': '原文明示在场'}]}]})
    run = reopen(run)
    assert run.snapshot()['scene_partition_reviews'][0]['receipt']['version'] == 6
    assert any(r['code'] == 'SCENE_DAY_TRANSITION_REVIEW' for r in
               run.snapshot()['structure_source_checks']['current']['report']['risks'])
    saved = run.checkpoint()
    with pytest.raises(ValueError, match='STRUCTURE_SOURCE_REVIEW_REQUIRED'):
        await run.continue_current(provider, expected_fingerprint=run.snapshot()['fingerprint'])
    assert len(provider.calls) == 1 and run.checkpoint() == saved


async def test_explicit_reattribution_reuses_reviewed_structure_and_roundtrips():
    run, provider = session(), Provider()
    await run.analyze_next(provider)
    review(run)
    await run.continue_current(provider, expected_fingerprint=run.snapshot()['fingerprint'])
    before = run.checkpoint()
    with pytest.raises(ValueError, match='STRUCTURE_NOT_READY'):
        await run.continue_current(provider, expected_fingerprint=run.snapshot()['fingerprint'])
    assert run.checkpoint() == before
    await run.continue_current(provider, expected_fingerprint=run.snapshot()['fingerprint'], retry=True)
    assert len(provider.calls) == 3
    assert len(run.snapshot()['structure_source_reviews']) == 1
    assert reopen(run).checkpoint() == run.checkpoint()
    accept(run)
    reopen(run)


async def test_reattribution_without_reviewed_boundary_is_blocked():
    run, provider = session(policy=False), Provider(vocative=False)
    await run.analyze_next(provider)
    await run.continue_current(provider, expected_fingerprint=run.snapshot()['fingerprint'])
    before = run.checkpoint()
    with pytest.raises(ValueError, match='REQUIRES_REVIEWED_SOURCE_BOUNDARY'):
        await run.continue_current(provider, expected_fingerprint=run.snapshot()['fingerprint'], retry=True)
    assert run.checkpoint() == before and len(provider.calls) == 2


@pytest.mark.parametrize('damage', ['stale', 'missing', 'duplicate', 'foreign', 'reason', 'action',
    'quote', 'offset', 'boolean', 'future', 'duplicate_quote', 'reviewer', 'extra'])
async def test_invalid_source_decisions_are_atomic_and_never_call_provider(damage):
    run, provider = session(texts=[TEXT, '次日，林夏在庭院等候。'], split=True), Provider()
    await run.analyze_next(provider)
    value = packet(run)
    item = value['decisions'][0]
    if damage == 'stale':
        value['context_sha256'] = '0' * 64
    elif damage == 'missing':
        value['decisions'] = []
    elif damage == 'duplicate':
        value['decisions'] *= 2
    elif damage == 'foreign':
        item['risk_id'] = '0' * 64
    elif damage == 'reason':
        item['reason'] = ' ' * 10
    elif damage == 'action':
        item['action'] = 'IGNORE_ALL'
    elif damage == 'quote':
        item['citations'][0]['quote'] = '并不存在的引文'
    elif damage == 'offset':
        item['citations'][0]['end'] -= 1
    elif damage == 'boolean':
        item['citations'][0]['start'] = False
    elif damage == 'future':
        span = run._spans[-1]
        item['citations'].append({'span_id': span.id, 'start': 0,
            'end': len(span.normalized_text), 'quote': span.normalized_text})
    elif damage == 'duplicate_quote':
        item['citations'] *= 2
    elif damage == 'reviewer':
        item['reviewer'] = 'AUTOMATIC_CERTIFICATE'
    else:
        item['certified'] = True
    before = run.checkpoint()
    with pytest.raises(ValueError):
        review(run, value)
    assert run.checkpoint() == before and len(provider.calls) == 1


@pytest.mark.parametrize('accepted', [False, True])
@pytest.mark.parametrize('damage', ['quote', 'context', 'missing', 'duplicate', 'core', 'policy', 'flag', 'receipt', 'owner'])
async def test_outer_checksum_does_not_replace_source_receipt_replay(accepted, damage):
    run, provider = session(), Provider()
    await run.analyze_next(provider)
    review(run)
    await run.continue_current(provider, expected_fingerprint=run.snapshot()['fingerprint'])
    if accepted:
        accept(run)
    checkpoint = run.checkpoint()
    payload = checkpoint['payload']
    records = payload['snapshot']['structure_source_reviews']
    record = records[0]
    if damage == 'quote':
        record['receipt']['review']['decisions'][0]['citations'][0]['quote'] = '篡改后的假引文'
    elif damage == 'context':
        record['receipt']['context_sha256'] = '0' * 64
    elif damage == 'missing':
        records.clear()
    elif damage == 'duplicate':
        records *= 2
    elif damage == 'core':
        record['snapshot']['raw']['scenes'][0]['location'] = '别处'
    elif damage == 'policy':
        payload['source_checks_from_unit'] = True
    elif damage == 'flag':
        payload['require_structure_review'] = False
    elif damage == 'receipt':
        record['receipt']['semantic_fidelity_certified'] = True
    else:
        record['snapshot']['project_id'] = 'foreign'
    checkpoint['sha256'] = fingerprint(payload)
    with pytest.raises(ValueError):
        ChapterAnalysisSession.from_checkpoint(checkpoint)
    assert len(provider.calls) == 2


async def test_review_is_last_structure_step_and_does_not_hide_other_review_causes():
    run, provider = session(), Provider()
    await run.analyze_next(provider)
    review(run)
    before = run.checkpoint()
    for action, args in [('review_structure', {}), ('review_entity_identity', {'decision': {}}),
        ('review_entity_separation', {'decision': {}}), ('review_scene_partition', {'decision': {}})]:
        with pytest.raises(ValueError, match='SOURCE_REVIEW_MUST_BE_LAST'):
            getattr(run, action)(expected_fingerprint=run.snapshot()['fingerprint'], **args)
        assert run.checkpoint() == before
    with pytest.raises(ValueError):
        review(run)


async def test_policy_continues_to_the_next_unit_and_cannot_be_enabled_after_attribution():
    run, provider = session(texts=[TEXT, TEXT], split=True), Provider()
    await run.analyze_next(provider)
    review(run)
    await run.continue_current(provider, expected_fingerprint=run.snapshot()['fingerprint'])
    accept(run)
    run = reopen(run)
    await run.analyze_next(provider)
    assert len(provider.calls) == 3
    assert run.snapshot()['analysis_units']['current_unit_index'] == 1
    assert run.snapshot()['structure_source_checks']['current']['remaining_risk_ids']
    with pytest.raises(ValueError, match='STRUCTURE_SOURCE_REVIEW_REQUIRED'):
        await run.continue_current(provider, expected_fingerprint=run.snapshot()['fingerprint'])
    review(run)
    run = reopen(run)
    await run.continue_current(provider, expected_fingerprint=run.snapshot()['fingerprint'])
    accept(run)
    reopen(run)
    legacy = session(policy=False)
    await legacy.analyze_next(Provider(vocative=False))
    await legacy.continue_current(Provider(), expected_fingerprint=legacy.snapshot()['fingerprint'])
    with pytest.raises(ValueError, match='UNATTRIBUTED_BOUNDARY'):
        legacy.enable_source_checks(expected_fingerprint=legacy.snapshot()['fingerprint'])


async def test_runtime_enable_block_review_continue_and_idempotent_restore(tmp_path):
    store = ChapterCheckpointStore(tmp_path / 'chapters.sqlite')
    run, provider = session(policy=False), Provider()
    await run.analyze_next(provider)
    store.save(run, expected_revision=0, request_id='import-synthetic')
    identity = {k: run.snapshot()[k] for k in ('project_id', 'run_id', 'source_sha256')}
    runtime = ChapterRuntime(store)
    enabled = await runtime.execute(**identity, expected_revision=1, request_id='enable', action='enable_source_checks')
    assert enabled['status'] == 'SUCCEEDED'
    blocked = await runtime.execute(**identity, expected_revision=2, request_id='blocked', action='continue', provider=provider)
    assert blocked['status'] == 'FAILED' and len(provider.calls) == 1
    replay = await runtime.execute(**identity, expected_revision=2, request_id='blocked', action='continue', provider=provider)
    assert replay == blocked and len(provider.calls) == 1
    restored, revision = store.load(project_id=identity['project_id'], run_id=identity['run_id'],
                                   expected_source_sha256=identity['source_sha256'])
    args = {'review': packet(restored)}
    reviewed = await runtime.execute(**identity, expected_revision=revision, request_id='review',
                                     action='review_source_checks', arguments=args)
    assert reviewed['status'] == 'SUCCEEDED'
    restored, revision = store.load(project_id=identity['project_id'], run_id=identity['run_id'],
                                   expected_source_sha256=identity['source_sha256'])
    ready = await runtime.execute(**identity, expected_revision=revision, request_id='continue',
                                  action='continue', provider=provider)
    assert ready['status'] == 'SUCCEEDED' and len(provider.calls) == 2
    assert await runtime.execute(**identity, expected_revision=revision, request_id='continue',
                                  action='continue', provider=provider) == ready
    assert len(provider.calls) == 2


@pytest.mark.parametrize('failure', ['transport', 'cancel'])
async def test_failure_or_cancel_keeps_source_boundary_and_requires_explicit_retry(failure):
    run = session()
    provider = Provider()
    await run.analyze_next(provider)
    review(run)

    class Failing:
        calls = 0

        async def generate_json(self, **kwargs):
            self.calls += 1
            if failure == 'cancel':
                raise asyncio.CancelledError
            raise RuntimeError('synthetic transport failure')

    failing = Failing()
    with pytest.raises(asyncio.CancelledError if failure == 'cancel' else VS1AExecutionError):
        await run.continue_current(failing, expected_fingerprint=run.snapshot()['fingerprint'])
    run = reopen(run)
    assert run.snapshot()['error'] in {'ATTRIBUTION_CANCELLED', 'CHAPTER_ATTRIBUTION_FAILED'}
    assert len(run.snapshot()['structure_source_reviews']) == 1
    with pytest.raises(ValueError, match='EXPLICIT_RETRY_REQUIRED'):
        await run.continue_current(failing, expected_fingerprint=run.snapshot()['fingerprint'])
    assert failing.calls == 1
    await run.continue_current(provider, expected_fingerprint=run.snapshot()['fingerprint'], retry=True)
    reopen(run)


async def test_enable_after_previously_accepted_unit_is_forward_only_and_scope_allows_prior_evidence():
    run, provider = session(policy=False, texts=[TEXT, TEXT], split=True), Provider()
    await run.analyze_next(provider)
    await run.continue_current(provider, expected_fingerprint=run.snapshot()['fingerprint'])
    accept(run)
    accepted = deepcopy(run.snapshot()['accepted_structure'])
    run.enable_source_checks(expected_fingerprint=run.snapshot()['fingerprint'])
    run = reopen(run)
    assert run.snapshot()['structure_source_checks']['from_unit_index'] == 1
    assert run.snapshot()['accepted_structure'] == accepted
    await run.analyze_next(provider)
    value = packet(run)
    prior = run._spans[0]
    value['decisions'][0]['citations'].append({'span_id': prior.id, 'start': 0,
        'end': len(prior.normalized_text), 'quote': prior.normalized_text})
    review(run, value)
    run = reopen(run)
    await run.continue_current(provider, expected_fingerprint=run.snapshot()['fingerprint'])
    accept(run)
    reopen(run)


async def test_stale_policy_review_low_confidence_and_busy_state_do_not_clear_risks():
    run, provider = session(policy=False), Provider()
    before = run.checkpoint()
    with pytest.raises(ValueError, match='STALE_SOURCE_CHECK_POLICY'):
        run.enable_source_checks(expected_fingerprint='0' * 64)
    assert run.checkpoint() == before
    run.enable_source_checks(expected_fingerprint=run.snapshot()['fingerprint'])
    await run.analyze_next(provider)
    value = packet(run)
    with pytest.raises(ValueError, match='STALE_CHAPTER_DECISION'):
        run.review_source_checks(expected_fingerprint='0' * 64, review=value)
    before = run.checkpoint()
    run._busy = True
    with pytest.raises(ValueError, match='NO_REVIEWABLE_CANDIDATE'):
        review(run, value)
    run._busy = False
    assert run.checkpoint() == before
    with pytest.raises(ValueError, match='UNATTRIBUTED_BOUNDARY'):
        run.enable_source_checks(expected_fingerprint=run.snapshot()['fingerprint'])

    class Low(Provider):
        async def generate_json(self, **kwargs):
            result = await super().generate_json(**kwargs)
            result.characters[0].confidence = 0.1
            return result

    low = session()
    await low.analyze_next(Low())
    with pytest.raises(ValueError, match='SOURCE_REVIEW_REQUIRES_READY_STRUCTURE'):
        review(low)

    low.review_structure(expected_fingerprint=low.snapshot()['fingerprint'],
                         review_id=low._candidate.pending_review_ids[0])
    review(low)
    reopened = reopen(low)
    assert reopened.snapshot() == low.snapshot()
    # Restoration may replay an earlier confirmation, but live mutation after
    # the source boundary remains forbidden.
    with pytest.raises(ValueError, match='SOURCE_REVIEW_MUST_BE_LAST_STRUCTURE_REVIEW'):
        reopened.review_structure(expected_fingerprint=reopened.snapshot()['fingerprint'],
                                  review_id='char:checks:0001')
    damaged = low.checkpoint()
    damaged['payload']['snapshot']['review_receipts'].clear()
    damaged['sha256'] = fingerprint(damaged['payload'])
    with pytest.raises(ValueError):
        ChapterAnalysisSession.from_checkpoint(damaged)


def test_old_real_scan_is_unchanged_after_package_extraction():
    if os.environ.get('STRUCTURE_SOURCE_RUNTIME_REAL_EVIDENCE') != '1':
        pytest.skip('opt-in old real checkpoint; never calls a Provider')
    from scripts.structure_source_checks import inspect_session

    data = Path('data/real_acceptance/natural-10k-unit1-structure-live-20261130')
    store = ChapterCheckpointStore(data / 'chapters.sqlite', read_only=True)
    run, revision = store.load(project_id='natural-guduzhe-structure-probe',
        run_id='run:natural-guduzhe-structure-probe:20261129',
        expected_source_sha256='996e21b2edc9e6840cf983e2e2d4d56c7629c05e1a257252c335129a76fbcfdb')
    saved = json.loads(Path('data/real_acceptance/structure-source-checks-v01-20261130/report.json').read_text())
    before = run.checkpoint()
    assert saved == {'revision': revision, 'report': inspect_session(run)}
    assert inspect_structure(run._candidate.structure_review_snapshot) == inspect_structure(
        run.snapshot()['candidate']['structure_review_snapshot'])
    run.enable_source_checks(expected_fingerprint=run.snapshot()['fingerprint'])
    assert len(run.snapshot()['structure_source_checks']['current']['remaining_risk_ids']) == 9
    assert run.snapshot()['analysis_units']['accepted_units'] == 1
    reopen(run)
    assert ChapterAnalysisSession.from_checkpoint(before).checkpoint() == before
