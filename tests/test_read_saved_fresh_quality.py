"""Saved readback is explicit and rejects changed evidence before serving."""
import hashlib
import os
import shutil
from unittest.mock import AsyncMock

import pytest

from scripts import read_saved_fresh_quality as reader
from scripts import serve_fresh_quality as server


def test_inventory_and_digest(tmp_path):
    path = tmp_path / 'raw.json'
    path.write_bytes(b'original')
    expected = {'raw.json': hashlib.sha256(b'original').hexdigest()}
    assert reader.checked_files(tmp_path, expected) == {path: b'original'}
    path.write_bytes(b'changed')
    with pytest.raises(ValueError, match='FROZEN_EVIDENCE_CHANGED'):
        reader.checked_files(tmp_path, expected)
    with pytest.raises(ValueError, match='EVIDENCE_INVENTORY_CHANGED'):
        reader.checked_files(tmp_path, {})


@pytest.mark.skipif(os.name == 'nt', reason='symlinks to /dev/null are POSIX-only')
def test_symlink_rejected(tmp_path):
    (tmp_path / 'raw.json').symlink_to('/dev/null')
    with pytest.raises(ValueError, match='UNSAFE_EVIDENCE_FILE'):
        reader.checked_files(tmp_path, {'raw.json': 'unused'})


async def test_changed_public_index_stops_before_rebuild(tmp_path, monkeypatch):
    public = tmp_path / 'index.json'
    public.write_bytes(b'{}')
    monkeypatch.setattr(reader, 'PUBLIC', public)
    rebuild = AsyncMock()
    monkeypatch.setattr(reader.trial, 'rebuild', rebuild)
    with pytest.raises(ValueError, match='PUBLIC_INDEX_CHANGED'):
        await reader.prepare()
    rebuild.assert_not_called()


async def test_explicit_mode_does_not_call_frozen_replay(monkeypatch):
    saved = AsyncMock(return_value={'readback_scope': 'saved'})
    frozen = AsyncMock(return_value={'readback_scope': 'frozen'})
    monkeypatch.setattr(reader, 'prepare', saved)
    monkeypatch.setattr(server.exporter, 'prepare', frozen)
    assert await server.prepare_view(True) == {'readback_scope': 'saved'}
    frozen.assert_not_called()
    assert await server.prepare_view() == {'readback_scope': 'frozen'}
    saved.assert_awaited_once()


def test_saved_preflight_mode_is_reported(monkeypatch, capsys):
    monkeypatch.setattr(reader, 'prepare', AsyncMock(return_value={'report_sha256': 'a' * 64}))
    server.main(['--saved-readback'])
    assert '"verification_mode": "saved-readback"' in capsys.readouterr().out


@pytest.fixture
def private_copy(tmp_path, monkeypatch):
    if os.environ.get('SAVED_QUALITY_EVIDENCE') != '1':
        pytest.skip('explicit private saved-score evidence required')
    trial = reader.trial
    original_root = trial.ROOT
    output = tmp_path / trial.OUTPUT.relative_to(original_root)
    shutil.copytree(trial.OUTPUT, output)
    review = tmp_path / reader.exporter.review.OUTPUT.relative_to(original_root)
    review.mkdir(parents=True)
    shutil.copy2(reader.exporter.review.OUTPUT / 'review.json', review / 'review.json')
    database = tmp_path / trial.parent.DIRECTORY.relative_to(original_root)
    database.mkdir(parents=True)
    shutil.copy2(trial.parent.DIRECTORY / 'chapters.sqlite', database / 'chapters.sqlite')
    public = tmp_path / 'public.json'
    shutil.copy2(reader.PUBLIC, public)
    monkeypatch.setattr(reader, 'PUBLIC', public)
    monkeypatch.setattr(trial, 'ROOT', tmp_path)
    monkeypatch.setattr(trial, 'OUTPUT', output)
    monkeypatch.setattr(trial.parent, 'DIRECTORY', database)
    monkeypatch.setattr(reader.exporter.review, 'OUTPUT', review)
    monkeypatch.setattr(trial, 'replay', AsyncMock(side_effect=AssertionError('historical replay forbidden')))
    return output, review


async def test_private_saved_readback(private_copy):
    view = await reader.prepare()
    assert view['model_calls'] == 0
    assert view['readback_scope'].endswith('NOT_FROZEN_EXECUTION_REPLAY')
    assert len(view['report']['reports']) == 3


@pytest.mark.parametrize('filename', ['raw-1.json', 'manifest.json', 'result.json', 'budget.sqlite'])
async def test_private_changed_file_rejected(private_copy, filename):
    output, _ = private_copy
    path = output / filename
    path.write_bytes(path.read_bytes() + b' ')
    with pytest.raises(ValueError, match='FROZEN_EVIDENCE_CHANGED'):
        await reader.prepare()


async def test_private_changed_review_rejected(private_copy):
    _, review = private_copy
    (review / 'review.json').write_text('{}', encoding='utf-8')
    with pytest.raises(ValueError, match='SAVED_REVIEW_CHANGED'):
        await reader.prepare()


async def test_private_current_input_drift_rejected(private_copy, monkeypatch):
    from scripts import prepare_fresh_quality
    original = prepare_fresh_quality.prepare

    async def changed(*args, **kwargs):
        result = await original(*args, **kwargs)
        result['scenes'][0]['request']['prompt_version'] = 'changed-prompt'
        return result

    monkeypatch.setattr(prepare_fresh_quality, 'prepare', changed)
    with pytest.raises(ValueError, match='QUALITY_PREPARATION_BINDING_MISMATCH'):
        await reader.prepare()


async def test_private_evidence_changed_during_read_rejected(private_copy, monkeypatch):
    output, _ = private_copy
    original = reader.exporter.view_from_saved

    def changed():
        result = original()
        path = output / 'raw-1.json'
        path.write_bytes(path.read_bytes() + b' ')
        return result

    monkeypatch.setattr(reader.exporter, 'view_from_saved', changed)
    with pytest.raises(ValueError, match='EVIDENCE_CHANGED_DURING_READ'):
        await reader.prepare()
