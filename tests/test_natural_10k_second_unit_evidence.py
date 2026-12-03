"""Read-only real trial checks and an explicitly authored offline repair proposal.

This source-specific proposal is tested on a disposable Session; never a model
response, saved correction, new authorization or automatic semantic approval.
"""
import os
from copy import deepcopy

import pytest

from packages.agent.chapter_analysis import ChapterAnalysisSession, fingerprint
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts import run_natural_10k_second_unit as subject


@pytest.fixture(scope='module')
def evidence():
    if os.environ.get('NATURAL_10K_SECOND_UNIT_TRIAL_EVIDENCE') != '1':
        pytest.skip('opt-in private real second-unit trial')
    _, packet = subject.prepare()
    receipt = subject.inspect_saved(subject.OUTPUT, packet)
    run, revision = subject.load_store(ChapterCheckpointStore(subject.OUTPUT / 'chapters.sqlite', read_only=True), packet)
    assert revision == 2
    return run, packet, receipt


def test_real_one_call_settled_context_and_trace(evidence):
    run, packet, receipt = evidence
    snapshot = run.snapshot()
    assert receipt['budget']['new_attempts'] == receipt['budget']['settled_attempts'] == 1
    assert receipt['budget']['accounted_cny'] == 5.861092
    assert receipt['accepted_units'] == 1 and not receipt['candidate_accepted']
    candidate = snapshot['candidate']
    assert len(candidate['story_structure']['scenes']) == 3
    assert len(candidate['story_structure']['characters']) == 7
    assert candidate['dialogue_results'] == [] and candidate['structure_review_snapshot']
    trace, = candidate['call_traces']
    assert (trace['model'], trace['input_tokens'], trace['output_tokens']) == ('deepseek-flash', 7200, 2192)
    assert trace['latency_ms'] == 12850
    assert snapshot['context_receipts'][-1]['prompt_version'] == packet['request']['prompt_version']
    assert snapshot['context_receipts'][-1]['status'] == 'RETURNED'
    subject.check_guards(packet['guarded_sha256'])


def test_real_content_defects_are_retained_and_blocked(evidence):
    run, _, _ = evidence
    candidate = run.snapshot()['candidate']['story_structure']
    first = candidate['scenes'][0]
    landlord = next(c for c in candidate['characters'] if c['canonical_name'] == '房主人')
    assert first['location'] == 'S城连殳的书铺子客厅' and first['time_of_day'] == 'DAY'
    assert landlord['id'] in first['cast_ids']
    assert '连殳不介意' in candidate['scenes'][2]['beats'][2]
    assert '似乎并不介意' in run._spans[39].normalized_text
    assert sum(len(c['traits']) for c in candidate['characters']) == 13
    assert subject.read(subject.OUTPUT / 'STOP.json')['retry_allowed'] is False
    # Local IDs have different owners from the accepted project IDs.
    assert candidate['characters'][0]['canonical_name'] == '连殳'
    assert run.snapshot()['accepted_structure']['characters'][0]['canonical_name'] == '我'


