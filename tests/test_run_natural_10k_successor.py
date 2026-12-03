"""Synthetic engineering flow and budget guards; never literary/model evidence."""
import hashlib
import json

import pytest

from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts import prepare_natural_10k_successor as prep
from scripts import run_natural_10k_successor as runner


@pytest.fixture(autouse=True)
def synthetic_source_binding(monkeypatch):
    # Isolate synthetic input from the real literary source authorization.
    monkeypatch.setattr(prep, 'SOURCE_HASH', hashlib.sha256(workflow_source().encode()).hexdigest())


def authority(**updates):
    return {'version': 1, 'scope': 'NATURAL_10K_SUCCESSOR_20261129', 'granted': True,
            'source_file_sha256': prep.SOURCE_HASH, 'parent_ledger_sha256': prep.LEDGER_HASH,
            'carry_micro_cny': prep.CARRY, 'original_round_ceiling_micro_cny': runner.ROUND_CEILING,
            'cumulative_ceiling_micro_cny': runner.TOTAL_CEILING, 'first_failure_stop': True,
            'approval_text': 'SYNTHETIC TEST ONLY; not a human authorization',
            'max_new_requests': 40, 'additional_micro_cny_limit': 1000000,
            'pricing_checked': 'SYNTHETIC TEST ONLY', **updates}


@pytest.mark.parametrize('change', [None, {'granted': False}, {'version': True},
    {'source_file_sha256': 'wrong'}, {'parent_ledger_sha256': 'older'}, {'carry_micro_cny': 5395192},
    {'first_failure_stop': False}, {'max_new_requests': 41}, {'max_new_requests': True},
    {'additional_micro_cny_limit': 1000001}, {'additional_micro_cny_limit': 0},
    {'cumulative_ceiling_micro_cny': 20000000}, {'approval_text': ''}, {'pricing_checked': ''}])
def test_no_authority_or_changed_scope_stops_before_directory_creation(tmp_path, change):
    run, packet = prep.input_plan('甲走进门。')
    destination = tmp_path / 'live'
    with pytest.raises(ValueError, match='AUTHORIZATION_'):
        runner.initialize(destination, run, packet, None if change is None else authority(**change))
    assert not destination.exists()


def reserve(budget):
    return budget.reserve(model='deepseek-flash', messages=[{'role': 'user', 'content': 'test'}],
                          response_format={'type': 'json_object'})


def test_budget_counts_and_settlements_survive_reopen(tmp_path):
    path = tmp_path / 'budget.sqlite'
    budget = runner.TrialBudget(path, authority(max_new_requests=2))
    budget.create(prep.CARRY)
    first = reserve(budget)
    with pytest.raises(ValueError, match='UNSETTLED'):
        reserve(budget)
    budget.settle(first, 100, 20)
    assert budget.status()['accounted_cny'] == (prep.CARRY + 360) / 1000000
    reopened = runner.TrialBudget(path, authority(max_new_requests=2))
    reopened.settle(reserve(reopened), 100, 20)
    with pytest.raises(ValueError, match='REQUEST_LIMIT'):
        reserve(reopened)
    assert reopened.status()['new_attempts'] == 2
    assert reopened.status()['accounted_cny'] == (prep.CARRY + 720) / 1000000
    before = path.read_bytes()
    with pytest.raises(FileExistsError):
        reopened.create(prep.CARRY)
    assert path.read_bytes() == before


def test_budget_exhaustion_unknown_usage_and_parent_mutation(tmp_path):
    low = runner.TrialBudget(tmp_path / 'low.sqlite', authority(additional_micro_cny_limit=1))
    low.create(prep.CARRY)
    with pytest.raises(ValueError, match='BUDGET_EXHAUSTED'):
        reserve(low)
    assert low.status()['new_attempts'] == 0
    normal = runner.TrialBudget(tmp_path / 'normal.sqlite', authority())
    normal.create(prep.CARRY)
    normal.settle(reserve(normal), 0, 0)  # Missing usage is not a refund.
    with pytest.raises(ValueError, match='UNSETTLED'):
        normal.require_settled()
    with normal.connect() as db:
        db.execute('UPDATE budget SET carry=0')
    with pytest.raises(ValueError, match='LEDGER_CHANGED'):
        reserve(normal)


def test_reopening_with_larger_authority_cannot_expand_old_budget(tmp_path):
    path = tmp_path / 'limited.sqlite'
    limited = runner.TrialBudget(path, authority(max_new_requests=1, additional_micro_cny_limit=100000))
    limited.create(prep.CARRY)
    larger = runner.TrialBudget(path, authority())
    before = path.read_bytes()
    with pytest.raises(ValueError, match='FROZEN_AUTHORIZATION_CHANGED'):
        larger.require_settled()
    with pytest.raises(ValueError, match='FROZEN_AUTHORIZATION_CHANGED'):
        reserve(larger)
    assert path.read_bytes() == before


