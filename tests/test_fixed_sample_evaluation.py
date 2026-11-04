import json
import shutil

import pytest

from packages.agent.validation import derive_rolebook
from packages.domain import CanonicalScreenplay
from scripts.evaluate_fixed_samples import build_report, digest, evaluate_run, main
from scripts.run_real_upload_acceptance import SAMPLES


def test_missing_samples_are_not_passes():
    report = build_report([])
    assert len(report["missing_samples"]) == len(SAMPLES)
    assert report["provider_calls"] == 0
    assert not any(report["counts"].values())


def test_new_experiment_does_not_expand_historical_baseline(monkeypatch):
    from scripts import evaluate_fixed_samples as evaluator
    from scripts.run_real_upload_acceptance import ADDITIONAL_SAMPLES, sample_paths

    assert len(SAMPLES) == 11
    sample, source, _ = sample_paths("tide_ledger")
    assert source == ADDITIONAL_SAMPLES[sample]
    assert sample not in build_report([])["missing_samples"]
    monkeypatch.setattr(evaluator, "evaluate_run", lambda _: {
        "sample": sample, "status": "FAIL", "analysis_result": "FAIL",
        "generation": {"status": "NOT_EVALUATED"},
    })
    report = build_report([source.parent])
    assert sample in report["generation_missing_samples"]
    assert next(item for item in report["manifest"] if item["sample"] == sample)["selected_run_count"] == 1


def test_invalid_and_duplicate_evidence(tmp_path):
    assert evaluate_run(tmp_path)["status"] == "INVALID_EVIDENCE"
    with pytest.raises(ValueError, match="Duplicate"):
        build_report([tmp_path, tmp_path])


def test_failed_attempt_retained_and_hashes_required(tmp_path):
    source = SAMPLES["rainy_archive"]
    identity = {"sample": "rainy_archive", "run_id": "run:test", "project_id": "p",
                "source_sha256": digest(source),
                "expected_sha256": digest(source.with_suffix('.expected.json'))}
    (tmp_path / "identity.json").write_text(json.dumps(identity))
    (tmp_path / "analyze-status.json").write_text(json.dumps({
        "run_id": "run:test", "project_id": "p", "status": "FAILED"}))
    assert evaluate_run(tmp_path)["status"] == "ANALYSIS_FAILED"
    identity.pop("source_sha256")
    (tmp_path / "identity.json").write_text(json.dumps(identity))
    assert evaluate_run(tmp_path)["status"] == "INVALID_EVIDENCE"


def test_oracle_pass_failure_and_foreign_snapshot(tmp_path):
    source = SAMPLES["rainy_archive"]
    oracle = source.with_suffix('.expected.json')
    expected = json.loads(oracle.read_text())
    identity = {"sample": "rainy_archive", "run_id": "r", "project_id": "p",
                "source_sha256": digest(source), "expected_sha256": digest(oracle)}
    status = {"run_id": "r", "project_id": "p", "status": "PENDING"}
    lines = [{"text": line["text"], "speaker_id": line["speaker"],
              "speaker_type": "CHARACTER"} for line in expected["spoken_lines"]]
    lines += [{"text": text, "speaker_id": None, "speaker_type": "INNER_VOICE"}
              for text in expected["inner_voice_lines"]]
    story = {"characters": [{"id": name, "canonical_name": name} for name in expected["characters"]],
             "scenes": [{"id": "s", "chapter_id": "c", "summary": "sample", "confidence": 1,
                         "location": expected["location"], "time_of_day": expected["time_of_day"]}],
             "dialogues": [{**line, "id": str(index), "scene_id": "s", "confidence": 1,
                            "evidence_level": "E1", "review_status": "NOT_REQUIRED"}
                           for index, line in enumerate(lines)]}
    (tmp_path / "identity.json").write_text(json.dumps(identity))
    (tmp_path / "analyze-status.json").write_text(json.dumps(status))
    snapshot = {"run_status": status, "structure": story}
    path = tmp_path / "analyze-structure.json"
    path.write_text(json.dumps(snapshot))
    result = evaluate_run(tmp_path)
    assert result["analysis_result"] == "PASS"
    assert result["status"] == "NOT_RUN"
    story["dialogues"][0]["text"] = "wrong"
    path.write_text(json.dumps(snapshot))
    assert evaluate_run(tmp_path)["status"] == "FAIL"
    status["project_id"] = "foreign"
    path.write_text(json.dumps(snapshot))
    assert evaluate_run(tmp_path)["status"] == "INVALID_EVIDENCE"


