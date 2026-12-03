"""Free, source-confirmed first-unit copy; no attribution or generation calls.

Defaults to memory only. --output creates a NEW private checkpoint directory;
--verify-saved only reads an existing preparation. Neither is paid authority.
"""
from __future__ import annotations

import argparse
import asyncio
import json
from copy import deepcopy
from pathlib import Path

from packages.agent.chapter_analysis import ChapterAnalysisSession, fingerprint
from packages.agent.chapter_runtime import ChapterRuntime
from packages.agent.narrative_layer_review import validate_narrative_review
from packages.agent.scene_partition_review import parse_partition_decision
from packages.agent.structure_review import StructureReviewSnapshot
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts import prepare_natural_10k_content_review as content
from scripts.run_last_ferry import write

parent = content.parent
ROOT = content.ROOT
REPORT = ROOT / "notes/reviews/A_NATURAL_10K_CONTENT_REVIEW_2026-11-29.json"
OUTPUT = ROOT / "data/real_acceptance/natural-10k-attribution-prepared-20261129"

# Source-specific AGENT judgments, not a generic semantic classifier or edits.
TRAIT_REVIEW = [
    ("我", "好奇心强", "LOCAL_UNCERTAIN_MOTIVE", [16],
     "原文恐怕大半也还是因为好奇心是一次探访的自我推测，不能推广为稳定的好奇心强。"),
    ("我", "感慨", "UNSUPPORTED_GLOBAL_TRAIT", [1, 16],
     "原文回顾相识和自述探访，没有把感慨作为人物稳定性格；不能凭叙述语气建立全局设定。"),
    ("魏连殳", "古怪", "REPORTED_CHARACTERIZATION", [2],
     "人们都说他古怪是他人评价，不能改成作者或系统认证的人格事实。"),
    ("魏连殳", "爱理不理", "REPORTED_CHARACTERIZATION", [2],
     "S城谈助中的评价应保留报告来源，不指示演员在所有场景均爱理不理。"),
    ("魏连殳", "喜欢管闲事", "REPORTED_CHARACTERIZATION", [2],
     "管别人的闲事来自旁人话柄，不能去掉来源后当作确定性格。"),
    ("魏连殳", "神色不动", "LOCAL_OBSERVED_BEHAVIOR", [8, 11],
     "到家谈判来自传说，大殓现场也描述神色不动；保留各处行为，不推广成所有场景的固定表情。"),
    ("魏连殳", "冷漠", "LOCAL_DESCRIPTION_NOT_GLOBAL_TRAIT", [16],
     "门口出见冷冷的是局部外在描述，不足以确定内在冷漠或全篇始终冷漠。"),
    ("魏连殳", "孝顺", "INFERRED_MOTIVE", [2, 11, 13],
     "寄钱、穿寿衣、长嚎是原文行为；孝顺属于对动机的概括，不据此新增心理、台词或动作。"),
    ("连殳的祖母", "年老病重", "TIME_BOUND_STATE", [4, 5],
     "年龄与患病是此时状态，随后已咽气；不能将病重作为后续任何时点都有效的设定。"),
]


def confirmed_decision(packet):
    after = StructureReviewSnapshot.model_validate(packet["draft"])
    spans = after.source_spans
    story = after.normalized().structure
    ids = {c.canonical_name: c.id for c in story.characters}

    def cite(index):
        return {"span_id": spans[index].id, "quote": spans[index].normalized_text}

    data = deepcopy(packet["decision"])
    data["character_confirmations"] = [
        {"character_id": ids["族长"], "citations": [cite(6), cite(8)],
         "reason": "确认原文族长/族长们的群体身份，仅限本单元称谓，不编造个体或宣称每处为同一个人。"},
        {"character_id": ids["村人"], "citations": [cite(7), cite(10), cite(15)],
         "reason": "确认原文村人们及口口相传者的群体称谓；不把内嵌转引另归魏连殳，不推定跨时点同一具体人。"},
    ]
    data["scene_confirmations"] = [{"part_index": 6, "citations": [cite(16), cite(17), cite(18)],
        "reason": "确认门口吊慰及道谢属于同一来源区间；二只保留为章节号，不生成新现场。置信度0.6不提高。"}]
    expected = [ids["族长"], ids["村人"], story.scenes[6].id]
    if after.normalized().pending_review_ids != expected:
        raise ValueError("ATTRIBUTION_EXPECTED_THREE_REVIEWS_REQUIRED")
    data["reason"] = "AGENT逐项确认两个群体身份及末区间来源边界；仅为归属前结构准备，不认可全局traits、不接受单元、不授权付费。"
    return parse_partition_decision(data).model_dump(mode="json")