def test_initialize_rejects_wrong_source_before_creating_ledger(tmp_path):
    run, packet = prep.input_plan('不是绑定的样例。')
    with pytest.raises(ValueError, match='FRESH_SOURCE_PREPARATION_REQUIRED'):
        runner.initialize(tmp_path / 'wrong', run, packet, authority())
    assert not (tmp_path / 'wrong').exists()


@pytest.mark.asyncio
async def test_json_and_quote_repair_block_before_provider_or_charge():
    provider = object.__new__(runner.TrialProvider)  # No SDK/client/key construction.
    with pytest.raises(ValueError, match='QUOTE_REPAIR_NOT_AUTHORIZED'):
        await provider.generate_json(prompt_version='screenplay_quote_repair@v0.1')
    with pytest.raises(ValueError, match='JSON_REPAIR_NOT_AUTHORIZED'):
        await provider._generate_text(repaired=True)


def workflow_source():
    return '\n\n'.join(f'甲说：“这是第{i}轮。”' + '窗外树影摇动，甲站在门前。' * 7 for i in range(100))


class FakeProvider:
    """Invented single-location fixture; no inference about the literary sample."""
    def __init__(self, fail_scene=None):
        self.calls = []
        self.scene_calls = 0
        self.fail_scene = fail_scene

    def scene_resume_identity(self):
        return {'provider': 'SYNTHETIC_TEST_ONLY', 'model': 'deterministic-fixture'}

    async def close(self):
        pass

    async def generate_json(self, **kwargs):
        self.calls.append(kwargs)
        payload = json.loads(kwargs['messages'][-1]['content'])
        source = payload['source_spans']
        sid = source[0]['id']
        if kwargs['stage'] == 'EXTRACT_STRUCTURE':
            raw = {'characters': [{'mention': '甲', 'aliases': [], 'confidence': 0.6,
                                   'evidence_span_ids': [sid]}],
                   'scenes': [{'start_span_id': sid, 'end_span_id': source[-1]['id'],
                               'location': '门前', 'time_of_day': 'DAY', 'summary': '甲说话',
                               'cast_mentions': ['甲'], 'confidence': 0.95, 'evidence_span_ids': [sid]}],
                   'unresolved': []}
        elif kwargs['stage'] == 'ATTRIBUTE_DIALOGUE':
            raw = {'lines': [{'text': s['normalized_text'].split('“')[1].split('”')[0],
                             'span_ids': [s['id']], 'speaker_id': payload['cast'][0]['character_id'],
                             'speaker_type': 'CHARACTER', 'evidence_level': 'E1', 'confidence': 0.99,
                             'reasoning': '合成原文明示甲说'} for s in source]}
        else:
            assert kwargs['stage'] == 'ADAPT_SCENE'
            self.scene_calls += 1
            if self.scene_calls == self.fail_scene:
                raise ValueError('SYNTHETIC_GENERATION_FAILURE')
            raw = {'source_scene_id': payload['scene']['scene_id'], 'blocks': [
                {'block_type': 'SCENE_HEADING', 'text': '外景 - 门前 - 白天',
                 'source_span_ids': [s['id'] for s in source], 'transformation_type': 'PARAPHRASE'},
                *[{'block_type': 'DIALOGUE', 'line_id': d['line_id'], 'speaker_id': d['speaker_id'],
                   'text': d['text'], 'source_span_ids': d['source_span_ids'],
                   'confidence': d['confidence'], 'transformation_type': 'QUOTE'} for d in payload['dialogues']]]}
        return kwargs['response_model'].model_validate(raw)


def load(directory, packet):
    return ChapterCheckpointStore(directory / 'chapters.sqlite', read_only=True).load(
        project_id=prep.PROJECT, run_id=prep.RUN, expected_source_sha256=packet['source_sha256'])


async def analyze_all(directory, packet, fake):
    for unit in packet['analysis_units']:
        _, revision = load(directory, packet)
        async def issue(action, arguments=None):
            nonlocal revision
            result = await runner.command(directory, packet, action=action, revision=revision,
                arguments=arguments or {}, factory=lambda *args: fake)
            assert result['status'] == 'SUCCEEDED'
            revision = result['revision']
            return load(directory, packet)[0].snapshot()
        pending = await issue('analyze')
        assert pending['candidate']['structure_review_snapshot'] is not None
        cid = pending['candidate']['pending_review_ids'][0]
        await issue('review_structure', {'review_id': cid})
        ready = await issue('continue')
        assert len(fake.calls) == 2 * (unit['part_index'] + 1)
        char_id = ready['candidate']['story_structure']['characters'][0]['id']
        accepted = await issue('accept', {'decisions': {char_id: None if unit['part_index'] == 0 else char_id}})
        assert accepted['analysis_units']['accepted_units'] == unit['part_index'] + 1
        assert not accepted['publication_allowed']


