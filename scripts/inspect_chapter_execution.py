"""Read-only experimental execution diagnostics. Never clears an execution claim."""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from packages.storage.chapter_checkpoints import ChapterCheckpointStore


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("--project-id", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--source-sha256", required=True)
    args = parser.parse_args()
    try:
        store = ChapterCheckpointStore(args.database, read_only=True)
        result = store.diagnose(project_id=args.project_id, run_id=args.run_id,
                                expected_source_sha256=args.source_sha256)
    except (ValueError, TypeError, KeyError, sqlite3.Error, OSError):
        # Exception messages from malformed data may embed source text. Keep the
        # CLI failure safe; do not dump the checkpoint or database contents.
        print(json.dumps({"error": "CHAPTER_DIAGNOSTIC_FAILED"}), file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
