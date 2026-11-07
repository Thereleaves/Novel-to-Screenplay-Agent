"""One synthetic real-model analysis through the experimental HTTP contract.

No auto-review, publication, retry loop or overwrite. Evidence stays in a fresh
private directory. This validates connectivity, not literary quality/capacity.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from dataclasses import asdict
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

SOURCE = ('第一章 档案室\n白天，林澈和苏晚站在档案室的桌旁。桌上放着封好的红色文件袋。\n'
          '林澈对苏晚说：“今晚把文件袋带到庭院，先不要拆。”\n'
          '苏晚回答：“我记住了。”\n苏晚把文件袋放进布包。\n'
          '第二章 庭院\n当晚，林澈和苏晚在庭院见面。苏晚把封好的文件袋放在石桌上。\n'
          '苏晚对林澈说：“先等通知，还是不要拆。”\n林澈回答：“好。”')


async def run(workdir: Path) -> dict:
    import httpx

    from apps.api.chapter_experiment import create_chapter_experiment_app
    from packages.infra.bounded_llm import BoundedDeepSeekProvider, RequestBudget
    from packages.storage.chapter_checkpoints import ChapterCheckpointStore

    key = os.environ.get("DEEPSEEK_API_KEY")
    if not key:
        raise ValueError("REAL_MODEL_KEY_REQUIRED")
    workdir.mkdir(mode=0o700, parents=True, exist_ok=False)
    budget = RequestBudget(workdir / "budget.sqlite", max_requests=4,
                           max_input_chars=40000, max_output_tokens=4096)
    provider = BoundedDeepSeekProvider(budget=budget, api_key=key,
        base_url=os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
        fast_model=os.environ.get("LLM_FAST_MODEL", "deepseek-chat"),
        quality_model=os.environ.get("LLM_QUALITY_MODEL", "deepseek-chat"), timeout_seconds=90)
    store = ChapterCheckpointStore(workdir / "chapters.sqlite")
    import secrets
    token = secrets.token_urlsafe(32)
    app = create_chapter_experiment_app(enabled=True, store=store, provider=provider, access_token=token)
    summary = {"status": "INCOMPLETE", "real_provider": True,
               "scope": "first chapter analysis; no automatic review/generation/publication",
               "billing_verified": False}
    try:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
            base_url="http://experiment", headers={"X-Chapter-Token": token}) as client:
            prefix = "/experimental/chapters/real-smoke/run:real-smoke"
            imported = await client.put(prefix + "/source-text", json={"request_id": "import",
                                                                        "text": SOURCE})
            imported.raise_for_status()
            initial = imported.json()
            source_hash = initial["snapshot"]["source_sha256"]
            response = await client.post(prefix + "/commands", json={
                "request_id": "analyze-once", "source_sha256": source_hash,
                "expected_revision": initial["revision"], "action": "analyze"})
            response.raise_for_status()
            result = response.json()
            # Re-open SQLite through a fresh store; require exact committed readback.
            restored, revision = ChapterCheckpointStore(store.path).load(
                project_id="real-smoke", run_id="run:real-smoke", expected_source_sha256=source_hash)
            if revision != result["revision"] or restored.snapshot() != result["snapshot"]:
                raise ValueError("CHECKPOINT_READBACK_MISMATCH")
            before = budget.status()
            replay = await client.post(prefix + "/commands", json={
                "request_id": "analyze-once", "source_sha256": source_hash,
                "expected_revision": initial["revision"], "action": "analyze"})
            if replay.status_code != 200 or replay.json() != result or budget.status() != before:
                raise ValueError("IDEMPOTENT_REPLAY_MISMATCH")
            (workdir / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), "utf-8")
            summary.update(status=result["status"], checkpoint_readback=True, replay_without_call=True,
                snapshot_status=result["snapshot"]["status"], source_sha256=source_hash,
                chapter_count=result["snapshot"]["chapter_count"])
    finally:
        await provider.close()
        summary["budget"] = budget.status()
        records = [asdict(item) for item in provider.logger.records]
        for record in records:
            record.pop("cost", None)  # Static price defaults are not billing evidence.
        summary["provider_calls"] = records
        (workdir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), "utf-8")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--workdir", type=Path)
    args = parser.parse_args()
    if not args.execute:
        print("DRY_RUN: no files or Provider calls; maximum 4 requests / 4096 output tokens each")
        return 0
    if args.workdir is None:
        parser.error("--workdir required")
    try:
        summary = asyncio.run(run(args.workdir))
    except Exception as exc:  # noqa: BLE001 - CLI boundary must redact provider exceptions.
        print("REAL_MODEL_CHECK_FAILED:", type(exc).__name__)  # Never print credentials/provider body.
        return 1
    print(json.dumps({k: v for k, v in summary.items() if k != "provider_calls"}, ensure_ascii=False))
    return 0 if summary["status"] == "SUCCEEDED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
