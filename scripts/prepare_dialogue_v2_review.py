"""Build seven-pair human packets from frozen v0.2 outputs, with zero model calls.

Default validates only. Requires local private evidence (not included in Git).
This is a fixed diagnostic pilot, not a quality certification or release command.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import sys
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from packages.agent.chapter_quality import validate_saved_quality_report
from packages.agent.dialogue_quality import QualityInput
from packages.agent.dialogue_wording import RawWordingProposal, WordingPlan, validate_wording
from packages.agent.human_dialogue_review import (
    THREE_REVIEWER_PROTOCOL,
    THREE_REVIEWERS,
    digest,
    packets,
    validate_study,
)
from scripts.dialogue_human_review import prepare, read_json, write_json

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "notes/reviews/A_DIALOGUE_V2_HUMAN_PLAN_2026-11-11.json"
GUIDE = ROOT / "notes/handoffs/TEAM_DIALOGUE_V2_REVIEW_GUIDE_2026-11-11.md"
PAIR_IDS = ("workshop_instruction", "rain_retry", "quoted_reminder", "historical_punctuation_anchor")
CONTROL_IDS = ("knowledge", "reported_speech", "meaningful_repeat")


def file_sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def bound_json(spec):
    path = (ROOT / spec["path"]).resolve()
    if not path.is_relative_to(ROOT.resolve()) or file_sha256(path) != spec["sha256"]:
        raise ValueError("FROZEN_INPUT_MISMATCH")
    return read_json(path)


def indexed(rows, key, expected):
    result = {row[key]: row for row in rows}
    if len(result) != len(rows) or set(result) != set(expected):
        raise ValueError("FROZEN_CASE_SET_MISMATCH")
    return result


async def load_study(plan_path=PLAN):
    plan = read_json(plan_path)
    if (plan["protocol"] != "dialogue-v2-human-materials-1"
            or plan["status"] != "FROZEN_BEFORE_NEW_HUMAN_COLLECTION"
            or plan["rubric_version"] != "dialogue-quality-0.2"
            or plan["pair_ids"] != list(PAIR_IDS) or plan["control_ids"] != list(CONTROL_IDS)
            or plan["reviewers"] != list(THREE_REVIEWERS)
            or type(plan["seed"]) is not int or plan["model_calls_max"] != 0
            or plan["automatic_application"] is not False or plan["automatic_publication"] is not False):
        raise ValueError("FIXED_HUMAN_PLAN_REQUIRED")
    inputs = {key: bound_json(plan["inputs"][key]) for key in (
        "trial_report", "manifest", "result", "rubric", "historical_study")}
    frozen, result, rubric = (inputs[k] for k in ("manifest", "result", "rubric"))
    if (frozen["protocol"] != "dialogue-quality-v2-fixed-trial-1"
            or frozen["rubric"] != rubric or rubric["version"] != plan["rubric_version"]
            or result["manifest_sha256"] != digest(frozen)
            or result["status"] != "COMPLETE_NEEDS_CONTENT_REVIEW"
            or result["decision"] != "KEEP_ORIGINAL"
            or any(result[k] is not False for k in (
                "applied", "published", "rubric_calibrated", "quality_improvement_established"))):
        raise ValueError("FROZEN_TRIAL_BINDING_MISMATCH")
    # Bind which saved attempt the organizer report described, not a
    # conveniently selected replacement result with newly computed input hashes.
    manifest_path = Path(plan["inputs"]["manifest"]["path"])
    result_path = Path(plan["inputs"]["result"]["path"])
    attempts = [a for a in inputs["trial_report"]["attempts"]
                if Path(a["directory"]) == manifest_path.parent]
    if (len(attempts) != 1 or manifest_path.name != "manifest.json"
            or result_path != manifest_path.with_name("result.json")
            or attempts[0]["status"] != result["status"]
            or attempts[0]["manifest_file_sha256"] != plan["inputs"]["manifest"]["sha256"]
            or attempts[0]["result_file_sha256"] != plan["inputs"]["result"]["sha256"]):
        raise ValueError("TRIAL_REPORT_BINDING_MISMATCH")

    old = await validate_study(inputs["historical_study"])
    old_pairs = {p.pair_id: p for p in old.pairs}
    specs = indexed(frozen["pairs"], "case_id", PAIR_IDS)
    rows = indexed(result["pairs"], "case_id", PAIR_IDS)
    pairs = []
    for name in PAIR_IDS:
        spec, row = specs[name], rows[name]
        if (row["status"] != "SCORED_NEEDS_CONTENT_REVIEW"
                or row["provenance"] != spec["provenance"]
                or row["inputs"]["original"] != spec["original"]
                or set(row["reports"]) != {"original", "proposed"}):
            raise ValueError("SAVED_PAIR_MISMATCH")
        original = QualityInput.model_validate(spec["original"])
        if name == "historical_punctuation_anchor":
            anchor = old_pairs["saved-proposal"]
            if (spec["study_sha256"] != digest(old.model_dump())
                    or anchor.provenance != "SAVED_MODEL_PROPOSAL"
                    or spec["original"] != anchor.original.model_dump()
                    or spec["proposed"] != anchor.proposed.model_dump()):
                raise ValueError("HISTORICAL_PAIR_MISMATCH")
            proposed = spec["proposed"]
        else:
            proposal = validate_wording(original, WordingPlan.model_validate(spec["plan"]),
                                       RawWordingProposal.model_validate(row["structured_proposal"]))
            if proposal != row["proposal"] or proposal["status"] != "PROPOSED":
                raise ValueError("SAVED_PROPOSAL_MISMATCH")
            proposed = {**original.model_dump(), "lines": proposal["proposed_lines"]}
        if row["inputs"]["proposed"] != proposed:
            raise ValueError("PROPOSED_INPUT_MISMATCH")
        pairs.append({"pair_id": name, "provenance": "SAVED_MODEL_PROPOSAL",
                      "original": original.model_dump(), "proposed": proposed,
                      "original_report": row["reports"]["original"],
                      "proposed_report": row["reports"]["proposed"]})

    control_names = [name + "_changed" for name in CONTROL_IDS]
    controls = indexed(frozen["controls"], "case", control_names)
    control_rows = indexed(result["controls"], "case", control_names)
    for name in CONTROL_IDS:
        previous = old_pairs[name]
        changed = QualityInput.model_validate(controls[name + "_changed"]["request"])
        if (previous.provenance != "SYNTHETIC_CONTROL"
                or changed.model_dump(exclude={"artifact_id"}) !=
                previous.proposed.model_dump(exclude={"artifact_id"})):
            raise ValueError("CONTROL_INPUT_MISMATCH")
        await validate_saved_quality_report(control_rows[name + "_changed"]["report"],
                                            changed, rubric=rubric)
        # Only the changed control has a v0.2 score: never invent its baseline
        # score or borrow v0.1 scores for a paired comparison.
        pairs.append({"pair_id": name, "provenance": "SYNTHETIC_CONTROL",
                      "original": previous.original.model_dump(), "proposed": changed.model_dump()})
    study = await validate_study({"protocol": THREE_REVIEWER_PROTOCOL, "seed": plan["seed"],
                                  "rubric": rubric, "pairs": pairs})
    return plan, study


async def run(plan_path=PLAN, *, output=None):
    plan, study = await load_study(plan_path)
    public, mapping = packets(study)
    provenance = {"plan_file_sha256": file_sha256(plan_path), "inputs": plan["inputs"],
                  "study_sha256": digest(study.model_dump()),
                  "packet_sha256": {r: p["packet_sha256"] for r, p in public.items()},
                  "assignments": mapping, "model_calls": 0, "actual_human_responses": 0,
                  "paired_model_report_pairs": list(PAIR_IDS),
                  "controls_without_paired_model_scores": list(CONTROL_IDS)}
    if output is None:
        return {"status": "DRY_RUN", "writes": False, "model_calls": 0, "scene_pairs": 7,
                "reviewers": list(THREE_REVIEWERS), "study_sha256": provenance["study_sha256"]}
    # New isolated private directory only; shared/broad paths are not destinations.
    if output.resolve().parent != (ROOT / "data/human_review").resolve():
        raise ValueError("FRESH_PRIVATE_OUTPUT_REQUIRED")
    guide = GUIDE.read_text(encoding="utf-8")
    provenance["guide_file_sha256"] = file_sha256(GUIDE)
    result = prepare(output, study, guide_text=guide)
    write_json(output / "plan-private.json", plan)
    write_json(output / "provenance-private.json", provenance)
    for name in ("plan-private.json", "provenance-private.json"):
        (output / name).chmod(0o600)
    return {**result, "study_sha256": provenance["study_sha256"], "actual_human_responses": 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, default=PLAN)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.execute != (args.output is not None):
        parser.error("Use both --execute and a fresh --output to prepare; otherwise omit both")
    try:
        result = asyncio.run(run(args.plan, output=args.output))
    except (ValueError, OSError, KeyError, TypeError, IndexError):
        parser.exit(2, "HUMAN_V2_INPUT_OR_OUTPUT_REJECTED: check frozen files and fresh output.\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
