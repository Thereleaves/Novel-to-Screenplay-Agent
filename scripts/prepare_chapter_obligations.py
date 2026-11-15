"""Prepare or verify exact saved-candidate diagnostic inputs offline; no model calls.

Default only inspects. --export-dir creates a fresh private folder with original
text and candidate dialogue. --verify rechecks a saved manifest against the DB.
Neither option creates a diagnosis, comparison, quality score or publication.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from packages.agent.chapter_obligation_binding import (
    prepare_obligation_inputs,
    verify_obligation_inputs,
)
from packages.storage.chapter_checkpoints import ChapterCheckpointStore

ROOT = Path(__file__).resolve().parents[1]


def execute(args):
    store = ChapterCheckpointStore(args.database, read_only=True)

    def load():
        return store.load(project_id=args.project_id, run_id=args.run_id,
                          expected_source_sha256=args.source_sha256)

    session, revision = load()
    manifest = prepare_obligation_inputs(session, revision)
    if args.verify:
        manifest = json.loads(args.verify.read_text(encoding="utf-8"))
    current, current_revision = load()
    verified = verify_obligation_inputs(current, current_revision, manifest)
    if args.export_dir:
        directory = args.export_dir.resolve()
        if directory.parent != (ROOT / "data/real_acceptance").resolve():
            raise ValueError("FRESH_PRIVATE_EXPORT_REQUIRED")
        directory.mkdir(mode=0o700, exist_ok=False)
        with os.fdopen(os.open(directory / "inputs.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600),
                       "w", encoding="utf-8") as handle:
            json.dump(manifest, handle, ensure_ascii=False, indent=2, allow_nan=False)
            handle.write("\n")
    return {**verified, "writes": bool(args.export_dir)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, required=True)
    for key in ("project-id", "run-id", "source-sha256"):
        parser.add_argument("--" + key, required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--export-dir", type=Path)
    mode.add_argument("--verify", type=Path)
    args = parser.parse_args()
    try:
        result = execute(args)
    except (ValueError, KeyError, TypeError, OSError):
        parser.exit(2, "INPUT_BINDING_REJECTED: check saved candidate, revision and source.\n")
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