def profile_audit(after):
    actual = [(c.mention, trait) for c in after.raw.characters for trait in c.traits]
    if actual != [(name, trait) for name, trait, _, _, _ in TRAIT_REVIEW]:
        raise ValueError("ATTRIBUTION_PROFILE_SCOPE_CHANGED")
    chars = {c.canonical_name: c.id for c in after.normalized().structure.characters}
    items = []
    for name, trait, kind, indexes, reason in TRAIT_REVIEW:
        items.append({"character_id": chars[name], "character_name": name, "original_trait": trait,
            "interpretation": kind, "global_trait_accepted": False,
            "citations": [{"span_id": after.source_spans[i].id, "quote": after.source_spans[i].normalized_text}
                          for i in indexes], "reason": reason})
    return {"version": 1, "status": "GENERATION_PROFILE_REVIEW_REQUIRED", "reviewer": "AGENT",
        "context_fingerprint": fingerprint({"characters": [c.model_dump(mode="json") for c in after.raw.characters],
                                            "source_spans": [s.model_dump(mode="json") for s in after.source_spans]}),
        "items": items, "traits_mutated": False,
        "role_type_review": {"character_id": chars["我"], "value": "叙述者",
            "reason": "原文第一人称回顾者身份可保留，但不由此选择画外音或把叙述全部改成台词。",
            "citations": [{"span_id": after.source_spans[1].id, "quote": after.source_spans[1].normalized_text}]},
        "attribution_consumes_traits_or_role": False, "generation_consumes_traits_and_role": True,
        "generation_profile_approved": False, "automatic_profile_guard_added": False}


def verify_attribution_projection(after):
    """Prove the current builder excludes profiles; don't silently strip runtime data."""
    previews = content.build_attribution_previews(after)
    altered = after.model_copy(deep=True)
    for character in altered.raw.characters:
        character.traits = ["ATTRIBUTION_PROFILE_SENTINEL"]
        character.role_type = "ATTRIBUTION_ROLE_SENTINEL"
    if content.build_attribution_previews(altered) != previews:
        raise ValueError("ATTRIBUTION_PROFILE_EXCLUSION_CHANGED")
    for request in previews["requests"]:
        payload = json.loads(request["messages"][1]["content"])
        if (any(set(c) != {"character_id", "canonical_name", "aliases"} for c in payload["cast"])
                or {"speech_audit", "expected_direct_speech", "narrative_layer_review"}.intersection(payload)):
            raise ValueError("ATTRIBUTION_UNREVIEWED_PAYLOAD")
    return previews


def validate_boundary(run):
    snapshot = run.snapshot()
    candidate = snapshot.get("candidate")
    if (not snapshot.get("require_structure_review") or candidate is None
            or candidate["structure_review_snapshot"] is None or candidate["pending_review_ids"]
            or candidate["structure_core"]["pending_review_ids"] or candidate["structure_core"]["unresolved"]
            or candidate["dialogue_results"] or candidate["story_structure"]["dialogues"]
            or snapshot["receipts"] or snapshot["publication_allowed"]
            or run.generation_result() is not None):
        raise ValueError("ATTRIBUTION_PREPARATION_BOUNDARY_REQUIRED")
    if ChapterAnalysisSession.from_checkpoint(run.checkpoint()).snapshot() != snapshot:
        raise ValueError("ATTRIBUTION_CHECKPOINT_REPLAY_CHANGED")
    before = run.checkpoint()
    try:
        run.accept_current({c["id"]: None for c in candidate["story_structure"]["characters"]},
                           expected_fingerprint=snapshot["fingerprint"])
    except ValueError as exc:
        if str(exc) != "LOCAL_REVIEW_REQUIRED":
            raise
    else:
        raise ValueError("ATTRIBUTION_MISSING_RESULT_MUST_BLOCK_ACCEPTANCE")
    if run.checkpoint() != before:
        raise ValueError("ATTRIBUTION_REJECTED_ACCEPTANCE_MUTATED_SESSION")
    return StructureReviewSnapshot.model_validate(candidate["structure_review_snapshot"])


