"""运行期数据落库 sink（成员 C）。

P0 只实现 LLM 调用日志落库；后续可在此扩展 agent_runs 状态写回、
成本预算累计等持久化动作。
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from packages.infra.llm import LLMCallLogger
from packages.storage.models import LLMCall


def flush_llm_logs(session: Session, logger: LLMCallLogger, *, run_id: str = "") -> int:
    """把 logger 缓存的调用记录写入 llm_calls 表并清空缓存，返回写入条数。

    ``logger`` 仍保留内存态缓冲语义（调用期间零 DB 开销），本函数是显式的
    落库点：业务层在一个阶段结束后调用一次即可。
    """
    rows = [
        LLMCall(
            run_id=run_id,
            stage=r.stage,
            model=r.model,
            model_tier=r.model_tier,
            prompt_version=r.prompt_version,
            prompt_tokens=r.prompt_tokens,
            completion_tokens=r.completion_tokens,
            total_tokens=r.total_tokens,
            latency_ms=r.latency_ms,
            cost=r.cost,
            ok=r.ok,
            repaired=r.repaired,
            error=r.error or "",
        )
        for r in logger.records
    ]
    session.add_all(rows)
    session.commit()
    n = len(rows)
    logger.records.clear()
    return n
