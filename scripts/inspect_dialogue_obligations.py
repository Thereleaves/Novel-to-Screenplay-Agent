"""Offline obligation-protocol preflight and immutable prior-conflict inspection.

No execution mode, credentials, model calls, publication or evidence rewriting.
The previous joint judge responses are never relabeled as isolated observations.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from packages.agent import dialogue_obligations as protocol
from packages.agent import dialogue_pairwise_source as previous_judge
from packages.agent.human_dialogue_review import digest
from packages.infra.llm import DeepSeekProvider
from scripts.check_dialogue_pairwise_source import verify_saved
from scripts.dialogue_human_review import read_json
from scripts.inspect_dialogue_changes import _inside, development_cases
from scripts.prepare_dialogue_v2_review import file_sha256

ROOT = Path(__file__).resolve().parents[1]
PREVIOUS_RESULT = ROOT / "notes/reviews/A_DIALOGUE_PAIRWISE_SOURCE_RESULT_2026-11-13.json"
PREVIOUS_SHA256 = "6ad86d1d4ab5422a2ada3651df331e55a7b3168f136a1a1f6805e19ec11e87b4"


def preflight():
    profiles = []
    for p in development_cases():
        inputs = [("source", protocol.RawRequirements, protocol.messages_for_source(p["original"])),
                  ("original", protocol.RawObservations, protocol.messages_for_candidate(p["original"])),
                  ("proposed", protocol.RawObservations, protocol.messages_for_candidate(p["proposed"]))]
        rows = []
        for role, schema, messages in inputs:
            injected = DeepSeekProvider._with_schema(messages, json.dumps(schema.model_json_schema(), ensure_ascii=False))
            chars = sum(len(v) for message in injected for v in message.values())
            if chars > 40000:
                raise ValueError("OBLIGATION_PREFLIGHT_TOO_LARGE")
            rows.append({"role": role, "input_sha256": digest(json.loads(messages[-1]["content"])),
                         "messages_with_schema_sha256": digest(injected), "input_chars_with_schema": chars})
        profiles.append({"case_id": p["case_id"], "inputs": rows})
    return {"protocol": protocol.PROTOCOL, "prompt_version": protocol.PROMPT_VERSION,
            "status": "OFFLINE_PREFLIGHT_ONLY", "model_calls": 0, "writes": False,
            "profiles": profiles, "isolated_model_validation": "NOT_RUN",
            "decision": "KEEP_ORIGINAL", "automatic_publication_allowed": False}


def inspect_prior(directory):
    checked = verify_saved(directory)
    frozen = read_json(directory / "manifest.json")
    record = read_json(directory / "result.json")
    pairs = {p["case_id"]: p for p in frozen["pairs"]}
    rows = []
    files = sorted(directory.glob("structured-*.json"))
    if [p.name for p in files] != [f"structured-{i:02d}.json" for i in range(1, len(files) + 1)]:
        raise ValueError("PRIOR_STRUCTURED_SEQUENCE_INVALID")
    if len(files) > len(frozen["tasks"]):
        raise ValueError("PRIOR_TOO_MANY_RESPONSES")
    for number, path in enumerate(files):
        saved = read_json(path)
        task = frozen["tasks"][number]
        if saved["task"] != task:
            raise ValueError("PRIOR_TASK_BINDING_MISMATCH")
        p, raw = pairs[task["case_id"]], saved["response"]
        try:
            report = previous_judge.build_pairwise_report(raw, p["original"], p["proposed"],
                rubric=frozen["rubric"], first=task["first"])
            if number >= len(record["results"]) or record["results"][number] != {
                    "case_id": task["case_id"], "report": report}:
                raise ValueError("PRIOR_ACCEPTED_RECORD_MISMATCH")
            code = "VALID_UNDER_PRIOR_PROTOCOL_NOT_SEMANTIC_CERTIFICATION"
        except ValueError as exc:
            # Preserve the prior validator result. Do not complete or repair it.
            if number < len(record["results"]) or record.get("active_task") != task:
                raise ValueError("PRIOR_FAILURE_BINDING_MISMATCH") from exc
            code = str(exc) if re.fullmatch(r"[A-Z_]+", str(exc)) else "PRIOR_WIRE_VALIDATION_ERROR"
        rows.append({"task": task, "wire_sha256": digest(raw), "prior_validation": code,
                     "isolated_observation": "NOT_RUN", "verdict_rewritten": False})
    if len(files) < len(record["results"]):
        raise ValueError("PRIOR_STRUCTURED_RESPONSES_MISSING")
    return {"source_status": checked["source_status"], "result_file_sha256": file_sha256(directory / "result.json"),
            "responses": rows, "unattempted_tasks": frozen["tasks"][len(files):],
            "model_calls": 0, "writes": False, "decision": "KEEP_ORIGINAL"}


def inspect_frozen_prior():
    if file_sha256(PREVIOUS_RESULT) != PREVIOUS_SHA256:
        raise ValueError("PRIOR_PUBLIC_REPORT_CHANGED")
    report = read_json(PREVIOUS_RESULT)
    directory = _inside(ROOT, report["evidence_directory"])
    for name, expected in report["frozen_sha256"].items():
        if file_sha256(_inside(directory, name)) != expected:
            raise ValueError("PRIOR_FROZEN_EVIDENCE_CHANGED")
    return inspect_prior(directory)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--include-saved", action="store_true")
    args = parser.parse_args()
    try:
        result = preflight()
        if args.include_saved:
            result["prior_inspection"] = inspect_frozen_prior()
    except (ValueError, OSError, KeyError, TypeError):
        parser.exit(2, "OBLIGATION_OFFLINE_BINDING_REJECTED\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
