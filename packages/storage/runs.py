"""agent_runs 持久化 adapter（成员 C）：AgentState ⇄ AgentRun 行。

对齐 A2 Runtime Contract（ADR-013）：
- ``checkpoint`` 存 ``AgentState.model_dump_json()``（权威完整状态），
  读取用 ``AgentState.model_validate_json(...)`` 反序列化；
- ``phase``/``task``/``status``/``error`` 为反规范化查询列，值取枚举
  ``.value``（Phase / Task / RunLifecycleStatus 均为 str Enum，value 即大写字符串），
  供按阶段/状态快速查询，不另起第二套状态语义。
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from packages.agent import AgentState
from packages.storage.models import AgentRun


def persist_run(session: Session, state: AgentState) -> AgentRun:
    """把 AgentState 写入 agent_runs（按 run_id upsert，可建可更新）。"""
    row = AgentRun(
        id=state.run_id,
        project_id=state.project_id,
        phase=state.phase.value,
        task=state.task.value if state.task is not None else None,
        status=state.lifecycle_status.value,
        checkpoint=state.model_dump_json(),
        error=state.errors[-1].model_dump_json() if state.errors else "",
    )
    merged = session.merge(row)
    session.commit()
    return merged


def load_run(session: Session, run_id: str) -> AgentState:
    """按 run_id 读回完整 AgentState（checkpoint 反序列化）。"""
    row = session.get(AgentRun, run_id)
    if row is None:
        raise KeyError(f"run not found: {run_id}")
    return AgentState.model_validate_json(row.checkpoint)
