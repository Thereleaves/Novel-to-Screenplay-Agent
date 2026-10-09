"""单场景 run 的原子领取与结果发布（成员 C，单场景生产执行链）。

实现 `notes/handoffs/C_INTEGRATION_PROPOSAL_2026-10-09.md` 的方案一/二/三：

- 原子 claim：单条条件 UPDATE（WHERE checkpoint == 读到的原串），
  SQLite 行写锁保证同一 run 只有一个领取者；claim 串即后续发布/失败写回的
  版本标识。
- 原子发布：候选包全部 JSON 先以独占临时文件 + ``os.link`` 发布（不覆盖已有
  版本文件），文件全部就绪后在**一个事务**内写入 artifacts 索引、固定关联
  （``validated_by`` / ``derived_from``）与发布后 checkpoint；任何失败整体回滚，
  并仅清理本次创建的文件。
- validation 绑定：不新增共享字段，用 ``ArtifactDependency`` 固定关联
  （screenplay --validated_by--> validation），``GET /results`` 从当前 checkpoint
  的 screenplay 指针出发精确解析；0 行 = null，>1 行 = 明确失败。

不承诺跨文件系统与数据库的分布式事务；崩溃可能遗留未被引用的孤儿文件，
以"artifacts 表无对应行"识别，由后续清理任务处理。
"""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from packages.agent import AgentState, RunLifecycleStatus
from packages.agent.single_scene_execution import SingleSceneCandidate
from packages.domain import Phase, ScreenplayBlockType
from packages.storage.models import AgentRun, Artifact, ArtifactDependency


class ClaimConflictError(Exception):
    """checkpoint 已被其他执行者更新，领取失败。"""


class ClaimStaleError(Exception):
    """发布/写回时 claim 串已失效（checkpoint 已变化），拒绝覆盖。"""


def load_checkpoint_string(session: Session, run_id: str) -> str:
    """读取 run 当前 checkpoint 原串（作为 claim 的版本依据）。"""
    row = session.get(AgentRun, run_id)
    if row is None:
        raise KeyError(f"run not found: {run_id}")
    return row.checkpoint


def conditional_write_checkpoint(
    session: Session, *, run_id: str, expected_checkpoint: str, state: AgentState
) -> None:
    """以条件更新原子写回 checkpoint（claim / 发布 / 失败写回共用）。

    WHERE 比对 claim 时的 checkpoint 原串：已被其他执行者改动则 ``rowcount == 0``，
    抛 :class:`ClaimStaleError` 且不产生任何写入。反规范化查询列同步更新。
    """
    claimed = session.execute(
        update(AgentRun)
        .where(AgentRun.id == run_id, AgentRun.checkpoint == expected_checkpoint)
        .values(
            checkpoint=state.model_dump_json(),
            stage=state.phase.value,
            status=state.lifecycle_status.value,
            error=state.errors[-1].model_dump_json() if state.errors else "",
        )
    )
    if claimed.rowcount != 1:
        raise ClaimStaleError(
            f"run {run_id} checkpoint changed since claim; write-back rejected"
        )


