"""All model outputs and completed answers here are SYNTHETIC engineering fixtures."""
import json
import subprocess
import sys
import zipfile
from copy import deepcopy

import pytest

from packages.agent.human_dialogue_review import digest, packets, summarize, validate_study
from scripts import prepare_dialogue_v2_review as cli
from scripts.check_dialogue_quality_v2 import initial_record, manifest, new_cases, run_trial
from scripts.dialogue_human_review import pilot_study
from tests.test_dialogue_quality_v2 import Fake
from tests.test_human_dialogue_review import synthetic_response


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


@pytest.fixture
async def evidence(tmp_path, monkeypatch):
    base = tmp_path / "trial"
    base.mkdir()
    old = (await pilot_study(reviewers=3)).model_dump()
    original = new_cases()[0]["original"]
    original = {**original, "run_id": "SYNTHETIC:historical", "scene_id": "old:scene"}
    proposed = deepcopy(original)
    proposed["lines"][0]["text"] += "。"
    old["pairs"].append({"pair_id": "saved-proposal", "provenance": "SAVED_MODEL_PROPOSAL",
                         "original": original, "proposed": proposed})
    old = (await validate_study(old)).model_dump()
    old_path = tmp_path / "historical.json"
    save(old_path, old)
    frozen = await manifest(old_path)
    record = initial_record(frozen)
    await run_trial(Fake(frozen), frozen, record)
    rubric = deepcopy(frozen["rubric"])
    plan = cli.read_json(cli.PLAN)
    paths = {"manifest": base / "manifest.json", "result": base / "result.json",
             "trial_report": tmp_path / "trial-report.json", "rubric": tmp_path / "rubric.json",
             "historical_study": old_path}
    objects = {"manifest": frozen, "result": record, "rubric": rubric, "historical_study": old}
    plan_path = tmp_path / "plan.json"

    def persist(*, rebind=True):
        if rebind:
            record["manifest_sha256"] = digest(frozen)
        for key, value in objects.items():
            save(paths[key], value)
        report = {"attempts": [{"directory": "trial", "status": "COMPLETE_NEEDS_CONTENT_REVIEW",
            "manifest_file_sha256": cli.file_sha256(paths["manifest"]),
            "result_file_sha256": cli.file_sha256(paths["result"])}]}
        save(paths["trial_report"], report)
        plan["inputs"] = {key: {"path": str(path.relative_to(tmp_path)),
                                "sha256": cli.file_sha256(path)} for key, path in paths.items()}
        save(plan_path, plan)

    persist()
    monkeypatch.setattr(cli, "ROOT", tmp_path)
    return plan_path, objects, plan, paths, persist


async def test_full_saved_trial_zero_network_roundtrip_and_blinding(evidence, tmp_path):
    plan_path, _, _, _, _ = evidence
    dry = await cli.run(plan_path)
    assert dry["writes"] is False and dry["model_calls"] == 0
    assert dry["scene_pairs"] == 7
    assert not (tmp_path / "data").exists()
    plan, study = await cli.load_study(plan_path)
    public, private = packets(study)
    assert len(study.pairs) == 7 and len(public) == 3
    assert [p.pair_id for p in study.pairs] == plan["pair_ids"] + plan["control_ids"]
    for pair in study.pairs[-3:]:
        assert pair.original_report is pair.proposed_report is None
    assert sum(a["A"] == "original" for m in private.values() for a in m.values()) in (10, 11)
    for packet in public.values():
        assert packet["rubric"]["version"] == "dialogue-quality-0.2"
        text = json.dumps(packet)
        for secret in ("original_report", "proposed_report", "pair_id", "provenance",
                       "expected", "review_focus", "structured_proposal", "score_deltas"):
            assert secret not in text
    answers = [synthetic_response(p) for p in public.values()]
    assert summarize(study, [answers[0], answers[2]])["status"] == "AWAITING_REVIEW"
    summary = summarize(study, answers)
    assert summary["status"] == "PILOT_COMPLETE_NEEDS_DISCUSSION"
    assert len(summary["model_human_comparisons"]) == 120
    assert not summary["rubric_calibrated"] and summary["decision"] == "KEEP_ORIGINAL"
    assert not summary["automatic_publication_allowed"]
    old = await pilot_study(reviewers=3)
    old_answer = synthetic_response(packets(old)[0]["reviewer-1"])
    with pytest.raises(ValueError, match="RESPONSE_PACKET_MISMATCH"):
        summarize(study, [old_answer])


@pytest.mark.parametrize("mutation", ["status", "published", "pair_missing", "pair_duplicate",
    "original", "proposed", "proposal", "report", "prompt", "control", "control_report",
    "historical", "rubric", "manifest_hash"])
