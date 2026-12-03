"""Free source-bound role and narrative draft for the stopped first unit.

No Provider, acceptance, generation or STOP bypass. Defaults to read-only;
--output writes a NEW private draft, never a runnable checkpoint or permission.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from packages.agent.chapter_analysis import fingerprint
from packages.agent.narrative_layer_review import (
    narrative_context_fingerprint,
    validate_narrative_review,
)
from packages.agent.scene_partition_review import (
    parse_partition_decision,
    partition_scene,
    replay_scene_partition,
)
from packages.agent.structure_review import StructureReviewSnapshot
from packages.prompts import dialogue_attribute_v0_1 as attribution
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts import review_natural_10k_partition as parent
from scripts.prepare_kong_yiji_generation import split_paragraph
from scripts.run_last_ferry import write

ROOT = parent.ROOT
PARENT_REPORT = ROOT / "notes/reviews/A_NATURAL_10K_REPARTITION_2026-11-29.json"
OUTPUT = ROOT / "data/real_acceptance/natural-10k-content-draft-20261129"

# Explicit A readings of this fixed source, not a generic automatic classifier.
# Markers are exact and unique. Offsets refer to normalized Unicode code points.
SEGMENTS = [
    [("BACKGROUND", "")],
    [("BACKGROUND", "")],
    [("BACKGROUND", ""), ("CURRENT_EVENT", "有一年的秋天，"), ("REPORTED_EVENT", "但他们却更不明白他")],
    [("BACKGROUND", "")],
    [("BACKGROUND", ""), ("INTENTION", "就想回到城中去。"), ("REPORTED_EVENT", "那时听说"),
     ("BACKGROUND", "所谓他的家属者"), ("REPORTED_EVENT", "听说她先前")],
    [("BACKGROUND", ""), ("REPORTED_EVENT", "山村僻陋，")],
    [("CURRENT_EVENT", ""), ("INTENTION", "豫计连殳的到来"), ("BACKGROUND", "寿材寿衣早已做成，"),
     ("INTENTION", "他们的第一大问题"), ("CURRENT_EVENT", "聚议之后，"), ("INTENTION", "要他必行。")],
    [("INTENTION", ""), ("CURRENT_EVENT", "村人们都咽著唾沫，"), ("BACKGROUND", "他们知道连殳是"),
     ("INTENTION", "两面的争斗，")],
    [("REPORTED_EVENT", "")],
    [("REPORTED_EVENT", "")],
    [("BACKGROUND", ""), ("CURRENT_EVENT", "打听新闻的村人们也很失望，"),
     ("BACKGROUND", "都可以就是照旧，"), ("CURRENT_EVENT", "黄昏之后，")],
    [("CURRENT_EVENT", ""), ("BACKGROUND", "原来他是一个"), ("CURRENT_EVENT", "那穿衣也穿得真好"),
     ("BACKGROUND", "寒石山老例，"), ("CURRENT_EVENT", "他却只是默默地，")],
    [("CURRENT_EVENT", "")],
    [("CURRENT_EVENT", ""), ("BACKGROUND", "像一匹受伤的狼，"), ("CURRENT_EVENT", "这模样，")],
    [("CURRENT_EVENT", ""), ("REPORTED_EVENT", "接著就有前去窥探的人来报告：")],
    [("REPORTED_EVENT", "")],
    [("BACKGROUND", ""), ("CURRENT_EVENT", "我归途中经过")],
    [("CURRENT_EVENT", "")],
    [("BACKGROUND", "")],
]

REASONS = [
    ("标题一、回顾和人物背景不是全部人物同场；秋日暂住是叙述者经历，病重来自听说，回城是意图。"
     "亲戚的同我们都异样的属于背景中的评价片语，不据此编造一轮现场对白。"),
    "路程是背景；轰传病重、死亡与临终话保留消息来源。祖母是原话主体，连殳未赶到，不能写成他在床前应答。",
    ("亲族聚议是已发生行为；预计、约定、三项条件和可能争斗是预期，不把预设仪式或谈判写成已执行。"
     "族长为群体称谓，不虚构一个有姓名的族长；村人等待消息不等于连殳已到。"),
    ("8–9段的到家/答话出自传说；10段村人实际转引的完整话语只归村人，其中他说都可以不能再变成魏连殳新台词。"
     "黄昏之后另标现场，仍不把同段不同时点混为一次谈判。BACKGROUND保留叙述的心理推测，不口播。"),
    ("大殓现场、外貌/地方习惯、长嚎比喻及窥探者报告分开。狼是比喻，不能生成狼的事件；"
     "回房躺下和似乎睡熟来自报告，不是叙述者亲见，也不把似乎改成确定。"),
    ("隔两日听到村人议论处置器具和借房；保留议论主体及消息来源，不表演为叙述者亲见的烧毁、赠送或搬家。"
     "村人为同一称谓的群体角色，不证明与10段是同一个人或完全相同的一批人。"),
    ("好奇心的自我解释是非口播背景；门口吊慰及道谢为此处事件。二仅为章节标题，不是下一场事件。"
     "第一人称只做来源标记，不擅改实际台词中的人称或自动选择画外音。"),
]


def build_decision(before):
    spans = before.source_spans
    data = parent.decision_for(before).model_dump(mode="python")

    def cite(i):
        return {"span_id": spans[i].id, "quote": spans[i].normalized_text}

    data["added_characters"] = [
        {"name": "族长", "entity_kind": "GROUP", "citations": [cite(6), cite(8)],
         "reason": "6段族长与其他人聚议、8段族长们谈判；本次仅用原文群体称谓，不编造个体身份。"},
        {"name": "村人", "entity_kind": "GROUP", "citations": [cite(7), cite(10), cite(15)],
         "reason": "村人们等待、口口相传和发议论；表演/归属用群体称谓，不声称各处是同一位个体。"},
    ]
    for part_index, name, source_index, reason in [
        (2, "族长", 6, "本段明确族长等聚议，魏连殳尚未到场。"),
        (2, "村人", 7, "村人等待消息是本区间另一群体行为，不证明与亲族同屋。"),
        (3, "族长", 8, "传说中参与谈判的族长群体；不冒充叙述者现场目击。"),
        (3, "村人", 10, "完整直接引语归口口相传的村人群体，内嵌他说不是魏连殳再次开口。"),
        (5, "村人", 15, "叙述者听到该群体议论，不证明被谈及的魏连殳或女工在现场。"),
    ]:
        data["parts"][part_index]["cast"].append({"name": name, "citations": [cite(source_index)], "reason": reason})
    data["reason"] = "补录原文明确出现而模型遗漏的群体角色，连同来源区间一起留痕；不确认低置信度、不签收或续跑。"
    return parse_partition_decision(data)


def build_narrative_reviews(after):
    spans = after.source_spans
    if len(spans) != len(SEGMENTS) or len(after.raw.scenes) != len(REASONS):
        raise ValueError("CONTENT_REVIEW_SCOPE_CHANGED")
    paragraphs = {span.id: split_paragraph(span, segments)
                  for span, segments in zip(spans, SEGMENTS, strict=True)}
    reviews = {}
    for scene, reason in zip(after.normalized().structure.scenes, REASONS, strict=True):
        source = [s for s in spans if s.id in scene.source_span_ids]
        review = {"context_fingerprint": narrative_context_fingerprint(scene, source),
            "paragraphs": [paragraphs[s.id] for s in source], "reviewer": "AGENT", "reason": reason}
        validated = validate_narrative_review(scene, source, review)
        if validated["coverage"] != "FULL_SCENE":
            raise ValueError("CONTENT_FULL_NARRATIVE_COVERAGE_REQUIRED")
        reviews[scene.id] = validated
    return reviews


def speech_audit(after):
    """Source expectations, NOT model output; never included in request messages."""
    source = after.source_spans
    story = after.normalized().structure
    identities = {c.canonical_name: c.id for c in story.characters}

    def cite(index, quote):
        text = source[index].normalized_text
        if text.count(quote) != 1:
            raise ValueError("CONTENT_SPEECH_CITATION_NOT_UNIQUE")
        start = text.index(quote)
        return {"span_id": source[index].id, "start": start, "end": start + len(quote), "quote": quote}

    expected = [
        (5, "为什么不肯给我会一会连殳的呢？……", "连殳的祖母", "消息叙述内的临终原话；不能编造连殳当场应答。"),
        (9, "都可以的。", "魏连殳", "传说中的一次完整答话。"),
        (10, "奇怪！他说‘都可以’哩！我们看去罢！", "村人", "村人完整转引话语，不剪掉他说，不另造魏连殳的第二条发言。"),
        (17, "多谢你的好意。", "魏连殳", "门口吊慰后的道谢；不与前次答应礼仪合并。"),
    ]
    lines = []
    for index, quote, name, reason in expected:
        scene = next(s for s in story.scenes if source[index].id in s.source_span_ids)
        if identities[name] not in scene.cast_ids:
            raise ValueError("CONTENT_EXPECTED_SPEAKER_NOT_IN_SCENE")
        lines.append({"scene_id": scene.id, "expected_speaker_id": identities[name], "expected_speaker_name": name,
                      "citation": cite(index, quote), "reason": reason})
    return {"status": "SOURCE_REVIEW_EXPECTATIONS_NOT_ATTRIBUTION_RESULT", "reviewer": "AGENT",
        "expected_direct_speech": lines,
        "not_separate_lines": [
            {"citation": cite(6, "承重孙"), "reason": "身份称谓，不是发言。"},
            {"citation": cite(7, "吃洋教"), "reason": "村人看法中的标签，不能改成现场对白。"},
            {"citation": cite(7, "新党"), "reason": "引用的标签词语，不是发言。"},
            {"citation": cite(10, "‘都可以’"), "reason": "嵌于村人完整原话，不是魏连殳在此又说一句。"},
        ],
        "review_only_fragments": [{"citation": cite(2, "同我们都异样的"),
            "reason": "背景亲戚评价片语，未给出独立现场发言边界；先保留背景来源，不强制新建一条台词。"}],
        "generated_dialogue_lines": 0, "oracle_sent_to_provider": False}


def build_attribution_previews(after):
    """Preview the unmodified runtime builder, not an executable paid plan."""
    story = after.normalized().structure
    requests = []
    for scene in story.scenes:
        messages = attribution.build_messages(scene, [c for c in story.characters if c.id in scene.cast_ids],
            [s for s in after.source_spans if s.id in scene.source_span_ids])
        request = {"scene_id": scene.id, "prompt_version": f"{attribution.PROMPT_ID}@{attribution.PROMPT_VERSION}",
                   "messages": messages}
        requests.append({**request, "fingerprint": fingerprint(request)})
    return {"status": "DRAFT_PREVIEWS_NOT_AUTHORIZED_NOT_EXECUTED", "ready_for_paid_execution": False,
            "requests": requests, "oracle_included": False, "narrative_annotations_included": False}


def prepare():
    old_packet = parent.build_draft()
    report = parent.read(PARENT_REPORT)
    directory = ROOT / report["real_evidence"]["draft_directory"]
    guards = dict(old_packet["summary"]["protected_sha256"])
    guards[PARENT_REPORT.relative_to(ROOT).as_posix()] = parent.sha(PARENT_REPORT)
    guards.update({(directory / name).relative_to(ROOT).as_posix(): digest
                   for name, digest in report["real_evidence"]["draft_sha256"].items()})
    parent.check_guards(guards)
    if any(parent.read(directory / f"{name}.json") != value for name, value in old_packet.items()):
        raise ValueError("CONTENT_PARENT_DRAFT_CHANGED")
    before = StructureReviewSnapshot.model_validate(old_packet["receipt"]["before"])
    decision = build_decision(before)
    after, receipt = partition_scene(before, source_spans=before.source_spans, decision=decision,
                                    expected_fingerprint=before.fingerprint())
    if replay_scene_partition(before, source_spans=before.source_spans, receipt=receipt) != after:
        raise ValueError("CONTENT_COMPOSITE_REPLAY_CHANGED")
    reviews = build_narrative_reviews(after)
    audit = speech_audit(after)
    previews = build_attribution_previews(after)

    probe_report = parent.read(parent.REPORT)
    run, revision = ChapterCheckpointStore(ROOT / probe_report["evidence_directory"] / "chapters.sqlite", read_only=True).load(
        project_id=parent.PROJECT, run_id=parent.RUN, expected_source_sha256=probe_report["runtime_source_sha256"])
    original = run.checkpoint()
    try:
        run.review_scene_partition(expected_fingerprint=run.snapshot()["fingerprint"], decision=decision.model_dump(mode="json"))
    except ValueError as exc:
        if str(exc) != "OTHER_STRUCTURE_REVIEW_REQUIRED":
            raise
    else:
        raise ValueError("CONTENT_DRAFT_MUST_NOT_RELEASE_REVIEW")
    if revision != 2 or run.checkpoint() != original:
        raise ValueError("CONTENT_ORIGINAL_SESSION_CHANGED")
    parent.check_guards(guards)
    summary = {"kind": "NATURAL_10K_SOURCE_CONTENT_DRAFT", "version": 1,
        "status": "ROLE_AND_NARRATIVE_DRAFT_NOT_APPLIED", "reviewer": "AGENT", "human_signoff": False,
        "model_calls": 0, "new_accounted_micro_cny": 0, "accounted_micro_cny": 5790336,
        "accepted_units": 0, "attribution_executed": False, "generated": False, "published": False,
        "original_revision": revision, "parent_report": PARENT_REPORT.relative_to(ROOT).as_posix(),
        "source_file_sha256": parent.SOURCE_FILE_SHA256,
        "original_snapshot_fingerprint": old_packet["summary"]["original_snapshot_fingerprint"],
        "draft_fingerprint": after.fingerprint(), "source_paragraphs": len(before.source_spans),
        "source_ranges": old_packet["summary"]["draft_ranges"],
        "added_characters": [{"name": c.name, "kind": c.entity_kind, "confidence": 0.0}
                             for c in decision.added_characters],
        "pending_review_ids": after.normalized().pending_review_ids,
        "narrative_review_count": len(reviews), "narrative_full_coverage": True,
        "fragment_count": sum(len(p["fragments"]) for r in reviews.values() for p in r["review"]["paragraphs"]),
        "expected_direct_speech_count": len(audit["expected_direct_speech"]),
        "gate": "OTHER_STRUCTURE_REVIEW_REQUIRED", "protected_sha256": guards,
        "limits": ["仅首单元的AGENT来源复核草案，不是全文完成或人类签收。",
            "新角色0.0为强制待审占位，不能声称模型已给出高置信度。",
            "分层绑定来源片段，不改变SourceSpan或新增段内场景，不自动选择口播、画外音或演出动作。",
            "4条直接话语为来源审阅预期，不是模型归属结果，不发送审阅答案给模型。",
            "默认归属提示未接入叙述标注；本轮只预览真实构造器，尚未验证真实模型能否遵守。",
            "既有模型traits未在此轮校正；人物认同及语义仍需最终显式复核。",
            "确认结构后才可另行申请有界真实归属；旧STOP、请求上限和账本不改。"]}
    return {"summary": summary, "decision": decision.model_dump(mode="json"), "receipt": receipt,
            "draft": after.model_dump(mode="json"), "narrative_reviews": reviews,
            "speech_audit": audit, "attribution_previews": previews}


def export(packet, output):
    parent.check_guards(packet["summary"]["protected_sha256"])
    if packet != prepare():
        raise ValueError("CONTENT_DRAFT_BINDING_CHANGED")
    output.mkdir(mode=0o700, exist_ok=False)
    for name, value in packet.items():
        write(output / f"{name}.json", value)
    parent.check_guards(packet["summary"]["protected_sha256"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="new private draft directory; never overwrites or executes")
    args = parser.parse_args()
    packet = prepare()
    if args.output is not None:
        export(packet, args.output)
    print(json.dumps(packet["summary"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
