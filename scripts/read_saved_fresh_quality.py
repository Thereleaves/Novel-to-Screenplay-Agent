"""Explicit historical score readback, not frozen execution replay or new scoring."""
import hashlib
import json

from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts import export_fresh_quality as exporter

trial = exporter.trial
PUBLIC = trial.ROOT / 'notes/reviews/A_FRESH_QUALITY_LIVE_RESULT_2026-11-25.json'
PUBLIC_SHA = 'ef8a4aa6e8a8522fc347f060c20da6a0271a4b6b813ec957f6993f9c72120395'


def checked_files(directory, expected):
    trial.require(not directory.is_symlink() and directory.is_dir(), 'UNSAFE_EVIDENCE_DIRECTORY')
    trial.require({p.name for p in directory.iterdir()} == set(expected), 'EVIDENCE_INVENTORY_CHANGED')
    snapshot = {}
    for name, checksum in expected.items():
        trial.require('/' not in name and '\\' not in name and name not in {'.', '..'}, 'UNSAFE_EVIDENCE_NAME')
        path = directory / name
        trial.require(not path.is_symlink() and path.is_file(), 'UNSAFE_EVIDENCE_FILE')
        value = path.read_bytes()
        trial.require(hashlib.sha256(value).hexdigest() == checksum, 'FROZEN_EVIDENCE_CHANGED')
        snapshot[path] = value
    return snapshot


async def prepare():
    public_bytes = PUBLIC.read_bytes()
    trial.require(hashlib.sha256(public_bytes).hexdigest() == PUBLIC_SHA, 'PUBLIC_INDEX_CHANGED')
    public = json.loads(public_bytes)
    trial.require(public['status'] == 'SAVED_NOT_ACCEPTED' and public['decision'] == 'KEEP_ORIGINAL',
                  'READ_ONLY_REPORT_REQUIRED')
    trial.require(public['private_evidence']['directory'] == trial.OUTPUT.relative_to(trial.ROOT).as_posix(),
                  'EVIDENCE_DIRECTORY_CHANGED')
    frozen = checked_files(trial.OUTPUT, public['private_evidence']['sha256'])
    plan = trial.read(trial.OUTPUT / 'manifest.json')
    record = trial.read(trial.OUTPUT / 'result.json')
    trial.require(trial.digest(plan) == public['plan_sha256'] == record['manifest_sha256'], 'PLAN_CHANGED')
    trial.require(record['status'] == 'SAVED_NOT_ACCEPTED' and record['published'] is False
                  and record['applied'] is False, 'READ_ONLY_REPORT_REQUIRED')
    trial.require(record['artifacts_sha256'] == {k: v for k, v in public['private_evidence']['sha256'].items()
                                               if k != 'result.json'}, 'ARTIFACT_BINDING_CHANGED')
    trial.require(trial.digest(record['report']) == public['report_sha256'], 'REPORT_CHANGED')
    review_path = exporter.review.OUTPUT / 'review.json'
    trial.require(not review_path.is_symlink() and trial.digest(trial.read(review_path))
                  == public['agent_review']['review_sha256'], 'SAVED_REVIEW_CHANGED')
    frozen[review_path] = review_path.read_bytes()
    database = trial.parent.DIRECTORY / 'chapters.sqlite'
    trial.require(not database.is_symlink(), 'UNSAFE_DATABASE')
    database_sha = trial.sha(database)
    store = ChapterCheckpointStore(database, read_only=True)
    binding = plan['inputs']['binding']

    def loader():
        return store.load(project_id=binding['project_id'], run_id=binding['run_id'],
                          expected_source_sha256=binding['source_sha256'])

    # Captures current scoring requests without a model; rejects changed source,
    # candidate, revision, prompt/schema or rubric. Rebuilds every saved raw score.
    await trial.rebuild(plan, loader, record)
    view = exporter.view_from_saved()
    await trial.current(plan, loader)
    trial.require(trial.sha(database) == database_sha and PUBLIC.read_bytes() == public_bytes
                  and all(p.read_bytes() == value for p, value in frozen.items()), 'EVIDENCE_CHANGED_DURING_READ')
    view['readback_scope'] = 'PINNED_SAVED_SCORES_CURRENT_BINDING_NOT_FROZEN_EXECUTION_REPLAY'
    return view