@pytest.mark.asyncio
@pytest.mark.parametrize('fail_scene', [None, 2])
async def test_ten_thousand_character_pipeline_reopens_every_command_and_fails_closed(tmp_path, fail_scene):
    run, packet = prep.input_plan(workflow_source())
    assert packet['non_whitespace_characters'] >= 10000
    assert len(packet['analysis_units']) >= 5
    directory = tmp_path / 'synthetic-live'
    runner.initialize(directory, run, packet, authority())
    fake = FakeProvider(fail_scene=fail_scene)
    await analyze_all(directory, packet, fake)
    session, revision = load(directory, packet)
    structure = session.snapshot()['accepted_structure']
    assert session.snapshot()['status'] == 'COMPLETE_ANALYSIS'
    assert [sid for s in structure['scenes'] for sid in s['source_span_ids']] == [s.id for s in run._spans]
    assert len(structure['characters']) == 1 and len(structure['dialogues']) == 100
    # Later unit prompts receive bounded prior context, never future paragraphs as evidence.
    later = json.loads(fake.calls[2]['messages'][1]['content'])
    assert later['prior_chapter_context']['source_excerpts']
    assert not {s['id'] for s in later['source_spans']} & {
        s['span_id'] for s in later['prior_chapter_context']['source_excerpts']}
    result = await runner.command(directory, packet, action='generate', revision=revision,
        arguments={'target_format': 'short_drama'}, factory=lambda *args: fake)
    reopened, _ = load(directory, packet)
    candidate = reopened.generation_result()['candidate']
    if fail_scene is None:
        assert result['status'] == 'SUCCEEDED'
        assert candidate['validation']['passed']
        assert len(candidate['screenplay']['scenes']) == len(packet['analysis_units'])
        dialogues = [b for s in candidate['screenplay']['scenes'] for b in s['blocks'] if b['block_type'] == 'DIALOGUE']
        assert [d['text'] for d in dialogues] == [f'这是第{i}轮。' for i in range(100)]
        assert len(candidate['rolebooks']) == 1
        assert len(fake.calls) == len(packet['analysis_units']) * 3
        assert not (directory / 'STOP.json').exists()
    else:
        assert result['status'] == 'FAILED' and candidate is None
        assert fake.scene_calls == 2
        before = len(fake.calls)
        with pytest.raises(ValueError, match='TRIAL_STOPPED'):
            await runner.command(directory, packet, action='generate', revision=result['revision'],
                arguments={'target_format': 'short_drama', 'retry': True}, factory=lambda *args: fake)
        assert len(fake.calls) == before
    assert not reopened.snapshot()['publication_allowed']
    assert runner.TrialBudget(directory / 'budget.sqlite', authority()).status()['new_attempts'] == 0


@pytest.mark.asyncio
@pytest.mark.parametrize('block', ['pending', 'interrupted', 'plan', 'revision', 'premature_accept', 'stop'])
async def test_blockers_never_construct_provider(tmp_path, block):
    run, packet = prep.input_plan(workflow_source())
    directory = tmp_path / 'blocked'
    runner.initialize(directory, run, packet, authority())
    action, revision, args = 'analyze', 1, {}
    if block == 'pending':
        reserve(runner.TrialBudget(directory / 'budget.sqlite', authority()))
    elif block == 'interrupted':
        runner.write(directory / 'started-step-1-analyze.json', {'action': 'analyze'})
    elif block == 'plan':
        frozen = prep.read(directory / 'plan.json')
        frozen['publication_allowed'] = True
        (directory / 'plan.json').write_text(json.dumps(frozen))
    elif block == 'revision':
        revision = 2
    elif block == 'premature_accept':
        action, args = 'accept', {'decisions': {}}
    else:
        runner.stop(directory, 'CONTENT_REVIEW_FAILED')
        before = (directory / 'STOP.json').read_bytes()
        runner.stop(directory, 'DIFFERENT_REASON')
        assert (directory / 'STOP.json').read_bytes() == before
    def forbidden(*args):
        raise AssertionError('MODEL_MUST_NOT_BE_CONSTRUCTED')
    if block == 'premature_accept':
        result = await runner.command(directory, packet, action=action, revision=revision,
                                      arguments=args, factory=forbidden)
        assert result['status'] == 'FAILED'
        assert (directory / 'STOP.json').exists()
    else:
        with pytest.raises(ValueError):
            await runner.command(directory, packet, action=action, revision=revision,
                                 arguments=args, factory=forbidden)
    assert load(directory, packet)[0].generation_result() is None
