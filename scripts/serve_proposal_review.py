"""Explicit offline proposal review on a private COPY of a saved database.

Never constructs a model provider or changes the source database. No public host,
automatic confirmation, automatic retry, scoring or publishing option exists.
"""
import argparse
import json
import os
import sqlite3
import sys
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def prepare_copy(database: Path, workdir: Path):
    if not database.is_file():
        raise ValueError("EXISTING_SOURCE_DATABASE_REQUIRED")
    # exist_ok=False makes reusing/overwriting historical evidence impossible.
    workdir.mkdir(mode=0o700, parents=True, exist_ok=False)
    source = sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)
    target = sqlite3.connect(workdir / "chapters.sqlite")
    try:
        source.backup(target)
    finally:
        target.close()
        source.close()
    return workdir / "chapters.sqlite"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--database", type=Path)
    parser.add_argument("--workdir", type=Path)
    parser.add_argument("--resume-existing", action="store_true")
    parser.add_argument("--proposal-bundle", type=Path)
    parser.add_argument("--assessment-bundle", type=Path)
    parser.add_argument("--review-findings", type=Path, help="JSON array of explicitly report-bound findings")
    parser.add_argument("--port", type=int, default=8001)
    args = parser.parse_args()
    if not args.execute:
        print("DRY_RUN: no files/server/model calls; explicit operator confirmation required")
        return 0
    token = os.environ.get("CHAPTER_EXPERIMENT_TOKEN", "")
    if (args.workdir is None or args.proposal_bundle is None or len(token) < 32
            or not token.isascii() or not 1 <= args.port <= 65535):
        parser.error("Require --workdir, --proposal-bundle, ASCII access token (32+ chars), valid port")
    if args.resume_existing:
        database = args.workdir / "chapters.sqlite"
        if args.database is not None or not database.is_file() or not (args.workdir / "review-copy.json").is_file():
            parser.error("Resume requires an existing review copy, never --database")
    elif args.database is None:
        parser.error("New review requires --database; a private copy is created")
    proposal = json.loads(args.proposal_bundle.read_text(encoding="utf-8"))
    assessment = json.loads(args.assessment_bundle.read_text(encoding="utf-8")) if args.assessment_bundle else None
    findings = json.loads(args.review_findings.read_text(encoding="utf-8")) if args.review_findings else []
    if not isinstance(findings, list):
        parser.error("--review-findings must contain a JSON array")
    if not args.resume_existing:
        database = prepare_copy(args.database, args.workdir)
        with (args.workdir / "review-copy.json").open("x", encoding="utf-8") as handle:
            json.dump({"kind": "PRIVATE_PROPOSAL_REVIEW_COPY", "source": str(args.database.resolve()),
                       "published": False}, handle)
    import uvicorn

    from apps.api.chapter_experiment import create_chapter_experiment_app
    from packages.storage.chapter_checkpoints import ChapterCheckpointStore
    app = create_chapter_experiment_app(enabled=True, store=ChapterCheckpointStore(database),
        access_token=token, enable_proposal_decisions=True, proposal_bundle=proposal,
        proposal_assessment_bundle=assessment, proposal_review_findings=findings)
    uvicorn.run(app, host="127.0.0.1", port=args.port, access_log=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