def publish_candidate(
    session: Session,
    *,
    candidate: SingleSceneCandidate,
    state: AgentState,
    claimed_checkpoint: str,  # = claimed state JSON（HTTP claim 后的 checkpoint 串）
    data_dir: str | Path,
) -> list[str]:
    """把 READY_TO_PUBLISH 候选包一次性发布为可见结果（方案二/三）。

    原子写集：screenplay / rolebooks / validation 三类 artifact 索引行 +
    ``validated_by``/``derived_from`` 固定关联 + 发布后 checkpoint（携带全部
    指针，phase=VERIFY, lifecycle=COMPLETED, progress=1.0）。任一步失败整体
    回滚，并仅删除本次创建的文件；旧产物不受影响。
    返回本次发布的 artifact ID 列表（screenplay, rolebooks..., validation）。
    """
    project_id = state.project_id
    data_dir = Path(data_dir)
    created_files: list[Path] = []

    def _stage(
        artifact_type: str, version: int, payload: BaseModelLike
    ) -> tuple[Path, str]:
        """写独占临时文件并原子发布，返回 (最终路径, artifact id)。"""
        directory = data_dir / project_id / "artifacts" / artifact_type
        directory.mkdir(parents=True, exist_ok=True)
        final_path = directory / f"v{version}.json"
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=directory,
            prefix=f".v{version}.",
            suffix=".tmp",
            delete=False,
        ) as stream:
            tmp_path = Path(stream.name)
            try:
                json.dump(payload.model_dump(mode="json"), stream, ensure_ascii=False, indent=2)
                stream.flush()
                os.fsync(stream.fileno())
            except Exception:
                tmp_path.unlink(missing_ok=True)
                raise
        try:
            # 同文件系统原子创建；目标已存在（版本被他人占用）则失败回滚。
            os.link(tmp_path, final_path)
        except FileExistsError as exc:
            raise FileExistsError(f"artifact version already published: {final_path}") from exc
        finally:
            tmp_path.unlink(missing_ok=True)
        created_files.append(final_path)
        return final_path, f"{artifact_type}:{project_id}:v{version}"

    try:
        # 发布适配边界：候选与 state 的绑定复核——不因为传入的是已验证过的
        # Pydantic 对象就跳过（候选可能由任意调用方构造）。
        _verify_candidate_binding(candidate, state)

        # 发布前最终核对：claim 串必须仍是当前 checkpoint（契约 §3 发布前 CAS）
        run_row = session.get(AgentRun, state.run_id)
        if run_row is None or run_row.checkpoint != claimed_checkpoint:
            raise ClaimStaleError(
                f"run {state.run_id} checkpoint changed during generation; "
                "stale candidate rejected"
            )

        # 事务内分配版本（与既有 save_artifact 相同规则），文件先行、统一绑定
        versions = _allocate_versions(
            session,
            project_id=project_id,
            types=("screenplay", "rolebook", "validation"),
        )

        screenplay_path, screenplay_id = _stage(
            "screenplay", versions["screenplay"], candidate.screenplay
        )
        rolebook_rows: list[tuple[int, str, Path]] = []
        for index, rolebook in enumerate(candidate.rolebooks, start=1):
            path, artifact_id = _stage(
                "rolebook", versions["rolebook"] + index - 1, rolebook
            )
            rolebook_rows.append((index, artifact_id, path))
        validation_path, validation_id = _stage(
            "validation", versions["validation"], candidate.validation
        )

        # ---- 数据库绑定：一个事务边界 ----
        session.add(
            Artifact(
                id=screenplay_id,
                project_id=project_id,
                type="screenplay",
                version=versions["screenplay"],
                path=str(screenplay_path),
                schema_version="0.1",
                status="created",
            )
        )
        for _index, artifact_id, path in rolebook_rows:
            session.add(
                Artifact(
                    id=artifact_id,
                    project_id=project_id,
                    type="rolebook",
                    version=int(artifact_id.rsplit(":v", 1)[1]),
                    path=str(path),
                    schema_version="0.1",
                    status="created",
                )
            )
        session.add(
            Artifact(
                id=validation_id,
                project_id=project_id,
                type="validation",
                version=versions["validation"],
                path=str(validation_path),
                schema_version="0.1",
                status="created",
            )
        )
        # 固定关联（方案三）：structure→screenplay 派生；screenplay→validation 校验
        session.add(
            ArtifactDependency(
                upstream_id=candidate.structure_artifact_id,
                downstream_id=screenplay_id,
                relation="derived_from",
            )
        )
        session.add(
            ArtifactDependency(
                upstream_id=screenplay_id,
                downstream_id=validation_id,
                relation="validated_by",
            )
        )

        published = state.model_copy(
            deep=True,
            update={
                "screenplay_artifact_id": screenplay_id,
                "rolebook_artifact_ids": [rid for _, rid, _ in rolebook_rows],
                # 发布即单场景终态（方案四）：VERIFY/COMPLETED、进度 1.0；
                # EXPORT 为另立流程，不在本 checkpoint 内表达。
                "phase": Phase.VERIFY,
                "lifecycle_status": RunLifecycleStatus.COMPLETED,
                "progress": 1.0,
            },
        )
        conditional_write_checkpoint(
            session,
            run_id=state.run_id,
            expected_checkpoint=claimed_checkpoint,
            state=published,
        )
        session.commit()
    except Exception:
        session.rollback()
        for path in created_files:
            path.unlink(missing_ok=True)
        raise

    return [
        screenplay_id,
        *(rid for _, rid, _ in rolebook_rows),
        validation_id,
    ]


