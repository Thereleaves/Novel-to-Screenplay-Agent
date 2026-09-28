"""台词复核接受的原子持久化适配层（A/C Runtime 契约 §3）。

职责（成员 C）：
- receipt 查重与重放：同一 ``(run_id, decision_id)`` 的已提交决定直接重放响应；
  相同 ID 但不同请求体必须拒绝（409 语义），防止决定被偷换。
- 原子提交：新结构 artifact 引用、checkpoint、receipt 与旧产物失效标记
  在同一事务边界内落库；任何一步失败都整体回滚，不向客户端报告成功。
- 文件写入与数据库索引的失败清理：文件先写独占临时名，再以不覆盖已有
  文件的方式发布；数据库失败时只移除本次创建的文件。
- 并发防覆盖：先用 checkpoint compare-and-swap 获取数据库写锁，再分配
  artifact 版本和写文件；receipt 由 ``uq_receipt_run_decision`` 兜底。

与既有 ``save_artifact()`` / ``persist_run()`` 的关系：这两个 helper 各自
commit，直接组合不具备契约要求的原子性；本模块在受控事务内复用它们的
落库语义（版本号分配、路径规则、checkpoint 序列化），不复制第二套存储规则。
"""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.exc import OperationalError, SQLAlchemyError
from sqlalchemy.orm import Session

from packages.agent import AgentState, DialogueReviewAcceptance
from packages.storage.models import (
    AgentRun,
    Artifact,
    ReviewDecisionReceipt,
)

_FINGERPRINT_FIELDS = (
    "review_id",
    "decision_id",
    "expected_structure_artifact_id",
    "expected_speaker_id",
    "action",
    "to_character_id",
    "reviewer",
)


