"""Free source narrative review + one explicitly authorized second-unit acceptance.

Default memory preview; output is an independent copy with actual Runtime accept.
No Provider, generation, publication, paid retry or next-unit analysis options.
"""
from __future__ import annotations

import argparse
import asyncio
import json
from copy import deepcopy
from pathlib import Path

from packages.agent.chapter_analysis import ChapterAnalysisSession, fingerprint
from packages.agent.chapter_runtime import ChapterRuntime
from packages.agent.narrative_layer_review import (
    build_reviewed_messages,
    narrative_context_fingerprint,
    prepare_reviews,
    request_fingerprint,
    validate_narrative_review,
)
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts import prepare_natural_10k_second_unit_review as parent
from scripts.prepare_kong_yiji_generation import split_paragraph
from scripts.run_last_ferry import write

ROOT = parent.ROOT
PARENT_REPORT = ROOT / 'notes/reviews/A_NATURAL_10K_SECOND_UNIT_OFFLINE_IMPORT_2026-11-30.json'
PARENT_REPORT_SHA = '8f24f16b5537738e9d90bfe96ddde506d5f5c430ad60fd07c41240f08183d8bb'
PARENT_CHECKPOINT = 'e4c47b115800dbdc5a2d33d82f641067d747d069f90b48704a132279251ec47a'
OUTPUT = ROOT / 'data/real_acceptance/natural-10k-unit1-accepted-20261130'
TARGET = 'screenplay'
sha, read = parent.sha, parent.read

# Explicit readings of this fixed source. Not a generic literary classifier.
SEGMENTS = {
    19: [('MEMORY', ''), ('BACKGROUND', '从此，我便常常访问连殳去。'),
         ('REPORTED_EVENT', '二则，因为听人说，'), ('BACKGROUND', '但是世事升沉无定，'),
         ('CURRENT_EVENT', '他便接见了。'), ('BACKGROUND', '两间连通的客厅，'),
         ('REPORTED_EVENT', '大家虽说他是一个可怕的'), ('BACKGROUND', '架上却不很有新书。'),
         ('CURRENT_EVENT', '但套话一说就完，'), ('BACKGROUND', '逐渐沉闷起来。'),
         ('CURRENT_EVENT', '我只见他很快地吸完一枝烟，')],
    20: [('CURRENT_EVENT', '')],
    21: [('CURRENT_EVENT', ''), ('BACKGROUND', '但也还觉得沉闷。'), ('INTENTION', '我正想走时，'),
         ('CURRENT_EVENT', '门外一阵喧嚷和脚步声，'), ('BACKGROUND', '大的八九岁，'),
         ('CURRENT_EVENT', '但是连殳的眼里却即刻发出欢喜的光来了，')],
    22: [('CURRENT_EVENT', '')],
    23: [('CURRENT_EVENT', '')],
    24: [('CURRENT_EVENT', '')],
    25: [('CURRENT_EVENT', '')],
    26: [('REPORTED_EVENT', '')],
    27: [('CURRENT_EVENT', '')],
    28: [('REPORTED_EVENT', ''), ('CURRENT_EVENT', '他说著，冷冷地微笑了。')],
    29: [('INTENTION', '')],
    30: [('BACKGROUND', ''), ('REPORTED_EVENT', '听说有一回，')],
    31: [('CURRENT_EVENT', ''), ('BACKGROUND', '他似乎也觉得我有些不耐烦了，'),
         ('CURRENT_EVENT', '有一天特地乘机对我说。')],
    32: [('CURRENT_EVENT', '')],
    33: [('CURRENT_EVENT', '')],
    34: [('CURRENT_EVENT', ''), ('BACKGROUND', '我因为闲著无事，')],
    35: [('CURRENT_EVENT', ''), ('BACKGROUND', '我也猜不出他是无话可说呢，还是不屑辩。'),
         ('CURRENT_EVENT', '但见他又显出')],
    36: [('BACKGROUND', ''), ('CURRENT_EVENT', '其时是在我的寓里的酒后，'),
         ('BACKGROUND', '他似乎微露悲哀模样，'), ('CURRENT_EVENT', '半仰著头道：')],
    37: [('MEMORY', '')],
    38: [('CURRENT_EVENT', '')],
    39: [('BACKGROUND', ''), ('CURRENT_EVENT', '只竭力地喝酒，')],
    40: [('CURRENT_EVENT', '')],
    41: [('CURRENT_EVENT', ''), ('REPORTED_EVENT', '我的寓里正有')],
    42: [('CURRENT_EVENT', '')],
    43: [('REPORTED_EVENT', '')],
    44: [('CURRENT_EVENT', '')],
    45: [('REPORTED_EVENT', '')],
    46: [('CURRENT_EVENT', '')],
    47: [('REPORTED_EVENT', '')],
    48: [('BACKGROUND', ''), ('CURRENT_EVENT', '但我还慰解他说：')],
    49: [('CURRENT_EVENT', ''), ('MEMORY', '譬如，你那年大哭的时候，')],
    50: [('MEMORY', ''), ('CURRENT_EVENT', '他两眼向上凝视，'),
         ('BACKGROUND', '仿佛要在空中寻出那时的情景来。')],
}
REASONS = [
    ('第19段混合冬初书铺相遇、年底失业、常态探访、听说他亲近失意者与当次客厅动作。'
     '书铺与客厅不合并地点，不猜日夜。新党为他人标签，沉闷/已知失业为非口播背景；'
     '相对、吸完烟和丢烟蒂是原有动作，不能用新皱眉、叹气或灯光代替。原句的特殊文字也不擅校改。'),
    ('20至29段是当次接续发言与孩子来访。想走/想问但没开口仅为意图，不能提前离开或造问句。'
     '儿童外貌和大小是描述，不能按群体动作猜出另两名孩子姓名。26/28段是连殳正在说出的家庭信息，'
     'REPORTED_EVENT只约束所述家庭事件，不撤销这两句当前对白；大概与罢保留。孩子祖母不是前篇已故祖母。'),
    ('第30段为熟悉之后的常态背景；新青年的自称是标签不是独立完整对白，螃蟹为比喻不生成动物。'
     '三良患病、轻症及被祖母传作笑柄来自听说有一回，不当成本次发生，也不让未在场者突然出现。'),
    ('31至35段有一天的争论与吸烟离开不能由前段常态硬推同一时点。孩子天真与坏根苗是双方论点，'
     '不作为系统裁定；种子是比喻，不表演生长事件。看佛经为阶段解释，猜不出对方原因保持未知。'
     '四句原话逐条保留，后台说明不改口播或内心独白。'),
    ('36至50段三月后在我的寓里酒后谈话；和解原因只是我推测，似乎微露悲哀/并不介意不变心理事实。'
     '37段街上小孩及43/45/47段堂兄父子等是当前对白所述回忆/转述，不让这些人到本场，不另造杀的发言。'
     '这些MEMORY/REPORTED_EVENT标注不撤销或改写当前14条话语片段。49段仅说那年大哭，50段明说父亲死后，'
     '不能因围劝措辞相似合并成同一往事。凝视向上保留原动作，仿佛寻出情景不生成幻象或确认心理。'),
]


