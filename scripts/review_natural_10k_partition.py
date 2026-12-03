"""Free, source-bound draft from the stopped probe. No Provider or live action.

Default: read-only summary. --output writes a NEW private draft directory,
never a runnable checkpoint, an authorization, or an accepted structure.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
from pathlib import Path

from packages.agent.scene_partition_review import (
    SceneRepartitionDecision,
    partition_scene,
    replay_scene_partition,
)
from packages.agent.structure_normalization import RawStoryStructure
from packages.agent.structure_review import StructureReviewSnapshot
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.run_last_ferry import write

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "notes/reviews/A_NATURAL_10K_STRUCTURE_PROBE_2026-11-29.json"
PROJECT = "natural-guduzhe-structure-probe"
RUN = "run:natural-guduzhe-structure-probe:20261129"
SOURCE_FILE_SHA256 = "74e77b212ff7f53dae6689b60584d28712d08296a607ee83e19dcae2fbd86800"
LATEST_LEDGER_SHA256 = "50ae43eb573dc699fa4aa0f65428f759fa1f33a74f7b1571074134b7d666e9d3"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def check_guards(guards):
    if any(sha(ROOT / name) != digest for name, digest in guards.items()):
        raise ValueError("REPARTITION_PARENT_EVIDENCE_CHANGED")


def decision_for(review: StructureReviewSnapshot) -> SceneRepartitionDecision:
    """A's explicit draft, not a general detector or a learned partition rule."""
    spans = review.source_spans
    if ([s.paragraph_index for s in spans] != list(range(19)) or len(review.raw.scenes) != 2
            or spans[0].normalized_text != "一" or spans[-1].normalized_text != "二"):
        raise ValueError("REPARTITION_EXPECTED_FIRST_UNIT_REQUIRED")

    def cite(i):
        return {"span_id": spans[i].id, "quote": spans[i].normalized_text}

    def cast(name, local, *, antecedent=None, reason):
        return {"name": name, "citations": [cite(local)],
                "antecedent_citations": [] if antecedent is None else [cite(antecedent)], "reason": reason}

    parts = []

    def part(first, last, summary, reason, citations, names):
        parts.append({"start_span_id": spans[first].id, "end_span_id": spans[last].id,
            "summary": summary, "boundary_reason": reason, "location": None,
            "citations": [cite(i) for i in citations], "cast": names})

    part(0, 4, "背景区间：叙述者回顾相识、转述S城和寒石山传闻，继而听说祖母病重；不是同一时空的现场。",
         "保留章标题一；背景和闻讯不冒充全部人物在场。后继需做叙述层次复核。", [0, 1, 2, 4], [])
    part(5, 5, "消息叙述：专差已出发但连殳尚未赶到，祖母去世并留下盼望见连殳的话。",
         "祖母临终及最后的话与前文背景、后文议事分开；不将传闻扩展为目击。", [5],
         [cast("连殳的祖母", 5, antecedent=4, reason="前段病重的祖母是本段她及临终话的指代对象；连殳未赶到。")])
    part(6, 7, "亲族等人在连殳到来之前聚议丧葬条件，约定以后在厅前谈判；尚非实际谈判。",
         "预先商议和预想独立于随后传说中的到家。具名人物表不足，不把连殳列为在场。", [6, 7], [])
    part(8, 10, "转述区间：传说连殳下午到家、答应照旧；村人转述其答话，黄昏后聚来观看。",
         "保留传说和村人转引；第10段内部转到黄昏，完整SourceSpan不能再拆，仍需层次复核。", [8, 10],
         [cast("魏连殳", 8, reason="原文传说中的参与者连殳，不提升为叙述者目击。")])
    part(11, 14, "叙述者去看大殓，连殳先不落泪后长嚎；其回房躺下是窥探者来报告，睡熟仅为似乎。",
         "亲见的大殓与更早到家、之后隔日事件分开；第14段报告来源仍须在表演改编中保留。", [11, 14],
         [cast("我", 11, reason="叙述者明确说我也是去看的一个。"),
          cast("魏连殳", 11, reason="原文连殳正在为死者穿衣，后续进行丧葬。")])
    part(15, 15, "隔了两日，叙述者听到村人议论连殳处置器具、借房给女工；不是处置现场的目击。",
         "隔了两日是明确时间跃迁；保留听到议论的来源，不把被谈及的人列为现场。", [15], [])
    part(16, 18, "叙述者归途到门口吊慰，连殳出见并道谢；末尾二仅为下一章标题，不是事件。",
         "从村人的传闻转到叙述者探访；相邻纯标题纳入来源，不删除、不另造一场。", [16, 18],
         [cast("我", 16, reason="本段第一人称明确经过门口并吊慰。"),
          cast("魏连殳", 16, antecedent=15, reason="15段连殳为话题对象，16段他出见承接该人物。")])
    return SceneRepartitionDecision.model_validate({"scene_index": 0, "end_scene_index": 1,
        "parts": parts, "reviewer": "AGENT", "scene_confirmations": [],
        "reason": "只提交19段来源的分层区间草案；不是7场已签收表演场景。低置信度及内部层次、群体人物问题继续阻挡。"})


