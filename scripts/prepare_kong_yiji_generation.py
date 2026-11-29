"""Offline seven-scene narrative preparation; never constructs a model provider.

Default is read-only/in-memory. --save creates a new, exclusive preparation store.
Analysis acceptance is AGENT judgment, not output approval or permission to spend.
The performance plan is source-bound planning data, NOT a performance_review for
the web exporter: generated block IDs and actual before-text do not exist yet.
"""
from __future__ import annotations

import argparse
import json

from packages.agent.chapter_analysis import ChapterAnalysisSession, fingerprint
from packages.agent.narrative_layer_review import (
    build_reviewed_messages,
    narrative_context_fingerprint,
    prepare_reviews,
    request_fingerprint,
)
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.check_kong_yiji_assembly import OUTPUT as PARENT
from scripts.run_kong_yiji_successor import PROJECT, ROOT, RUN, SOURCE, sha
from scripts.run_last_ferry import write

OUTPUT = ROOT / 'data/real_acceptance/kong-yiji-seven-scene-prepared-20261129'
SOURCE_HASH = '6efbfd5e1b9f4ef78193f914d7fd8e06354d2a6de1d6cb06e46a4604ab875cbb'
RUNTIME_SOURCE_HASH = 'd01e34ea061bb6eee181196e3e59c1651393ba1322b5684d47f2e87517e9987e'
PARENT_HASHES = {
    'import.json': '18181d09ff23beb03c843e00f3f5db674bb9c9496c884ec41e7b5f4db74115fd',
    'review.json': '60c95b0e689363672c0dbd16d17f42f3b03b660486e583236d0ffdaaacece66e',
    'chapters.sqlite': '9c36caaa60657beee406b2115383f1e7b5cb26b6fcd969c5298943626bc8c637',
}
TARGET_FORMAT = 'screenplay'

# Explicit readings of this fixed source, not general-purpose automatic inference.
# Each marker starts a fragment; unique matching and contiguous coverage are checked.
SEGMENTS = [
    [('BACKGROUND', '')],
    [('BACKGROUND', '')],
    [('BACKGROUND', '')],
    [('BACKGROUND', ''), ('CURRENT_EVENT', '孔乙己一到店')],
    [('REPORTED_EVENT', ''), ('BACKGROUND', '但他在我们店里')],
    [('CURRENT_EVENT', '')],
    [('BACKGROUND', ''), ('CURRENT_EVENT', '有一回对我说道'),
     ('BACKGROUND', '我想，'), ('CURRENT_EVENT', '便回过脸去'),
     ('BACKGROUND', '我暗想'), ('CURRENT_EVENT', '懒懒的答他道'),
     ('BACKGROUND', '我愈不耐烦了，'), ('CURRENT_EVENT', '努着嘴走远。'),
     ('INTENTION', '想在柜上写字'), ('CURRENT_EVENT', '，见我毫不热心')],
    [('MEMORY', '')],
    [('BACKGROUND', '')],
    [('CURRENT_EVENT', ''), ('BACKGROUND', '我才也觉得他的确长久没有来了。'),
     ('CURRENT_EVENT', '一个喝酒的人说道')],
    [('BACKGROUND', ''), ('CURRENT_EVENT', '一天的下半天，')],
    [('BACKGROUND', ''), ('MEMORY', '到了年关，'), ('MEMORY', '到第二年的端午，'),
     ('BACKGROUND', '到中秋可是没有说')],
    [('BACKGROUND', '')],
]