async def test_unbound_or_incomplete_evidence_refused_before_writes(evidence, tmp_path, mutation):
    plan_path, objects, _, _, persist = evidence
    result, frozen = objects["result"], objects["manifest"]
    row = next(r for r in result["pairs"] if r["case_id"] == "workshop_instruction")
    if mutation == "status":
        result["status"] = "FAILED"
    elif mutation == "published":
        result["published"] = True
    elif mutation == "pair_missing":
        result["pairs"].pop()
    elif mutation == "pair_duplicate":
        result["pairs"].append(deepcopy(row))
    elif mutation in {"original", "proposed"}:
        row["inputs"][mutation]["lines"][0]["text"] = "unbound text"
    elif mutation == "proposal":
        row["proposal"]["applied"] = True
    elif mutation in {"report", "control_report"}:
        report = (row["reports"]["original"] if mutation == "report" else result["controls"][0]["report"])
        report["input_sha256"] = "0" * 64
    elif mutation == "prompt":
        row["reports"]["original"]["prompt_version"] = "dialogue-quality-0.1.3"
    elif mutation == "control":
        frozen["controls"][0]["request"]["lines"][0]["text"] = "unbound control"
    elif mutation == "historical":
        objects["historical_study"]["seed"] += 1
    elif mutation == "rubric":
        objects["rubric"]["version"] = "dialogue-quality-0.1"
    else:
        result["manifest_sha256"] = "0" * 64
    persist(rebind=mutation != "manifest_hash")
    with pytest.raises(ValueError):
        await cli.run(plan_path, output=tmp_path / "data/human_review/no-output")
    assert not (tmp_path / "data").exists()


@pytest.mark.parametrize("mutation", ["bytes", "path", "report_binding", "plan"])
async def test_file_binding_and_plan_rejected(evidence, tmp_path, mutation):
    plan_path, _, plan, paths, _ = evidence
    if mutation == "bytes":
        paths["result"].write_bytes(paths["result"].read_bytes() + b"\n")
    elif mutation == "path":
        plan["inputs"]["rubric"]["path"] = "../outside.json"
        save(plan_path, plan)
    elif mutation == "report_binding":
        report = cli.read_json(paths["trial_report"])
        report["attempts"][0]["result_file_sha256"] = "0" * 64
        save(paths["trial_report"], report)
        plan["inputs"]["trial_report"]["sha256"] = cli.file_sha256(paths["trial_report"])
        save(plan_path, plan)
    else:
        plan["reviewers"].pop()
        save(plan_path, plan)
    with pytest.raises(ValueError):
        await cli.run(plan_path)


async def test_exclusive_seven_pair_public_packages(evidence, tmp_path):
    plan_path, _, _, paths, _ = evidence
    before = {str(p): cli.file_sha256(p) for p in paths.values()}
    output = tmp_path / "data/human_review/pilot"
    result = await cli.run(plan_path, output=output)
    assert result["actual_human_responses"] == result["model_calls"] == 0
    assert (output / "status.json").stat().st_mode & 0o777 == 0o600
    assert cli.read_json(output / "status.json")["missing_reviewers"] == list(cli.THREE_REVIEWERS)
    for filename in result["reviewer_packages"]:
        with zipfile.ZipFile(filename) as archive:
            assert set(archive.namelist()) == {"review.html", "packet.json", "操作指南.md"}
            packet = json.loads(archive.read("packet.json"))
            assert len(packet["cases"]) == 7
            guide = archive.read("操作指南.md").decode()
            assert "7 组场景" in guide and "dialogue-quality-0.2" in guide
            for hidden in cli.PAIR_IDS + cli.CONTROL_IDS:
                assert hidden not in archive.read("review.html").decode()
    with pytest.raises(FileExistsError):
        await cli.run(plan_path, output=output)
    with pytest.raises(ValueError, match="FRESH_PRIVATE"):
        await cli.run(plan_path, output=tmp_path / "broad")
    assert {str(p): cli.file_sha256(p) for p in paths.values()} == before


def test_cli_missing_evidence_safe_error_no_model_key(tmp_path):
    result = subprocess.run([sys.executable, "scripts/prepare_dialogue_v2_review.py", "--plan",
                             str(tmp_path / "missing.json")], capture_output=True, text=True, check=False,
                            env={"PATH": "/usr/bin:/bin"})
    assert result.returncode == 2
    assert "HUMAN_V2_INPUT_OR_OUTPUT_REJECTED" in result.stderr and not result.stdout
