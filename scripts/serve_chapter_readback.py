"""Read-only loopback access to saved chapter acceptance, without any Provider."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--workdir", type=Path)
    parser.add_argument("--capacity-tier", choices=["small", "medium", "large"])
    parser.add_argument("--quality-bundle", type=Path, help="Explicit saved assessment JSON; never scores on read")
    parser.add_argument("--proposal-bundle", type=Path, help="Isolated proposal JSON, never applied on read")
    parser.add_argument("--proposal-assessment-bundle", type=Path, help="Saved original/proposed reports, no scoring on read")
    args = parser.parse_args()
    if not args.execute:
        print("DRY_RUN: no server or Provider")
        return 0
    root = Path(__file__).resolve().parents[1] / "data/real_acceptance"
    token = os.environ.get("CHAPTER_EXPERIMENT_TOKEN", "")
    database = f"{args.capacity_tier}.sqlite" if args.capacity_tier else "chapters.sqlite"
    if (args.workdir is None or args.workdir.resolve().parent != root.resolve()
            or not (args.workdir / database).is_file()
            or len(token) < 32 or not token.isascii()):
        parser.error("Existing isolated acceptance and ASCII access token (32+ chars) required")
    import uvicorn
    from fastapi.responses import JSONResponse

    from apps.api.chapter_experiment import create_chapter_experiment_app
    from packages.storage.chapter_checkpoints import ChapterCheckpointStore

    quality = None
    if args.quality_bundle is not None:
        quality = json.loads(args.quality_bundle.read_text(encoding="utf-8"))
    proposal = None
    if args.proposal_bundle is not None:
        proposal = json.loads(args.proposal_bundle.read_text(encoding="utf-8"))
    assessment = None
    if args.proposal_assessment_bundle is not None:
        if proposal is None:
            parser.error("Proposal assessment requires --proposal-bundle")
        assessment = json.loads(args.proposal_assessment_bundle.read_text(encoding="utf-8"))
    app = create_chapter_experiment_app(enabled=True, access_token=token, quality_bundle=quality,
        proposal_bundle=proposal, proposal_assessment_bundle=assessment,
        store=ChapterCheckpointStore(args.workdir / database, read_only=True))

    @app.middleware("http")
    async def read_only(request, call_next):
        if request.method not in {"GET", "HEAD"}:
            return JSONResponse({"detail": "READ_ONLY_ACCEPTANCE"}, status_code=403)
        return await call_next(request)

    uvicorn.run(app, host="127.0.0.1", port=8001, access_log=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
