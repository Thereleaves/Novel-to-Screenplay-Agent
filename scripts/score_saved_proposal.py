"""Assess an unapplied proposal with two fresh, separately bound reports.

Default offline. Explicit execution allows at most four HTTP requests including
JSON repair, in original-then-proposed order. This is not a blinded experiment or
an independent-judge guarantee. No automatic application, retry, or publication.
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

from packages.agent.chapter_proposal import read_candidate_proposal
from packages.agent.dialogue_proposal import digest
from packages.agent.dialogue_quality import PROMPT_VERSION
from packages.agent.proposal_assessment import (
    PROTOCOL,
    assess_proposal_pair,
    proposal_assessment_inputs,
    read_proposal_assessment,
)
from packages.infra.bounded_llm import BoundedDeepSeekProvider, RequestBudget
from packages.storage.chapter_checkpoints import ChapterCheckpointStore

ROOT = Path(__file__).resolve().parents[1]


def load_proposal(store, bundle):
    binding = bundle["binding"]
    session, revision = store.load(project_id=binding["project_id"], run_id=binding["run_id"],
                                  expected_source_sha256=binding["source_sha256"])
    verified = read_candidate_proposal(session, revision, bundle)
    return session, revision, verified


async def execute(args):
    bundle = json.loads(args.proposal_bundle.read_text(encoding="utf-8"))
    store = ChapterCheckpointStore(args.database, read_only=True)
    session, revision, verified = load_proposal(store, bundle)
    if verified["status"] == "NO_CHANGE":
        return {"status": "NO_CHANGE", "model_calls": 0, "applied": False}
    _, original, proposed = proposal_assessment_inputs(session, revision, bundle)
    if not args.execute:
        return {"status": "DRY_RUN", "binding": bundle["binding"],
                "proposal_sha256": bundle["proposal"]["proposal_sha256"], "model_calls": 0,
                "logical_assessments": 2, "max_requests": 4, "max_output_tokens": 4096,
                "protocol": PROTOCOL, "applied": False}
    directory = args.workdir
    if directory is None or directory.resolve().parent != (ROOT / "data/real_acceptance").resolve():
        raise ValueError("FRESH_ISOLATED_OUTPUT_REQUIRED")
    key = os.environ.get("DEEPSEEK_API_KEY")
    if not key:
        raise ValueError("MODEL_KEY_REQUIRED")
    version = getattr(args, "rubric_version", "0.1")
    if version not in {"0.1", "0.2"}:
        raise ValueError("UNSUPPORTED_RUBRIC_VERSION")
    rubric = json.loads((ROOT / f"notes/fixtures/dialogue_quality_rubric_v{version}.json").read_text(encoding="utf-8"))
    manifest = {"proposal_bundle": bundle, "original_input": original.model_dump(),
                "proposed_input": proposed.model_dump(), "rubric": rubric, "prompt_version": PROMPT_VERSION,
                "protocol": PROTOCOL, "evaluator_independence": "NOT_ESTABLISHED", "max_requests": 4}
    directory.mkdir(mode=0o700, exist_ok=False)
    (directory / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    budget = RequestBudget(directory / "budget.sqlite", max_requests=4,
                           max_input_chars=40000, max_output_tokens=4096)
    record = {"status": "FAILED", "applied": False, "published": False,
              "manifest_sha256": digest(manifest), "structured_responses": []}
    provider = BoundedDeepSeekProvider(budget=budget, api_key=key,
        base_url=os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
        quality_model=os.environ.get("LLM_QUALITY_MODEL", "deepseek-chat"), timeout_seconds=90)

    class Recorder:
        async def generate_json(self, **kwargs):
            raw = await provider.generate_json(**kwargs)
            record["structured_responses"].append(raw.model_dump(mode="json"))
            return raw

    try:
        assessment = await assess_proposal_pair(Recorder(), session, revision, bundle, rubric=rubric)
        current_bundle = json.loads(args.proposal_bundle.read_text(encoding="utf-8"))
        if current_bundle != bundle:
            raise ValueError("SAVED_PROPOSAL_CHANGED")
        current, current_revision, _ = load_proposal(store, current_bundle)
        await read_proposal_assessment(current, current_revision, current_bundle, assessment, rubric=rubric)
        (directory / "proposal-assessment.json").write_text(json.dumps(assessment, ensure_ascii=False, indent=2), encoding="utf-8")
        record["status"] = "REPORTS_SAVED"
    except Exception as exc:  # noqa: BLE001 - retain safe evidence, never retry.
        record["error_type"] = type(exc).__name__
    finally:
        await provider.close()
        record["budget"] = budget.status()
        record["provider_calls"] = [{k: v for k, v in asdict(call).items() if k != "cost"}
                                    for call in provider.logger.records]
        (directory / "result.json").write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    return {key: record[key] for key in ("status", "budget", "applied")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--rubric-version", choices=["0.1", "0.2"], default="0.1")
    parser.add_argument("--database", type=Path, required=True)
    parser.add_argument("--proposal-bundle", type=Path, required=True)
    parser.add_argument("--workdir", type=Path)
    result = asyncio.run(execute(parser.parse_args()))
    print(json.dumps(result, ensure_ascii=False))
    return 1 if result["status"] == "FAILED" else 0


if __name__ == "__main__":
    raise SystemExit(main())