@pytest.fixture
def saved_generation(tmp_path):
    """A complete saved run on a registered source; no DB, network or model."""
    source = SAMPLES["rainy_archive"]
    oracle = source.with_suffix('.expected.json')
    expected = json.loads(oracle.read_text())
    identity = {"sample": "rainy_archive", "run_id": "r", "project_id": "p",
                "source_sha256": digest(source), "expected_sha256": digest(oracle)}
    paragraphs = source.read_text().strip().split('\n\n')
    spans = [{"id": f"src:sample:0:{i}", "document_id": "sample", "chapter_index": 0,
              "paragraph_index": i, "original_text": text, "normalized_text": text}
             for i, text in enumerate(paragraphs)]
    scene = {"id": "s", "chapter_id": "c", "summary": "sample", "confidence": 1,
             "source_span_ids": [span["id"] for span in spans],
             "location": expected["location"], "time_of_day": expected["time_of_day"],
             "cast_ids": expected["characters"]}
    lines = [{"text": line["text"], "speaker_id": line["speaker"], "speaker_type": "CHARACTER"}
             for line in expected["spoken_lines"]]
    lines += [{"text": text, "speaker_id": None, "speaker_type": "INNER_VOICE"}
              for text in expected["inner_voice_lines"]]
    lines = [{**line, "id": str(i), "scene_id": "s", "confidence": 1, "evidence_level": "E1",
              "review_status": "NOT_REQUIRED",
              "source_span_ids": [next(span["id"] for span in spans if line["text"] in span["original_text"])]}
             for i, line in enumerate(lines)]
    lines.sort(key=lambda line: int(line["source_span_ids"][0].rsplit(':', 1)[1]))
    structure = {"characters": [{"id": name, "canonical_name": name} for name in expected["characters"]],
                 "scenes": [scene], "dialogues": lines}
    script = {"id": "script", "project_id": "p", "scenes": [{
        "id": "out", "source_scene_id": "s", "cast_ids": scene["cast_ids"],
        "blocks": [{"id": f"block:{i}", "scene_id": "out", "line_id": line["id"],
                    "speaker_id": line["speaker_id"], "text": line["text"],
                    "block_type": "DIALOGUE" if line["speaker_id"] else "ACTION",
                    "source_span_ids": line["source_span_ids"], "transformation_type": "QUOTE"}
                   for i, line in enumerate(lines)]}]}
    canonical = CanonicalScreenplay.model_validate(script)

    def envelope(kind, content, version=1):
        return {"artifact_id": f"{kind}:p:v{version}", "type": kind, "version": version,
                "schema_version": "0.1", "content": content}

    status = {"run_id": "r", "project_id": "p", "status": "COMPLETED", "phase": "VERIFY",
              "review_required": False, "result_artifact_id": "screenplay:p:v1"}
    payload = {"run_status": status, "screenplay": envelope("screenplay", script),
               "rolebooks": [envelope("rolebook", derive_rolebook(canonical, name).model_dump(mode="json"), i)
                             for i, name in enumerate(expected["characters"], 1)],
               "validation": envelope("validation", {"issues": [], "passed": True})}
    files = {"identity.json": identity,
             "analyze-status.json": {**status, "status": "PENDING", "phase": "ADAPT"},
             "analyze-structure.json": {"run_status": {**status, "status": "PENDING", "phase": "ADAPT"},
                                        "structure": structure},
             "resume-status.json": status, "resume-results.json": payload,
             "resume-structure.json": {"run_status": status, "structure": structure, "source_id": "source"},
             "source.json": {"source_hash": identity["source_sha256"], "source_id": "source",
                             "document_id": "sample", "span_count": len(spans)},
             "projects/p/source/v001_spans.json": spans}
    for name, value in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value))
    return tmp_path


