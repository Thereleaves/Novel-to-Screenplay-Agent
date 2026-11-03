"""Read-only order audit of saved real-upload runs; no model, server or DB access.

Run with PYTHONPATH=. python scripts/check_saved_source_order.py <workdir> [...].
Prints JSON to stdout only. A historical completed run is not modified/re-certified.
Exit 3 means a proven inversion; 0 means no proven inversion, NOT full fidelity.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from packages.agent.validation import validate_source_order
from packages.domain import CanonicalScreenplay, SourceSpan, StoryStructure


def audit(workdir: Path) -> dict:
    span_files = list(workdir.glob("projects/*/source/*_spans.json"))
    if len(span_files) != 1:
        raise ValueError("Expected exactly one saved SourceSpan file")
    hashes: dict[str, str] = {}

    def read(path: Path):
        content = path.read_bytes()
        hashes[str(path.relative_to(workdir))] = hashlib.sha256(content).hexdigest()
        return json.loads(content)

    spans = [SourceSpan.model_validate(item) for item in read(span_files[0])]
    structure = StoryStructure.model_validate(read(workdir / "resume-structure.json")["structure"])
    screenplay = CanonicalScreenplay.model_validate(
        read(workdir / "resume-results.json")["screenplay"]["content"]
    )
    report = validate_source_order(source_spans=spans, structure=structure, screenplay=screenplay)
    unchanged = all(
        hashlib.sha256((workdir / name).read_bytes()).hexdigest() == digest
        for name, digest in hashes.items()
    )
    if not unchanged:
        raise ValueError("Saved evidence changed during read-only audit")
    return {
        "workdir": workdir.name,
        "input_sha256": hashes,
        "inputs_unchanged": unchanged,
        "model_calls": 0,
        "status": "NO_PROVEN_INVERSION" if report.passed else "PROVEN_INVERSION",
        "report": report.model_dump(mode="json"),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workdirs", type=Path, nargs="+")
    args = parser.parse_args()
    results = [audit(path) for path in args.workdirs]
    print(json.dumps({"audits": results}, ensure_ascii=False, indent=2))
    return 3 if any(item["status"] == "PROVEN_INVERSION" for item in results) else 0


if __name__ == "__main__":
    raise SystemExit(main())