def build_reviews(story, spans):
    if ([s.paragraph_index for s in spans] != list(SEGMENTS)
            or len(story.scenes) != 5
            or [sid for scene in story.scenes for sid in scene.source_span_ids] != [s.id for s in spans]):
        raise ValueError('SECOND_UNIT_NARRATIVE_SCOPE_CHANGED')
    paragraphs = {s.id: split_paragraph(s, SEGMENTS[s.paragraph_index]) for s in spans}
    result = {}
    for scene, reason in zip(story.scenes, REASONS, strict=True):
        source = [s for s in spans if s.id in scene.source_span_ids]
        review = {'context_fingerprint': narrative_context_fingerprint(scene, source),
            'paragraphs': [paragraphs[s.id] for s in source], 'reviewer': 'AGENT', 'reason': reason}
        if not any(d.scene_id == scene.id for d in story.dialogues):
            review['presentation'] = 'LABELED_PROSE_V1'
        if validate_narrative_review(scene, source, review)['coverage'] != 'FULL_SCENE':
            raise ValueError('SECOND_UNIT_FULL_NARRATIVE_COVERAGE_REQUIRED')
        result[scene.id] = review
    return result


def inventory(story, spans, reviews):
    if list(reviews) != [s.id for s in story.scenes]:
        raise ValueError('ACCEPTANCE_EXACT_NARRATIVE_SCENES_REQUIRED')
    copied, bindings = prepare_reviews(story, spans, TARGET, reviews)
    requests = []
    for scene in story.scenes:
        source = [s for s in spans if s.id in scene.source_span_ids]
        checked = validate_narrative_review(scene, source, copied[scene.id])
        if checked['coverage'] != 'FULL_SCENE' or checked['unreviewed_span_ids']:
            raise ValueError('ACCEPTANCE_FULL_NARRATIVE_COVERAGE_REQUIRED')
        lines = [d for d in story.dialogues if d.scene_id == scene.id]
        messages = build_reviewed_messages(scene, [c for c in story.characters if c.id in scene.cast_ids],
            lines, source, target_format=TARGET, review=copied[scene.id])
        payload = json.loads(messages[1]['content'])
        if (request_fingerprint(messages) != bindings[scene.id]
                or [(d['line_id'], d['speaker_id'], d['text']) for d in payload['dialogues']]
                != [(d.id, d.speaker_id, d.text) for d in lines]
                or payload['source_spans'] != [
                    {'id': s.id, 'chapter_index': s.chapter_index, 'paragraph_index': s.paragraph_index,
                     'normalized_text': s.normalized_text} for s in source]):
            raise ValueError('ACCEPTANCE_GENERATION_INPUT_CHANGED')
        requests.append({'scene_id': scene.id, 'binding': bindings[scene.id], 'messages': messages,
            'line_ids': [d.id for d in lines], 'source_span_ids': list(scene.source_span_ids)})
    return requests