def test_complete_result_keeps_evidence_unchanged(saved_generation):
    paths = list(saved_generation.rglob('*.json'))
    before = {p: digest(p) for p in paths}
    result = evaluate_run(saved_generation)
    assert result["status"] == result["analysis_result"] == result["generation"]["status"] == "PASS"
    assert result["inputs_unchanged"]
    assert len(result["input_sha256"]) == 8
    assert {p: digest(p) for p in paths} == before


@pytest.mark.parametrize("case", ["paused", "missing_continuation", "valid", "changed_source", "foreign",
                                 "changed_scene", "changed_character", "stale_before_status"])
def test_structure_review_requires_bound_continuation_evidence(saved_generation, case):
    from copy import deepcopy

    directory = saved_generation
    original = json.loads((directory / "analyze-structure.json").read_text())
    paused = deepcopy(original)
    paused["structure"]["dialogues"] = []
    paused["run_status"].update(phase="REVIEW", task="EXTRACT_STRUCTURE", status="WAITING_REVIEW")
    (directory / "analyze-status.json").write_text(json.dumps(paused["run_status"]))
    (directory / "analyze-structure.json").write_text(json.dumps(paused))
    if case == "paused":
        for name in ["resume-status.json", "resume-results.json"]:
            (directory / name).unlink()
        assert evaluate_run(directory)["status"] == "INCOMPLETE"
        return
    if case == "missing_continuation":
        assert evaluate_run(directory)["status"] == "INVALID_EVIDENCE"
        return
    before = {**paused, "snapshot": {"source_spans": [{"text": "fixed source"}]}}
    after = deepcopy(before)
    after.update(pending_review_ids=[], unresolved=[])
    after["run_status"]["status"] = "PENDING"
    if case == "changed_source":
        after["snapshot"]["source_spans"] = [{"text": "changed"}]
    if case == "foreign":
        after["run_status"]["project_id"] = "foreign"
    if case == "changed_scene":
        original["structure"]["scenes"][0]["summary"] = "unreviewed replacement"
    if case == "changed_character":
        original["structure"]["characters"][0]["aliases"] = ["unreviewed alias"]
    if case == "stale_before_status":
        before["run_status"]["phase"] = "EXTRACT"
    files = {"structure-review-before.json": before, "structure-review-after.json": after,
             "structure-review-status.json": {"status": "PENDING", "receipts": [{"response": after}]},
             "structure-continue-status.json": original["run_status"],
             "structure-continue-structure.json": original}
    for name, value in files.items():
        (directory / name).write_text(json.dumps(value))
    result = evaluate_run(directory)
    assert result["status"] == ("PASS" if case == "valid" else "INVALID_EVIDENCE")


@pytest.mark.parametrize("stage", ["analyze", "resume"])
def test_same_run_stale_structure_status_rejected(saved_generation, stage):
    path = saved_generation / f"{stage}-structure.json"
    snapshot = json.loads(path.read_text())
    snapshot["run_status"]["status"] = "RUNNING"
    path.write_text(json.dumps(snapshot))
    assert evaluate_run(saved_generation)["status"] == "INVALID_EVIDENCE"


@pytest.mark.parametrize("mutation", ["missing_rolebook", "wrong_speaker", "duplicate_line",
                                     "wrong_rolebook_text", "reversed_lines", "report_failed",
                                     "explicit_false_report", "missing_inner_voice"])
def test_cannot_pass_corrupted_generation(saved_generation, mutation):
    path = saved_generation / "resume-results.json"
    payload = json.loads(path.read_text())
    blocks = payload["screenplay"]["content"]["scenes"][0]["blocks"]
    if mutation == "missing_rolebook":
        payload["rolebooks"].pop()
    elif mutation == "wrong_speaker":
        blocks[0]["speaker_id"] = "许宁"
    elif mutation == "duplicate_line":
        blocks.insert(1, blocks[0])
    elif mutation == "wrong_rolebook_text":
        payload["rolebooks"][0]["content"]["scenes"][0]["core"]["lines"][0]["text"] = "changed"
    elif mutation == "reversed_lines":
        blocks.reverse()
    elif mutation == "report_failed":
        payload["validation"]["content"]["issues"] = [{"issue_code": "BAD", "severity": "ERROR",
                                                         "message": "failed", "affected_ids": [], "repairable": False}]
        payload["validation"]["content"]["passed"] = False
    elif mutation == "explicit_false_report":
        payload["validation"]["content"]["passed"] = False
    elif mutation == "missing_inner_voice":
        blocks[:] = [block for block in blocks if block["speaker_id"] is not None]
    path.write_text(json.dumps(payload))
    result = evaluate_run(saved_generation)
    assert result["analysis_result"] == "PASS"
    assert result["status"] == result["generation"]["status"] == "FAIL"


