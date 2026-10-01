"""关系表模型（对应工程文档 8.1）。

P0 采用 SQLite + 版本化 JSON 文件：关系表承载项目、运行、规则、
产物索引与调用日志；复杂故事结构以 JSON 保存。
"""
from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from packages.storage.db import Base


def _now() -> datetime:
    return datetime.now(UTC)


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    target_format: Mapped[str] = mapped_column(String, default="short_drama")
    status: Mapped[str] = mapped_column(String, default="created")
    current_version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class SourceDocument(Base):
    __tablename__ = "source_documents"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    project_id: Mapped[str] = mapped_column(String, ForeignKey("projects.id"), index=True)
    filename: Mapped[str] = mapped_column(String, nullable=False)
    sha256: Mapped[str] = mapped_column(String, nullable=False)
    text_path: Mapped[str] = mapped_column(String, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class Artifact(Base):
    __tablename__ = "artifacts"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    project_id: Mapped[str] = mapped_column(String, ForeignKey("projects.id"), index=True)
    type: Mapped[str] = mapped_column(String, nullable=False)  # structure/screenplay/rolebook/validation
    version: Mapped[int] = mapped_column(Integer, default=1)
    path: Mapped[str] = mapped_column(String, nullable=False)
    schema_version: Mapped[str] = mapped_column(String, default="0.1")
    status: Mapped[str] = mapped_column(String, default="created")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class ArtifactDependency(Base):
    __tablename__ = "artifact_dependencies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    upstream_id: Mapped[str] = mapped_column(String, ForeignKey("artifacts.id"), index=True)
    downstream_id: Mapped[str] = mapped_column(String, ForeignKey("artifacts.id"), index=True)
    relation: Mapped[str] = mapped_column(String, default="derived_from")


class CorrectionRule(Base):
    __tablename__ = "correction_rules"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    project_id: Mapped[str] = mapped_column(String, ForeignKey("projects.id"), index=True)
    type: Mapped[str] = mapped_column(String, nullable=False)
    scope: Mapped[str] = mapped_column(String, default="SCENE")
    payload: Mapped[str] = mapped_column(Text, default="{}")  # JSON
    affected_ids: Mapped[str] = mapped_column(Text, default="[]")  # JSON
    created_by: Mapped[str] = mapped_column(String, default="user")
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class AgentRun(Base):
    """一次 Agent 运行（对齐 A2 Runtime Contract）。

    ``checkpoint`` 是权威状态（``AgentState.model_dump_json()``）；
    P0 保留 legacy 物理列 ``stage`` 以兼容已有 SQLite 数据库，其值为
    ``AgentState.phase.value``。``task`` 只存在完整 checkpoint 中；``status`` 与
    ``error`` 是反规范化查询/调试字段。
    """

    __tablename__ = "agent_runs"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    project_id: Mapped[str] = mapped_column(String, ForeignKey("projects.id"), index=True)
    stage: Mapped[str] = mapped_column(String, default="INGEST")  # Phase.value（legacy 列名）
    status: Mapped[str] = mapped_column(String, default="PENDING")  # RunLifecycleStatus.value
    checkpoint: Mapped[str] = mapped_column(Text, default="")  # AgentState JSON
    error: Mapped[str] = mapped_column(Text, default="")  # 最新 AgentError JSON
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class ReviewDecisionReceipt(Base):
    """台词复核接受操作的持久化回执（A/C Runtime 契约 §3）。

    ``run_id + decision_id`` 唯一约束保证同一运行内同一决定只提交一次；
    ``request_fingerprint`` 是规范化请求体的 SHA-256，用于区分"重放同一请求"
    与"复用 decision_id 提交不同请求体"（后者必须 409）。
    """

    __tablename__ = "review_decision_receipts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(String, ForeignKey("agent_runs.id"), index=True)
    decision_id: Mapped[str] = mapped_column(String, nullable=False, index=True)
    request_fingerprint: Mapped[str] = mapped_column(String, nullable=False)
    review_id: Mapped[str] = mapped_column(String, nullable=False)
    action: Mapped[str] = mapped_column(String, nullable=False)
    reviewer: Mapped[str] = mapped_column(String, default="")
    structure_artifact_id: Mapped[str] = mapped_column(String, nullable=False)
    stale_artifact_ids: Mapped[str] = mapped_column(Text, default="[]")  # JSON
    response: Mapped[str] = mapped_column(Text, default="{}")  # 已提交响应 JSON
    replayed: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)

    __table_args__ = (
        UniqueConstraint("run_id", "decision_id", name="uq_receipt_run_decision"),
    )


class LLMCall(Base):
    __tablename__ = "llm_calls"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(String, default="")
    stage: Mapped[str] = mapped_column(String, nullable=False)
    model: Mapped[str] = mapped_column(String, default="")
    model_tier: Mapped[str] = mapped_column(String, default="fast")
    prompt_version: Mapped[str] = mapped_column(String, default="")
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0)
    total_tokens: Mapped[int] = mapped_column(Integer, default=0)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    cost: Mapped[float] = mapped_column(Float, default=0.0)
    ok: Mapped[bool] = mapped_column(Boolean, default=True)
    repaired: Mapped[bool] = mapped_column(Boolean, default=False)
    error: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class Export(Base):
    __tablename__ = "exports"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    project_id: Mapped[str] = mapped_column(String, ForeignKey("projects.id"), index=True)
    artifact_version: Mapped[str] = mapped_column(String, default="")
    format: Mapped[str] = mapped_column(String, nullable=False)
    path: Mapped[str] = mapped_column(String, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
