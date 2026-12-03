"""Free successor accepts only the already-reviewed first unit, with no Provider."""
import asyncio
import json
import os

import pytest

from packages.agent.chapter_analysis import ChapterAnalysisSession
from scripts import accept_natural_10k_first_unit as subject
from tests.agent.test_multi_scene_execution import Provider


@pytest.fixture(autouse=True)
def forbid_live_provider(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError('NO_LIVE_PROVIDER')
    monkeypatch.setattr('packages.infra.llm.DeepSeekProvider.__init__', forbidden)


@pytest.mark.parametrize('flag', ['--allow-real', '--budget', '--retry', '--generate'])
def test_no_paid_or_retry_cli(flag):
    with pytest.raises(SystemExit) as error:
        subject.main([flag])
    assert error.value.code == 2


def test_guard_rejects_changed_and_outside_files(tmp_path, monkeypatch):
    monkeypatch.setattr(subject, 'ROOT', tmp_path)
    missing = tmp_path / 'missing'
    with pytest.raises(FileNotFoundError):
        subject.check_guards({'missing': '0' * 64})
    outside = tmp_path.parent / 'outside'
    with pytest.raises(ValueError, match='PARENT_CHANGED'):
        subject.check_guards({str(outside): '0' * 64})
    assert not missing.exists() and not outside.exists()


@pytest.fixture
def real():
    if os.environ.get('NATURAL_10K_FIRST_UNIT_EVIDENCE') != '1':
        pytest.skip('opt-in private first-unit evidence')
    return subject.prepare()


def test_real_replay_profile_scope_first_unit_and_guards(real):
    original, accepted, packet = real
    assert original.snapshot()['analysis_units']['accepted_units'] == 0
    assert sum(len(c.traits) for c in original._candidate.story_structure.characters) == 9
    assert accepted.snapshot()['analysis_units']['accepted_units'] == 1
    assert accepted.snapshot()['analysis_units']['current_unit_index'] == 1
    assert len(packet['guarded_sha256']) == 92
    assert packet['summary']['profile_decisions_applied'] == 9
    assert packet['summary']['new_model_calls'] == 0
    before = original._candidate.model_dump(mode='json')
    after = accepted.checkpoint()['payload']['accepted_candidates'][0]
    for key in ('structure_core', 'dialogue_results', 'attribution_replay', 'state', 'call_traces'):
        assert after[key] == before[key]
    assert after['story_structure']['dialogues'] == before['story_structure']['dialogues']
    assert all(c['traits'] == [] for c in accepted.snapshot()['accepted_structure']['characters'])
    assert ChapterAnalysisSession.from_checkpoint(accepted.checkpoint()).checkpoint() == accepted.checkpoint()
    provider = Provider()
    with pytest.raises(ValueError):
        asyncio.run(accepted.generate_candidate(provider, expected_fingerprint=accepted.snapshot()['fingerprint'],
                                                target_format='screenplay'))
    assert provider.calls == []
    subject.check_guards(packet['guarded_sha256'])


def test_private_runtime_save_readback_no_overwrite_and_stable_parent(real, tmp_path):
    directory = tmp_path / 'new-successor'
    result = asyncio.run(subject.save(directory))
    assert result['saved_revision'] == 3 and result['accepted_units'] == 1
    assert subject.verify_saved(directory) == result
    with pytest.raises(FileExistsError):
        asyncio.run(subject.save(directory))
    subject.check_guards(real[2]['guarded_sha256'])


@pytest.mark.parametrize('damage', ['proposal', 'receipt', 'extra'])
def test_private_saved_tamper_is_rejected(real, tmp_path, damage):
    directory = tmp_path / 'tamper-only-temporary'
    asyncio.run(subject.save(directory))
    if damage == 'extra':
        (directory / 'unexpected.json').write_text('{}')
    else:
        path = directory / ('preparation.json' if damage == 'proposal' else 'receipt.json')
        packet = json.loads(path.read_text())
        if damage == 'proposal':
            packet['review']['decisions'][0]['reason'] = '改变审阅依据'
        else:
            packet['new_model_calls'] = 1
        path.write_text(json.dumps(packet, ensure_ascii=False))
    with pytest.raises(ValueError):
        subject.verify_saved(directory)
    subject.check_guards(real[2]['guarded_sha256'])


def test_legacy_paid_guard_is_not_bypassed(real):
    from scripts import run_natural_10k_attribution as legacy
    original, packet = legacy.prepare()
    assert original.snapshot()['analysis_units']['accepted_units'] == 0
    with pytest.raises(ValueError):
        legacy.verify_base(legacy.OUTPUT, packet)
    subject.check_guards(real[2]['guarded_sha256'])