def test_generation_failure_not_counted_as_success(saved_generation):
    status = json.loads((saved_generation / "resume-status.json").read_text())
    status.update(status="FAILED", phase="ADAPT", error={"code": "VS1B_PROVIDER_FAILED"})
    (saved_generation / "resume-status.json").write_text(json.dumps(status))
    (saved_generation / "resume-results.json").write_text(json.dumps({"run_status": status,
        "screenplay": None, "rolebooks": [], "validation": None}))
    report = build_report([saved_generation])
    row = report["runs"][0]
    assert row["analysis_result"] == "PASS"
    assert row["status"] == "GENERATION_FAILED"
    assert row["generation"]["no_published_results"]
    assert "rainy_archive" not in report["missing_samples"]
    assert "rainy_archive" in report["generation_missing_samples"]


def test_generation_cross_run_and_missing_files_rejected(saved_generation):
    path = saved_generation / "resume-results.json"
    payload = json.loads(path.read_text())
    payload["run_status"]["run_id"] = "foreign"
    path.write_text(json.dumps(payload))
    assert evaluate_run(saved_generation)["status"] == "INVALID_EVIDENCE"
    path.unlink()
    assert evaluate_run(saved_generation)["status"] == "INVALID_EVIDENCE"


def test_invalid_evidence_does_not_cover_sample(tmp_path):
    (tmp_path / "identity.json").write_text(json.dumps({"sample": "rainy_archive", "run_id": "r"}))
    report = build_report([tmp_path])
    assert "rainy_archive" in report["missing_samples"]
    assert "rainy_archive" in report["generation_missing_samples"]


def test_copied_run_cannot_be_counted_twice(saved_generation, tmp_path_factory):
    copied = tmp_path_factory.mktemp("copy") / "run"
    shutil.copytree(saved_generation, copied)
    with pytest.raises(ValueError, match="same saved run"):
        build_report([saved_generation, copied])


@pytest.mark.parametrize("bad_json", [None, [], "bad"])
def test_malformed_json_does_not_abort_report(tmp_path, bad_json):
    (tmp_path / "identity.json").write_text(json.dumps(bad_json))
    assert evaluate_run(tmp_path)["status"] == "INVALID_EVIDENCE"


def test_source_span_tampering_is_not_valid_evidence(saved_generation):
    path = saved_generation / "projects/p/source/v001_spans.json"
    spans = json.loads(path.read_text())
    spans[0]["normalized_text"] = "fabricated"
    path.write_text(json.dumps(spans))
    assert evaluate_run(saved_generation)["generation"]["status"] == "INVALID_EVIDENCE"


def test_edit_during_audit_invalidates_receipt(saved_generation, monkeypatch):
    from scripts import evaluate_fixed_samples as evaluator
    original = evaluator.evaluate_generation

    def concurrent_edit(*args):
        result = original(*args)
        path = saved_generation / "identity.json"
        path.write_text(path.read_text() + '\n')
        return result

    monkeypatch.setattr(evaluator, "evaluate_generation", concurrent_edit)
    row = evaluate_run(saved_generation)
    assert row["status"] == "INVALID_EVIDENCE"
    assert row["inputs_unchanged"] is False


def test_cli_selection_resolves_paths_relative_to_selection(saved_generation, monkeypatch, capsys):
    selection = saved_generation.parent / "selection.json"
    selection.write_text(json.dumps({"schema_version": "1.0", "directories": [saved_generation.name]}))
    monkeypatch.setattr('sys.argv', ['evaluate', '--selection', str(selection)])
    assert main() == 1  # One passed sample does not cover the full registered set.
    report = json.loads(capsys.readouterr().out)
    assert report["counts"]["PASS"] == 1
    assert len(report["runs"]) == 1
