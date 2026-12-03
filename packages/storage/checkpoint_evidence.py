"""Pinned read-only archival access, deliberately not a resumable session loader."""
import hashlib
import json
import re
import sqlite3
from pathlib import Path


def _fingerprint(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                    separators=(',', ':')).encode()).hexdigest()


def read_checkpoint_evidence(path: Path, *, project_id: str, run_id: str,
                             expected_source_sha256: str, expected_revision: int,
                             expected_checkpoint_sha256: str) -> dict:
    """Read an independently pinned envelope, without applying today's prompts.

    This establishes byte-content/identity binding only. The returned plain dict
    is historical evidence, not a validated live session or permission to resume,
    accept, publish or reuse its candidates under a newer generation contract.
    No schema creation, migration, cache loading or provider call is performed.
    """
    if (not isinstance(expected_checkpoint_sha256, str)
            or not re.fullmatch('[0-9a-f]{64}', expected_checkpoint_sha256)
            or type(expected_revision) is not int or expected_revision < 1):
        raise ValueError('CHECKPOINT_EVIDENCE_PIN_REQUIRED')
    with sqlite3.connect(Path(path).resolve().as_uri() + '?mode=ro', uri=True) as db:
        row = db.execute('SELECT revision, source, payload FROM chapter_checkpoints '
                         'WHERE project=? AND run=?', (project_id, run_id)).fetchone()
    if row is None:
        raise ValueError('CHECKPOINT_EVIDENCE_NOT_FOUND')
    if row[0] != expected_revision or row[1] != expected_source_sha256:
        raise ValueError('CHECKPOINT_EVIDENCE_ROW_MISMATCH')
    envelope = json.loads(row[2])
    if (not isinstance(envelope, dict) or set(envelope) != {'payload', 'sha256'}
            or _fingerprint(envelope) != expected_checkpoint_sha256
            or not isinstance(envelope['payload'], dict)
            or _fingerprint(envelope['payload']) != envelope['sha256']):
        raise ValueError('CHECKPOINT_EVIDENCE_HASH_MISMATCH')
    snapshot = envelope['payload'].get('snapshot')
    if not isinstance(snapshot, dict) or tuple(snapshot.get(k) for k in (
            'project_id', 'run_id', 'source_sha256')) != (project_id, run_id, expected_source_sha256):
        raise ValueError('CHECKPOINT_EVIDENCE_OWNER_MISMATCH')
    return envelope