REASONS = [
    ('前三段是酒店格局、反复营业习惯与小伙计任职经历，采用非口播背景说明；'
    '没有一次确定时刻的在场对话，不把掌柜的间接说法截成台词。'),
    ('人物外貌习惯与酒店争辩分开；抄书和生计来自背地里谈论，店内还债是叙述者概述。'
    'CURRENT_EVENT标的是争辩行为，酒客说偷书、吊打仍是其指控，不是已核实事件；'
    '君子固穷/者乎是叙述所举话语片语，未另确认完整台词。'),
    ('开头掌柜每每打趣是习惯背景，不证明本次在场。BACKGROUND在本段还表示非口播心理说明，'
    '不是现场动作，也不是未来意图；两条INNER_VOICE保留为来源记录，不自动口播或画外音。'
    '表演稿另按原文回脸、不理会、懒懒回答、努嘴走远处理，不能声称动作传达了全部内心命题。'
    '指甲蘸酒是已做动作，想在柜上写字只是意图，不能改成已经写出字。'),
    ('有几回表明多次往事，整段标MEMORY；允许另做明确标注的代表性表演段，不冒称一次实录，'
    '两条台词仍各保留一次，不为表现多次而复制。后段是叙述评价，非角色现场话语。'),
    ('CURRENT_EVENT是掌柜结帐与酒店内问答；谈及丁举人家、打人是酒客转述的内容，'
    '不是本场在酒店发生的动作。丁举人、孔乙己没有因此在场；许是死了仍是酒客猜测。'
    '我才也觉得是叙述者认识变化，单列非口播说明。'),
    ('秋凉近冬是时间背景，下半天不等于黄昏。现场由没有顾客到后来聚集几人，'
    '匿名围观者不证明与此前任何具体酒客相同。两次温一碗酒、四文钱、用手离去均保留，'
    '眼色很像恳求仍保留很像，不替孔乙己确认偷窃或编造画外音。'),
    ('末场为时间蒙太奇：年关与第二年端午是两个时间点，两句欠款台词文字相同但line_id不同，'
    '均需保留。中秋未提与后来年关未见不能变成第三次欠款对白。末段是叙述者的不确定结语，'
    '大约不能删除，不证明孔乙己死亡；不擅自增加死亡画面、旁白口播或舞台事件。'),
]

MODES = ['NON_SPOKEN_BACKGROUND', 'CURRENT_WITH_BACKGROUND', 'CURRENT_WITH_INNER_NOTES',
         'REPEATED_EVENT_REPRESENTATION', 'CURRENT_WITH_REPORTED_CLAIMS',
         'CURRENT_EVENT', 'TIME_MONTAGE_WITH_UNCERTAIN_CODA']


def split_paragraph(span, segments):
    """Fail closed if an editorial marker is absent, duplicated or out of order."""
    text = span.normalized_text
    if not segments or segments[0][1] != '':
        raise ValueError('FIRST_FRAGMENT_MUST_START_AT_ZERO')
    starts = [0]
    for _, marker in segments[1:]:
        if not marker or text.count(marker) != 1:
            raise ValueError('NARRATIVE_MARKER_NOT_UNIQUE')
        starts.append(text.index(marker))
    if starts != sorted(set(starts)) or starts[-1] >= len(text):
        raise ValueError('NARRATIVE_MARKER_ORDER')
    return {'span_id': span.id, 'fragments': [
        {'start': start, 'end': end, 'quote': text[start:end], 'layer': layer}
        for (layer, _), start, end in zip(segments, starts, [*starts[1:], len(text)], strict=True)]}


def build_reviews(story, spans):
    if (len(story.scenes) != 7 or len(spans) != 13
            or [sid for scene in story.scenes for sid in scene.source_span_ids] != [s.id for s in spans]):
        raise ValueError('KONG_YIJI_REVIEW_SCOPE_CHANGED')
    paragraphs = {span.id: split_paragraph(span, parts)
                  for span, parts in zip(spans, SEGMENTS, strict=True)}
    reviews = {}
    for index, scene in enumerate(story.scenes):
        reviews[scene.id] = {
            'context_fingerprint': narrative_context_fingerprint(scene,
                [s for s in spans if s.id in scene.source_span_ids]),
            'paragraphs': [paragraphs[sid] for sid in scene.source_span_ids],
            'reviewer': 'AGENT', 'reason': REASONS[index],
        }
    # Only scene 1 has no attributed lines. Never apply the prose-only renderer
    # to scenes with dialogue, even if those dialogues occur in a recalled event.
    reviews[story.scenes[0].id]['presentation'] = 'LABELED_PROSE_V1'
    return prepare_reviews(story, spans, TARGET_FORMAT, reviews)