def rebind_reviews(before, after, spans, reviews, scene_map):
    if set(scene_map) != {s.id for s in before.scenes} or len(set(scene_map.values())) != len(scene_map):
        raise ValueError('ACCEPTANCE_EXACT_SCENE_MAP_REQUIRED')
    result = {}
    for scene in before.scenes:
        source = [s for s in spans if s.id in scene.source_span_ids]
        validate_narrative_review(scene, source, reviews[scene.id])
        target = next(s for s in after.scenes if s.id == scene_map[scene.id])
        if target.source_span_ids != scene.source_span_ids:
            raise ValueError('ACCEPTANCE_NARRATIVE_REBIND_SOURCE_CHANGED')
        review = deepcopy(reviews[scene.id])
        review['context_fingerprint'] = narrative_context_fingerprint(target, source)
        validate_narrative_review(target, source, review)
        result[target.id] = review
    return result


def load_parent():
    parent.check_guards({PARENT_REPORT.relative_to(ROOT).as_posix(): PARENT_REPORT_SHA})
    report = read(PARENT_REPORT)
    directory = ROOT / report['saved_evidence']['directory']
    root, plan, summary, guards = parent.prepare()
    parent.importer.verify_saved(root, plan, directory)
    guards = {**guards, PARENT_REPORT.relative_to(ROOT).as_posix(): PARENT_REPORT_SHA,
        **{(directory / n).relative_to(ROOT).as_posix(): d for n, d in report['saved_evidence']['files_sha256'].items()}}
    parent.check_guards(guards)
    identity = plan['identity']
    run, revision = ChapterCheckpointStore(directory / 'chapters.sqlite', read_only=True).load(
        project_id=identity['project_id'], run_id=identity['run_id'], expected_source_sha256=identity['source_sha256'])
    if (revision != 3 or fingerprint(run.checkpoint()) != PARENT_CHECKPOINT
            or len(run.snapshot()['receipts']) != 1 or run.snapshot()['error']
            or run._candidate.pending_review_ids or run.generation_result() is not None):
        raise ValueError('SECOND_UNIT_NARRATIVE_PARENT_CHANGED')
    return run, summary['next_identity_decisions'], guards


