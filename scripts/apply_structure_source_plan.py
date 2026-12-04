"""Apply an explicit offline source plan to a NEW private database; never an LLM.

Default: preview only. --output: independent saved copy. --verify-saved: read only.
This checks provenance and commands, not whether a reviewer's judgment is correct.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
from copy import deepcopy
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from packages.agent.chapter_analysis import ChapterAnalysisSession, fingerprint
from packages.agent.chapter_runtime import ChapterRuntime
from packages.agent.scene_partition_review import parse_partition_decision
from packages.agent.structure_source_review import SourceRiskReview
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.run_last_ferry import write


class Identity(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    project_id: str = Field(min_length=1)
    run_id: str = Field(min_length=1)
    source_sha256: str = Field(pattern=r'^[0-9a-f]{64}$')


class SourcePlan(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    version: int = Field(ge=1, le=1)
    parent_file_sha256: str = Field(pattern=r'^[0-9a-f]{64}$')
    parent_checkpoint_sha256: str = Field(pattern=r'^[0-9a-f]{64}$')
    identity: Identity
    partition_decision: dict | None
    source_review: SourceRiskReview


def encode_plan(plan):
    """Keep old v1 encodings stable while retaining non-null review conditions."""
    value = plan.model_dump(mode='json')
    # Do not drop partition_decision=None: that was part of the original plan.
    # Only the nested review gained optional fields after v1 was introduced.
    value['source_review'] = plan.source_review.model_dump(mode='json', exclude_none=True)
    return value


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def _load(store, identity):
    return store.load(project_id=identity.project_id, run_id=identity.run_id,
                      expected_source_sha256=identity.source_sha256)


def preview(parent, value):
    plan = SourcePlan.model_validate(deepcopy(value))
    parent = Path(parent)
    if sha(parent) != plan.parent_file_sha256:
        raise ValueError('SOURCE_PLAN_PARENT_FILE_CHANGED')
    original, revision = _load(ChapterCheckpointStore(parent, read_only=True), plan.identity)
    before = original.checkpoint()
    state = original.snapshot()
    candidate = state.get('candidate')
    if (fingerprint(before) != plan.parent_checkpoint_sha256 or state['error']
            or candidate is None or candidate['structure_review_snapshot'] is None
            or candidate['dialogue_results'] or candidate['story_structure']['dialogues']
            or original.generation_result() is not None or state['publication_allowed']
            or 'structure_source_checks' not in state
            or state['structure_source_checks']['current']['reviewed']):
        raise ValueError('SOURCE_PLAN_REQUIRES_UNREVIEWED_PRE_ATTRIBUTION_BOUNDARY')
    reviewed = ChapterAnalysisSession.from_checkpoint(before)
    commands = []
    if plan.partition_decision is not None:
        decision = parse_partition_decision(plan.partition_decision).model_dump(mode='json')
        snapshot = reviewed.review_scene_partition(
            expected_fingerprint=reviewed.snapshot()['fingerprint'], decision=decision)
        commands.append({'action': 'review_scene_partition', 'arguments': {'decision': decision},
                         'snapshot': snapshot})
    packet = plan.source_review.model_dump(mode='json', exclude_none=True)
    snapshot = reviewed.review_source_checks(expected_fingerprint=reviewed.snapshot()['fingerprint'], review=packet)
    commands.append({'action': 'review_source_checks', 'arguments': {'review': packet}, 'snapshot': snapshot})
    after = snapshot['candidate']
    if (snapshot['accepted_structure'] != state['accepted_structure']
            or snapshot['receipts'] != state['receipts']
            or after['story_structure']['characters'] != candidate['story_structure']['characters']
            or after['call_traces'] != candidate['call_traces']
            or snapshot['context_receipts'] != state['context_receipts']
            or after['dialogue_results'] != candidate['dialogue_results']
            or reviewed.checkpoint()['payload']['spans'] != before['payload']['spans']):
        raise ValueError('SOURCE_PLAN_CHANGED_UNRELATED_DATA')
    if sha(parent) != plan.parent_file_sha256 or original.checkpoint() != before:
        raise ValueError('SOURCE_PLAN_PARENT_CHANGED_DURING_PREVIEW')
    return plan, original, reviewed, commands, revision


def _result(plan, reviewed, commands, parent_revision):
    snapshot = reviewed.snapshot()
    checks = snapshot['structure_source_checks']['current']
    return {'kind': 'OFFLINE_STRUCTURE_SOURCE_PLAN', 'status': 'SOURCE_REVIEWED_NOT_ATTRIBUTED',
        'plan_sha256': fingerprint(encode_plan(plan)), 'parent_revision': parent_revision,
        'checkpoint_sha256': fingerprint(reviewed.checkpoint()), 'revision': len(commands) + 1,
        'command_actions': [c['action'] for c in commands], 'model_calls': 0,
        'remaining_risk_ids': checks['remaining_risk_ids'], 'lexical_risks_retained': len(checks['report']['risks']),
        'accepted_units': len(snapshot['receipts']), 'generated': False, 'published': False,
        'semantic_fidelity_certified': False, 'human_signoff': False}


async def save(parent, value, output):
    plan, original, reviewed, commands, parent_revision = preview(parent, value)
    output = Path(output)
    output.mkdir(mode=0o700, exist_ok=False)
    write(output / 'plan.json', encode_plan(plan))
    store = ChapterCheckpointStore(output / 'chapters.sqlite')
    store.path.chmod(0o600)
    store.save(original, expected_revision=0, request_id='source-plan:import')
    runtime = ChapterRuntime(store)
    for offset, command in enumerate(commands, start=1):
        kwargs = {**plan.identity.model_dump(), 'expected_revision': offset,
                  'request_id': 'source-plan:' + command['action'], 'action': command['action'],
                  'arguments': command['arguments']}
        actual = await runtime.execute(**kwargs)
        expected = {'status': 'SUCCEEDED', 'revision': offset + 1, 'snapshot': command['snapshot']}
        if actual != expected:
            raise ValueError('SOURCE_PLAN_RUNTIME_RESULT_CHANGED')
        digest = sha(store.path)
        if await runtime.execute(**kwargs) != actual or sha(store.path) != digest:
            raise ValueError('SOURCE_PLAN_IDEMPOTENT_REPLAY_CHANGED')
        restored, revision = _load(ChapterCheckpointStore(store.path, read_only=True), plan.identity)
        if revision != offset + 1 or restored.snapshot() != command['snapshot']:
            raise ValueError('SOURCE_PLAN_RUNTIME_REOPEN_CHANGED')
    if sha(parent) != plan.parent_file_sha256:
        raise ValueError('SOURCE_PLAN_PARENT_CHANGED_DURING_SAVE')
    write(output / 'result.json', _result(plan, reviewed, commands, parent_revision))
    write(output / 'receipt.json', {'kind': 'OFFLINE_STRUCTURE_SOURCE_SAVE', 'model_calls': 0,
        'files_sha256': {name: sha(output / name) for name in ('plan.json', 'result.json', 'chapters.sqlite')}})
    return verify_saved(parent, encode_plan(plan), output)


def verify_saved(parent, value, directory):
    plan, _, reviewed, commands, parent_revision = preview(parent, value)
    directory = Path(directory)
    names = {'plan.json', 'result.json', 'chapters.sqlite', 'receipt.json'}
    if ({p.name for p in directory.iterdir()} != names or directory.stat().st_mode & 0o777 != 0o700
            or any((directory / name).stat().st_mode & 0o777 != 0o600 for name in names)):
        raise ValueError('SOURCE_PLAN_PRIVATE_FILES_REQUIRED')
    expected = _result(plan, reviewed, commands, parent_revision)
    receipt = {'kind': 'OFFLINE_STRUCTURE_SOURCE_SAVE', 'model_calls': 0,
        'files_sha256': {name: sha(directory / name) for name in ('plan.json', 'result.json', 'chapters.sqlite')}}
    if (read(directory / 'plan.json') != encode_plan(plan)
            or read(directory / 'result.json') != expected or read(directory / 'receipt.json') != receipt):
        raise ValueError('SOURCE_PLAN_SAVED_RESULT_CHANGED')
    store = ChapterCheckpointStore(directory / 'chapters.sqlite', read_only=True)
    loaded, revision = _load(store, plan.identity)
    if revision != expected['revision'] or loaded.checkpoint() != reviewed.checkpoint():
        raise ValueError('SOURCE_PLAN_CHECKPOINT_CHANGED')
    with store._connect() as db:
        rows = db.execute('SELECT request, digest, status, result FROM chapter_commands WHERE project=? AND run=?',
                          (plan.identity.project_id, plan.identity.run_id)).fetchall()
    expected_rows = []
    for offset, command in enumerate(commands, start=1):
        digest = fingerprint({'source': plan.identity.source_sha256, 'revision': offset,
            'command': {'action': command['action'], 'arguments': command['arguments']}})
        expected_rows.append(('source-plan:' + command['action'], digest, 'SUCCEEDED',
            {'status': 'SUCCEEDED', 'revision': offset + 1, 'snapshot': command['snapshot']}))
    actual_rows = [(request, digest, status, json.loads(result)) for request, digest, status, result in rows]
    if sorted(actual_rows) != sorted(expected_rows) or sha(parent) != plan.parent_file_sha256:
        raise ValueError('SOURCE_PLAN_COMMAND_HISTORY_CHANGED')
    return expected


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--parent', type=Path, required=True)
    parser.add_argument('--plan', type=Path, required=True)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--output', type=Path)
    modes.add_argument('--verify-saved', type=Path)
    args = parser.parse_args(argv)
    value = read(args.plan)
    if args.output:
        result = asyncio.run(save(args.parent, value, args.output))
    elif args.verify_saved:
        result = verify_saved(args.parent, value, args.verify_saved)
    else:
        plan, _, reviewed, commands, revision = preview(args.parent, value)
        result = _result(plan, reviewed, commands, revision)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