def _verify_candidate_binding(candidate: SingleSceneCandidate, state: AgentState) -> None:
    """发布前复核候选与发布 state 的绑定（A 的发布适配边界要求）。

    核对 run / project / source / structure 归属、单场景、角色本完整性（每个
    有台词的说话人恰好一本）与通过的校验报告；任一项不符即抛错，由
    :func:`publish_candidate` 整体回滚。不新增通用依赖图。
    """
    if candidate.run_id != state.run_id:
        raise ValueError("candidate is bound to another run")
    if candidate.screenplay.project_id != state.project_id:
        raise ValueError("candidate screenplay belongs to another project")
    if candidate.structure_artifact_id != state.structure_artifact_id:
        raise ValueError("candidate structure does not match published state")
    if candidate.source_artifact_id != state.source_artifact_id:
        raise ValueError("candidate source does not match published state")
    if len(candidate.screenplay.scenes) != 1:
        raise ValueError("candidate is not single-scene")
    if candidate.screenplay.scenes[0].source_scene_id != candidate.scene_id:
        raise ValueError("candidate scene binding mismatch")
    if not candidate.validation.passed:
        raise ValueError("candidate validation report did not pass")
    speakers = list(
        dict.fromkeys(
            block.speaker_id
            for block in candidate.screenplay.scenes[0].blocks
            if block.block_type is ScreenplayBlockType.DIALOGUE
        )
    )
    if [book.character_id for book in candidate.rolebooks] != speakers:
        raise ValueError("candidate rolebooks do not cover each speaker exactly once")


class BaseModelLike:
    """发布载荷的最小协议（pydantic BaseModel 满足）。"""

    def model_dump(self, *, mode: str) -> dict[str, Any]: ...


def _allocate_versions(
    session: Session, *, project_id: str, types: tuple[str, ...]
) -> dict[str, int]:
    """在同一事务内为三类产物分配单调版本号（与 save_artifact 规则一致）。"""
    rows = session.execute(
        select(Artifact).where(Artifact.project_id == project_id)
    ).scalars().all()
    versions: dict[str, int] = {}
    for artifact_type in types:
        current = max(
            (a.version for a in rows if a.type == artifact_type), default=0
        )
        versions[artifact_type] = current + 1
    # rolebook 一组多本，从分配基数起连号
    rolebook_base = versions.pop("rolebook")
    versions["rolebook"] = rolebook_base
    return versions


def resolve_validation_for_results(
    session: Session, *, screenplay_artifact_id: str
) -> Artifact | None:
    """按固定关联解析当前 screenplay 的 validation artifact（方案三投影）。

    恰好一行 → 返回；0 行 → None（真实未就绪）；>1 行 → 抛 :class:`LookupError`
    （歧义必须明确失败，不猜 latest）。
    """
    rows = session.execute(
        select(ArtifactDependency).where(
            ArtifactDependency.upstream_id == screenplay_artifact_id,
            ArtifactDependency.relation == "validated_by",
        )
    ).scalars().all()
    if not rows:
        return None
    if len(rows) > 1:
        raise LookupError(
            f"ambiguous validation binding for screenplay {screenplay_artifact_id}"
        )
    return session.get(Artifact, rows[0].downstream_id)
