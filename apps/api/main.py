"""FastAPI 应用入口。"""
from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI

from apps.api.analysis_runner import cancel_analysis_jobs
from apps.api.config import settings
from apps.api.routers import health, projects, runs, runtime, sources, structure_review
from packages.storage.db import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    Path(settings.project_data_dir).mkdir(parents=True, exist_ok=True)
    init_db(settings.database_url)
    try:
        yield
    finally:
        await cancel_analysis_jobs()


app = FastAPI(
    title="Novel-to-Screenplay Agent API",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(health.router)
app.include_router(projects.router)
app.include_router(sources.router)
app.include_router(runs.router)
app.include_router(runtime.router)
app.include_router(structure_review.router)