def prepare():
    packet = content.prepare()
    report = parent.read(REPORT)
    directory = ROOT / report["real_evidence"]["draft_directory"]
    guards = dict(packet["summary"]["protected_sha256"])
    guards[REPORT.relative_to(ROOT).as_posix()] = parent.sha(REPORT)
    guards.update({(directory / name).relative_to(ROOT).as_posix(): digest
                   for name, digest in report["real_evidence"]["draft_sha256"].items()})
    parent.check_guards(guards)
    if any(parent.read(directory / f"{name}.json") != value for name, value in packet.items()):
        raise ValueError("ATTRIBUTION_CONTENT_PARENT_CHANGED")
    probe = parent.read(parent.REPORT)
    original, revision = ChapterCheckpointStore(ROOT / probe["evidence_directory"] / "chapters.sqlite", read_only=True).load(
        project_id=parent.PROJECT, run_id=parent.RUN, expected_source_sha256=probe["runtime_source_sha256"])
    if revision != 2:
        raise ValueError("ATTRIBUTION_PARENT_REVISION_CHANGED")
    before = original.checkpoint()
    reviewed = ChapterAnalysisSession.from_checkpoint(before)
    decision = confirmed_decision(packet)
    reviewed.review_scene_partition(expected_fingerprint=reviewed.snapshot()["fingerprint"], decision=decision)
    after = validate_boundary(reviewed)
    if (after.raw != StructureReviewSnapshot.model_validate(packet["draft"]).raw
            or after.source_spans != original._current_source()[0]):
        raise ValueError("ATTRIBUTION_CONFIRMATION_CHANGED_CONTENT")
    for scene in after.normalized().structure.scenes:
        spans = [s for s in after.source_spans if s.id in scene.source_span_ids]
        item = packet["narrative_reviews"][scene.id]
        if validate_narrative_review(scene, spans, item["review"]) != item:
            raise ValueError("ATTRIBUTION_NARRATIVE_BINDING_CHANGED")
    previews = verify_attribution_projection(after)
    if previews != packet["attribution_previews"] or original.checkpoint() != before:
        raise ValueError("ATTRIBUTION_SOURCE_OR_REQUEST_CHANGED")
    parent.check_guards(guards)
    summary = {"kind": "NATURAL_10K_ATTRIBUTION_PREPARATION", "version": 1,
        "status": "STRUCTURE_CONFIRMED_ATTRIBUTION_NOT_EXECUTED", "reviewer": "AGENT", "human_signoff": False,
        "project_id": parent.PROJECT, "run_id": parent.RUN, "original_revision": revision,
        "source_sha256": reviewed.snapshot()["source_sha256"],
        "original_checkpoint_fingerprint": fingerprint(before), "reviewed_snapshot_fingerprint": reviewed.snapshot()["fingerprint"],
        "reviewed_checkpoint_fingerprint": fingerprint(reviewed.checkpoint()),
        "confirmed_review_ids": after.confirmed_review_ids, "pending_review_ids": after.normalized().pending_review_ids,
        "source_paragraphs": len(after.source_spans), "source_ranges": packet["summary"]["source_ranges"],
        "source_file_sha256": packet["summary"]["source_file_sha256"],
        "narrative_fragment_count": packet["summary"]["fragment_count"], "profile_items_requiring_generation_review": 9,
        "attribution_request_count": len(previews["requests"]), "requests_unchanged_from_draft": True,
        "model_calls": 0, "new_accounted_micro_cny": 0, "accounted_micro_cny": packet["summary"]["accounted_micro_cny"],
        "paid_execution_authorized": False, "accepted_units": 0, "generated": False, "published": False,
        "generation_ready": False, "protected_sha256": guards,
        "limits": ["仅确认首单元三项来源结构问题，不是全文分析完成或人类签收。",
            "新副本保留原project/run/source身份以保持引用，不能冒充新模型运行或解除旧STOP。",
            "默认归属请求不含traits/role_type，但生成请求包含；9项traits需生成前限定或移除，本轮不改原始数据。",
            "人物设定待办是显式审计记录，不是新增自动语义门禁；现有未归属/未完成分析门槛仍有效。",
            "7请求只做预览，没构造Provider、没有预算库、不接收付费执行参数。",
            "真实后继需新的范围/请求数/金额/首败停止授权；余额不是旧STOP续跑许可。"]}
    return original, reviewed, {"summary": summary, "decision": decision,
        "partition_receipt": reviewed.snapshot()["scene_partition_reviews"][-1]["receipt"],
        "profile_audit": profile_audit(after), "narrative_reviews": packet["narrative_reviews"],
        "speech_audit": packet["speech_audit"], "attribution_previews": previews}


