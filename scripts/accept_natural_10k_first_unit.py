"""Free, independent successor: apply source-bound profiles and accept unit zero.

No Provider construction, new budget, retries, next-unit analysis or generation.
The legacy paid runner remains implementation-locked. Its files are never edited.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
from pathlib import Path

from packages.agent.chapter_analysis import ChapterAnalysisSession, fingerprint
from packages.agent.chapter_runtime import ChapterRuntime
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.prepare_natural_10k_unit_review import previews
from scripts.run_last_ferry import write

ROOT = Path(__file__).resolve().parents[1]
PARENT_REPORT = 'notes/reviews/A_NATURAL_10K_OFFLINE_UNIT_REVIEW_2026-11-29.json'
PARENT_REPORT_SHA = '61cb78f79b276ecadbd6e73defc897d100c479a84190ca08c85b239a59d0c9d6'
OUTPUT = ROOT / 'data/real_acceptance/natural-10k-unit0-accepted-20261129'
CHANGED_PARENT_CODE = {
    'packages/agent/chapter_analysis.py': 'c9f15705a2d333e9e7a759368881d1d220de7fc182bbc881b899e36ac547f1f0',
    'packages/agent/chapter_runtime.py': '1fa28abad5aa6e29a58340361a020c4cce162cb673c9bb2571c9bcc0c617478b',
}
NEW_PACKAGE = 'packages/agent/character_profile_review.py'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def check_guards(guards):
    for name, digest in guards.items():
        path = ROOT / name
        if path.resolve().is_relative_to(ROOT) is False or sha(path) != digest:
            raise ValueError(f'ACCEPTANCE_PARENT_CHANGED:{name}')


def load_parent():
    check_guards({PARENT_REPORT: PARENT_REPORT_SHA})
    report = read(ROOT / PARENT_REPORT)
    evidence = report['real_evidence']
    directory = ROOT / evidence['directory']
    files = {f'{evidence["directory"]}/{name}': digest for name, digest in evidence['files_sha256'].items()}
    check_guards(files)
    packet = read(directory / 'preparation.json')
    guards = {**packet['manifest']['guarded_sha256'], **files, PARENT_REPORT: PARENT_REPORT_SHA}
    check_guards(guards)
    check_guards(report['implementation_sha256'])
    frozen = read(ROOT / 'data/real_acceptance/natural-10k-attribution-live-20261129/plan.json')['preparation']['implementation']
    if any(frozen[name] != digest for name, digest in CHANGED_PARENT_CODE.items()):
        raise ValueError('SUCCESSOR_PARENT_IMPLEMENTATION_MISMATCH')
    check_guards({name: digest for name, digest in frozen.items() if name not in CHANGED_PARENT_CODE})
    package_names = {p.relative_to(ROOT).as_posix() for p in (ROOT / 'packages').rglob('*.py')}
    if package_names != {name for name in frozen if name.startswith('packages/')} | {NEW_PACKAGE}:
        raise ValueError('UNREVIEWED_PACKAGE_FILE_SET')
    manifest = packet['manifest']
    run, revision = ChapterCheckpointStore(directory / 'chapters.sqlite', read_only=True).load(
        project_id=manifest['project_id'], run_id=manifest['run_id'], expected_source_sha256=manifest['source_sha256'])
    if (revision != 1 or fingerprint(run.checkpoint()) != evidence['candidate_checkpoint_fingerprint']
            or run.snapshot()['receipts'] or run.snapshot()['error'] or run.generation_result() is not None):
        raise ValueError('UNACCEPTED_VERIFIED_PARENT_REQUIRED')
    own = [Path(__file__).relative_to(ROOT).as_posix(), NEW_PACKAGE,
           'notes/contracts/character_profile_review_v0.1.md',
           'notes/contracts/natural_10k_first_unit_acceptance_v0.1.md']
    implementation = {name: sha(ROOT / name) for name in {*frozen, *own}}
    return run, packet, guards, implementation


def prepare():
    original, packet, guards, implementation = load_parent()
    run = ChapterAnalysisSession.from_checkpoint(original.checkpoint())
    before = run.snapshot()
    review = packet['profile_proposal']['review']
    run.review_character_profiles(expected_fingerprint=before['fingerprint'], review=review)
    candidate = run.snapshot()['candidate']
    if candidate['story_structure'] != packet['projected_structure']:
        raise ValueError('ACCEPTANCE_PROFILE_PROJECTION_CHANGED')
    for key in ('structure_core', 'dialogue_results', 'attribution_replay', 'call_traces', 'state'):
        if candidate[key] != before['candidate'][key]:
            raise ValueError('ACCEPTANCE_MODEL_EVIDENCE_CHANGED')
    source, _ = run._current_source()
    annotations = {key: {'review': value} for key, value in packet['generation_previews']['reviews'].items()}
    if previews(run._candidate.story_structure, source, annotations) != packet['generation_previews']:
        raise ValueError('ACCEPTANCE_GENERATION_INPUT_CHANGED')
    revised_checkpoint = fingerprint(run.checkpoint())
    decisions = {c['id']: None for c in candidate['story_structure']['characters']}
    run.accept_current(decisions, expected_fingerprint=run.snapshot()['fingerprint'])
    after = run.snapshot()
    if (after['analysis_units']['accepted_units'] != 1 or after['analysis_units']['current_unit_index'] != 1
            or after['candidate'] is not None or after['publication_allowed']
            or after['accepted_structure'] != candidate['story_structure']):
        raise ValueError('FIRST_UNIT_ONLY_ACCEPTANCE_REQUIRED')
    restored = ChapterAnalysisSession.from_checkpoint(run.checkpoint())
    if restored.checkpoint() != run.checkpoint():
        raise ValueError('ACCEPTED_PROFILE_ROUNDTRIP_CHANGED')
    summary = {'status': 'FIRST_UNIT_ACCEPTED_PROFILES_APPLIED', 'accepted_units': 1, 'total_capacity_units': 7,
        'remaining_units': 6, 'source_paragraphs_accepted': len(source), 'source_ranges': len(after['accepted_structure']['scenes']),
        'profile_decisions_applied': len(review['decisions']), 'remaining_traits_in_first_unit': 0,
        'character_lines': sum(d['speaker_type'] == 'CHARACTER' for d in after['accepted_structure']['dialogues']),
        'narrator_lines': sum(d['speaker_type'] == 'NARRATOR' for d in after['accepted_structure']['dialogues']),
        'checkpoint_version': run.checkpoint()['payload']['version'],
        'profile_reviewed_checkpoint_sha256': revised_checkpoint, 'accepted_checkpoint_sha256': fingerprint(run.checkpoint()),
        'project_id': after['project_id'], 'run_id': after['run_id'], 'source_sha256': after['source_sha256'],
        'generated': False, 'published': False, 'human_signoff': False, 'new_model_calls': 0,
        'new_accounted_micro_cny': 0, 'accounted_micro_cny': 5829156,
        'legacy_paid_executor': 'UNCHANGED_GUARD_REJECTS_NEW_IMPLEMENTATION',
        'next_step': '另行规划并授权余下6个容量单元的结构/归属；全部接受后才可生成全文。'}
    check_guards(guards)
    return original, run, {'summary': summary, 'review': review, 'identity_decisions': decisions,
                           'guarded_sha256': guards, 'implementation_sha256': implementation}


def verify_saved(directory):
    _, expected, packet = prepare()
    names = {'preparation.json', 'receipt.json', 'chapters.sqlite'}
    if ({p.name for p in directory.iterdir()} != names or directory.stat().st_mode & 0o777 != 0o700
            or any((directory / name).stat().st_mode & 0o777 != 0o600 for name in names)):
        raise ValueError('ACCEPTANCE_PRIVATE_FILE_SET')
    before = {name: sha(directory / name) for name in names}
    if read(directory / 'preparation.json') != packet:
        raise ValueError('ACCEPTANCE_PREPARATION_CHANGED')
    summary = packet['summary']
    loaded, revision = ChapterCheckpointStore(directory / 'chapters.sqlite', read_only=True).load(
        project_id=summary['project_id'], run_id=summary['run_id'], expected_source_sha256=summary['source_sha256'])
    receipt = {'status': 'SAVED_FIRST_UNIT_ACCEPTED', 'revision': 3,
        'checkpoint_sha256': fingerprint(expected.checkpoint()),
        'files_sha256': {name: before[name] for name in ('preparation.json', 'chapters.sqlite')},
        'new_model_calls': 0, 'new_accounted_micro_cny': 0}
    if (revision != 3 or loaded.checkpoint() != expected.checkpoint()
            or read(directory / 'receipt.json') != receipt
            or before != {name: sha(directory / name) for name in names}):
        raise ValueError('ACCEPTANCE_SAVED_RESULT_CHANGED')
    check_guards(packet['guarded_sha256'])
    return {**summary, 'saved_revision': revision, 'readback': 'PASS_NO_CALLS_NO_MUTATION'}


async def save(directory):
    original, expected, packet = prepare()
    directory.mkdir(mode=0o700, exist_ok=False)
    write(directory / 'preparation.json', packet)
    store = ChapterCheckpointStore(directory / 'chapters.sqlite')
    store.path.chmod(0o600)
    store.save(original, expected_revision=0, request_id='import-reviewed-parent')
    common = {k: original.snapshot()[k] for k in ('project_id', 'run_id', 'source_sha256')}
    args = dict(**common, expected_revision=1, request_id='review-source-bound-profiles',
                action='review_character_profiles', arguments={'review': packet['review']})
    result = await ChapterRuntime(store).execute(**args)
    if result['status'] != 'SUCCEEDED' or result['revision'] != 2:
        raise ValueError('PROFILE_COMMAND_FAILED')
    accepted = await ChapterRuntime(store).execute(**common, expected_revision=2, request_id='accept-unit-zero',
        action='accept', arguments={'decisions': packet['identity_decisions']})
    if accepted['status'] != 'SUCCEEDED' or accepted['snapshot'] != expected.snapshot():
        raise ValueError('FIRST_UNIT_ACCEPT_COMMAND_FAILED')
    if await ChapterRuntime(store).execute(**args) != result:
        raise ValueError('PROFILE_COMMAND_REPLAY_CHANGED')
    write(directory / 'receipt.json', {'status': 'SAVED_FIRST_UNIT_ACCEPTED', 'revision': 3,
        'checkpoint_sha256': fingerprint(expected.checkpoint()),
        'files_sha256': {name: sha(directory / name) for name in ('preparation.json', 'chapters.sqlite')},
        'new_model_calls': 0, 'new_accounted_micro_cny': 0})
    return verify_saved(directory)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--output', type=Path)
    group.add_argument('--verify-saved', type=Path)
    args = parser.parse_args(argv)
    result = (verify_saved(args.verify_saved) if args.verify_saved else
              asyncio.run(save(args.output)) if args.output else prepare()[2]['summary'])
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
