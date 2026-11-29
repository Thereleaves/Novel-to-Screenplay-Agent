"""Offline proposed scene partition against saved evidence; never accepts or generates."""
import json
from pathlib import Path

from packages.agent.scene_metadata_review import apply_metadata_decision, parse_metadata_decision
from packages.agent.scene_partition_review import (
    ScenePartitionDecision,
    partition_scene,
    replay_scene_partition,
)
from packages.agent.structure_review import StructureReviewSnapshot

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / 'data/real_acceptance/kong-yiji-full-live-20261129'


def proposal(snapshot):
    spans = snapshot.source_spans

    def citation(index):
        return {'span_id': spans[index].id, 'quote': spans[index].normalized_text}

    def part(start, end, summary, cast):
        return {'start_span_id': spans[start].id, 'end_span_id': spans[end].id,
            'summary': summary, 'boundary_reason': '原文不同访问时间与叙事层次的显式区分；非模型自动分场',
            'citations': [citation(start)],
            'cast': [{'name': name, 'citations': [citation(index)], 'reason': reason}
                     for name, index, reason in cast]}

    return ScenePartitionDecision.model_validate({'scene_index': 1, 'reviewer': 'AGENT',
        'reason': '分开喝酒争辩、有一回教字、有几回分豆；不把多次概述当同一次现场。',
        'parts': [
            part(3, 5, '喝酒争辩与未进学的嘲讽；中间抄书生计为传闻背景，非现场重演。', [
                ('孔乙己', 3, '进店买酒并与酒客争辩'), ('短衣主顾', 3, '喝酒的人与众人参与对话和哄笑')]),
            part(6, 6, '有一回：孔乙己教伙计写茴字，伙计不耐烦离开；内心内容不得直接作口播。', [
                ('孔乙己', 6, '向伙计问话并示范写字'), ('我', 6, '原文叙述者参与教字对话')]),
            part(7, 8, '多次分豆的概述及叙述评价；代表性场景压缩尚待明确改编决定，不宣称单次事件。', [
                ('孔乙己', 7, '给孩子分豆并说话'), ('邻舍孩子', 7, '孩子围拢吃豆并散去')]),
        ]})


def verify():
    import hashlib

    frozen = json.loads((ROOT / 'notes/reviews/A_KONG_YIJI_FULL_LIVE_REVIEW_2026-11-29.json').read_text())
    for name, digest in frozen['sha256'].items():
        assert hashlib.sha256((EVIDENCE / name).read_bytes()).hexdigest() == digest
    original = json.loads((EVIDENCE / 'result-step-1-analyze.json').read_text())['snapshot']
    before = StructureReviewSnapshot.model_validate(original['candidate']['structure_review_snapshot'])
    after, receipt = partition_scene(before, source_spans=before.source_spans,
        decision=proposal(before), expected_fingerprint=before.fingerprint())
    restored = replay_scene_partition(before, source_spans=before.source_spans,
        receipt=json.loads(json.dumps(receipt)))
    assert restored == after
    scenes = after.normalized().structure.scenes
    assert [sid for s in scenes for sid in s.source_span_ids] == [s.id for s in before.source_spans]
    assert len(scenes) == 7
    story = after.normalized().structure
    spans = before.source_spans
    def cite(index):
        return {'span_id': spans[index].id, 'quote': spans[index].normalized_text}
    ding = next(c.id for c in story.characters if c.canonical_name == '丁举人')
    reported, final_visit, ending = story.scenes[4:7]
    decisions = [
        {'scene_id': reported.id, 'field': 'cast_ids', 'expected_cast_ids': reported.cast_ids,
         'value': [c for c in reported.cast_ids if c != ding], 'citations': [cite(9)],
         'reason': '丁举人仅在酒客转述中出现，不在酒店现场', 'reviewer': 'AGENT'},
        {'scene_id': final_visit.id, 'field': 'time_of_day', 'value': 'UNKNOWN',
         'citations': [cite(10)], 'reason': '下半天不足以确定黄昏，保留保守未知'},
        {'scene_id': ending.id, 'field': 'summary', 'value': spans[12].normalized_text,
         'citations': [cite(12)], 'reason': '恢复完整原文结尾，避免断定死亡；跨年经过仍保留于原场beats'},
    ]
    for raw in decisions:
        story, _ = apply_metadata_decision(story, parse_metadata_decision(raw),
            current_spans=spans, all_spans=spans, previous=None)
    assert ding not in story.scenes[4].cast_ids
    assert story.scenes[5].time_of_day.value == 'UNKNOWN'
    assert story.scenes[6].summary == spans[12].normalized_text
    return {'status': 'PURE_PARTITION_VERIFIED_NOT_APPLIED_TO_SESSION', 'model_calls': 0,
        'before_scenes': 5, 'proposed_scenes': 7, 'source_paragraphs': 13,
        'exact_ordered_coverage': True, 'receipt_json_replay': True,
        'accepted': False, 'publication_allowed': False,
        'pending_review_ids': after.normalized().pending_review_ids,
        'metadata_proposals_verified': decisions,
        'remaining': ['分豆多次概述的呈现决定', '完整会话复核顺序与持久化接线验证', '对白归属与真实生成'],
        'decision': receipt['decision']}


if __name__ == '__main__':
    print(json.dumps(verify(), ensure_ascii=False, indent=2))
