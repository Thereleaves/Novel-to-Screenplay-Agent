import json
import sqlite3

import pytest

from packages.storage.checkpoint_evidence import _fingerprint, read_checkpoint_evidence


@pytest.fixture
def archive(tmp_path):
    path = tmp_path / 'archive ? #.sqlite'
    payload = {'snapshot': {'project_id': 'p', 'run_id': 'r', 'source_sha256': 's'},
               'generation': {'old_contract': True}}
    envelope = {'payload': payload, 'sha256': _fingerprint(payload)}
    with sqlite3.connect(path) as db:
        db.execute('CREATE TABLE chapter_checkpoints(project, run, revision, source, payload)')
        db.execute('INSERT INTO chapter_checkpoints VALUES(?,?,?,?,?)',
                   ('p', 'r', 2, 's', json.dumps(envelope)))
    args = {'project_id': 'p', 'run_id': 'r', 'expected_source_sha256': 's',
            'expected_revision': 2, 'expected_checkpoint_sha256': _fingerprint(envelope)}
    return path, envelope, args


def test_pinned_read_is_detached_and_never_changes_db(archive):
    path, envelope, args = archive
    before = path.read_bytes()
    result = read_checkpoint_evidence(path, **args)
    assert result == envelope
    result['payload']['generation'] = None
    assert read_checkpoint_evidence(path, **args) == envelope
    assert path.read_bytes() == before


@pytest.mark.parametrize('field,value', [
    ('expected_checkpoint_sha256', None), ('expected_checkpoint_sha256', ''),
    ('expected_checkpoint_sha256', '0' * 64), ('expected_revision', True),
    ('expected_revision', 3), ('expected_source_sha256', 'other'), ('project_id', 'other')])
def test_wrong_or_absent_pin_and_identity_rejected(archive, field, value):
    path, _, args = archive
    args[field] = value
    with pytest.raises(ValueError):
        read_checkpoint_evidence(path, **args)


@pytest.mark.parametrize('damage', ['body', 'internal_hash', 'owner'])
def test_self_consistent_tampering_cannot_replace_external_pin(archive, damage):
    path, envelope, args = archive
    if damage == 'body':
        envelope['payload']['generation'] = {'forged': True}
        envelope['sha256'] = _fingerprint(envelope['payload'])
    elif damage == 'internal_hash':
        envelope['sha256'] = 'bad'
        args['expected_checkpoint_sha256'] = _fingerprint(envelope)
    else:
        envelope['payload']['snapshot']['run_id'] = 'foreign'
        envelope['sha256'] = _fingerprint(envelope['payload'])
        args['expected_checkpoint_sha256'] = _fingerprint(envelope)
    with sqlite3.connect(path) as db:
        db.execute('UPDATE chapter_checkpoints SET payload=?', (json.dumps(envelope),))
    with pytest.raises(ValueError):
        read_checkpoint_evidence(path, **args)


def test_missing_db_not_created(tmp_path):
    path = tmp_path / 'missing.sqlite'
    with pytest.raises(sqlite3.OperationalError):
        read_checkpoint_evidence(path, project_id='p', run_id='r', expected_source_sha256='s',
                                 expected_revision=1, expected_checkpoint_sha256='0' * 64)
    assert not path.exists()


@pytest.mark.asyncio
async def test_prompt_upgrade_allows_archive_but_does_not_allow_resume(tmp_path, monkeypatch):
    import packages.prompts.screenplay_generate_v0_1 as prompt
    from packages.agent.chapter_analysis import fingerprint
    from tests.agent.test_chapter_generation_storage import setup
    from tests.agent.test_multi_scene_execution import Provider
    from tests.agent.test_narrative_resume import annotations

    store, runtime, common = await setup(tmp_path)
    session, _ = store.load(project_id='book', run_id='run:book',
                            expected_source_sha256=common['source_sha256'])
    reviews = annotations(session._accepted, session._spans)
    provider = Provider()
    result = await runtime.execute(**common, expected_revision=1, request_id='annotated',
        action='generate', arguments={'target_format': 'short_drama', 'narrative_reviews': reviews},
        provider=provider)
    assert result['status'] == 'SUCCEEDED'
    restored, revision = store.load(project_id='book', run_id='run:book',
                                    expected_source_sha256=common['source_sha256'])
    envelope = restored.checkpoint()
    calls = len(provider.calls)
    monkeypatch.setattr(prompt, 'SYSTEM_MESSAGE', prompt.SYSTEM_MESSAGE + '\nChanged generation rules.')
    with pytest.raises(ValueError, match='NARRATIVE_GENERATION_BINDING_MISMATCH'):
        store.load(project_id='book', run_id='run:book', expected_source_sha256=common['source_sha256'])
    before = store.path.read_bytes()
    archived = read_checkpoint_evidence(store.path, project_id='book', run_id='run:book',
        expected_source_sha256=common['source_sha256'], expected_revision=revision,
        expected_checkpoint_sha256=fingerprint(envelope))
    assert archived == envelope and store.path.read_bytes() == before
    assert len(provider.calls) == calls
