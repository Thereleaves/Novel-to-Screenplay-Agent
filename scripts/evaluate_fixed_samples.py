"""Read-only evaluation of explicitly selected saved runs; never calls a Provider.

Run: PYTHONPATH=. python scripts/evaluate_fixed_samples.py --run-dir PATH [--run-dir PATH]
Or: --selection notes/fixtures/fixed_sample_runs_20261103.json
JSON goes to stdout. No auto-selection of successful runs and no inferred human scores.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from packages.agent.validation import (
    validate_evidence_integrity,
    validate_references,
    validate_rolebook_consistency,
    validate_source_order,
)
from packages.domain import (
    CanonicalScreenplay,
    Rolebook,
    SourceSpan,
    StoryStructure,
    ValidationReport,
)
from packages.infra.parsing import parse_text
from scripts.run_real_upload_acceptance import (
    ADDITIONAL_SAMPLES,
    SAMPLES,
    check_analysis,
    sample_paths,
)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class EvidenceReader:
    """Record exactly the bytes evaluated and detect edits during the audit."""

    def __init__(self, directory: Path):
        self.directory = directory
        self.hashes: dict[str, str] = {}

    def read(self, name: str):
        content = (self.directory / name).read_bytes()
        self.hashes[name] = hashlib.sha256(content).hexdigest()
        return json.loads(content)

    def unchanged(self) -> bool:
        try:
            return all(digest(self.directory / name) == value for name, value in self.hashes.items())
        except OSError:
            return False


def check_identity(status: dict, identity: dict) -> None:
    if (status["run_id"] != identity["run_id"]
            or status["project_id"] != identity["project_id"]):
        raise ValueError("Saved run/project identity mismatch")


def evaluate_generation(reader: EvidenceReader, identity: dict, expected: dict) -> dict:
    """Re-evaluate persisted outputs with current deterministic checks, read-only."""
    directory = reader.directory
    if not (directory / "resume-status.json").exists():
        if (directory / "resume-results.json").exists():
            raise ValueError("Generation results exist without generation status")
        return {"status": "NOT_RUN"}
    status = reader.read("resume-status.json")
    check_identity(status, identity)
    payload = reader.read("resume-results.json")
    check_identity(payload["run_status"], identity)
    if payload["run_status"] != status:
        raise ValueError("Generation result/status snapshots disagree")
    if status["status"] in {"FAILED", "CANCELLED"}:
        return {"status": "GENERATION_FAILED", "error_code": (status.get("error") or {}).get("code"),
                "no_published_results": payload["screenplay"] is None
                and payload["rolebooks"] == [] and payload["validation"] is None}
    if status["status"] != "COMPLETED":
        return {"status": "INCOMPLETE", "run_status": status["status"]}
    snapshot = reader.read("resume-structure.json")
    check_identity(snapshot["run_status"], identity)
    if snapshot["run_status"] != status:
        raise ValueError("Generation structure/status snapshots disagree")
    structure = StoryStructure.model_validate(snapshot["structure"])
    screenplay = CanonicalScreenplay.model_validate(payload["screenplay"]["content"])
    rolebooks = [Rolebook.model_validate(item["content"]) for item in payload["rolebooks"]]
    report = ValidationReport.model_validate(payload["validation"]["content"])
    source = reader.read("source.json")
    if source["source_hash"] != identity["source_sha256"] or source["source_id"] != snapshot["source_id"]:
        raise ValueError("Uploaded source metadata does not match frozen sample/structure")
    span_paths = sorted((directory / "projects" / identity["project_id"] / "source").glob("*_spans.json"))
    if len(span_paths) != 1:
        raise ValueError("Expected exactly one saved source-span file")
    spans = [SourceSpan.model_validate(item) for item in
             reader.read(str(span_paths[0].relative_to(directory)))]
    if len(spans) != source["span_count"] or any(span.document_id != source["document_id"] for span in spans):
        raise ValueError("Saved spans do not match uploaded source metadata")
    _, original, _ = sample_paths(None, identity)
    parsed = parse_text(original.read_text("utf-8"), document_id=source["document_id"])
    if spans != parsed.spans:
        raise ValueError("Saved source spans differ from frozen original text")
    checks = {
        "ready": status["phase"] == "VERIFY" and status["review_required"] is False,
        "project": screenplay.project_id == identity["project_id"]
            and all(rb.project_id == identity["project_id"] for rb in rolebooks),
        "artifact_pointer": status["result_artifact_id"] == payload["screenplay"]["artifact_id"],
        "artifact_types": payload["screenplay"]["type"] == "screenplay"
            and payload["validation"]["type"] == "validation"
            and all(rb["type"] == "rolebook" for rb in payload["rolebooks"]),
        "saved_validation": payload["validation"]["content"].get("passed") is True and report.passed is True
            and not any(issue.severity.value == "ERROR" for issue in report.issues),
        "reviewed_analysis_oracle": check_analysis(snapshot["structure"], expected, after_review=True)["passed"],
        "scene_order": [scene.source_scene_id for scene in screenplay.scenes]
            == [scene.id for scene in structure.scenes],
        "exact_dialogue_occurrences": [
            (scene.source_scene_id, block.line_id, block.speaker_id, block.text)
            for scene in screenplay.scenes for block in scene.blocks if block.block_type.value == "DIALOGUE"
        ] == [(line.scene_id, line.id, line.speaker_id, line.text)
              for line in structure.dialogues if line.speaker_type.value == "CHARACTER"],
        "all_rolebooks_present": sorted(rb.character_id for rb in rolebooks)
            == sorted(character.id for character in structure.characters),
        "all_bound_input_lines": Counter(
            (block.line_id, block.text, block.speaker_id, block.block_type.value)
            for scene in screenplay.scenes for block in scene.blocks if block.line_id is not None
        ) == Counter((line.id, line.text, line.speaker_id,
                      "DIALOGUE" if line.speaker_type.value == "CHARACTER" else "ACTION")
                     for line in structure.dialogues),
    }
    reports = {
        "references": validate_references(source_spans=spans, structure=structure,
                                          screenplay=screenplay, rolebooks=rolebooks),
        "evidence": validate_evidence_integrity(source_spans=spans, structure=structure,
                                               screenplay=screenplay),
        "rolebook_consistency": validate_rolebook_consistency(screenplay=screenplay, rolebooks=rolebooks),
        "source_order": validate_source_order(source_spans=spans, structure=structure, screenplay=screenplay),
    }
    checks.update({name: result.passed for name, result in reports.items()})
    return {"status": "PASS" if all(checks.values()) else "FAIL", "checks": checks,
            "saved_issues": [issue.model_dump(mode="json") for issue in report.issues],
            "current_validator_issues": {name: result.model_dump(mode="json")["issues"]
                                         for name, result in reports.items()},
            "scope": "Current deterministic checks on historical outputs; semantic quality needs review"}


def evaluate_run(directory: Path) -> dict:
    row = {"directory": str(directory.resolve()), "status": "INVALID_EVIDENCE",
           "human_quality": "NOT_REVIEWED", "generation": {"status": "NOT_EVALUATED"}}
    reader = EvidenceReader(directory)
    try:
        identity = reader.read("identity.json")
        sample, source, oracle = sample_paths(None, identity)
        row.update(sample=sample, run_id=identity["run_id"], code_sha=identity.get("code_sha"))
        # Older receipts without hashes cannot establish a frozen comparison baseline.
        if identity.get("source_sha256") != digest(source) or identity.get("expected_sha256") != digest(oracle):
            raise ValueError("Missing or mismatched source/oracle hashes")
        status = reader.read("analyze-status.json")
        check_identity(status, identity)
        row["analysis_status"] = status["status"]
        if status["status"] in {"FAILED", "CANCELLED"}:
            row["status"] = "ANALYSIS_FAILED"
            return row
        snapshot = reader.read("analyze-structure.json")
        check_identity(snapshot["run_status"], identity)
        if snapshot["run_status"] != status:
            raise ValueError("Analysis structure/status snapshots disagree")
        StoryStructure.model_validate(snapshot["structure"])
        if status.get("task") == "EXTRACT_STRUCTURE" and status["status"] == "WAITING_REVIEW":
            row["initial_structure_review"] = "WAITING_REVIEW"
            if not (directory / "structure-continue-status.json").exists():
                if (directory / "resume-status.json").exists():
                    raise ValueError("Generation exists without structure continuation evidence")
                row["status"] = "INCOMPLETE"
                row["scope"] = "Paused before attribution; not a completed missing-dialogue result"
                return row
            before = reader.read("structure-review-before.json")
            after = reader.read("structure-review-after.json")
            receipt = reader.read("structure-review-status.json")
            for item in (before, after):
                check_identity(item["run_status"], identity)
            if (receipt.get("status") != "PENDING" or not receipt.get("receipts")
                    or receipt["receipts"][-1]["response"] != after
                    or before["snapshot"]["source_spans"] != after["snapshot"]["source_spans"]
                    or before["structure"] != snapshot["structure"]
                    or before["run_status"] != snapshot["run_status"]
                    or after["pending_review_ids"] or after["unresolved"]
                    or after["run_status"]["task"] != "EXTRACT_STRUCTURE"
                    or after["run_status"]["status"] != "PENDING"):
                raise ValueError("Incomplete or mismatched structure-review receipts")
            status = reader.read("structure-continue-status.json")
            check_identity(status, identity)
            row["analysis_status"] = status["status"]
            if status["status"] in {"FAILED", "CANCELLED"}:
                row["status"] = "ANALYSIS_FAILED"
                return row
            snapshot = reader.read("structure-continue-structure.json")
            check_identity(snapshot["run_status"], identity)
            if snapshot["run_status"] != status:
                raise ValueError("Continuation status and snapshot disagree")
            StoryStructure.model_validate(snapshot["structure"])
            if any(snapshot["structure"][key] != after["structure"][key]
                   for key in ("characters", "scenes")):
                raise ValueError("Continuation changed the accepted structure core")
            row["analysis_stage"] = "structure-continue"
        expected = json.loads(oracle.read_text("utf-8"))
        result = check_analysis(snapshot["structure"], expected)
        row.update(status="PASS" if result["passed"] else "FAIL", analysis_oracle=result)
        row["scope"] = "Post-analysis, pre-dialogue-review oracle only; not screenplay quality"
        try:
            row["generation"] = evaluate_generation(reader, identity, expected)
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            row["generation"] = {"status": "INVALID_EVIDENCE", "error": f"{type(error).__name__}: {error}"}
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        row["status"] = "INVALID_EVIDENCE"
        row["error"] = f"{type(error).__name__}: {error}"
    finally:
        row["analysis_result"] = row["status"]
        if row["status"] == "PASS":
            row["status"] = row["generation"]["status"]
        row["input_sha256"] = reader.hashes
        row["inputs_unchanged"] = reader.unchanged()
        if not row["inputs_unchanged"]:
            row["status"] = "INVALID_EVIDENCE"
            row["analysis_result"] = "INVALID_EVIDENCE"
            row["generation"] = {"status": "INVALID_EVIDENCE"}
            row["error"] = "Evidence changed during evaluation"
    return row


def build_report(directories: list[Path]) -> dict:
    resolved = [path.resolve() for path in directories]
    if len(set(resolved)) != len(resolved):
        raise ValueError("Duplicate run directories are not allowed")
    runs = [evaluate_run(path) for path in resolved]
    run_ids = [row["run_id"] for row in runs if "run_id" in row]
    if len(set(run_ids)) != len(run_ids):
        raise ValueError("The same saved run cannot be counted from multiple directories")
    selected_samples = {row.get("sample") for row in runs}
    manifest_samples = {**SAMPLES, **{name: source for name, source in ADDITIONAL_SAMPLES.items()
                                    if name in selected_samples}}
    manifest = [{"sample": name, "source_sha256": digest(source),
                 "oracle_sha256": digest(source.with_suffix('.expected.json')),
                 "selected_run_count": sum(row.get("sample") == name for row in runs),
                 "valid_analysis_count": sum(row.get("sample") == name and row["analysis_result"] == "PASS" for row in runs),
                 "valid_generation_count": sum(row.get("sample") == name and row["status"] == "PASS" for row in runs)}
                for name, source in manifest_samples.items()]
    return {
        "schema_version": "2.0", "provider_calls": 0,
        "scope": "Fixed authored samples; selected saved runs, not population accuracy or latest-code acceptance",
        "selection": "Explicit directories; all attempts retained, no best-of selection",
        "manifest": manifest, "runs": runs,
        "missing_samples": [item["sample"] for item in manifest if not item["valid_analysis_count"]],
        "generation_missing_samples": [item["sample"] for item in manifest if not item["valid_generation_count"]],
        "counts": {status: sum(row["status"] == status for row in runs)
                   for status in ("PASS", "FAIL", "ANALYSIS_FAILED", "INVALID_EVIDENCE",
                                  "GENERATION_FAILED", "INCOMPLETE", "NOT_RUN")},
        "analysis_counts": {status: sum(row["analysis_result"] == status for row in runs)
                            for status in ("PASS", "FAIL", "ANALYSIS_FAILED", "INVALID_EVIDENCE", "INCOMPLETE")},
        "generation_counts": {status: sum(row["generation"]["status"] == status for row in runs)
                              for status in ("PASS", "FAIL", "GENERATION_FAILED", "INCOMPLETE",
                                             "NOT_RUN", "NOT_EVALUATED", "INVALID_EVIDENCE")},
        "human_review_required": ["plot fidelity", "actable dialogue", "inner voice presentation",
                                  "speaker cues and redundant actions", "cross-scene continuity"],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", action="append", type=Path, default=[])
    parser.add_argument("--selection", type=Path, help="Frozen explicit directory list; paths relative to this JSON file")
    args = parser.parse_args()
    try:
        directories = args.run_dir
        if args.selection:
            selection = json.loads(args.selection.read_text("utf-8"))
            if not isinstance(selection, dict) or selection.get("schema_version") != "1.0":
                raise ValueError("Invalid selection schema")
            names = selection.get("directories")
            if not isinstance(names, list) or any(not isinstance(name, str) or not name for name in names):
                raise ValueError("Selection must contain a list of directory paths")
            directories += [args.selection.parent / name for name in names]
        report = build_report(directories)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 1 if (any(row["status"] != "PASS" or row["generation"]["status"] != "PASS"
                     for row in report["runs"]) or report["generation_missing_samples"]) else 0


if __name__ == "__main__":
    raise SystemExit(main())