def prepare():
    original, decisions, guards = load_parent()
    original_checkpoint = original.checkpoint()
    run = ChapterAnalysisSession.from_checkpoint(original_checkpoint)
    local = run._candidate.story_structure.model_copy(deep=True)
    spans = run._current_source()[0]
    reviews = build_reviews(local, spans)
    local_requests = inventory(local, spans, reviews)
    if ([len(r['line_ids']) for r in local_requests] != [0, 7, 0, 4, 14]
            or [bool(r.get('presentation')) for r in reviews.values()] != [True, False, True, False, False]):
        raise ValueError('SECOND_UNIT_DIALOGUE_AND_PROSE_SCOPE_CHANGED')
    # Explicit AGENT structural acceptance in a detached memory clone only.
    run.accept_current(decisions, expected_fingerprint=run.snapshot()['fingerprint'])
    after = run.snapshot()
    receipt = after['receipts'][-1]
    if (len(after['receipts']) != 2 or after['analysis_units']['current_unit_index'] != 2
            or after['candidate'] is not None or after['publication_allowed']
            or run.generation_result() is not None or run._generation_attempted):
        raise ValueError('ONLY_ONE_MORE_UNIT_ACCEPTANCE_ALLOWED')
    canonical = rebind_reviews(local, run._accepted, spans, reviews, receipt['id_maps']['scenes'])
    first = read(ROOT / 'data/real_acceptance/natural-10k-unit0-offline-review-20261129/preparation.json')
    all_reviews = {**first['generation_previews']['reviews'], **canonical}
    all_requests = inventory(run._accepted, run._spans, all_reviews)
    old_requests = first['generation_previews']['requests']
    if ([r['binding'] for r in all_requests[:7]] != [r['binding'] for r in old_requests]
            or [r['messages'] for r in all_requests[:7]] != [r['messages'] for r in old_requests]):
        raise ValueError('FIRST_UNIT_GENERATION_INPUT_MUST_REMAIN_UNCHANGED')
    if (ChapterAnalysisSession.from_checkpoint(run.checkpoint()).checkpoint() != run.checkpoint()
            or original.checkpoint() != original_checkpoint):
        raise ValueError('SECOND_UNIT_ACCEPTANCE_RESTORE_OR_PARENT_CHANGED')
    parent.check_guards(guards)
    summary = {'status': 'SECOND_UNIT_NARRATIVE_READY_ACCEPTANCE_MEMORY_PREVIEW',
        'model_calls': 0, 'new_accounted_micro_cny': 0, 'accounted_micro_cny': 5939492,
        'parent_checkpoint_sha256': fingerprint(original_checkpoint),
        'accepted_checkpoint_sha256': fingerprint(run.checkpoint()), 'accepted_units': 2, 'total_units': 7,
        'remaining_units': 5, 'accepted_source_paragraphs': sum(len(s.source_span_ids) for s in run._accepted.scenes),
        'accepted_source_ranges': len(run._accepted.scenes), 'physical_scene_count_certified': False,
        'second_unit_source_paragraphs': len(spans), 'second_unit_speech_fragments': len(local.dialogues),
        'second_unit_narrative_fragments': sum(len(p['fragments']) for r in reviews.values() for p in r['paragraphs']),
        'all_accepted_source_lines': len(run._accepted.dialogues),
        'project_character_count': len(run._accepted.characters), 'profile_traits': sum(len(c.traits) for c in run._accepted.characters),
        'guarded_files': len(guards), 'generated': False, 'published': False, 'human_signoff': False,
        'generation_input_preview_only': True, 'generation_or_paid_authority': False}
    return original, run, {'summary': summary, 'identity_decisions': decisions, 'id_maps': receipt['id_maps'],
        'local_narrative_reviews': reviews, 'canonical_second_unit_reviews': canonical,
        'all_accepted_narrative_reviews': all_reviews, 'local_generation_previews': local_requests,
        'all_accepted_generation_previews': all_requests, 'guarded_sha256': guards,
        'source_quality_notes': [{
            'span_id': spans[0].id, 'quote': '但是世事升沉无定，失意人也不会我一投名片，他便接见了。',
            'status': 'SOURCE_JUNCTION_UNUSUAL_PRESERVED_NOT_EMENDED',
            'reason': '冻结输入中原有的语句衔接异常，已核与source.txt一致；不猜缺文或修改既有source身份。'
                      '接受仅针对这份来源的工程结构，不认证它是校勘完整的原著版本；改源须重新绑定审核。'}]}


def validate_authority(value):
    fixed = {'version': 1, 'scope': 'NATURAL_10K_SECOND_UNIT_OFFLINE_ACCEPTANCE_20261130',
        'granted': True, 'parent_checkpoint_sha256': PARENT_CHECKPOINT,
        'unit_index': 1, 'accepted_units_before': 1, 'accepted_units_after': 2,
        'max_new_model_calls': 0, 'max_new_generation_calls': 0, 'publication_allowed': False}
    if (not isinstance(value, dict) or set(value) != set(fixed) | {'approval_text'}
            or any(type(value[k]) is not type(v) or value[k] != v for k, v in fixed.items())
            or not isinstance(value['approval_text'], str) or not value['approval_text'].strip()):
        raise ValueError('EXPLICIT_SECOND_UNIT_OFFLINE_ACCEPTANCE_AUTHORIZATION_REQUIRED')


