"""Generic offline plan saves; no online client or sample-specific production rules."""
import json
import os
import sqlite3
from copy import deepcopy
from pathlib import Path

import pytest

from packages.agent.chapter_analysis import ChapterAnalysisSession, fingerprint
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts import apply_structure_source_plan as subject
from tests.agent.test_structure_source_runtime import Provider, packet, session
from tests.test_structure_source_checks import Responses


@pytest.fixture(autouse=True)
def forbid_live_provider(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError('NO_LIVE_MODEL_IN_OFFLINE_PLAN_TESTS')
    monkeypatch.setattr('packages.infra.llm.DeepSeekProvider.__init__', forbidden)


async def inputs(tmp_path, *, correction=False):
    text = '林夏在书房等候。她似乎并不介意。林夏说：“房东还没来。”'
    run = session(texts=[text, '后来，林夏仍在书房。']) if correction else session()

    class BadBoth(Responses):
        async def generate_json(self, **kwargs):
            raw = await super().generate_json(**kwargs)
            spans = json.loads(kwargs['messages'][1]['content'])['source_spans']
            raw.scenes[0].end_span_id = spans[-1]['id']
            raw.scenes[0].evidence_span_ids = [s['id'] for s in spans]
            return raw

    await run.analyze_next(BadBoth(['bad']) if correction else Provider())
    parent = tmp_path / 'parent.sqlite'
    ChapterCheckpointStore(parent).save(run, expected_revision=0, request_id='synthetic-import')
    clone = ChapterAnalysisSession.from_checkpoint(run.checkpoint())
    decision = None
    if correction:
        span = clone._current_source()[0][0]
        cite = {'span_id': span.id, 'quote': span.normalized_text}
        decision = {'scene_index': 0, 'reviewer': 'AGENT', 'reason': '以原文当前地点与未到场说明修正结构，不删原文事件。',
            'parts': [{'start_span_id': span.id, 'end_span_id': span.id, 'location': '书房',
                'summary': '林夏在书房等候，她似乎并不介意；林夏说房东还没来。',
                'boundary_reason': '原文只给出当前书房现场，没有日夜依据。', 'citations': [cite],
                'cast': [{'name': '林夏', 'citations': [cite], 'reason': '原文明确林夏在书房等候并说话。'}]}]}
        last = clone._current_source()[0][-1]
        last_cite = {'span_id': last.id, 'quote': last.normalized_text}
        decision['parts'].append({'start_span_id': last.id, 'end_span_id': last.id, 'location': '书房',
            'summary': last.normalized_text, 'boundary_reason': '原文后来续段，不杜撰移动地点。',
            'citations': [last_cite], 'cast': [{'name': '林夏', 'citations': [last_cite],
                                            'reason': '原文明示林夏仍在书房。'}]})
        clone.review_scene_partition(expected_fingerprint=clone.snapshot()['fingerprint'], decision=decision)
    plan = {'version': 1, 'parent_file_sha256': subject.sha(parent),
        'parent_checkpoint_sha256': fingerprint(run.checkpoint()),
        'identity': {k: run.snapshot()[k] for k in ('project_id', 'run_id', 'source_sha256')},
        'partition_decision': decision, 'source_review': packet(clone)}
    return parent, run, plan


@pytest.mark.parametrize('correction', [False, True])
async def test_preview_save_restore_idempotency_preserves_parent_and_other_data(tmp_path, correction):
    parent, run, plan = await inputs(tmp_path, correction=correction)
    before = parent.read_bytes()
    parsed, original, reviewed, commands, revision = subject.preview(parent, plan)
    assert revision == 1 and original.checkpoint() == run.checkpoint()
    assert len(commands) == (2 if correction else 1)
    assert parent.read_bytes() == before
    output = tmp_path / 'output'
    result = await subject.save(parent, plan, output)
    assert result['model_calls'] == 0 and result['remaining_risk_ids'] == []
    assert result['revision'] == (3 if correction else 2)
    assert not result['generated'] and not result['semantic_fidelity_certified']
    assert output.stat().st_mode & 0o777 == 0o700
    assert all(p.stat().st_mode & 0o777 == 0o600 for p in output.iterdir())
    assert subject.verify_saved(parent, parsed.model_dump(mode='json'), output) == result
    loaded, _ = ChapterCheckpointStore(output / 'chapters.sqlite', read_only=True).load(
        project_id=plan['identity']['project_id'], run_id=plan['identity']['run_id'],
        expected_source_sha256=plan['identity']['source_sha256'])
    assert loaded.checkpoint() == reviewed.checkpoint()
    assert loaded.snapshot()['candidate']['dialogue_results'] == []
    assert loaded.snapshot()['candidate']['call_traces'] == run.snapshot()['candidate']['call_traces']
    with pytest.raises(FileExistsError):
        await subject.save(parent, plan, output)
    assert parent.read_bytes() == before


@pytest.mark.parametrize('damage', ['version_bool', 'parent', 'checkpoint', 'identity', 'context',
    'missing', 'duplicate', 'quote', 'paid_extra', 'partition', 'unreviewed_true_error'])
async def test_bad_plan_never_creates_output_or_changes_parent(tmp_path, damage):
    parent, run, plan = await inputs(tmp_path, correction=damage in {'partition', 'unreviewed_true_error'})
    if damage == 'version_bool':
        plan['version'] = True
    elif damage == 'parent':
        plan['parent_file_sha256'] = '0' * 64
    elif damage == 'checkpoint':
        plan['parent_checkpoint_sha256'] = '0' * 64
    elif damage == 'identity':
        plan['identity']['project_id'] = 'foreign'
    elif damage == 'context':
        plan['source_review']['context_sha256'] = '0' * 64
    elif damage == 'missing':
        plan['source_review']['decisions'] = []
    elif damage == 'duplicate':
        plan['source_review']['decisions'] *= 2
    elif damage == 'quote':
        plan['source_review']['decisions'][0]['citations'][0]['quote'] = '不存在的来源文字'
    elif damage == 'paid_extra':
        plan['provider'] = 'online'
    elif damage == 'partition':
        plan['partition_decision']['parts'][0]['location'] = '不存在的地点'
    else:
        plan['partition_decision'] = None  # Empty decisions from a repaired structure cannot clear original risks.
    before = parent.read_bytes()
    with pytest.raises(ValueError):
        await subject.save(parent, plan, tmp_path / 'must-not-exist')
    assert not (tmp_path / 'must-not-exist').exists()
    assert parent.read_bytes() == before and run.snapshot()['candidate']['dialogue_results'] == []


@pytest.mark.parametrize('damage', ['result', 'receipt', 'plan', 'permission', 'extra', 'command', 'database'])
async def test_saved_verifier_rederives_from_parent_and_rejects_tampering(tmp_path, damage):
    parent, _, plan = await inputs(tmp_path)
    output = tmp_path / 'output'
    await subject.save(parent, plan, output)
    if damage in {'result', 'receipt', 'plan'}:
        target = output / (damage + '.json')
        value = json.loads(target.read_text())
        value['fake_pass'] = True
        target.write_text(json.dumps(value))
    elif damage == 'permission':
        (output / 'plan.json').chmod(0o644)
    elif damage == 'extra':
        (output / 'extra.txt').touch()
    elif damage == 'command':
        with sqlite3.connect(output / 'chapters.sqlite') as db:
            db.execute("UPDATE chapter_commands SET status='FAILED'")
    else:
        with sqlite3.connect(output / 'chapters.sqlite') as db:
            db.execute('UPDATE chapter_checkpoints SET revision=99')
    if damage in {'result', 'command', 'database'}:
        # Recompute outer file digests; independently reconstructed content/commands must still reject.
        receipt = subject.read(output / 'receipt.json')
        receipt['files_sha256'] = {name: subject.sha(output / name)
            for name in ('plan.json', 'result.json', 'chapters.sqlite')}
        (output / 'receipt.json').write_text(json.dumps(receipt))
    before = {p.name: p.read_bytes() for p in output.iterdir()}
    with pytest.raises(ValueError):
        subject.verify_saved(parent, plan, output)
    assert {p.name: p.read_bytes() for p in output.iterdir()} == before


async def test_parent_changes_during_preview_rejected_and_cli_default_is_readonly(tmp_path, monkeypatch, capsys):
    parent, _, plan = await inputs(tmp_path)
    actual_sha = subject.sha
    calls = 0

    def changed(path):
        nonlocal calls
        if Path(path) == parent:
            calls += 1
            if calls > 1:
                return '0' * 64
        return actual_sha(path)

    monkeypatch.setattr(subject, 'sha', changed)
    with pytest.raises(ValueError, match='PARENT_CHANGED_DURING_PREVIEW'):
        subject.preview(parent, plan)
    monkeypatch.setattr(subject, 'sha', actual_sha)
    plan_path = tmp_path / 'plan.json'
    plan_path.write_text(json.dumps(plan))
    before = parent.read_bytes()
    subject.main(['--parent', str(parent), '--plan', str(plan_path)])
    assert json.loads(capsys.readouterr().out)['model_calls'] == 0
    assert parent.read_bytes() == before
    assert len(list(tmp_path.iterdir())) == 2


async def test_async_caller_cannot_mutate_the_captured_plan(tmp_path, monkeypatch):
    parent, _, plan = await inputs(tmp_path)
    original = deepcopy(plan)
    execute = subject.ChapterRuntime.execute

    async def mutate(*args, **kwargs):
        plan['source_review']['decisions'][0]['reason'] = '调用中更改不应进入已捕获的审核方案。'
        return await execute(*args, **kwargs)

    monkeypatch.setattr(subject.ChapterRuntime, 'execute', mutate)
    output = tmp_path / 'output'
    await subject.save(parent, plan, output)
    assert subject.read(output / 'plan.json') == original
    assert subject.verify_saved(parent, original, output)['model_calls'] == 0


async def test_new_time_condition_is_preserved_without_changing_legacy_null_fields(tmp_path):
    from tests.agent.test_required_narrative_review import setup_review

    run, _, annotation, review = await setup_review()
    parent = tmp_path / 'parent.sqlite'
    ChapterCheckpointStore(parent).save(run, expected_revision=0, request_id='conditional-parent')
    plan = {'version': 1, 'parent_file_sha256': subject.sha(parent),
        'parent_checkpoint_sha256': fingerprint(run.checkpoint()),
        'identity': {k: run.snapshot()[k] for k in ('project_id', 'run_id', 'source_sha256')},
        'partition_decision': None, 'source_review': review}
    original = deepcopy(plan)
    output = tmp_path / 'conditional'
    await subject.save(parent, plan, output)
    saved = subject.read(output / 'plan.json')
    assert saved == original and 'partition_decision' in saved and saved['partition_decision'] is None
    assert saved['source_review']['decisions'][0]['required_narrative_review'] == annotation
    assert subject.verify_saved(parent, original, output)['model_calls'] == 0
    restored, _ = ChapterCheckpointStore(output / 'chapters.sqlite', read_only=True).load(
        project_id=plan['identity']['project_id'], run_id=plan['identity']['run_id'],
        expected_source_sha256=plan['identity']['source_sha256'])
    required = restored.snapshot()['structure_source_reviews'][0]['receipt']['review']['decisions'][0]
    assert required['required_narrative_review'] == annotation


def test_real_saved_plan_roundtrip_and_residual_dispositions_are_source_bound():
    if os.environ.get('OFFLINE_SOURCE_PLAN_REAL_EVIDENCE') != '1':
        pytest.skip('opt-in saved real candidate; no online requests')
    directory = Path('data/real_acceptance/natural-10k-unit1-source-reviewed-20261130')
    parent = Path('data/real_acceptance/structure-source-runtime-20261130/chapters.sqlite')
    plan = subject.read(directory / 'plan.json')
    result = subject.verify_saved(parent, plan, directory)
    assert result['remaining_risk_ids'] == [] and result['lexical_risks_retained'] == 3
    _, original, reviewed, _, _ = subject.preview(parent, plan)
    snapshot = reviewed.snapshot()
    assert snapshot['analysis_units']['accepted_units'] == 1
    assert snapshot['candidate']['dialogue_results'] == []
    before = original.snapshot()['candidate']['story_structure']
    after = snapshot['candidate']['story_structure']
    assert before['characters'] == after['characters']
    assert sum(len(c['traits']) for c in after['characters']) == 13
    assert [(s['source_span_ids'][0].rsplit(':', 1)[1], s['source_span_ids'][-1].rsplit(':', 1)[1])
            for s in after['scenes']] == [('19', '19'), ('20', '29'), ('30', '30'), ('31', '35'), ('36', '50')]
    landlord = next(c['id'] for c in after['characters'] if c['canonical_name'] == '房主人')
    assert all(landlord not in s['cast_ids'] for s in after['scenes'])
    assert all(s['time_of_day'] == 'UNKNOWN' for s in after['scenes'])
    assert [s['location'] for s in after['scenes']] == [None, '客厅', None, None, '我的寓里']
    assert '似乎并不介意' in after['scenes'][-1]['summary']
    assert {r['code'] for r in snapshot['structure_source_checks']['current']['report']['risks']} == {
        'CAST_ONLY_IN_QUOTES', 'CAST_LITERAL_ANCHOR_MISSING'}
    restored = ChapterAnalysisSession.from_checkpoint(reviewed.checkpoint())
    assert restored.snapshot() == snapshot
    with pytest.raises(ValueError, match='LEGACY_SOURCE_CHECKS_REQUIRE_INDEPENDENT_REVIEW'):
        restored.accept_current({c['id']: None for c in after['characters']},
                                expected_fingerprint=restored.snapshot()['fingerprint'])
    assert restored.snapshot() == snapshot  # No fake attribution or acceptance to advance the counter.
