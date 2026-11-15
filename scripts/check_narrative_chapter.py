"""Frozen, stepwise real-model acceptance of one original naturalistic story.

Dry-run by default. No automatic review, paid retries, adoption or publication.
An independent literal oracle checks text, speakers and duplicate occurrences;
semantic acceptance remains a separate explicit engineering inspection.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import re
import sys
from dataclasses import asdict
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from packages.agent.chapter_analysis import ChapterAnalysisSession
from packages.agent.state import AgentState
from packages.infra.parsing import parse_text
from scripts.check_segmented_chapter import RecordedProvider, validate_command

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "notes/fixtures/original/borrowed_light_20261111.txt"
ORACLE = SOURCE.with_suffix(".expected.json")
PROJECT = "real-borrowed-light"
RUN = f"run:{PROJECT}:context-v03"
UNIT_CHARS = 2600
# New v0.3-context experiment only; never extend/reset the stopped v1 ledger.
# 3 structure calls + up to 10 attribution + 10 generation + 3 bounded repairs.
LIMITS = {"max_requests": 26, "max_input_chars": 40000, "max_output_tokens": 8192}


def source_text():
    return SOURCE.read_text("utf-8")


def fresh_session():
    doc = parse_text(source_text(), filename=SOURCE.name)
    return ChapterAnalysisSession(doc.spans, state=AgentState(project_id=PROJECT, run_id=RUN,
        source_artifact_id=f"experimental-source:{doc.source_hash}"),
        max_chapter_chars=UNIT_CHARS, split_long_chapters=True)


def model_settings():
    return {"base_url": os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
            "fast_model": os.environ.get("LLM_FAST_MODEL", "deepseek-chat"),
            "quality_model": os.environ.get("LLM_QUALITY_MODEL", "deepseek-chat"),
            "timeout_seconds": 120}


def expected_dialogues(spans):
    rows = json.loads(ORACLE.read_text("utf-8"))["dialogues"]
    by_paragraph = {s["paragraph_index"]: s for s in spans}
    expected = []
    for row in rows:
        span = by_paragraph.get(row["paragraph"])
        if span is None:
            continue
        text = span["normalized_text"]
        if not text.startswith(row["speaker"]) or f'“{row["text"]}”' not in text:
            raise ValueError("SOURCE_ORACLE_MISMATCH")
        expected.append({"speaker": row["speaker"], "text": row["text"], "source_span_ids": [span["id"]]})
    # An omitted or duplicated expected quotation must not silently pass.
    quoted = [(s["id"], q) for s in spans for q in re.findall(r"“([^”]+)”", s["normalized_text"])]
    if quoted != [(d["source_span_ids"][0], d["text"]) for d in expected]:
        raise ValueError("ORACLE_DOES_NOT_COVER_QUOTES")
    return expected


def manifest():
    session = fresh_session()
    paths = sorted({*ROOT.glob("packages/**/*.py"), ROOT / "apps/api/chapter_experiment.py",
                    ROOT / "scripts/serve_chapter_experiment.py",
                    ROOT / "scripts/check_segmented_chapter.py", Path(__file__).resolve(), SOURCE, ORACLE})
    return {"version": "narrative-acceptance-v2-context-v03", "project_id": PROJECT, "run_id": RUN,
        "source_text_sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
        "source_sha256": session.snapshot()["source_sha256"], "characters": len(source_text()),
        "chapter_count": session.snapshot()["chapter_count"], "plan": session.snapshot()["analysis_units"],
        "oracle": json.loads(ORACLE.read_text("utf-8")), "limits": LIMITS, "model": model_settings(),
        "expected_dialogues": expected_dialogues(session.checkpoint()["payload"]["spans"]),
        "implementation_sha256": {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
        "stop_conditions": ["failed/incomplete command or checkpoint error", "truncation/provider error",
                            "literal or semantic mismatch", "budget exhaustion", "changed input/code/profile"],
        "scope": "One authored engineering regression, not blind generalization, statistical efficacy or human signoff",
        "method_reference": {"title": "Scientific Agent Skills: A Library of Procedural Knowledge for Research Agents",
            "authors": "Timothy Kassis, Vinayak Agarwal, Yuhuan He, Darshil Patel, Aubrey M. Brueckner",
            "year": 2026, "url": "https://arxiv.org/abs/2609.00065",
            "use": "experimental-design skill: freeze criteria before collection; do not count scenes as independent stories"}}


def inspect_session(session):
    payload = session.checkpoint()["payload"]
    snapshot = payload["snapshot"]
    plan = snapshot["analysis_units"]
    current = plan["current_unit_index"]
    unit = plan["units"][current] if current is not None else None
    spans = [s for s in payload["spans"] if unit is None or s["id"] in unit["source_span_ids"]]
    expected = expected_dialogues(spans)
    candidate = snapshot["candidate"]
    story = candidate.get("story_structure") if candidate else None
    actual = []
    coverage = "NOT_READY"
    if story:
        names = {c["id"]: c["canonical_name"] for c in story["characters"]}
        actual = [{"speaker": names.get(d["speaker_id"]), "text": d["text"], "source_span_ids": d["source_span_ids"]}
                  for d in story["dialogues"]]
        covered = [sid for scene in story["scenes"] for sid in scene["source_span_ids"]]
        coverage = "PASS" if covered == [s["id"] for s in spans] else "FAIL"
    ready = bool(story and not candidate["structure_review_snapshot"])
    generated = session.generation_result()
    generation_oracle = None
    if generated and generated["candidate"]:
        names = {c["id"]: c["canonical_name"] for c in snapshot["accepted_structure"]["characters"]}
        blocks = [b for scene in generated["candidate"]["screenplay"]["scenes"] for b in scene["blocks"]]
        lines = [{"speaker": names.get(b["speaker_id"]), "text": b["text"], "source_span_ids": b["source_span_ids"]}
                 for b in blocks if b["block_type"] == "DIALOGUE"]
        generation_oracle = {"status": "PASS" if lines == expected_dialogues(payload["spans"]) else "FAIL",
                             "actual_dialogues": lines, "semantic_review": "REQUIRED_NOT_IMPLIED_BY_LITERAL_PASS"}
    return {"unit": unit, "source_spans": spans, "expected_dialogues": expected,
        "candidate": candidate, "actual_dialogues": actual,
        "dialogue_oracle": "PASS" if ready and actual == expected else "FAIL" if ready else "NOT_READY",
        "source_coverage": coverage, "generation_oracle": generation_oracle,
        "accepted_structure": snapshot["accepted_structure"], "generation_result": generated}


def inspection_failed(check):
    return (check.get("dialogue_oracle") == "FAIL" or check.get("source_coverage") == "FAIL"
            or (check.get("generation_oracle") or {}).get("status") == "FAIL")


def private_json(path, value):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)


async def execute(directory, *, action, revision=None, request_id=None, arguments=None):
    from packages.agent.chapter_runtime import ChapterRuntime
    from packages.infra.bounded_llm import BoundedDeepSeekProvider, RequestBudget
    from packages.storage.chapter_checkpoints import ChapterCheckpointStore
    from scripts.serve_chapter_experiment import validate_existing_workdir

    if directory.resolve().parent != (ROOT / "data/real_acceptance").resolve():
        raise ValueError("ISOLATED_ACCEPTANCE_DIRECTORY_REQUIRED")
    frozen = manifest()
    if action == "init":
        directory.mkdir(mode=0o700, parents=True, exist_ok=False)
        private_json(directory / "manifest.json", frozen)
        fd = os.open(directory / "source.txt", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(source_text())
        RequestBudget(directory / "budget.sqlite", **LIMITS)
        store = ChapterCheckpointStore(directory / "chapters.sqlite")
        store.save(fresh_session(), expected_revision=0, request_id="import")
        for name in ("budget.sqlite", "chapters.sqlite"):
            (directory / name).chmod(0o600)
        return {"status": "INITIALIZED_NO_MODEL", "revision": 1, "characters": frozen["characters"],
                "units": len(frozen["plan"]["units"]), "limits": LIMITS}
    if (not (directory / "manifest.json").is_file()
            or json.loads((directory / "manifest.json").read_text("utf-8")) != frozen
            or not (directory / "source.txt").is_file()
            or (directory / "source.txt").read_text("utf-8") != source_text()
            or not (directory / "budget.sqlite").is_file() or not (directory / "chapters.sqlite").is_file()):
        raise ValueError("FROZEN_ACCEPTANCE_CHANGED_OR_INCOMPLETE")
    binding = {"project_id": PROJECT, "run_id": RUN, "source_sha256": frozen["source_sha256"]}
    reader = ChapterCheckpointStore(directory / "chapters.sqlite", read_only=True)
    session, current = reader.load(project_id=PROJECT, run_id=RUN, expected_source_sha256=frozen["source_sha256"])
    if action == "inspect":
        return {"revision": current, "snapshot": session.snapshot(), "inspection": inspect_session(session)}
    if (directory / "STOP.json").exists():
        raise ValueError("ACCEPTANCE_STOPPED_ON_SEMANTIC_REVIEW")
    for evidence in directory.glob("step-*.json"):
        previous = json.loads(evidence.read_text("utf-8"))
        if previous.get("status") != "SUCCEEDED" or inspection_failed(previous.get("inspection", {})):
            raise ValueError("ACCEPTANCE_STOPPED_ON_PREVIOUS_EVIDENCE")
    args = arguments if arguments is not None else {}
    validate_command(action, args)
    if revision != current or not request_id or not re.fullmatch(r"[a-z0-9-]{1,60}", request_id):
        raise ValueError("CURRENT_REVISION_AND_UNIQUE_REQUEST_REQUIRED")
    if session.snapshot()["error"]:
        raise ValueError("ACCEPTANCE_STOPPED_ON_FAILURE")
    check = inspect_session(session)
    if inspection_failed(check) or (action == "accept" and check["dialogue_oracle"] != "PASS"):
        raise ValueError("ACCEPTANCE_STOPPED_ON_ORACLE_MISMATCH")
    validate_existing_workdir(directory, **LIMITS)
    budget = RequestBudget(directory / "budget.sqlite", **LIMITS)
    if action == "generate":
        status = budget.status()
        if len(session.snapshot()["accepted_structure"]["scenes"]) > status["max_requests"] - status["reserved_requests"]:
            raise ValueError("INSUFFICIENT_BUDGET_FOR_ONE_CALL_PER_SCENE")
    provider = None
    if action in {"analyze", "continue", "generate"}:
        key = os.environ.get("DEEPSEEK_API_KEY")
        if not key:
            raise ValueError("REAL_MODEL_KEY_REQUIRED")
    # Reserve the receipt before any potentially paid call. Process death leaves
    # an unreadable/incomplete receipt, which blocks continuation rather than retry.
    fd = os.open(directory / f"step-{request_id}.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    receipt = {"status": "INCOMPLETE", "action": action, "arguments": args, "request_id": request_id,
               "reviewer": "AGENT_ENGINEERING_NOT_HUMAN", "published": False}
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        try:
            if action in {"analyze", "continue", "generate"}:
                provider = RecordedProvider(BoundedDeepSeekProvider(budget=budget, api_key=key,
                    **frozen["model"]), directory, request_id)
            result = await ChapterRuntime(ChapterCheckpointStore(reader.path)).execute(**binding,
                expected_revision=current, request_id=request_id, action=action, arguments=args, provider=provider)
            saved, saved_revision = reader.load(project_id=PROJECT, run_id=RUN,
                                               expected_source_sha256=frozen["source_sha256"])
            if saved_revision != result["revision"] or saved.snapshot() != result["snapshot"]:
                raise ValueError("CHECKPOINT_READBACK_MISMATCH")
            receipt.update(status=result["status"], result=result, inspection=inspect_session(saved), readback_verified=True)
        finally:
            receipt["provider_calls"] = []
            if provider:
                await provider.close()
                for item in provider.logger.records:
                    record = asdict(item)
                    record.pop("cost", None)
                    receipt["provider_calls"].append(record)
            receipt["budget"] = budget.status()
            json.dump(receipt, stream, ensure_ascii=False, indent=2)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--workdir", type=Path)
    parser.add_argument("--action", default="inspect", choices=["init", "inspect", "analyze", "continue",
        "review_structure", "review_dialogue", "review_scene_metadata", "accept", "generate"])
    parser.add_argument("--revision", type=int)
    parser.add_argument("--request-id")
    parser.add_argument("--arguments", default="{}")
    args = parser.parse_args()
    if not args.execute:
        plan = manifest()
        print(json.dumps({"status": "DRY_RUN_NO_WRITES_NO_MODEL", "characters": plan["characters"],
                          "plan": plan["plan"], "limits": LIMITS}, ensure_ascii=False))
        return 0
    if args.workdir is None:
        parser.error("--workdir required")
    try:
        result = asyncio.run(execute(args.workdir, action=args.action, revision=args.revision,
            request_id=args.request_id, arguments=json.loads(args.arguments)))
    except Exception as exc:  # noqa: BLE001 -- Never log provider bodies/keys.
        print(json.dumps({"status": "ACCEPTANCE_STOPPED", "error_type": type(exc).__name__}))
        return 1
    if args.action in {"init", "inspect"}:
        print(json.dumps(result, ensure_ascii=False))
        return 0
    check = result.get("inspection", {})
    print(json.dumps({"status": result["status"], "revision": result.get("result", {}).get("revision"),
        "budget": result["budget"], "dialogue_oracle": check.get("dialogue_oracle"),
        "source_coverage": check.get("source_coverage"),
        "generation_oracle": (check.get("generation_oracle") or {}).get("status"),
        "pending_review_ids": (check.get("candidate") or {}).get("pending_review_ids", [])}, ensure_ascii=False))
    return 0 if result["status"] == "SUCCEEDED" and not inspection_failed(check) else 1


if __name__ == "__main__":
    raise SystemExit(main())