def verify_saved(directory):
    original, expected, packet = prepare()
    expected_files = {"preparation.json", "result.json", "receipt.json", "chapters.sqlite"}
    if {p.name for p in directory.iterdir()} != expected_files:
        raise ValueError("ATTRIBUTION_SAVED_FILES_CHANGED")
    if directory.stat().st_mode & 0o777 != 0o700 or any((directory / name).stat().st_mode & 0o777 != 0o600 for name in expected_files):
        raise ValueError("ATTRIBUTION_PRIVATE_PERMISSIONS_REQUIRED")
    if parent.read(directory / "preparation.json") != packet:
        raise ValueError("ATTRIBUTION_PREPARATION_CHANGED")
    result = parent.read(directory / "result.json")
    receipt = parent.read(directory / "receipt.json")
    expected_receipt = {"kind": "OFFLINE_STRUCTURE_CONFIRMATION_ONLY", "revision": 2, "model_calls": 0,
        "files_sha256": {name: parent.sha(directory / name) for name in ("preparation.json", "result.json", "chapters.sqlite")}}
    if (receipt != expected_receipt or type(receipt.get("revision")) is not int
            or type(receipt.get("model_calls")) is not int
            or result != {"status": "SUCCEEDED", "revision": 2, "snapshot": expected.snapshot()}
            or type(result.get("revision")) is not int):
        raise ValueError("ATTRIBUTION_SAVED_RECEIPT_CHANGED")
    database = directory / "chapters.sqlite"
    digest = parent.sha(database)
    loaded, revision = ChapterCheckpointStore(database, read_only=True).load(
        project_id=parent.PROJECT, run_id=parent.RUN, expected_source_sha256=packet["summary"]["source_sha256"])
    after = validate_boundary(loaded)
    if (revision != 2 or loaded.checkpoint() != expected.checkpoint()
            or verify_attribution_projection(after) != packet["attribution_previews"] or parent.sha(database) != digest
            or fingerprint(original.checkpoint()) != packet["summary"]["original_checkpoint_fingerprint"]):
        raise ValueError("ATTRIBUTION_SAVED_BOUNDARY_CHANGED")
    parent.check_guards(packet["summary"]["protected_sha256"])
    return {"status": "SAVED_READBACK_PASS_NO_CALLS", "revision": revision,
            "snapshot_fingerprint": loaded.snapshot()["fingerprint"], "protected_file_count": len(packet["summary"]["protected_sha256"])}


async def save(directory, prepared=None):
    prepared = prepare() if prepared is None else prepared
    original, reviewed, packet = prepared
    fresh_original, fresh_reviewed, fresh_packet = prepare()
    if (packet != fresh_packet or original.checkpoint() != fresh_original.checkpoint()
            or reviewed.checkpoint() != fresh_reviewed.checkpoint()):
        raise ValueError("ATTRIBUTION_EXPORT_BINDING_CHANGED")
    parent.check_guards(packet["summary"]["protected_sha256"])
    directory.mkdir(mode=0o700, exist_ok=False)
    write(directory / "preparation.json", packet)
    store = ChapterCheckpointStore(directory / "chapters.sqlite")
    store.path.chmod(0o600)
    revision = store.save(original, expected_revision=0, request_id="offline-original-boundary-copy")
    command = {"project_id": parent.PROJECT, "run_id": parent.RUN,
        "source_sha256": packet["summary"]["source_sha256"], "expected_revision": revision,
        "request_id": "offline-source-confirmations", "action": "review_scene_partition",
        "arguments": {"decision": packet["decision"]}}
    runtime = ChapterRuntime(store)
    result = await runtime.execute(**command)
    if result != {"status": "SUCCEEDED", "revision": 2, "snapshot": reviewed.snapshot()}:
        raise ValueError("ATTRIBUTION_OFFLINE_COMMAND_FAILED")
    digest = parent.sha(store.path)
    if await runtime.execute(**command) != result or parent.sha(store.path) != digest:
        raise ValueError("ATTRIBUTION_COMMAND_REPLAY_CHANGED")
    write(directory / "result.json", result)
    write(directory / "receipt.json", {"kind": "OFFLINE_STRUCTURE_CONFIRMATION_ONLY", "revision": 2, "model_calls": 0,
        "files_sha256": {name: parent.sha(directory / name) for name in ("preparation.json", "result.json", "chapters.sqlite")}})
    return verify_saved(directory)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--output", type=Path, help="new private directory, never overwrites or calls a model")
    group.add_argument("--verify-saved", type=Path, help="read-only verification of a previously saved preparation")
    args = parser.parse_args()
    if args.verify_saved is not None:
        result = verify_saved(args.verify_saved)
    elif args.output is not None:
        result = asyncio.run(save(args.output))
    else:
        result = prepare()[2]["summary"]
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
