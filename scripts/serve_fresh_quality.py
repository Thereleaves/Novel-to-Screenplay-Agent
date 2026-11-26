"""Serve the verified saved candidate and scores on loopback; no model or writes."""
import argparse
import asyncio
import json
import os

from fastapi.responses import JSONResponse

from apps.api.chapter_experiment import create_chapter_experiment_app
from scripts import export_fresh_quality as exporter


async def prepare_view(saved_readback=False):
    if saved_readback:
        from scripts.read_saved_fresh_quality import prepare
        return await prepare()
    return await exporter.prepare()


async def create_app(token, *, saved_readback=False):
    if not isinstance(token, str) or len(token) < 32 or not token.isascii():
        raise ValueError("STRONG_TOKEN_REQUIRED")
    view = await prepare_view(saved_readback)
    binding = {k: view["report"]["binding"][k] for k in
               ("project_id", "run_id", "source_sha256", "revision", "candidate_sha256")}
    findings = [f for g in view["review"]["gates"] for f in g["findings"]]
    store = exporter.trial.ChapterCheckpointStore(exporter.trial.parent.DIRECTORY / "chapters.sqlite", read_only=True)
    app = create_chapter_experiment_app(enabled=True, store=store, access_token=token,
        quality_bundle={**binding, "reports": view["report"]["reports"]}, quality_review_findings=findings)

    @app.middleware("http")
    async def readonly(request, call_next):
        if request.method not in {"GET", "HEAD"}:
            return JSONResponse({"detail": "READ_ONLY_ACCEPTANCE"}, status_code=403)
        return await call_next(request)

    return app


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--port", type=int, default=8001)
    parser.add_argument("--saved-readback", action="store_true",
                        help="Verify pinned saved scores against current candidate; not historical execution replay")
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535:
        parser.error("port must be between 1 and 65535")
    token = os.environ.get("CHAPTER_ACCESS_TOKEN")
    if args.execute and (not token or len(token) < 32 or not token.isascii()):
        parser.error("CHAPTER_ACCESS_TOKEN must contain at least 32 ASCII characters; never pass it on the command line")
    try:
        if not args.execute:
            view = asyncio.run(prepare_view(args.saved_readback))
            print(json.dumps({"status": "VERIFIED_READ_ONLY", "model_calls": 0,
                              "report_sha256": view["report_sha256"],
                              "verification_mode": "saved-readback" if args.saved_readback else "frozen-replay"}))
            return
        app = asyncio.run(create_app(token, saved_readback=args.saved_readback))
    except FileNotFoundError:
        parser.error("PRIVATE_EVIDENCE_MISSING: git clone does not include private acceptance evidence; "
                     "obtain the verified evidence from its owner. Do not regenerate it with paid calls.")
    except (ValueError, KeyError):
        parser.error("EVIDENCE_VERIFICATION_FAILED: saved evidence or runtime binding is invalid; "
                     "do not bypass verification or overwrite the evidence.")
    except OSError:
        parser.error("EVIDENCE_READ_FAILED: check local file permissions and storage; no service was started.")
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=args.port, access_log=False, log_level="error")


if __name__ == "__main__":
    main()
