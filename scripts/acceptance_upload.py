"""Test-only HTTP write boundary for a single fresh browser upload run.

Reads actual production tables/snapshots, never fabricates model or API results.
The caller serializes writes; this is not a general production authorization layer.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from scripts.run_real_upload_acceptance import check_analysis, sample_paths, save


def upload_write_allowed(
    method: str, path: str, *, project_id: str | None, source_matches: bool,
    has_source: bool, run_id: str | None,
) -> bool:
    if method in {"GET", "HEAD", "OPTIONS"}:
        return True
    if method != "POST":
        return False
    if project_id is None:
        return path == "/api/projects"
    if path == f"/api/projects/{project_id}/sources":
        return not has_source and run_id is None
    if path == f"/api/projects/{project_id}/runs/analyze":
        return has_source and source_matches and run_id is None
    if not run_id or not source_matches:
        return False
    prefix = f"/api/runs/{run_id}"
    return path == prefix + "/resume" or (
        path.startswith(prefix + "/reviews/") and path.endswith("/accept")
    )


class UploadSession:
    def __init__(self, workdir: Path, identity: dict):
        self.workdir = workdir
        self.identity = identity
        self.source_matches = False
        self.has_source = False
        self.snapshot = None

    def refresh(self) -> None:
        from sqlalchemy import select

        from apps.api.routers.runtime import get_run_structure
        from packages.storage.db import get_session
        from packages.storage.models import AgentRun, Project, SourceDocument

        def _server_rule_content_sha256(raw_text: str) -> str:
            # packages/infra/parsing.py 的 build_document 在算 source_hash 前会做
            # 换行/BOM 归一化；本文件被证据计划冻结不宜改动 parsing.py，此处按
            # 同一规则内联复算（若 build_document 归一化规则变化须同步此函数）。
            raw = raw_text.replace("\r\n", "\n").replace("\r", "\n").replace("﻿", "")
            return hashlib.sha256(raw.encode("utf-8")).hexdigest()

        _, source_path, oracle_path = sample_paths(None, self.identity)
        expected = json.loads(oracle_path.read_text("utf-8"))
        previous = dict(self.identity)
        with get_session() as session:
            projects = session.scalars(select(Project)).all()
            sources = session.scalars(select(SourceDocument)).all()
            runs = session.scalars(select(AgentRun)).all()
            if any(len(rows) > 1 for rows in (projects, sources, runs)):
                raise ValueError("Fresh browser acceptance permits one project/source/run only")
            self.identity["project_id"] = projects[0].id if projects else None
            self.identity["run_id"] = runs[0].id if runs else None
            self.has_source = bool(sources)
            # DB sha256 由服务端按归一化文本计算（build_document 同规则）；
            # 比对必须用同一规则，否则 CRLF 检出环境（如 Windows）必然失配。
            self.source_matches = bool(sources) and sources[0].sha256 == _server_rule_content_sha256(
                source_path.read_bytes().decode("utf-8"),
            )
            if sources and sources[0].project_id != self.identity["project_id"]:
                raise ValueError("Source/project mismatch")
            if runs and runs[0].project_id != self.identity["project_id"]:
                raise ValueError("Run/project mismatch")
            if runs and json.loads(runs[0].checkpoint).get("structure_artifact_id"):
                self.snapshot = get_run_structure(runs[0].id, db=session).model_dump(mode="json")
                if not (self.workdir / "analyze-structure.json").exists():
                    save(self.workdir / "analyze-structure.json", self.snapshot)
                    save(self.workdir / "analyze-quality.json", check_analysis(self.snapshot["structure"], expected))
        if previous != self.identity:
            save(self.workdir / "identity.json", self.identity)

    def allowed(self, method: str, path: str) -> bool:
        permitted = upload_write_allowed(
            method, path, project_id=self.identity.get("project_id"),
            run_id=self.identity.get("run_id"), has_source=self.has_source,
            source_matches=self.source_matches,
        )
        if not permitted or self.snapshot is None or method != "POST":
            return permitted
        _, _, oracle = sample_paths(None, self.identity)
        status = self.snapshot["run_status"]
        # Gate against the fixed local oracle, not a generic production quality claim.
        # Unknown resume still reaches the actual API's REVIEWS_OUTSTANDING 409.
        if status["status"] in {"WAITING_REVIEW", "PENDING"}:
            return check_analysis(
                self.snapshot["structure"], json.loads(oracle.read_text("utf-8")),
                after_review=status["phase"] == "ADAPT",
            )["passed"]
        return permitted