def correction_proposal(run):
    """An A-authored source-range plan; no subparagraph or model-output invention."""
    current, _ = run._current_source()
    by_index = {s.paragraph_index: s for s in current}

    def cite(i):
        return {'span_id': by_index[i].id, 'quote': by_index[i].normalized_text}

    def part(start, end, summary, names, reason, *, location=None, cast_indices=None):
        # Antecedent quotations locate referents only; not current scene evidence.
        anchors = sorted({start, *(cast_indices or [])})
        return {'start_span_id': by_index[start].id, 'end_span_id': by_index[end].id,
            'summary': summary, 'location': location, 'boundary_reason': reason,
            'citations': [cite(i) for i in anchors],
            'cast': [{'name': name, 'citations': [cite(i) for i in anchors],
                      'antecedent_citations': [cite({20: 19, 31: 30, 36: 35}[start])]
                      if start in {20, 31, 36} else [],
                      'reason': '原文所述本段参与者；前文引文仅定位称呼，不将被谈及者列为在场。'} for name in names]}

    return {'scene_index': 0, 'end_scene_index': 2, 'reviewer': 'AGENT',
        'reason': '按完整原段区分混合叙事、当次访问、常态背景、另日争论与三月后谈话；来源区间不等于五个物理现场。',
        'parts': [
            part(19, 19, '冬初书铺相见、年底失业后常去访问和客厅相对吸烟在同段叙述。'
                 '保留时间层次，不指定一个统一现场地点或日夜。', ['我', '连殳'],
                 '同段包含不同时点，当前段落区间格式不能细分；与前单元吊慰有叙事切换，不自动继承场景。'),
            part(20, 29, '客厅相对吸烟后，四个孩子来访，其中大良、二良被叫到；连殳取出口琴，'
                 '孩子们随后争吵。主客谈及孩子的家庭，房主人未被写为在场；我想问单身原因但未开口。',
                 ['我', '连殳', '大良', '二良'], '续接第19段末的访问；拆开来源层次不表示又一次抵达客厅。',
                 location='客厅', cast_indices=[21, 22]),
            part(30, 30, by_index[30].normalized_text, [],
                 '常态来客和孩子的概述、听说三良患病的往事分别保留来源；不指认同时在场人物或统一时空。'),
            part(31, 35, '有一天，连殳与我争论孩子天性与环境；我用种子含有胚作比反驳。'
                 '连殳气忿后沉默吸烟，我在他取第三枝烟时离开。', ['我', '连殳'],
                 '有一天引出与背景概述区分的当次谈话；地点和日夜均未明确。', cast_indices=[32]),
            part(36, 50, '三月后在我的寓里酒后谈话；我对和解原因的解释只是推测。连殳谈起街上小孩的喊杀，'
                 '我后悔失言，他似乎并不介意。堂兄父子的过继意图和夺屋评价属于连殳所说，未写他们在场；'
                 '我提及那年丧礼，连殳另追忆父亲死后的夺屋往事。', ['我', '连殳'],
                 '三月之久与我的寓里有明确原文；不反推上一场一定在连殳客厅。', location='我的寓里')
        ]}


def test_source_bound_correction_proposal_replays_without_altering_trial(evidence):
    original, packet, _ = evidence
    before = deepcopy(original.checkpoint())
    revised = ChapterAnalysisSession.from_checkpoint(before)
    revised.review_scene_partition(expected_fingerprint=revised.snapshot()['fingerprint'],
                                  decision=correction_proposal(revised))
    after = revised.snapshot()
    story = after['candidate']['story_structure']
    ranges = [(int(scene['source_span_ids'][0].rsplit(':', 1)[1]),
               int(scene['source_span_ids'][-1].rsplit(':', 1)[1])) for scene in story['scenes']]
    assert ranges == [(19, 19), (20, 29), (30, 30), (31, 35), (36, 50)]
    assert len({sid for scene in story['scenes'] for sid in scene['source_span_ids']}) == 32
    assert [s['location'] for s in story['scenes']] == [None, '客厅', None, None, '我的寓里']
    assert all(s['time_of_day'] == 'UNKNOWN' for s in story['scenes'])
    assert story['scenes'][2]['cast_ids'] == []
    landlord = next(c['id'] for c in story['characters'] if c['canonical_name'] == '房主人')
    assert all(landlord not in scene['cast_ids'] for scene in story['scenes'])
    assert '似乎并不介意' in story['scenes'][-1]['summary']
    assert sum(len(c['traits']) for c in story['characters']) == 13  # Later review, not silently approved/removed.
    assert after['accepted_structure'] == original.snapshot()['accepted_structure']
    assert after['analysis_units']['accepted_units'] == 1 and after['candidate']['dialogue_results'] == []
    assert fingerprint(ChapterAnalysisSession.from_checkpoint(revised.checkpoint()).checkpoint()) == fingerprint(revised.checkpoint())
    assert original.checkpoint() == before
    subject.check_guards(packet['guarded_sha256'])


async def test_real_stopped_trial_cannot_construct_another_provider(evidence):
    _, packet, _ = evidence
    before = {p.name: subject.sha(p) for p in subject.OUTPUT.iterdir() if p.is_file()}

    def forbidden(*args):
        pytest.fail('REAL_TRIAL_IS_SINGLE_USE')

    with pytest.raises(ValueError, match='SECOND_UNIT_SINGLE_USE'):
        await subject.analyze(subject.OUTPUT, packet, factory=forbidden)
    assert before == {p.name: subject.sha(p) for p in subject.OUTPUT.iterdir() if p.is_file()}
