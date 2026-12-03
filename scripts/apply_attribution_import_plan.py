"""Apply an explicit saved-attribution plan in a NEW private copy; never a model.

Default preview; --output persists actual Runtime commands; --verify-saved reads.
Optional profile review uses the existing source-bound trait-removal command.
"""
from __future__ import annotations

import argparse
import asyncio
import json
from copy import deepcopy
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from packages.agent.chapter_analysis import ChapterAnalysisSession, fingerprint
from packages.agent.chapter_runtime import ChapterRuntime
from packages.agent.character_profile_review import CharacterProfileReview
from packages.agent.dialogue_replay import AttributionReplay
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.apply_structure_source_plan import Identity, _load, read, sha
from scripts.run_last_ferry import write


class ImportPlan(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    version: int = Field(ge=1, le=1)
    parent_file_sha256: str = Field(pattern=r'^[0-9a-f]{64}$')
    parent_checkpoint_sha256: str = Field(pattern=r'^[0-9a-f]{64}$')
    identity: Identity
    replay: AttributionReplay
    profile_review: CharacterProfileReview | None = None


def preview(parent, value):
    plan = ImportPlan.model_validate(deepcopy(value))
    parent = Path(parent)
    if sha(parent) != plan.parent_file_sha256:
        raise ValueError('ATTRIBUTION_PLAN_PARENT_CHANGED')
    original, revision = _load(ChapterCheckpointStore(parent, read_only=True), plan.identity)
    before = original.checkpoint()
    if fingerprint(before) != plan.parent_checkpoint_sha256:
        raise ValueError('ATTRIBUTION_PLAN_CHECKPOINT_CHANGED')
    reviewed = ChapterAnalysisSession.from_checkpoint(before)
    commands = []
    arguments = {'replay': plan.replay.model_dump(mode='json')}
    reviewed.replay_saved_attribution(expected_fingerprint=reviewed.snapshot()['fingerprint'], **arguments)
    commands.append({'action': 'replay_saved_attribution', 'arguments': arguments, 'snapshot': reviewed.snapshot()})
    if plan.profile_review is not None:
        arguments = {'review': plan.profile_review.model_dump(mode='json')}
        reviewed.review_character_profiles(expected_fingerprint=reviewed.snapshot()['fingerprint'], **arguments)
        commands.append({'action': 'review_character_profiles', 'arguments': arguments, 'snapshot': reviewed.snapshot()})
    after = reviewed.checkpoint()
    unchanged = ('spans', 'accepted_candidates')
    snapshot_keys = ('accepted_structure', 'receipts', 'context_receipts', 'review_receipts')
    if (any(after['payload'][k] != before['payload'][k] for k in unchanged)
            or any(reviewed.snapshot()[k] != original.snapshot()[k] for k in snapshot_keys)
            or reviewed._candidate.structure_core != original._candidate.structure_core
            or reviewed._candidate.call_traces != original._candidate.call_traces
            or original.checkpoint() != before or sha(parent) != plan.parent_file_sha256
            or reviewed.generation_result() is not None or reviewed.snapshot()['publication_allowed']):
        raise ValueError('ATTRIBUTION_PLAN_CHANGED_UNRELATED_DATA')
    if ChapterAnalysisSession.from_checkpoint(after).checkpoint() != after:
        raise ValueError('ATTRIBUTION_PLAN_RESTORE_CHANGED')
    return plan, original, reviewed, commands, revision


def _result(plan, reviewed, commands, parent_revision):
    snapshot = reviewed.snapshot()
    story = reviewed._candidate.story_structure
    return {'kind': 'OFFLINE_ATTRIBUTION_IMPORT_PLAN', 'status': 'IMPORTED_NOT_ACCEPTED',
        'plan_sha256': fingerprint(plan.model_dump(mode='json')), 'parent_revision': parent_revision,
        'revision': len(commands) + 1, 'checkpoint_sha256': fingerprint(reviewed.checkpoint()),
        'command_actions': [c['action'] for c in commands], 'model_calls': 0,
        'accepted_units': len(snapshot['receipts']), 'source_ranges': len(story.scenes),
        'dialogue_lines': len(story.dialogues), 'pending_review_ids': snapshot['candidate']['pending_review_ids'],
        'profile_decisions': len(plan.profile_review.decisions) if plan.profile_review is not None else 0,
        'remaining_global_traits': sum(len(c.traits) for c in story.characters),
        'generated': False, 'published': False, 'human_signoff': False, 'semantic_fidelity_certified': False}


async def save(parent, value, output):
    plan, original, reviewed, commands, revision = preview(parent, value)
    output = Path(output)
    output.mkdir(mode=0o700, exist_ok=False)
    write(output / 'plan.json', plan.model_dump(mode='json'))
    store = ChapterCheckpointStore(output / 'chapters.sqlite')
    store.path.chmod(0o600)
    store.save(original, expected_revision=0, request_id='attribution-plan:import')
    runtime = ChapterRuntime(store)
    for offset, command in enumerate(commands, start=1):
        kwargs = {**plan.identity.model_dump(), 'expected_revision': offset,
            'request_id': 'attribution-plan:' + command['action'],
            'action': command['action'], 'arguments': command['arguments']}
        actual = await runtime.execute(**kwargs)
        if actual != {'status': 'SUCCEEDED', 'revision': offset + 1, 'snapshot': command['snapshot']}:
            raise ValueError('ATTRIBUTION_PLAN_RUNTIME_RESULT_CHANGED')
        digest = sha(store.path)
        if await runtime.execute(**kwargs) != actual or sha(store.path) != digest:
            raise ValueError('ATTRIBUTION_PLAN_IDEMPOTENT_REPLAY_CHANGED')
        loaded, saved_revision = _load(ChapterCheckpointStore(store.path, read_only=True), plan.identity)
        if loaded.snapshot() != command['snapshot'] or saved_revision != offset + 1:
            raise ValueError('ATTRIBUTION_PLAN_RUNTIME_REOPEN_CHANGED')
    write(output / 'result.json', _result(plan, reviewed, commands, revision))
    write(output / 'receipt.json', {'kind': 'OFFLINE_ATTRIBUTION_SAVE', 'model_calls': 0,
        'files_sha256': {n: sha(output / n) for n in ('plan.json', 'chapters.sqlite', 'result.json')}})
    return verify_saved(parent, plan.model_dump(mode='json'), output)


def verify_saved(parent, value, output):
    plan, _, reviewed, commands, parent_revision = preview(parent, value)
    output = Path(output)
    names = {'plan.json', 'chapters.sqlite', 'result.json', 'receipt.json'}
    if ({p.name for p in output.iterdir()} != names or output.stat().st_mode & 0o777 != 0o700
            or any((output / n).stat().st_mode & 0o777 != 0o600 for n in names)):
        raise ValueError('ATTRIBUTION_PLAN_PRIVATE_FILES_REQUIRED')
    result = _result(plan, reviewed, commands, parent_revision)
    if (read(output / 'plan.json') != plan.model_dump(mode='json') or read(output / 'result.json') != result
            or read(output / 'receipt.json') != {'kind': 'OFFLINE_ATTRIBUTION_SAVE', 'model_calls': 0,
                'files_sha256': {n: sha(output / n) for n in ('plan.json', 'chapters.sqlite', 'result.json')}}):
        raise ValueError('ATTRIBUTION_PLAN_SAVED_RESULT_CHANGED')
    store = ChapterCheckpointStore(output / 'chapters.sqlite', read_only=True)
    loaded, revision = _load(store, plan.identity)
    if revision != result['revision'] or loaded.checkpoint() != reviewed.checkpoint():
        raise ValueError('ATTRIBUTION_PLAN_SAVED_CHECKPOINT_CHANGED')
    with store._connect() as db:
        rows = db.execute('SELECT request,digest,status,result FROM chapter_commands WHERE project=? AND run=?',
                          (plan.identity.project_id, plan.identity.run_id)).fetchall()
    expected = [('attribution-plan:' + c['action'], fingerprint({'source': plan.identity.source_sha256,
        'revision': i, 'command': {'action': c['action'], 'arguments': c['arguments']}}), 'SUCCEEDED',
        {'status': 'SUCCEEDED', 'revision': i + 1, 'snapshot': c['snapshot']})
        for i, c in enumerate(commands, start=1)]
    actual = [(request, digest, status, json.loads(raw)) for request, digest, status, raw in rows]
    if sorted(actual) != sorted(expected) or sha(parent) != plan.parent_file_sha256:
        raise ValueError('ATTRIBUTION_PLAN_COMMAND_HISTORY_CHANGED')
    return result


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