def performance_plan(story, spans, reviews):
    """Source-only plan, deliberately unusable as an output-bound export receipt."""
    def cite(index, quote):
        span = spans[index]
        if not quote or span.normalized_text.count(quote) != 1:
            raise ValueError('PERFORMANCE_CITATION_NOT_UNIQUE')
        return {'span_id': span.id, 'quote': quote}

    narrator = [c for c in story.characters if c.canonical_name == '我']
    inner = [d for d in story.dialogues if d.speaker_type.value == 'INNER_VOICE']
    if len(narrator) != 1 or len(inner) != 2 or any(d.scene_id != story.scenes[2].id for d in inner):
        raise ValueError('PERFORMANCE_IDENTITY_SCOPE_CHANGED')
    thought_actions = [
        ('便回过脸去，不再理会。', '小伙计回过脸去，不再理会孔乙己。',
         '动作没有完整表达对乞讨者是否配考问自己的评价；不编造冷笑、翻白眼等动作。'),
        ('懒懒的答他道', '小伙计懒懒地回答孔乙己。',
         '懒懒回答不能完整传达等级距离和茴香豆记帐习惯；这些内容保留在来源与改编说明。'),
    ]
    return {
        'version': 1, 'status': 'SOURCE_BOUND_PLAN_NOT_OUTPUT_REVIEW', 'reviewer': 'AGENT',
        'structure_sha256': fingerprint(story.model_dump(mode='json')),
        'narrative_reviews_sha256': fingerprint(reviews),
        'roles': [{'character_id': narrator[0].id, 'source_name': '我', 'performance_name': '小伙计',
                   'citation': cite(1, '我从十二岁起，便在镇口的咸亨酒店里当伙计')}],
        'canonical_source_and_names_unchanged': True,
        'narrative_first_person_only': True, 'spoken_quotes_unchanged': True,
        'perspective_note': '当时现场的我在表演稿称小伙计；回顾中的现在/至今属于叙述者，'
                            '不把成年回顾强行放回十二岁现场，不对引语内的我做全局替换。',
        'voiceover_selected': False, 'performance_export_allowed': False,
        'scenes': [{'scene_id': scene.id, 'mode': MODES[index], 'decision': REASONS[index],
                    'citations': [{'span_id': sid, 'quote': next(s.normalized_text for s in spans if s.id == sid)}
                                  for sid in scene.source_span_ids]}
                   for index, scene in enumerate(story.scenes)],
        'inner_thoughts': [{'line_id': line.id, 'source_text': line.text,
            'source_citation': cite(6, line.text), 'canonical_line_retained': True,
            'performance_body': 'OMIT_INNER_TEXT_KEEP_EXISTING_CITED_ACTION',
            'action_citation': cite(6, quote), 'proposed_action': action,
            'placement': 'KEEP_ORIGINAL_SOURCE_POSITION_DO_NOT_DUPLICATE_OR_MOVE',
            'meaning_not_fully_visualized': note}
            for line, (quote, action, note) in zip(inner, thought_actions, strict=True)],
        'time_montage': [
            {'label': '年关', 'line_id': story.dialogues[-2].id,
             'citation': cite(11, '到了年关，掌柜取下粉板说：『孔乙己还欠十九个钱呢！』')},
            {'label': '第二年端午', 'line_id': story.dialogues[-1].id,
             'citation': cite(11, '到第二年的端午，又说：『孔乙己还欠十九个钱呢！』')},
            {'label': '此后未再见', 'line_id': None,
             'citation': cite(11, '到中秋可是没有说，再到年关也没有看见他。')},
        ],
        'uncertain_coda': {'spoken': False, 'death_confirmed': False,
            'citation': cite(12, '我到现在终于没有见——大约孔乙己的确死了。')},
        'remaining': ['生成后逐块核对覆盖/时序/说话人及非口播边界',
            '按实际block_id和before原文生成独立performance_review，不伪造输出绑定',
            '表演稿/角色本导出后验收，源阅读稿和两条内心来源记录不删除'],
    }


def load_parent():
    if sha(SOURCE) != SOURCE_HASH:
        raise ValueError('PREPARATION_SOURCE_CHANGED')
    if any(sha(PARENT / name) != digest for name, digest in PARENT_HASHES.items()):
        raise ValueError('PREPARATION_PARENT_CHANGED')
    run, revision = ChapterCheckpointStore(PARENT / 'chapters.sqlite', read_only=True).load(
        project_id=PROJECT, run_id=RUN, expected_source_sha256=RUNTIME_SOURCE_HASH)
    snapshot = run.snapshot()
    if (revision != 6 or snapshot['status'] != 'WAITING_REVIEW' or snapshot['accepted_chapters']
            or run.generation_result() or snapshot['candidate']['pending_review_ids']):
        raise ValueError('PREPARATION_BOUNDARY_CHANGED')
    return run


