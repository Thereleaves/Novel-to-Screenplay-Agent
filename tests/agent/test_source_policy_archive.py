"""Old reports are verifiable, not permission to run under obsolete checks."""
from copy import deepcopy

import pytest

from packages.agent import chapter_analysis
from packages.agent.chapter_analysis import ChapterAnalysisSession, fingerprint
from packages.agent.structure_source_checks import (
    LEGACY_VERSION,
    PREVIOUS_VERSION,
    QUOTE_VERSION,
    VERSION,
    inspect_structure,
)
from tests.agent.test_structure_source_runtime import Provider, accept, packet, review, session


async def legacy_checkpoint(monkeypatch, stage, policy=LEGACY_VERSION):
    # Simulate a checkpoint produced before the policy upgrade, with real
    # source-bound hashes, decisions and normal acceptance reconstruction.
    with monkeypatch.context() as patch:
        patch.setattr(chapter_analysis, 'SOURCE_CHECK_VERSION', policy)
        run = session(texts=['林夏在书房等候。第二天林夏仍在书房等候。'])
        await run.analyze_next(Provider(vocative=False))
        if stage != 'unreviewed':
            review(run)
        if stage == 'complete':
            await run.continue_current(Provider(vocative=False), expected_fingerprint=run.snapshot()['fingerprint'])
            accept(run)
        return run.checkpoint()


@pytest.mark.parametrize('stage', ['unreviewed', 'reviewed', 'complete'])
@pytest.mark.parametrize('policy', [LEGACY_VERSION, PREVIOUS_VERSION, QUOTE_VERSION])
async def test_historical_checkpoint_exact_replay_cannot_advance(monkeypatch, stage, policy):
    saved = await legacy_checkpoint(monkeypatch, stage, policy)
    run = ChapterAnalysisSession.from_checkpoint(saved)
    assert run.checkpoint() == saved
    assert not run._restoring_checkpoint
    provider = Provider(vocative=False)
    expected = run.snapshot()['fingerprint']
    for operation in (lambda: run.analyze_next(provider),
                      lambda: run.continue_current(provider, expected_fingerprint=expected),
                      lambda: run.generate_candidate(provider, expected_fingerprint=expected, target_format='stage')):
        with pytest.raises(ValueError, match='LEGACY_SOURCE_CHECKS_REQUIRE_INDEPENDENT_REVIEW'):
            await operation()
    with pytest.raises(ValueError, match='LEGACY_SOURCE_CHECKS_REQUIRE_INDEPENDENT_REVIEW'):
        run.accept_current({}, expected_fingerprint=expected)
    with pytest.raises(ValueError, match='LEGACY_SOURCE_CHECKS_REQUIRE_INDEPENDENT_REVIEW'):
        run.generation_key('stage', {})
    assert not provider.calls and run.checkpoint() == saved


async def test_historical_local_review_is_replay_only_and_default_guard_stays_current(monkeypatch):
    old = ChapterAnalysisSession.from_checkpoint(await legacy_checkpoint(monkeypatch, 'unreviewed'))
    raw = old._candidate.structure_review_snapshot
    assert inspect_structure(raw)['version'] == VERSION
    assert 'SCENE_DAY_TRANSITION_REVIEW' in {r['code'] for r in inspect_structure(raw)['risks']}
    assert 'SCENE_DAY_TRANSITION_REVIEW' not in {
        r['code'] for r in inspect_structure(raw, version=LEGACY_VERSION)['risks']}
    review(old, packet(old))
    saved = old.checkpoint()
    assert ChapterAnalysisSession.from_checkpoint(saved).checkpoint() == saved
    with pytest.raises(ValueError, match='UNSUPPORTED_SOURCE_CHECK_VERSION'):
        inspect_structure(raw, version='structure-source-checks@v0.0')


@pytest.mark.parametrize('field', ['context_sha256', 'report_sha256', 'cleared_risk_ids'])
@pytest.mark.parametrize('policy', [LEGACY_VERSION, PREVIOUS_VERSION, QUOTE_VERSION])
async def test_legacy_receipt_tampering_is_not_a_version_fallback(monkeypatch, field, policy):
    saved = deepcopy(await legacy_checkpoint(monkeypatch, 'reviewed', policy))
    receipt = saved['payload']['snapshot']['structure_source_reviews'][0]['receipt']
    receipt[field] = ['f' * 64] if field == 'cleared_risk_ids' else 'f' * 64
    saved['sha256'] = fingerprint(saved['payload'])
    with pytest.raises(ValueError, match='SOURCE_RISK_RECEIPT_MISMATCH'):
        ChapterAnalysisSession.from_checkpoint(saved)


async def test_current_report_cannot_be_relabelled_as_old(monkeypatch):
    saved = await legacy_checkpoint(monkeypatch, 'reviewed')
    saved['payload']['snapshot']['structure_source_checks']['current']['report']['version'] = VERSION
    saved['sha256'] = fingerprint(saved['payload'])
    with pytest.raises(ValueError, match='UNSUPPORTED_OR_MIXED_SOURCE_CHECK_VERSION'):
        ChapterAnalysisSession.from_checkpoint(saved)
