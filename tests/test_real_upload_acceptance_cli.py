"""The real-model harness must not spend tokens without explicit opt-in."""
from __future__ import annotations

import copy
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from scripts.run_real_upload_acceptance import SAMPLES, check_analysis, sample_paths

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/run_real_upload_acceptance.py"


def invoke(*args):
    env = {**os.environ, "DEEPSEEK_API_KEY": "", "PYTHON_DOTENV_DISABLED": "1"}
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args], cwd=ROOT, env=env,
        capture_output=True, text=True, timeout=10, check=False,
    )


def test_default_is_dry_run_without_provider_credentials():
    result = invoke()
    assert result.returncode == 0
    assert "DRY_RUN: no Provider calls" in result.stdout


@pytest.mark.parametrize("sample", list(SAMPLES))
def test_samples_dry_run_and_resume_identity(sample):
    assert invoke("--sample", sample).returncode == 0
    key, source, expected = sample_paths(sample)
    assert key == sample
    identity = {"sample": sample,
                "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                "expected_sha256": hashlib.sha256(expected.read_bytes()).hexdigest()}
    assert sample_paths(None, identity) == (key, source, expected)
    assert sample_paths(sample, identity) == (key, source, expected)
    for field in ("source_sha256", "expected_sha256"):
        with pytest.raises(ValueError, match="changed since analysis"):
            sample_paths(None, {**identity, field: "changed"})


def test_resume_never_silently_changes_oracle():
    with pytest.raises(ValueError, match="does not match"):
        sample_paths("greenhouse", {"sample": "repair_shop"})
    with pytest.raises(ValueError, match="does not match"):
        sample_paths(None, {"source_path": "/unknown/source.txt"})
    assert sample_paths(None, {"source_path": str(SAMPLES["rainy_archive"])})[0] == "rainy_archive"


def test_resume_rejects_nonexistent_evidence_before_provider(tmp_path):
    result = invoke("--execute", "--step", "resume", "--workdir", str(tmp_path))
    assert result.returncode == 2
    assert "existing acceptance run" in result.stderr
    assert list(tmp_path.iterdir()) == []


def test_analysis_cannot_reuse_existing_data_directory(tmp_path):
    result = invoke("--execute", "--step", "analyze", "--workdir", str(tmp_path))
    assert result.returncode == 2
    assert "fresh isolated directory" in result.stderr
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("args", [
    ("--step", "review"),
    ("--apply-synthetic-review",),
    ("--step", "review-probe", "--apply-synthetic-review"),
    ("--inject-provider-failure",),
    ("--step", "review", "--apply-synthetic-review", "--inject-provider-failure"),
])
def test_exercise_flags_reject_ambiguous_modes_even_in_dry_run(args):
    assert invoke(*args).returncode == 2


@pytest.mark.parametrize("args", [
    ("--step", "review-probe"),
    ("--step", "review", "--apply-synthetic-review"),
    ("--step", "resume", "--inject-provider-failure"),
])
def test_exercises_default_to_dry_run_and_reject_external_directories(args, tmp_path):
    assert "DRY_RUN" in invoke(*args).stdout
    result = invoke(*args, "--execute", "--workdir", str(tmp_path))
    assert result.returncode == 2
    assert "isolated local acceptance directory" in result.stderr
    assert list(tmp_path.iterdir()) == []


def test_unknown_oracle_requires_pending_and_post_review_resolution():
    expected = {
        "scene_count": 1, "characters": ["甲"], "location": "室内", "time_of_day": "NIGHT",
        "spoken_lines": [], "inner_voice_lines": [], "unknown_lines": ["谁在那？"],
        "reviewed_spoken_lines": [{"text": "谁在那？", "speaker": "甲"}],
    }
    story = {
        "characters": [{"id": "char:p:0001", "canonical_name": "甲"}],
        "scenes": [{"location": "室内", "time_of_day": "NIGHT"}],
        "dialogues": [{"speaker_type": "UNKNOWN", "speaker_id": None,
                       "text": "谁在那？", "review_status": "PENDING"}],
    }
    assert check_analysis(story, expected)["passed"]
    assert not check_analysis(story, expected, after_review=True)["passed"]
    line = story["dialogues"][0]
    line["review_status"] = "APPROVED"
    assert not check_analysis(story, expected)["passed"]
    line.update(speaker_type="CHARACTER", speaker_id="char:p:0001")
    assert check_analysis(story, expected, after_review=True)["passed"]
    line["review_status"] = "PENDING"
    assert not check_analysis(story, expected, after_review=True)["passed"]


@pytest.mark.parametrize("damage", [
    None, "missing_inner", "inner_as_character", "duplicate_inner", "wrong_speaker",
    "wrong_valid_speaker", "extra_narrator",
])
def test_local_quality_gate_detects_extraction_gaps_without_mutating_outputs(damage):
    expected = {
        "scene_count": 1, "characters": ["甲"], "location": "室内", "time_of_day": "NIGHT",
        "spoken_lines": [{"text": "你好。", "speaker": "甲"}],
        "inner_voice_lines": ["还不能放弃。"],
    }
    story = {
        "characters": [{"id": "char:p:0001", "canonical_name": "甲"}],
        "scenes": [{"location": "室内", "time_of_day": "NIGHT"}],
        "dialogues": [
            {"speaker_type": "CHARACTER", "speaker_id": "char:p:0001", "text": "你好。"},
            {"speaker_type": "INNER_VOICE", "speaker_id": None, "text": "还不能放弃。"},
        ],
    }
    if damage == "missing_inner":
        story["dialogues"].pop()
    elif damage == "inner_as_character":
        story["dialogues"][1].update(speaker_type="CHARACTER", speaker_id="char:p:0001")
    elif damage == "duplicate_inner":
        story["dialogues"].append(dict(story["dialogues"][1]))
    elif damage == "wrong_speaker":
        story["dialogues"][0]["speaker_id"] = "unknown"
    elif damage == "wrong_valid_speaker":
        expected["characters"].append("乙")
        story["characters"].append({"id": "char:p:0002", "canonical_name": "乙"})
        story["dialogues"][0]["speaker_id"] = "char:p:0002"
    elif damage == "extra_narrator":
        story["dialogues"].append({"speaker_type": "NARRATOR", "speaker_id": None, "text": "extra"})
    before = copy.deepcopy(story)
    assert check_analysis(story, expected)["passed"] is (damage is None)
    assert story == before


@pytest.mark.parametrize("damage", [None, "scene_swap", "line_scene", "duplicate_id", "missing_scene"])
def test_two_scene_oracle_checks_membership_not_only_flat_recall(damage):
    expected = json.loads(SAMPLES["archive_courtyard"].with_suffix(".expected.json").read_text())
    names = expected["characters"]
    story = {
        "characters": [{"id": name, "canonical_name": name} for name in names],
        "scenes": [{"id": str(i), "location": scene["location"], "time_of_day": scene["time_of_day"]}
                   for i, scene in enumerate(expected["scenes"])],
        "dialogues": [{"id": f"{i}:{j}", "scene_id": str(i), "speaker_type": "CHARACTER",
                       "speaker_id": line["speaker"], "text": line["text"], "review_status": "NOT_REQUIRED"}
                      for i, scene in enumerate(expected["scenes"])
                      for j, line in enumerate(scene["spoken_lines"])],
    }
    if damage == "scene_swap":
        story["scenes"].reverse()
    elif damage == "line_scene":
        story["dialogues"][0]["scene_id"] = "1"
    elif damage == "duplicate_id":
        story["dialogues"][3]["id"] = story["dialogues"][1]["id"]
    elif damage == "missing_scene":
        story["scenes"].pop()
    before = copy.deepcopy(story)
    for after_review in (False, True):
        assert check_analysis(story, expected, after_review=after_review)["passed"] is (damage is None)
    assert story == before
