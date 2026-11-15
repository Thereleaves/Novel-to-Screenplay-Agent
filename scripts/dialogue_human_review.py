"""Prepare offline review packets / summarize human receipts; never call an LLM."""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
import zipfile
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from packages.agent.human_dialogue_review import (
    PROTOCOL,
    THREE_REVIEWER_PROTOCOL,
    packets,
    reviewers_for,
    summarize,
    validate_study,
)
from packages.agent.proposal_assessment import proposal_assessment_inputs, read_proposal_assessment
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.dialogue_quality_cases import complex_cases

ROOT = Path(__file__).resolve().parents[1]
RUBRIC = ROOT / "notes/fixtures/dialogue_quality_rubric_v0.1.json"
GUIDE = ROOT / "notes/handoffs/TEAM_DIALOGUE_HUMAN_REVIEW_GUIDE_2026-11-07.md"


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


async def pilot_study(*, database=None, proposal=None, assessment=None, seed=20261107, reviewers=2):
    """Three fixed controls, optionally one validated saved model pair. No cherry picking."""
    if type(reviewers) is not int or reviewers not in (2, 3):
        raise ValueError("TWO_OR_THREE_REVIEWERS_REQUIRED")
    samples = {sample["case"]: sample for sample in complex_cases()}
    pairs = [{"pair_id": name, "provenance": "SYNTHETIC_CONTROL",
              "original": samples[name + "_baseline"]["request"],
              "proposed": samples[name + "_changed"]["request"]}
             for name in ("knowledge", "reported_speech", "meaningful_repeat")]
    rubric = read_json(RUBRIC)
    if any(p is not None for p in (database, proposal, assessment)):
        if any(p is None for p in (database, proposal, assessment)):
            raise ValueError("ALL_SAVED_PAIR_PATHS_REQUIRED")
        bundle, reports = read_json(proposal), read_json(assessment)
        binding = bundle["binding"]
        session, revision = ChapterCheckpointStore(database, read_only=True).load(
            project_id=binding["project_id"], run_id=binding["run_id"],
            expected_source_sha256=binding["source_sha256"])
        await read_proposal_assessment(session, revision, bundle, reports, rubric=rubric)
        _, original, proposed = proposal_assessment_inputs(session, revision, bundle)
        pairs.append({"pair_id": "saved-proposal", "provenance": "SAVED_MODEL_PROPOSAL",
                      "original": original.model_dump(), "proposed": proposed.model_dump(),
                      "original_report": reports["original_report"],
                      "proposed_report": reports["proposed_report"]})
    return await validate_study({"protocol": PROTOCOL if reviewers == 2 else THREE_REVIEWER_PROTOCOL,
                                 "seed": seed, "rubric": rubric, "pairs": pairs})


def render_packet(packet):
    # Embedded data cannot terminate its inert JSON script or inject markup.
    payload = json.dumps(packet, ensure_ascii=False).replace("<", "\\u003c").replace(
        "&", "\\u0026").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    template = (ROOT / "scripts/templates/dialogue_human_review.html").read_text(encoding="utf-8")
    return template.replace("__PACKET_JSON__", payload)


def write_json(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")


def prepare(directory, study, *, guide_text=None):
    public, _ = packets(study)
    rendered = {reviewer: render_packet(packet) for reviewer, packet in public.items()}
    guide = guide_text
    if guide is None and study.protocol == THREE_REVIEWER_PROTOCOL:
        guide = GUIDE.read_text(encoding="utf-8")
        # The published team guide describes the four-pair saved pilot. A local
        # controls-only package has three pairs; never ship incorrect workload.
        guide = guide.replace("4 组", f"{len(study.pairs)} 组")
    directory.mkdir(mode=0o700, parents=True, exist_ok=False)
    # Neither study nor summary goes in the reviewer ZIPs.
    write_json(directory / "organizer-private.json", study.model_dump())
    write_json(directory / "status.json", summarize(study, []))
    for reviewer, packet in public.items():
        with zipfile.ZipFile(directory / f"{reviewer}.zip", mode="x") as archive:
            archive.writestr("review.html", rendered[reviewer])
            archive.writestr("packet.json", json.dumps(packet, ensure_ascii=False, indent=2))
            if guide is not None:
                archive.writestr("操作指南.md", guide)
        subdir = directory / reviewer
        subdir.mkdir()
        with (subdir / "review.html").open("x", encoding="utf-8") as stream:
            stream.write(rendered[reviewer])
        if guide is not None:
            with (subdir / "操作指南.md").open("x", encoding="utf-8") as stream:
                stream.write(guide)
    for path in directory.rglob("*"):
        path.chmod(0o700 if path.is_dir() else 0o600)
    return {"status": "AWAITING_REVIEW", "scene_pairs": len(study.pairs), "model_calls": 0,
            "reviewer_packages": [str(directory / f"{r}.zip") for r in public],
            "warning": "Send one ZIP to each reviewer, never send organizer-private.json or the whole directory"}


async def run(args):
    if args.command == "summarize":
        study = await validate_study(read_json(args.study))
        result = summarize(study, [read_json(path) for path in args.responses])
        if args.output:
            write_json(args.output, result)
        return result
    study = await pilot_study(database=args.database, proposal=args.proposal,
                              assessment=args.assessment, seed=args.seed, reviewers=args.reviewers)
    if args.command == "prepare":
        return prepare(args.output, study)
    return {"status": "DRY_RUN", "scene_pairs": len(study.pairs), "model_calls": 0,
            "reviewers": list(reviewers_for(study)), "protocol": study.protocol,
            "writes": False, "rubric_calibrated": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("plan", "prepare"):
        command = sub.add_parser(name)
        command.add_argument("--database", type=Path)
        command.add_argument("--proposal", type=Path)
        command.add_argument("--assessment", type=Path)
        command.add_argument("--seed", type=int, default=20261107)
        command.add_argument("--reviewers", type=int, choices=(2, 3), default=2)
        if name == "prepare":
            command.add_argument("--output", type=Path, required=True)
    command = sub.add_parser("summarize")
    command.add_argument("study", type=Path)
    command.add_argument("responses", type=Path, nargs="*")
    command.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        result = asyncio.run(run(args))
    except (ValueError, OSError, KeyError):
        # Do not echo raw manuscript/assessment data from validation exceptions.
        parser.exit(2, "REVIEW_INPUT_OR_OUTPUT_REJECTED: check binding, completeness and fresh output path.\n")
    print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