async def save(directory, authority):
    validate_authority(authority)
    original, expected, packet = prepare()
    packet = {**packet, 'authority': deepcopy(authority)}
    directory.mkdir(mode=0o700, exist_ok=False)
    write(directory / 'preparation.json', packet)
    store = ChapterCheckpointStore(directory / 'chapters.sqlite')
    store.path.chmod(0o600)
    store.save(original, expected_revision=0, request_id='second-unit-narrative:parent')
    args = {k: original.snapshot()[k] for k in ('project_id', 'run_id', 'source_sha256')}
    args.update(expected_revision=1, request_id='second-unit-narrative:accept', action='accept',
                arguments={'decisions': packet['identity_decisions']})
    actual = await ChapterRuntime(store).execute(**args)
    if actual != {'status': 'SUCCEEDED', 'revision': 2, 'snapshot': expected.snapshot()}:
        raise ValueError('SECOND_UNIT_ACCEPTANCE_RUNTIME_MISMATCH')
    digest = sha(store.path)
    if await ChapterRuntime(store).execute(**args) != actual or sha(store.path) != digest:
        raise ValueError('SECOND_UNIT_ACCEPTANCE_IDEMPOTENCY_CHANGED')
    write(directory / 'receipt.json', {'status': 'SECOND_UNIT_ACCEPTED_NOT_GENERATED', 'revision': 2,
        'checkpoint_sha256': fingerprint(expected.checkpoint()),
        'files_sha256': {n: sha(directory / n) for n in ('preparation.json', 'chapters.sqlite')},
        'new_model_calls': 0, 'new_accounted_micro_cny': 0})
    return verify_saved(directory)


def verify_saved(directory):
    original, expected, prepared = prepare()
    names = {'preparation.json', 'chapters.sqlite', 'receipt.json'}
    if ({p.name for p in directory.iterdir()} != names or directory.stat().st_mode & 0o777 != 0o700
            or any((directory / n).stat().st_mode & 0o777 != 0o600 for n in names)):
        raise ValueError('SECOND_UNIT_ACCEPTANCE_PRIVATE_FILES_REQUIRED')
    before = {n: sha(directory / n) for n in names}
    packet = read(directory / 'preparation.json')
    validate_authority(packet.get('authority'))
    if packet != {**prepared, 'authority': packet['authority']}:
        raise ValueError('SECOND_UNIT_ACCEPTANCE_PREPARATION_CHANGED')
    identity = {k: original.snapshot()[k] for k in ('project_id', 'run_id', 'source_sha256')}
    store = ChapterCheckpointStore(directory / 'chapters.sqlite', read_only=True)
    loaded, revision = store.load(project_id=identity['project_id'], run_id=identity['run_id'],
                                  expected_source_sha256=identity['source_sha256'])
    receipt = {'status': 'SECOND_UNIT_ACCEPTED_NOT_GENERATED', 'revision': 2,
        'checkpoint_sha256': fingerprint(expected.checkpoint()),
        'files_sha256': {n: before[n] for n in ('preparation.json', 'chapters.sqlite')},
        'new_model_calls': 0, 'new_accounted_micro_cny': 0}
    with store._connect() as db:
        rows = db.execute('SELECT request,digest,status,result FROM chapter_commands WHERE project=? AND run=?',
                          (identity['project_id'], identity['run_id'])).fetchall()
    command_digest = fingerprint({'source': identity['source_sha256'], 'revision': 1,
        'command': {'action': 'accept', 'arguments': {'decisions': prepared['identity_decisions']}}})
    if (revision != 2 or loaded.checkpoint() != expected.checkpoint() or read(directory / 'receipt.json') != receipt
            or [(a, b, c, json.loads(d)) for a, b, c, d in rows] != [
                ('second-unit-narrative:accept', command_digest, 'SUCCEEDED',
                 {'status': 'SUCCEEDED', 'revision': 2, 'snapshot': expected.snapshot()})]
            or before != {n: sha(directory / n) for n in names}):
        raise ValueError('SECOND_UNIT_ACCEPTANCE_SAVED_HISTORY_CHANGED')
    parent.check_guards(prepared['guarded_sha256'])
    return {**prepared['summary'], 'status': 'SECOND_UNIT_ACCEPTED_NOT_GENERATED', 'saved_revision': 2,
            'storage_status': 'READBACK_VERIFIED_NO_CALLS_NO_MUTATION'}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--output', type=Path)
    modes.add_argument('--verify-saved', type=Path)
    parser.add_argument('--authorization', type=Path)
    args = parser.parse_args(argv)
    if args.output:
        if args.authorization is None:
            raise ValueError('EXPLICIT_SECOND_UNIT_OFFLINE_ACCEPTANCE_AUTHORIZATION_REQUIRED')
        result = asyncio.run(save(args.output, read(args.authorization)))
    elif args.authorization is not None:
        raise ValueError('AUTHORIZATION_ONLY_ALLOWED_FOR_NEW_SAVE')
    elif args.verify_saved:
        result = verify_saved(args.verify_saved)
    else:
        result = {**prepare()[2]['summary'], 'storage_status': 'MEMORY_PREVIEW_NO_FILES_CREATED'}
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