def fingerprint_request(payload: dict[str, Any]) -> str:
    """对规范化请求字段计算 SHA-256 指纹（键序固定，语义等价请求同指纹）。"""
    normalized = {key: payload.get(key) for key in _FINGERPRINT_FIELDS}
    encoded = json.dumps(normalized, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def find_receipt(
    session: Session, *, run_id: str, decision_id: str
) -> ReviewDecisionReceipt | None:
    """按 (run_id, decision_id) 查找已提交 receipt。"""
    return session.execute(
        select(ReviewDecisionReceipt).where(
            ReviewDecisionReceipt.run_id == run_id,
            ReviewDecisionReceipt.decision_id == decision_id,
        )
    ).scalars().first()


class ReceiptConflictError(Exception):
    """同一 decision_id 被用于不同请求体。"""


class VersionConflictError(Exception):
    """expected_structure_artifact_id 与当前 checkpoint 不一致。"""


@dataclass(frozen=True)
class AcceptOutcome:
    """一次接受请求的最终结果：首次提交或重放。"""

    replayed: bool
    structure_artifact_id: str
    stale_artifact_ids: list[str]
    state: AgentState


def replay_receipt(receipt: ReviewDecisionReceipt) -> AcceptOutcome:
    """把已提交 receipt 还原为重放结果（不触碰 Provider、不新增版本）。"""
    return AcceptOutcome(
        replayed=True,
        structure_artifact_id=receipt.structure_artifact_id,
        stale_artifact_ids=json.loads(receipt.stale_artifact_ids),
        state=AgentState.model_validate_json(receipt.response),
    )


def _next_structure_version(session: Session, *, project_id: str) -> int:
    existing = session.execute(
        select(Artifact).where(
            Artifact.project_id == project_id, Artifact.type == "structure"
        )
    ).scalars().all()
    return max((a.version for a in existing), default=0) + 1


def _write_structure_file(
    data_dir: Path, project_id: str, version: int, structure: Any
) -> Path:
    """先写独占临时文件，再原子发布且绝不覆盖其他请求的同版本文件。"""
    directory = data_dir / project_id / "artifacts" / "structure"
    directory.mkdir(parents=True, exist_ok=True)
    final_path = directory / f"v{version}.json"
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=directory,
        prefix=f".v{version}.", suffix=".tmp", delete=False,
    ) as stream:
        tmp_path = Path(stream.name)
        try:
            json.dump(structure.model_dump(mode="json"), stream, ensure_ascii=False, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        except Exception:
            tmp_path.unlink(missing_ok=True)
            raise
    try:
        # os.link() is atomic on the same filesystem and fails if final_path exists.
        # os.replace() would overwrite another request's committed artifact.
        os.link(tmp_path, final_path)
    finally:
        tmp_path.unlink(missing_ok=True)
    return final_path


def persist_review_acceptance(
    session: Session,
    *,
    acceptance: DialogueReviewAcceptance,
    decision_id: str,
    request_payload: dict[str, Any],
    data_dir: str | Path,
    reviewer: str = "",
) -> AcceptOutcome:
    """在一个事务边界内提交一次台词复核接受（契约 §3 步骤 3-4）。

    前置条件（由调用方在进入本函数前完成）：
    - receipt 查找与指纹比对（``find_receipt`` + ``fingerprint_request``）；
    - ``accept_dialogue_review()`` 纯函数调用成功。

    原子写入集合：新结构 JSON 文件 + artifacts 索引行 + agent_runs checkpoint
    + receipt 行 + 旧产物失效标记（checkpoint 内 screenplay/rolebook 指针已被
    A 的纯函数清空，失效列表持久化在 receipt 供查询）。

    ``expected_structure_artifact_id``（来自 request_payload）与当前 checkpoint
    的 ``structure_artifact_id`` 比对：不一致抛 ``VersionConflictError`` 并整体
    回滚。任何异常都会回滚数据库并清理已写入文件，旧结构保持一致。
    """
    state = acceptance.state
    project_id = state.project_id
    fingerprint = fingerprint_request(request_payload)
    data_dir = Path(data_dir)

    expected = request_payload.get("expected_structure_artifact_id")
    if not isinstance(expected, str) or not expected.strip():
        raise ValueError("expected_structure_artifact_id is required")

    path: Path | None = None
    artifact_id: str | None = None
    try:
        run_row = session.get(AgentRun, state.run_id)
        if run_row is None:
            raise KeyError(f"run not found: {state.run_id}")
        current = AgentState.model_validate_json(run_row.checkpoint)
        if current.structure_artifact_id != expected:
            raise VersionConflictError(
                "expected structure artifact does not match current checkpoint: "
                f"expected {expected}, current {current.structure_artifact_id}"
            )

        # This conditional UPDATE acquires the database writer lock before any
        # version allocation or file write. A concurrent stale request cannot
        # pass the same checkpoint comparison after the winner commits.
        claimed = session.execute(
            update(AgentRun)
            .where(AgentRun.id == state.run_id, AgentRun.checkpoint == run_row.checkpoint)
            .values(checkpoint=run_row.checkpoint)
        )
        if claimed.rowcount != 1:
            raise VersionConflictError("run checkpoint changed during review acceptance")

        version = _next_structure_version(session, project_id=project_id)
        artifact_id = f"structure:{project_id}:v{version}"
        updated_state = state.model_copy(
            deep=True, update={"structure_artifact_id": artifact_id}
        )

        path = _write_structure_file(data_dir, project_id, version, acceptance.structure)

        session.add(
            Artifact(
                id=artifact_id,
                project_id=project_id,
                type="structure",
                version=version,
                path=str(path),
                schema_version="0.1",
                status="created",
            )
        )
        session.add(
            ReviewDecisionReceipt(
                run_id=state.run_id,
                decision_id=decision_id,
                request_fingerprint=fingerprint,
                review_id=str(request_payload.get("review_id", "")),
                action=str(request_payload.get("action", "CONFIRM")),
                reviewer=reviewer,
                structure_artifact_id=artifact_id,
                stale_artifact_ids=json.dumps(
                    acceptance.stale_artifact_ids, ensure_ascii=False
                ),
                response=updated_state.model_dump_json(),
                replayed=False,
            )
        )
        # checkpoint 与反规范化查询列在同一事务内更新
        run_row.stage = updated_state.phase.value
        run_row.status = updated_state.lifecycle_status.value
        run_row.checkpoint = updated_state.model_dump_json()
        run_row.error = updated_state.errors[-1].model_dump_json() if updated_state.errors else ""

        session.commit()
    except Exception as exc:
        try:
            session.rollback()
        except SQLAlchemyError:
            # The DB commit may already have completed (for example, an
            # after_commit callback failed). Keep its referenced file intact.
            raise exc
        if path is not None:
            # A commit can succeed before a later callback raises. Never delete
            # a file that the committed artifact index already references.
            try:
                committed = artifact_id is not None and session.get(Artifact, artifact_id) is not None
            except SQLAlchemyError:
                committed = True  # database unavailable: preserve data for recovery
            if not committed:
                path.unlink(missing_ok=True)
        if isinstance(exc, OperationalError) and "database is locked" in str(exc.orig).lower():
            raise VersionConflictError("concurrent review acceptance is in progress") from exc
        raise

    return AcceptOutcome(
        replayed=False,
        structure_artifact_id=artifact_id,
        stale_artifact_ids=list(acceptance.stale_artifact_ids),
        state=updated_state,
    )