def request_inventory(story, spans, reviews):
    """Prepare the actual runtime prompts, not a lookalike preview prompt."""
    copied, bindings = prepare_reviews(story, spans, TARGET_FORMAT, reviews)
    if list(copied) != [s.id for s in story.scenes]:
        raise ValueError('ALL_SEVEN_NARRATIVE_REVIEWS_REQUIRED')
    requests = []
    for scene in story.scenes:
        lines = [d for d in story.dialogues if d.scene_id == scene.id]
        messages = build_reviewed_messages(scene,
            [c for c in story.characters if c.id in scene.cast_ids], lines,
            [s for s in spans if s.id in scene.source_span_ids],
            target_format=TARGET_FORMAT, review=copied[scene.id])
        if json.loads(messages[1]['content'])['narrative_layer_review']['coverage'] != 'FULL_SCENE':
            raise ValueError('FULL_NARRATIVE_COVERAGE_REQUIRED')
        if request_fingerprint(messages) != bindings[scene.id]:
            raise ValueError('PREPARATION_REQUEST_CHANGED')
        requests.append({'scene_id': scene.id, 'binding': bindings[scene.id],
            'line_ids': [d.id for d in lines], 'source_span_ids': list(scene.source_span_ids),
            'messages': messages})
    return requests


def prepare():
    run = load_parent()
    original = run.snapshot()
    story = run._candidate.story_structure
    reviews, bindings = build_reviews(story, run._spans)
    performance = performance_plan(story, run._spans, reviews)
    requests = request_inventory(story, run._spans, reviews)
    # Explicit structural judgment based on the preceding source/cast/dialogue
    # audit and narrative decisions, not an automatic pending==[] acceptance rule.
    decisions = {character.id: None for character in story.characters}
    accepted = run.accept_current(decisions, expected_fingerprint=original['fingerprint'])
    if run._accepted != story or accepted['status'] != 'COMPLETE_ANALYSIS':
        raise ValueError('PREPARED_STRUCTURE_CHANGED_ON_ACCEPTANCE')
    if ChapterAnalysisSession.from_checkpoint(run.checkpoint()).snapshot() != accepted:
        raise ValueError('PREPARED_CHECKPOINT_ROUNDTRIP_FAILED')
    return run, {'status': 'ANALYSIS_ACCEPTED_GENERATION_NOT_AUTHORIZED', 'reviewer': 'AGENT',
        'source_file_sha256': SOURCE_HASH, 'source_sha256': RUNTIME_SOURCE_HASH,
        'parent_files_sha256': PARENT_HASHES, 'parent_candidate_fingerprint': original['fingerprint'],
        'accepted_fingerprint': accepted['fingerprint'], 'acceptance_decisions': decisions,
        'acceptance_reason': '七场来源/归属/元数据已逐项审阅，本轮补全叙事层次与表演边界；'
                             '仅接受分析输入，不签收尚不存在的生成剧本。',
        'source_paragraphs': 13, 'scenes': 7, 'dialogue_items': 37,
        'source_inner_thought_records': 2, 'target_format': TARGET_FORMAT,
        'narrative_reviews': reviews, 'request_bindings': bindings,
        'performance_plan': performance, 'requests': requests,
        'model_calls': 0, 'new_accounted_cny': 0, 'generation_authorized': False,
        'screenplay_generated': False, 'publication_allowed': False,
        'output_review_required': True, 'minimum_new_generation_requests': 7}


def execute(save=False):
    run, packet = prepare()
    if save:
        OUTPUT.mkdir(mode=0o700, exist_ok=False)
        store = ChapterCheckpointStore(OUTPUT / 'chapters.sqlite')
        revision = store.save(run, expected_revision=0, request_id='offline-accepted-preparation')
        restored, reopened = ChapterCheckpointStore(store.path, read_only=True).load(
            project_id=PROJECT, run_id=RUN, expected_source_sha256=RUNTIME_SOURCE_HASH)
        if reopened != revision or restored.snapshot() != run.snapshot():
            raise ValueError('PREPARED_REOPEN_CHANGED')
        if request_inventory(restored._accepted, restored._spans, packet['narrative_reviews']) != packet['requests']:
            raise ValueError('REOPENED_REQUESTS_CHANGED')
        write(OUTPUT / 'preparation.json', packet)
    return {'status': packet['status'], 'saved': save, 'model_calls': 0, 'scenes': 7,
        'paragraphs': 13, 'fragments': sum(len(p['fragments']) for r in packet['narrative_reviews'].values()
                                         for p in r['paragraphs']),
        'accepted_chapters': run.snapshot()['accepted_chapters'],
        'generation_authorized': False, 'screenplay_generated': False, 'publication_allowed': False,
        'request_bindings': packet['request_bindings'],
        'files_sha256': {name: sha(OUTPUT / name) for name in ('chapters.sqlite', 'preparation.json')} if save else {}}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--save', action='store_true', help='Create new private offline preparation store')
    print(json.dumps(execute(parser.parse_args().save), ensure_ascii=False, indent=2))
