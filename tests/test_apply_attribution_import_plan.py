"""Generic import plans: actual durable commands and preserved parent bytes."""
import json
import os
import sqlite3
from copy import deepcopy

import pytest

from packages.agent.chapter_analysis import fingerprint
from packages.agent.chapter_runtime import ChapterRuntime
from packages.agent.character_profile_review import profile_context
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts import apply_attribution_import_plan as subject
from tests.agent.test_context_bound_attribution_replay import prepared


@pytest.fixture(autouse=True)
def no_online(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError('NO_LIVE_PROVIDER_IN_IMPORT_PLAN_TESTS')
    monkeypatch.setattr('packages.infra.llm.DeepSeekProvider.__init__', forbidden)


async def inputs(tmp_path, *, profiles=False):
    run, replay = await prepared()
    if profiles:
        # A deterministic synthetic captured trait, not a personality inference.
        run._candidate.structure_review_snapshot.raw.characters[0].traits = ['局部状态']
        run._candidate.structure_core = run._candidate.structure_review_snapshot.normalized()
        run._candidate.story_structure = run._candidate.structure_core.structure.model_copy(deep=True)
        run._candidate_base = run._candidate.model_dump(mode='json')
        # Recreate capture after the pre-attribution source/core change.
        from tests.agent.test_context_bound_attribution_replay import captured
        replay = await captured(run)
    parent = tmp_path / 'parent.sqlite'
    ChapterCheckpointStore(parent).save(run, expected_revision=0, request_id='synthetic-parent')
    value = {'version': 1, 'parent_file_sha256': subject.sha(parent),
        'parent_checkpoint_sha256': fingerprint(run.checkpoint()),
        'identity': {k: run.snapshot()[k] for k in ('project_id', 'run_id', 'source_sha256')},
        'replay': replay}
    if profiles:
        _, _, imported, _, _ = subject.preview(parent, value)
        span = run._current_source()[0][0]
        value['profile_review'] = {'context_fingerprint': profile_context(imported._candidate.story_structure, [span]),
            'decisions': [{'character_id': 'char:book:0001', 'expected_trait': '局部状态',
                'action': 'REMOVE_FROM_GLOBAL_PROFILE', 'reviewer': 'AGENT',
                'reason': 'SYNTHETIC local state is not a global personality fact.',
                'citations': [{'span_id': span.id, 'quote': span.normalized_text}]}]}
    return parent, run, value


@pytest.mark.parametrize('profiles', [False, True])
async def test_save_runtime_reopen_command_idempotence_and_parent_preservation(tmp_path, profiles):
    parent, original, value = await inputs(tmp_path, profiles=profiles)
    before = parent.read_bytes()
    _, _, reviewed, _, _ = subject.preview(parent, value)
    output = tmp_path / 'imported'
    result = await subject.save(parent, value, output)
    assert result['status'] == 'IMPORTED_NOT_ACCEPTED' and result['model_calls'] == 0
    assert result['dialogue_lines'] == 1 and result['accepted_units'] == 1
    assert result['revision'] == (3 if profiles else 2)
    assert result['profile_decisions'] == int(profiles)
    assert not result['generated'] and not result['published']
    assert original.snapshot()['candidate']['dialogue_results'] == []
    assert subject.verify_saved(parent, value, output) == result
    loaded, revision = ChapterCheckpointStore(output / 'chapters.sqlite', read_only=True).load(
        project_id='book', run_id='run:book', expected_source_sha256=reviewed.snapshot()['source_sha256'])
    assert loaded.checkpoint() == reviewed.checkpoint() and revision == result['revision']
    assert parent.read_bytes() == before
    assert output.stat().st_mode & 0o777 == 0o700
    assert all(p.stat().st_mode & 0o777 == 0o600 for p in output.iterdir())
    with pytest.raises(FileExistsError):
        await subject.save(parent, value, output)


@pytest.mark.parametrize('damage', ['parent', 'checkpoint', 'identity', 'bool_version', 'paid_option',
    'context', 'request', 'capture', 'profile'])
async def test_invalid_plans_do_not_create_directory(tmp_path, damage):
    parent, _, value = await inputs(tmp_path, profiles=damage == 'profile')
    if damage == 'parent':
        value['parent_file_sha256'] = '0' * 64
    elif damage == 'checkpoint':
        value['parent_checkpoint_sha256'] = '0' * 64
    elif damage == 'identity':
        value['identity']['run_id'] = 'foreign'
    elif damage == 'bool_version':
        value['version'] = True
    elif damage == 'paid_option':
        value['provider'] = 'paid'
    elif damage == 'context':
        value['replay']['unit_context']['accepted_structure_sha256'] = '0' * 64
    elif damage == 'request':
        value['replay']['records'][0]['request']['messages'][1]['content'] = '{}'
    elif damage == 'capture':
        value['replay']['records'][0]['capture_json'] += ' '
    else:
        value['profile_review']['decisions'][0]['citations'][0]['quote'] = 'not source'
    before = parent.read_bytes()
    with pytest.raises(ValueError):
        await subject.save(parent, value, tmp_path / 'absent')
    assert not (tmp_path / 'absent').exists() and parent.read_bytes() == before


@pytest.mark.parametrize('damage', ['result', 'plan', 'receipt', 'command', 'database', 'permissions', 'extra'])
async def test_verify_saved_rederives_and_rejects_tampered_summaries(tmp_path, damage):
    parent, _, value = await inputs(tmp_path)
    output = tmp_path / 'imported'
    await subject.save(parent, value, output)
    if damage in {'result', 'plan', 'receipt'}:
        path = output / (damage + '.json')
        obj = subject.read(path)
        obj['fake_pass'] = True
        path.write_text(json.dumps(obj))
    elif damage == 'command':
        with sqlite3.connect(output / 'chapters.sqlite') as db:
            db.execute("UPDATE chapter_commands SET status='FAILED'")
    elif damage == 'database':
        with sqlite3.connect(output / 'chapters.sqlite') as db:
            db.execute('UPDATE chapter_checkpoints SET revision=99')
    elif damage == 'permissions':
        (output / 'plan.json').chmod(0o644)
    else:
        (output / 'extra').touch()
    if damage in {'result', 'command', 'database'}:
        receipt = subject.read(output / 'receipt.json')
        receipt['files_sha256'] = {n: subject.sha(output / n) for n in ('plan.json', 'chapters.sqlite', 'result.json')}
        (output / 'receipt.json').write_text(json.dumps(receipt))
    before = {p.name: p.read_bytes() for p in output.iterdir()}
    with pytest.raises(ValueError):
        subject.verify_saved(parent, value, output)
    assert {p.name: p.read_bytes() for p in output.iterdir()} == before


async def test_input_is_frozen_before_first_await(tmp_path, monkeypatch):
    parent, _, value = await inputs(tmp_path)
    original = deepcopy(value)
    actual = ChapterRuntime.execute

    async def mutate_then_execute(self, **kwargs):
        value['replay']['records'][0]['capture_json'] = 'tampered by caller during await'
        return await actual(self, **kwargs)

    monkeypatch.setattr(ChapterRuntime, 'execute', mutate_then_execute)
    output = tmp_path / 'imported'
    await subject.save(parent, value, output)
    assert subject.read(output / 'plan.json')['replay'] == subject.ImportPlan.model_validate(original).model_dump(mode='json')['replay']
    subject.verify_saved(parent, original, output)


@pytest.mark.skipif(os.environ.get('SECOND_UNIT_OFFLINE_REVIEW_EVIDENCE') != '1', reason='private second-unit evidence opt-in')
async def test_saved_real_second_unit_import_profiles_and_unchanged_parents():
    from scripts import prepare_natural_10k_second_unit_review as source
    parent, plan, summary, guards = source.prepare()
    assert summary['model_calls'] == 0 and summary['dialogue_lines'] == 25
    assert summary['profile_decisions'] == 13 and summary['remaining_global_traits'] == 0
    assert summary['accepted_units'] == 1 and summary['guarded_parent_files'] >= 140
    assert len(summary['next_identity_decisions']) == 7
    assert sum(target is not None for target in summary['next_identity_decisions'].values()) == 2
    assert not summary['identity_mapping_applied']
    before = {p.name: p.read_bytes() for p in source.OUTPUT.iterdir()}
    result = subject.verify_saved(parent, plan, source.OUTPUT)
    assert result['revision'] == 3 and result['pending_review_ids'] == []
    assert {p.name: p.read_bytes() for p in source.OUTPUT.iterdir()} == before
    source.check_guards(guards)
