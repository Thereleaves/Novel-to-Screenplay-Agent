"""Zero-provider acceptance of identity review on a new checkpoint, not the frozen original."""
from __future__ import annotations

import asyncio
import hashlib
import json
from pathlib import Path

from packages.agent.chapter_runtime import ChapterRuntime
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.check_borrowed_identity import PROJECT, RUN, inputs

ROOT = Path(__file__).resolve().parents[1]
PRIOR = ROOT / "data/real_acceptance/borrowed-identity-v015-20261115"
OUTPUT = ROOT / "data/real_acceptance/borrowed-entity-review-20261116"


async def main():
    names = ["plan.json", "receipt.json", "currency.sqlite", "chapters.sqlite", "final-snapshot.json"]

    def hashes():
        return {name: hashlib.sha256((PRIOR / name).read_bytes()).hexdigest() for name in names}

    before = hashes()
    fresh, _ = inputs()
    source = fresh.snapshot()["source_sha256"]
    session, _ = ChapterCheckpointStore(PRIOR / "chapters.sqlite", read_only=True).load(
        project_id=PROJECT, run_id=RUN, expected_source_sha256=source)
    state = session.snapshot()
    local = next(c for c in state["candidate"]["structure_core"]["structure"]["characters"]
                 if c["canonical_name"] == "老陈")
    target = next(c for c in state["accepted_structure"]["characters"] if c["canonical_name"] == "陈岳")
    quote = "周岑一直把陈岳称作老陈，许宁也知道老陈和陈岳是同一个人。"
    span = next(s for s in fresh.checkpoint()["payload"]["spans"] if quote in s["normalized_text"])
    decision = {"review_id": "structure-issue:borrowed-identity:0", "local_character_id": local["id"],
                "target_character_id": target["id"], "citations": [{"span_id": span["id"], "quote": quote}],
                "reason": "A 工程复核：前章明确说明老陈与陈岳是同一个人，复用已接受人物；不是模型自动判定。"}
    OUTPUT.mkdir(parents=True, exist_ok=False)
    store = ChapterCheckpointStore(OUTPUT / "chapters.sqlite")
    store.save(session, expected_revision=0, request_id="frozen-original-copy")
    command = {"project_id": PROJECT, "run_id": RUN, "source_sha256": source,
               "expected_revision": 1, "request_id": "source-bound-identity-review",
               "action": "review_entity_identity", "arguments": {"decision": decision}}
    result = await ChapterRuntime(store).execute(**command)
    if result["status"] != "SUCCEEDED":
        raise ValueError("IDENTITY_REVIEW_FAILED")
    if await ChapterRuntime(store).execute(**command) != result:
        raise ValueError("IDEMPOTENCY_FAILED")
    restored, revision = ChapterCheckpointStore(store.path, read_only=True).load(
        project_id=PROJECT, run_id=RUN, expected_source_sha256=source)
    current = restored.snapshot()
    if current != result["snapshot"] or current["candidate"]["pending_review_ids"]:
        raise ValueError("RESTORE_FAILED")
    if before != hashes() or session.snapshot() != state:
        raise ValueError("FROZEN_ORIGINAL_CHANGED")
    report = {"date": "2026-11-16", "status": "IDENTITY_REVIEWED_AWAITING_ATTRIBUTION",
              "new_model_calls": 0, "new_cost_cny": 0, "previous_accounted_cny": 4.104718,
              "remaining_original_budget_cny": 5.895282, "provider_invoice_verified": False,
              "checkpoint": str(store.path.relative_to(ROOT)), "revision": revision,
              "checkpoint_version": restored.checkpoint()["payload"]["version"],
              "idempotent_replay": "PASS", "restore": "PASS", "original_hashes_unchanged": before,
              "decision": decision, "accepted_chapters": current["accepted_chapters"],
              "limitations": ["Explicit engineering review, not independent human signoff",
                              "Attribution, chapter 3 and full 200k model experiment not executed",
                              "Only one final identity issue per unit is supported"]}
    for name, value in [("result.json", report), ("snapshot.json", current)]:
        with (OUTPUT / name).open("x", encoding="utf-8") as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