def build_draft():
    report = read(REPORT)
    directory = ROOT / report["evidence_directory"]
    plan = read(directory / "plan.json")
    guards = dict(plan["preparation"]["guarded_sha256"])
    guards.update({(directory / name).relative_to(ROOT).as_posix(): digest
                   for name, digest in report["evidence_sha256"].items()})
    guards[REPORT.relative_to(ROOT).as_posix()] = sha(REPORT)
    guards[report["source_file"]] = SOURCE_FILE_SHA256
    check_guards(guards)
    if (sha(directory / "budget.sqlite") != LATEST_LEDGER_SHA256
            or read(directory / "STOP.json")["retry_allowed"] is not False):
        raise ValueError("REPARTITION_STOP_AND_LEDGER_REQUIRED")
    with sqlite3.connect((directory / "budget.sqlite").as_uri() + "?mode=ro", uri=True) as db:
        carry = db.execute("SELECT carry FROM budget WHERE id=1").fetchone()[0]
        # Never create, reserve, settle, or amend the stopped ledger.
        accounted = carry + sum(row[0] for row in db.execute("SELECT charged FROM calls"))
    if accounted != 5790336:
        raise ValueError("REPARTITION_LATEST_ACCOUNTING_REQUIRED")
    run, revision = ChapterCheckpointStore(directory / "chapters.sqlite", read_only=True).load(
        project_id=PROJECT, run_id=RUN, expected_source_sha256=report["runtime_source_sha256"])
    before = run.checkpoint()
    snapshot = run.snapshot()
    if (revision != 2 or snapshot["analysis_units"]["accepted_units"] != 0
            or snapshot["candidate"]["dialogue_results"] or run.generation_result() is not None):
        raise ValueError("REPARTITION_UNACCEPTED_STRUCTURE_ONLY_REQUIRED")
    review = StructureReviewSnapshot.model_validate(snapshot["candidate"]["structure_review_snapshot"])
    raw = RawStoryStructure.model_validate(read(directory / "structured-structure-probe-001.json")["response"])
    if review.raw != raw:
        raise ValueError("REPARTITION_ORIGINAL_RESPONSE_MISMATCH")
    source, _ = run._current_source()
    decision = decision_for(review)
    after, receipt = partition_scene(review, source_spans=source, decision=decision,
                                    expected_fingerprint=review.fingerprint())
    if replay_scene_partition(review, source_spans=source, receipt=receipt) != after:
        raise ValueError("REPARTITION_DRAFT_REPLAY_MISMATCH")
    try:
        run.review_scene_partition(expected_fingerprint=snapshot["fingerprint"], decision=decision.model_dump(mode="json"))
    except ValueError as exc:
        if str(exc) != "OTHER_STRUCTURE_REVIEW_REQUIRED":
            raise
    else:
        raise ValueError("REPARTITION_MUST_NOT_RELEASE_REVIEW_GATE")
    if run.checkpoint() != before:
        raise ValueError("REPARTITION_MUST_NOT_MUTATE_STOPPED_SESSION")
    check_guards(guards)
    positions = {s.id: s.paragraph_index for s in source}
    summary = {"kind": "SOURCE_BOUND_ADJACENT_REPARTITION_DRAFT", "version": 1,
        "status": "OFFLINE_DRAFT_PENDING_REVIEW_NOT_APPLIED", "provider_calls": 0,
        "new_accounted_micro_cny": 0, "accounted_micro_cny": accounted,
        "accepted_units": 0, "generated": False, "published": False, "human_signoff": False,
        "original_revision": revision, "original_snapshot_fingerprint": snapshot["fingerprint"],
        "source_file_sha256": SOURCE_FILE_SHA256, "runtime_source_sha256": snapshot["source_sha256"],
        "source_paragraphs": len(source), "original_scene_ranges": [[positions[s.start_span_id], positions[s.end_span_id]] for s in raw.scenes],
        "draft_ranges": [[positions[s.start_span_id], positions[s.end_span_id]] for s in after.raw.scenes],
        "draft_confidences": [s.confidence for s in after.raw.scenes],
        "pending_review_ids": after.normalized().pending_review_ids,
        "gate": "OTHER_STRUCTURE_REVIEW_REQUIRED", "protected_sha256": guards,
        "limits": ["7个来源区间不是7个已签收现场；背景和转述仍需后续层次复核。",
                   "第10段同段由传闻转入黄昏，第14段含窥探者报告；当前粒度不能切开SourceSpan。",
                   "族长、村人等群体人物身份尚未补齐，尚未验证实际台词归属。",
                   "没有确认低置信度场景；不解除旧STOP，不构成真实后继授权。"]}
    return {"summary": summary, "decision": decision.model_dump(mode="json"),
            "receipt": receipt, "draft": after.model_dump(mode="json")}


def export_draft(packet, output: Path):
    check_guards(packet["summary"]["protected_sha256"])
    if packet != build_draft():
        raise ValueError("REPARTITION_DRAFT_BINDING_CHANGED")
    output.mkdir(mode=0o700, exist_ok=False)
    for name, value in packet.items():
        write(output / f"{name}.json", value)
    check_guards(packet["summary"]["protected_sha256"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="optional NEW private draft directory; never resumes the trial")
    args = parser.parse_args()
    packet = build_draft()
    if args.output is not None:
        export_draft(packet, args.output)
    print(json.dumps(packet["summary"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
