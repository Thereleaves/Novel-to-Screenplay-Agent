"""test-only 验收后端（成员 C，验收指导 C1 + D_PR42 回执种子要求）。

单文件启动入口：真实 FastAPI app + 真实后台执行链 + test-only fake Provider。

关键约束（对照 C_D_ACCEPTANCE_GUIDE_2026-10-14.md §4 C1 与
D_PR42_FIX_RECEIPT_2026-10-16.md「C 需要交付什么」）：
1. 使用真实 apps.api.main.app、resume 路由、后台任务与存储实现。
2. 明确注入 test-only Provider；无论机器是否配置真实密钥，绝不发出真实模型请求。
3. 隔离的临时 SQLite 与产物目录；不触碰开发/演示数据库。
4. 种入 Project / SourceDocument / SourceSpan / structure artifact / 各状态 run。
5. fake 输出仍走 A 的原始输出模型 → normalize → derive → verify 全链。
6. 情形由启动参数选择：--profile multi（默认，D 联调）或 --profile single（C 矩阵）。
7. 暴露 /api/_acceptance/* 端点：运行标识、Provider 逻辑调用计数、slow 任务释放。
8. 重启不清空已有测试结果；重建种子生成全新目录（固定 ID 在独立库中复用）。

两种 profile 的种子用途（对应 D 的 e2e 环境变量）：

multi（默认，一个服务实例覆盖 D01–D05/D04 全部场景）：
- proj_acc / run:acc:pending        ADAPT/PENDING 可消费 run（D01，受控慢任务）
- proj_acc / run:acc:completed      COMPLETED，三类产物齐全（D03/D04）
- proj_acc / run:acc:failed         FAILED，安全错误、无本次产物（D02）
- proj_acc / run:acc:nullvalidation COMPLETED 但 validation 关联缺失（D05，results 200）
- proj_acc_second / run:acc2:completed  第二项目 COMPLETED（D04 切换项目）

single（历史行为，C_REPORT 2026-10-14 证据口径）：
- 单 run 从 REVIEW/WAITING_REVIEW 开始，--scenario 决定 Provider 行为。

启动：  python -m tests.acceptance.server --profile multi --port 8000
停止：  Ctrl+C（后台任务由 --drain-timeout 收尾，见 README）
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import signal
import subprocess
import sys
import threading
import uuid
from datetime import UTC, datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="test-only acceptance backend")
    parser.add_argument(
        "--profile",
        choices=["multi", "single"],
        default="multi",
        help="multi=D 联调多种子（默认）；single=单 run + --scenario（C 矩阵口径）",
    )
    parser.add_argument(
        "--scenario",
        choices=["success", "slow", "failure", "bad_quote"],
        default="success",
        help="single profile 的 fake Provider 行为（C09/D01/C06/C06-QUOTE）",
    )
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument(
        "--workdir",
        type=Path,
        default=None,
        help="隔离工作目录（SQLite + 产物）；默认 tests/acceptance/.run/<时间戳>/",
    )
    parser.add_argument(
        "--reseed",
        action="store_true",
        help="生成全新种子目录，固定 ID 在独立库中复用；不清空旧目录",
    )
    parser.add_argument(
        "--slow-seconds",
        type=float,
        default=0.0,
        help="multi profile 下 D01 慢任务自动释放秒数；0=仅由 POST /api/_acceptance/release 释放",
    )
    parser.add_argument(
        "--drain-timeout",
        type=float,
        default=30.0,
        help="Ctrl+C 时等待后台任务收尾的最长秒数",
    )
    return parser.parse_args(argv)


ARGS = parse_args()

# ---- 隔离目录（必须在导入 apps.api.config 之前写环境变量）----
STARTED_AT = datetime.now(UTC).isoformat()
_RUN_ROOT = REPO_ROOT / "tests" / "acceptance" / ".run"
if ARGS.reseed or ARGS.workdir is None:
    _WORKDIR = _RUN_ROOT / f"{datetime.now(UTC).strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}"
else:
    _WORKDIR = ARGS.workdir.resolve()
_WORKDIR.mkdir(parents=True, exist_ok=True)

os.environ["DATABASE_URL"] = f"sqlite:///{(_WORKDIR / 'acceptance.db').as_posix()}"
os.environ["PROJECT_DATA_DIR"] = (_WORKDIR / "artifacts").as_posix()
# 双保险：即使误配了真实密钥，生产工厂也不会被走到（启动器显式覆盖工厂）。
os.environ["DEEPSEEK_API_KEY"] = ""
os.environ["PYTHON_DOTENV_DISABLED"] = "1"

from apps.api import single_scene_runner
from packages.infra import LLMProvider


class ScenarioProvider(LLMProvider):
    """single profile 的 test-only fake：固定载荷 / 失败 / slow 等待。"""

    def __init__(self, scenario: str, slow_seconds: float) -> None:
        self.scenario = scenario
        self.slow_seconds = slow_seconds
        self.calls = 0
        self._stages: list[str] = []
        self._lock = threading.Lock()
        self._payload_factory = None

    def bind_payload_factory(self, factory) -> None:
        self._payload_factory = factory

    async def generate_text(self, **kwargs):
        raise AssertionError("single-scene path must use generate_json only")

    async def generate_json(self, **kwargs):
        with self._lock:
            self.calls += 1
            self._stages.append(str(kwargs.get("stage")))
        if self.scenario == "failure":
            raise RuntimeError("injected provider outage (acceptance scenario)")
        if self.scenario == "slow":
            await asyncio.sleep(self.slow_seconds)
        assert self._payload_factory is not None, "seed must complete before resume"
        return kwargs["response_model"].model_validate(self._payload_factory())

    @property
    def stages(self) -> list[str]:
        with self._lock:
            return list(self._stages)


class GatedReleaseProvider(LLMProvider):
    """multi profile 的 test-only fake：受控慢任务 + 手动/定时释放。

    服务 pending 与 review 两个可消费 run，共享一次性释放闸门。
    释放途径：POST /api/_acceptance/release、--slow-seconds
    自动释放、或进程停止（drain 收尾）。
    """

    def __init__(self, auto_release_seconds: float) -> None:
        self.calls = 0
        self.auto_release_seconds = auto_release_seconds
        self._release_event = threading.Event()
        self._stages: list[str] = []
        self._lock = threading.Lock()
        self._payload_factory = None
        self._timer: threading.Timer | None = None

    def bind_payload_factory(self, factory) -> None:
        self._payload_factory = factory

    def release(self) -> None:
        self._release_event.set()
        if self._timer is not None:
            self._timer.cancel()

    @property
    def released(self) -> bool:
        return self._release_event.is_set()

    async def generate_text(self, **kwargs):
        raise AssertionError("single-scene path must use generate_json only")

    async def generate_json(self, **kwargs):
        with self._lock:
            self.calls += 1
            self._stages.append(str(kwargs.get("stage")))
            if self.calls == 1 and self.auto_release_seconds > 0 and not self.released:
                self._timer = threading.Timer(self.auto_release_seconds, self.release)
                self._timer.daemon = True
                self._timer.start()
        while not self._release_event.is_set():
            await asyncio.sleep(0.05)
        assert self._payload_factory is not None, "seed must complete before resume"
        return kwargs["response_model"].model_validate(self._payload_factory())

    @property
    def stages(self) -> list[str]:
        with self._lock:
            return list(self._stages)


if ARGS.profile == "multi":
    PROVIDER: LLMProvider = GatedReleaseProvider(ARGS.slow_seconds)
else:
    PROVIDER = ScenarioProvider(ARGS.scenario, ARGS.slow_seconds)

# 生产工厂直接替换为 fake：无需密钥、无网络出口。后台线程在 resume 派发时
# 通过 spawn_execution_job 的默认工厂取 Provider，因此替换模块级默认即可。
single_scene_runner._default_provider_factory = lambda: PROVIDER

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from apps.api.main import app, init_db
from packages.agent import AgentState, RunLifecycleStatus
from packages.agent.review import accept_dialogue_review
from packages.domain import Phase, SourceSpan, StoryStructure
from packages.infra.llm import LLMProvider as _LLMProvider  # noqa: F401 显式契约
from packages.storage.artifacts import save_artifact
from packages.storage.db import Base
from packages.storage.db import init_db as init_storage
from packages.storage.models import (
    AgentRun,
    ArtifactDependency,
    Project,
    SourceDocument,
)
from packages.storage.review_acceptance import persist_review_acceptance
from packages.storage.runs import load_run
from packages.storage.single_scene_runtime import (
    conditional_write_checkpoint,
    load_checkpoint_string,
    publish_candidate,
)

# ---- 种子 ID 规划（multi profile；single 沿用 proj_acc_demo 前缀）----
MAIN_PROJECT = "proj_acc"
SECOND_PROJECT = "proj_acc_second"


def _ids(project_id: str) -> dict[str, str]:
    """以 project_id 为命名空间生成全部 ID。

    A 的 accept 契约要求 scene/char ID 以 `scene:{project_id}:` /
    `char:{project_id}:` 开头，因此 ID 中段必须与 project_id 完全一致。
    """
    return {
        "project_id": project_id,
        "source_id": f"source:{project_id}:001",
        "scene_id": f"scene:{project_id}:0001",
        "char_one": f"char:{project_id}:0001",
        "char_two": f"char:{project_id}:0002",
        "review_id": f"line:scene:{project_id}:0001:0002",
        "narrator_id": f"line:scene:{project_id}:0001:0003",
        "inner_id": f"line:scene:{project_id}:0001:0004",
        "chapter_id": f"chapter:{project_id}:0001",
        "span_prefix": f"src:{project_id}",
        "document_id": project_id,
    }


_REVIEW_LINE_TEXT = "你来了。"
_NARRATOR_TEXT = "巷口的灯还亮着。"
_INNER_TEXT = "他心想，也许还能赶上。"


def build_structure(ids: dict[str, str]) -> StoryStructure:
    return StoryStructure.model_validate({
        "schema_version": "0.1",
        "characters": [
            {"id": ids["char_one"], "canonical_name": "林澈", "aliases": [], "role_type": "MAJOR", "traits": []},
            {"id": ids["char_two"], "canonical_name": "苏晚", "aliases": [], "role_type": "MAJOR", "traits": []},
        ],
        "scenes": [{
            "id": ids["scene_id"],
            "chapter_id": ids["chapter_id"],
            "source_span_ids": [f"{ids['span_prefix']}:0:0", f"{ids['span_prefix']}:0:1", f"{ids['span_prefix']}:0:2"],
            "location": "巷口",
            "time_of_day": "NIGHT",
            "cast_ids": [ids["char_one"], ids["char_two"]],
            "summary": "巷口相遇",
            "beats": [],
            "boundary_reason": "场景转换",
            "confidence": 0.9,
        }],
        "dialogues": [
            {
                "id": ids["review_id"],
                "scene_id": ids["scene_id"],
                "speaker_id": ids["char_two"],
                "speaker_type": "CHARACTER",
                "text": _REVIEW_LINE_TEXT,
                "confidence": 0.3,
                "source_span_ids": [f"{ids['span_prefix']}:0:0"],
                "evidence_level": "E1",
                "review_status": "PENDING",
            },
            {
                "id": ids["narrator_id"],
                "scene_id": ids["scene_id"],
                "speaker_id": None,
                "speaker_type": "NARRATOR",
                "text": _NARRATOR_TEXT,
                "confidence": 0.8,
                "source_span_ids": [f"{ids['span_prefix']}:0:1"],
                "evidence_level": "E1",
                "review_status": "NOT_REQUIRED",
            },
            {
                "id": ids["inner_id"],
                "scene_id": ids["scene_id"],
                "speaker_id": None,
                "speaker_type": "INNER_VOICE",
                "text": _INNER_TEXT,
                "confidence": 0.8,
                "source_span_ids": [f"{ids['span_prefix']}:0:2"],
                "evidence_level": "E1",
                "review_status": "NOT_REQUIRED",
            },
        ],
    })


def build_spans(ids: dict[str, str]) -> list[SourceSpan]:
    return [
        SourceSpan(id=f"{ids['span_prefix']}:0:0", document_id=ids["document_id"],
                   chapter_index=0, paragraph_index=0, original_text=_REVIEW_LINE_TEXT,
                   normalized_text=_REVIEW_LINE_TEXT),
        SourceSpan(id=f"{ids['span_prefix']}:0:1", document_id=ids["document_id"],
                   chapter_index=0, paragraph_index=1, original_text=_NARRATOR_TEXT,
                   normalized_text=_NARRATOR_TEXT),
        SourceSpan(id=f"{ids['span_prefix']}:0:2", document_id=ids["document_id"],
                   chapter_index=0, paragraph_index=2, original_text=_INNER_TEXT,
                   normalized_text=_INNER_TEXT),
    ]


def payload_for(ids: dict[str, str], *, bad_quote: bool = False) -> dict:
    """按 structure 逐字构造合法原始场景载荷（QUOTE 保真）。"""
    blocks: list[dict] = [{
        "block_type": "SCENE_HEADING", "text": "EXT. 巷口 - NIGHT",
        "source_span_ids": [f"{ids['span_prefix']}:0:0"],
        "transformation_type": "PARAPHRASE",
    }]
    for line in build_structure(ids).dialogues:
        text = line.text
        if bad_quote and line.id == ids["review_id"]:
            text = "伪造的台词。"
        blocks.append({
            "block_type": "DIALOGUE" if line.speaker_id is not None else "ACTION",
            "line_id": line.id,
            "speaker_id": line.speaker_id,
            "text": text,
            "confidence": line.confidence,
            "source_span_ids": list(line.source_span_ids),
            "transformation_type": "QUOTE",
        })
    return {"source_scene_id": ids["scene_id"], "blocks": blocks}


class _SeedProvider(LLMProvider):
    """种子阶段专用 fake：固定载荷或异常；不进入运行时路径。"""

    def __init__(self, payload: dict | Exception) -> None:
        self._payload = payload

    async def generate_text(self, **kwargs):
        raise AssertionError("single-scene path must use generate_json only")

    async def generate_json(self, **kwargs):
        if isinstance(self._payload, Exception):
            raise self._payload
        return kwargs["response_model"].model_validate(self._payload)


def _seed_project_base(
    engine, workdir: Path, ids: dict[str, str], name: str
) -> tuple[StoryStructure, list[SourceSpan], Path]:
    """建 Project / SourceDocument / src 文件 / structure artifact v1。"""
    data_dir = workdir / "artifacts"
    Base.metadata.create_all(engine)

    structure = build_structure(ids)
    spans = build_spans(ids)

    src_dir = workdir / "src" / ids["document_id"]
    src_dir.mkdir(parents=True, exist_ok=True)
    (src_dir / "normalized.txt").write_text(
        "\n\n".join(span.normalized_text for span in spans), encoding="utf-8"
    )
    (src_dir / "spans.json").write_text(
        json.dumps([span.model_dump(mode="json") for span in spans], ensure_ascii=False),
        encoding="utf-8",
    )

    with Session(engine) as session:
        session.add(Project(id=ids["project_id"], name=name, target_format="short_drama"))
        session.add(SourceDocument(
            id=ids["source_id"],
            project_id=ids["project_id"],
            filename="acceptance.txt",
            sha256="0" * 64,
            text_path=(src_dir / "normalized.txt").as_posix(),
            version=1,
        ))
        session.commit()
        artifact = save_artifact(
            session, project_id=ids["project_id"], artifact_type="structure",
            data=structure, data_dir=data_dir,
        )
        assert artifact.id == f"structure:{ids['project_id']}:v1", artifact.id
    return structure, spans, src_dir


def _insert_run(engine, state: AgentState) -> None:
    with Session(engine) as session:
        session.add(AgentRun(
            id=state.run_id,
            project_id=state.project_id,
            stage=state.phase.value,
            status=state.lifecycle_status.value,
            checkpoint=state.model_dump_json(),
        ))
        session.commit()


def _accept_via_production_chain(engine, run_id: str, ids: dict[str, str], data_dir: Path) -> str:
    """走真实 accept 纯函数 + 存储适配器，返回 accept 后的 structure artifact id。"""
    decision_id = f"decision:seed:{run_id}"
    with Session(engine) as session:
        state = load_run(session, run_id)
        artifact = _get_artifact(session, state.structure_artifact_id)
        assert artifact is not None, f"seed structure artifact missing: {state.structure_artifact_id}"
        structure = StoryStructure.model_validate(
            json.loads(Path(artifact.path).read_text(encoding="utf-8"))
        )
        acceptance = accept_dialogue_review(
            state,
            structure,
            review_id=ids["review_id"],
            decision_id=decision_id,
            expected_speaker_id=ids["char_two"],
            correction=None,  # CONFIRM：说话人保持不变
        )
        payload = {
            "review_id": ids["review_id"],
            "decision_id": decision_id,
            "expected_structure_artifact_id": state.structure_artifact_id,
            "expected_speaker_id": ids["char_two"],
            "action": "CONFIRM",
            "reviewer": "seed",
        }
        outcome = persist_review_acceptance(
            session,
            acceptance=acceptance,
            decision_id=decision_id,
            request_payload=payload,
            data_dir=data_dir,
            reviewer="seed",
        )
        return outcome.structure_artifact_id


def _get_artifact(session, artifact_id: str):
    from packages.storage.models import Artifact

    return session.get(Artifact, artifact_id)


def _claim_for_seed(engine, run_id: str) -> str:
    """等价于 HTTP resume 的原子 claim：PENDING → ADAPT/RUNNING（空结果指针）。

    execute_single_scene 的 A 契约要求 claimed state 处于 ADAPT/RUNNING；
    生产链路由 resume 路由完成本步，seed 预发布复刻同一形态。
    返回 claim 后的 checkpoint 串（作为 publish 的 CAS 基线）。
    """
    with Session(engine) as session:
        snapshot = load_checkpoint_string(session, run_id)
        state = AgentState.model_validate_json(snapshot)
        claimed = state.model_copy(
            deep=True,
            update={
                "phase": Phase.ADAPT,
                "lifecycle_status": RunLifecycleStatus.RUNNING,
                "task": None,
                "screenplay_artifact_id": None,
                "rolebook_artifact_ids": [],
            },
        )
        conditional_write_checkpoint(
            session, run_id=run_id, expected_checkpoint=snapshot, state=claimed,
        )
        session.commit()
        return load_checkpoint_string(session, run_id)


def _finish_completed(engine, run_id: str, structure_artifact_id: str,
                      ids: dict[str, str], data_dir: Path) -> list[str]:
    """真实链路跑到 READY_TO_PUBLISH 并原子发布；返回发布的 artifact IDs。"""
    from packages.agent import execute_single_scene
    from packages.domain import StoryStructure as _Story

    provider = _SeedProvider(payload_for(ids))
    claimed_checkpoint = _claim_for_seed(engine, run_id)
    with Session(engine) as session:
        state = load_run(session, run_id)
        artifact = _get_artifact(session, structure_artifact_id)
        structure = _Story.model_validate(
            json.loads(Path(artifact.path).read_text(encoding="utf-8"))
        )
        spans = build_spans(ids)
        result = asyncio.run(execute_single_scene(
            provider, structure, spans,
            state=state,
            structure_artifact_id=structure_artifact_id,
            scene_id=ids["scene_id"],
            target_format="short_drama",
        ))
        assert result.outcome == "READY_TO_PUBLISH", (
            f"{run_id} seed expected READY_TO_PUBLISH, got {result.outcome}: "
            f"{[e.code for e in result.state.errors]}"
        )
        publish_candidate(
            session,
            candidate=result.candidate,
            state=result.state,
            claimed_checkpoint=claimed_checkpoint,
            data_dir=data_dir,
        )
        final = load_run(session, run_id)
        return [
            *([final.screenplay_artifact_id] if final.screenplay_artifact_id else []),
            *final.rolebook_artifact_ids,
        ]


def _finish_failed(engine, run_id: str, structure_artifact_id: str,
                   ids: dict[str, str], data_dir: Path) -> None:
    """真实链路跑到 FAILED（Provider 故障），写回安全错误状态。"""
    from packages.agent import execute_single_scene
    from packages.domain import StoryStructure as _Story

    provider = _SeedProvider(RuntimeError("seed-injected provider outage"))
    _claim_for_seed(engine, run_id)
    with Session(engine) as session:
        state = load_run(session, run_id)
        artifact = _get_artifact(session, structure_artifact_id)
        structure = _Story.model_validate(
            json.loads(Path(artifact.path).read_text(encoding="utf-8"))
        )
        result = asyncio.run(execute_single_scene(
            provider, structure, build_spans(ids),
            state=state,
            structure_artifact_id=structure_artifact_id,
            scene_id=ids["scene_id"],
            target_format="short_drama",
        ))
        assert result.outcome == "FAILED", (
            f"{run_id} seed expected FAILED, got {result.outcome}"
        )
        checkpoint = load_checkpoint_string(session, run_id)
        conditional_write_checkpoint(
            session,
            run_id=run_id,
            expected_checkpoint=checkpoint,
            state=result.state,
        )
        session.commit()


def _strip_validation_binding(engine, run_id: str) -> None:
    """D05 种子：删掉 screenplay→validation 的 validated_by 关联。

    results 仍返回 200（screenplay/rolebook 真实存在），validation 投影为
    null（真实未就绪语义），用于验证页面不伪造"校验通过"。
    """
    with Session(engine) as session:
        state = load_run(session, run_id)
        screenplay_id = state.screenplay_artifact_id
        assert screenplay_id
        row = session.query(ArtifactDependency).filter(
            ArtifactDependency.upstream_id == screenplay_id,
            ArtifactDependency.relation == "validated_by",
        ).one_or_none()
        if row is not None:
            session.delete(row)
            session.commit()


def _git_sha() -> str:
    try:
        return subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=REPO_ROOT, capture_output=True, text=True, check=True,
        ).stdout.strip()
    except Exception:  # noqa: BLE001  种子清单容错
        return "unknown"


def seed_multi(workdir: Path) -> dict:
    """D 联调多种子：主项目 4 个 run + 第二项目 1 个 run，全部走真实链路。"""
    db_path = workdir / "acceptance.db"
    data_dir = workdir / "artifacts"
    engine = create_engine(f"sqlite:///{db_path.as_posix()}")

    main_ids = _ids(MAIN_PROJECT)
    second_ids = _ids(SECOND_PROJECT)

    # ---- 基础数据 ----
    _main_structure, _main_spans, _ = _seed_project_base(
        engine, workdir, main_ids, "acceptance-demo-main"
    )
    _second_structure, _second_spans, _ = _seed_project_base(
        engine, workdir, second_ids, "acceptance-demo-second"
    )
    main_structure_v1 = f"structure:{MAIN_PROJECT}:v1"
    second_structure_v1 = f"structure:{SECOND_PROJECT}:v1"

    del _main_structure, _main_spans, _second_structure, _second_spans  # 仅由 _seed_project_base 落库
    review_state = AgentState(
        run_id="run:acc:review",
        project_id=MAIN_PROJECT,
        phase=Phase.REVIEW,
        lifecycle_status=RunLifecycleStatus.WAITING_REVIEW,
        source_artifact_id=main_ids["source_id"],
        structure_artifact_id=main_structure_v1,
        pending_review_ids=[main_ids["review_id"]],
    )
    _insert_run(engine, review_state)

    # ---- D01: pending run（accept 到 ADAPT/PENDING；运行时由 gated Provider 驱动）----
    pending_run = "run:acc:pending"
    pending_ids = {**main_ids, "review_id": main_ids["review_id"]}
    with Session(engine) as session:
        state = AgentState(
            run_id=pending_run,
            project_id=MAIN_PROJECT,
            phase=Phase.REVIEW,
            lifecycle_status=RunLifecycleStatus.WAITING_REVIEW,
            source_artifact_id=main_ids["source_id"],
            structure_artifact_id=main_structure_v1,
            pending_review_ids=[main_ids["review_id"]],
        )
        session.add(AgentRun(
            id=state.run_id, project_id=state.project_id,
            stage=state.phase.value, status=state.lifecycle_status.value,
            checkpoint=state.model_dump_json(),
        ))
        session.commit()
    pending_structure_artifact = _accept_via_production_chain(
        engine, pending_run, pending_ids, data_dir
    )

    # ---- D03/D04: 主项目 COMPLETED ----
    completed_run = "run:acc:completed"
    with Session(engine) as session:
        state = AgentState(
            run_id=completed_run,
            project_id=MAIN_PROJECT,
            phase=Phase.REVIEW,
            lifecycle_status=RunLifecycleStatus.WAITING_REVIEW,
            source_artifact_id=main_ids["source_id"],
            structure_artifact_id=main_structure_v1,
            pending_review_ids=[main_ids["review_id"]],
        )
        session.add(AgentRun(
            id=state.run_id, project_id=state.project_id,
            stage=state.phase.value, status=state.lifecycle_status.value,
            checkpoint=state.model_dump_json(),
        ))
        session.commit()
    completed_structure = _accept_via_production_chain(
        engine, completed_run, pending_ids, data_dir
    )
    completed_artifacts = _finish_completed(
        engine, completed_run, completed_structure, pending_ids, data_dir
    )

    # ---- D05: COMPLETED 但 validation 关联缺失 ----
    nullval_run = "run:acc:nullvalidation"
    with Session(engine) as session:
        state = AgentState(
            run_id=nullval_run,
            project_id=MAIN_PROJECT,
            phase=Phase.REVIEW,
            lifecycle_status=RunLifecycleStatus.WAITING_REVIEW,
            source_artifact_id=main_ids["source_id"],
            structure_artifact_id=main_structure_v1,
            pending_review_ids=[main_ids["review_id"]],
        )
        session.add(AgentRun(
            id=state.run_id, project_id=state.project_id,
            stage=state.phase.value, status=state.lifecycle_status.value,
            checkpoint=state.model_dump_json(),
        ))
        session.commit()
    nullval_structure = _accept_via_production_chain(
        engine, nullval_run, pending_ids, data_dir
    )
    _finish_completed(engine, nullval_run, nullval_structure, pending_ids, data_dir)
    _strip_validation_binding(engine, nullval_run)

    # ---- D02: FAILED，安全错误、无本次产物 ----
    failed_run = "run:acc:failed"
    with Session(engine) as session:
        state = AgentState(
            run_id=failed_run,
            project_id=MAIN_PROJECT,
            phase=Phase.REVIEW,
            lifecycle_status=RunLifecycleStatus.WAITING_REVIEW,
            source_artifact_id=main_ids["source_id"],
            structure_artifact_id=main_structure_v1,
            pending_review_ids=[main_ids["review_id"]],
        )
        session.add(AgentRun(
            id=state.run_id, project_id=state.project_id,
            stage=state.phase.value, status=state.lifecycle_status.value,
            checkpoint=state.model_dump_json(),
        ))
        session.commit()
    failed_structure = _accept_via_production_chain(
        engine, failed_run, pending_ids, data_dir
    )
    _finish_failed(engine, failed_run, failed_structure, pending_ids, data_dir)

    # ---- D04: 第二项目 COMPLETED（独立 ID）----
    second_run = "run:acc2:completed"
    with Session(engine) as session:
        state = AgentState(
            run_id=second_run,
            project_id=SECOND_PROJECT,
            phase=Phase.REVIEW,
            lifecycle_status=RunLifecycleStatus.WAITING_REVIEW,
            source_artifact_id=second_ids["source_id"],
            structure_artifact_id=second_structure_v1,
            pending_review_ids=[second_ids["review_id"]],
        )
        session.add(AgentRun(
            id=state.run_id, project_id=state.project_id,
            stage=state.phase.value, status=state.lifecycle_status.value,
            checkpoint=state.model_dump_json(),
        ))
        session.commit()
    second_completed_structure = _accept_via_production_chain(
        engine, second_run, second_ids, data_dir
    )
    second_artifacts = _finish_completed(
        engine, second_run, second_completed_structure, second_ids, data_dir
    )
    engine.dispose()

    manifest = {
        "profile": "multi",
        "workdir": str(workdir),
        "code_sha": _git_sha(),
        "database_url": os.environ["DATABASE_URL"],
        "data_dir": str(data_dir),
        "provider_call_cap": "每个 run 最多 1 次逻辑调用（A 的单场景契约）",
        "main_project": {
            "project_id": MAIN_PROJECT,
            "target_format": "short_drama",
            "source_id": main_ids["source_id"],
            "scene_id": main_ids["scene_id"],
            "review_id": main_ids["review_id"],
            "expected_speaker_id": main_ids["char_two"],
            "reassignable_character_ids": [main_ids["char_one"], main_ids["char_two"]],
            "character_ids": {"lin_che": main_ids["char_one"], "su_wan": main_ids["char_two"]},
            "narrator_line_id": main_ids["narrator_id"],
            "inner_voice_line_id": main_ids["inner_id"],
            "structure_v1": main_structure_v1,
        },
        "second_project": {
            "project_id": SECOND_PROJECT,
            "target_format": "short_drama",
            "source_id": second_ids["source_id"],
            "scene_id": second_ids["scene_id"],
            "review_id": second_ids["review_id"],
            "expected_speaker_id": second_ids["char_two"],
            "structure_v1": second_structure_v1,
        },
        "d_env": {
            "ACCEPTANCE_PROJECT_ID": MAIN_PROJECT,
            "ACCEPTANCE_RUN_ID": pending_run,
            "ACCEPTANCE_COMPLETED_RUN_ID": completed_run,
            "ACCEPTANCE_FAILED_RUN_ID": failed_run,
            "ACCEPTANCE_NULL_VALIDATION_RUN_ID": nullval_run,
            "ACCEPTANCE_SECOND_PROJECT_ID": SECOND_PROJECT,
            "ACCEPTANCE_SECOND_RUN_ID": second_run,
        },
        "runs": {
            "run:acc:review": {
                "expected_state": "REVIEW/WAITING_REVIEW（含 PENDING 台词，供人工/浏览器走 accept）",
                "provider_calls_expected": 0,
            },
            pending_run: {
                "expected_state": "ADAPT/PENDING（已 accept，可直接 resume）",
                "provider_calls_expected": "1（受控慢任务：等 POST /api/_acceptance/release 或 --slow-seconds）",
                "structure_artifact_id_after_accept": pending_structure_artifact,
            },
            completed_run: {
                "expected_state": "VERIFY/COMPLETED，三类产物齐全，validation passed=true",
                "published_artifacts": completed_artifacts,
                "provider_calls_expected": "1（seed 阶段已消耗；运行时不再调用）",
            },
            nullval_run: {
                "expected_state": "VERIFY/COMPLETED，screenplay/rolebook 在、validation=null",
                "published_artifacts_note": "validation 关联已按 D05 要求移除",
                "provider_calls_expected": "1（seed 阶段已消耗）",
            },
            failed_run: {
                "expected_state": "FAILED / VS1B_PROVIDER_FAILED，无本次新产物",
                "provider_calls_expected": "1（seed 阶段已消耗）",
            },
            second_run: {
                "expected_state": "VERIFY/COMPLETED（第二项目，ID 与主项目完全独立）",
                "published_artifacts": second_artifacts,
                "provider_calls_expected": "1（seed 阶段已消耗）",
            },
        },
        "review_accept_example": {
            "method": "POST",
            "url": f"/api/runs/run:acc:review/reviews/{main_ids['review_id']}/accept",
            "body": {
                "decision_id": "decision:acc:review-001",
                "expected_structure_artifact_id": main_structure_v1,
                "expected_speaker_id": main_ids["char_two"],
                "action": "CONFIRM",
            },
        },
        "reseed": "重启本服务即生成全新 workdir/ID；或 --reseed。不清空任何旧目录。",
    }
    (workdir / "seed.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return manifest


def seed_single(workdir: Path) -> dict:
    """single profile：历史行为，一个 REVIEW run + --scenario Provider。"""
    db_path = workdir / "acceptance.db"
    data_dir = workdir / "artifacts"
    engine = create_engine(f"sqlite:///{db_path.as_posix()}")
    Base.metadata.create_all(engine)
    ids = _ids("proj_acc_demo")
    project_id = "proj_acc_demo"

    structure = build_structure(ids)
    spans = build_spans(ids)

    src_dir = workdir / "src"
    src_dir.mkdir(parents=True, exist_ok=True)
    (src_dir / "normalized.txt").write_text(
        "\n\n".join(span.normalized_text for span in spans), encoding="utf-8"
    )
    (src_dir / "spans.json").write_text(
        json.dumps([span.model_dump(mode="json") for span in spans], ensure_ascii=False),
        encoding="utf-8",
    )

    state = AgentState(
        run_id="run:acc_demo:0001",
        project_id=project_id,
        phase=Phase.REVIEW,
        lifecycle_status=RunLifecycleStatus.WAITING_REVIEW,
        source_artifact_id=ids["source_id"],
        structure_artifact_id=None,
        pending_review_ids=[ids["review_id"]],
    )

    with Session(engine) as session:
        session.add(Project(id=project_id, name="acceptance-demo", target_format="short_drama"))
        session.add(SourceDocument(
            id=ids["source_id"], project_id=project_id, filename="acceptance.txt",
            sha256="0" * 64, text_path=(src_dir / "normalized.txt").as_posix(), version=1,
        ))
        session.commit()
        artifact = save_artifact(
            session, project_id=project_id, artifact_type="structure",
            data=structure, data_dir=data_dir,
        )
        assert artifact.id == f"structure:{project_id}:v1", artifact.id
        state = state.model_copy(update={"structure_artifact_id": artifact.id})
        session.add(AgentRun(
            id=state.run_id, project_id=state.project_id,
            stage=state.phase.value, status=state.lifecycle_status.value,
            checkpoint=state.model_dump_json(),
        ))
        session.commit()
    engine.dispose()

    manifest = {
        "profile": "single",
        "workdir": str(workdir),
        "code_sha": _git_sha(),
        "scenario": ARGS.scenario,
        "database_url": os.environ["DATABASE_URL"],
        "data_dir": str(data_dir),
        "project_id": project_id,
        "target_format": "short_drama",
        "run_id": "run:acc_demo:0001",
        "source_id": ids["source_id"],
        "scene_id": ids["scene_id"],
        "structure_artifact_id": state.structure_artifact_id,
        "review_id": ids["review_id"],
        "expected_speaker_id": ids["char_two"],
        "reassignable_character_ids": [ids["char_one"], ids["char_two"]],
        "character_ids": {"lin_che": ids["char_one"], "su_wan": ids["char_two"]},
        "narrator_line_id": ids["narrator_id"],
        "inner_voice_line_id": ids["inner_id"],
        "provider_call_cap": "每个 run 最多 1 次逻辑调用",
        "expected_outcome": {
            "success": "COMPLETED + 三类产物",
            "slow": "先 RUNNING（阻塞 --slow-seconds 秒）后 COMPLETED",
            "failure": "FAILED / VS1B_PROVIDER_FAILED，无产物",
            "bad_quote": "FAILED / VS1B_NORMALIZATION_FAILED，无产物",
        }[ARGS.scenario],
        "review_accept_example": {
            "method": "POST",
            "url": "/api/runs/run:acc_demo:0001/reviews/" + ids["review_id"] + "/accept",
            "body": {
                "decision_id": "decision:acc:0001",
                "expected_structure_artifact_id": state.structure_artifact_id,
                "expected_speaker_id": ids["char_two"],
                "action": "CONFIRM",
            },
        },
    }
    (workdir / "seed.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return manifest


def _load_or_seed(workdir: Path) -> dict:
    """幂等启动：workdir 已有 seed.json 时直接复用（重启不清空已有结果）。

    指导 C1 第 8 条：重启不得静默清空已有测试结果；重建种子必须显式
    --reseed（生成全新目录）。不允许在旧结果上切换 profile/scenario。
    """
    seed_file = workdir / "seed.json"
    if seed_file.exists():
        manifest = json.loads(seed_file.read_text(encoding="utf-8"))
        if manifest.get("profile") != ARGS.profile:
            raise ValueError("workdir profile mismatch; use a fresh workdir or --reseed")
        if ARGS.profile == "single" and manifest.get("scenario") != ARGS.scenario:
            raise ValueError("workdir scenario mismatch; use a fresh workdir or --reseed")
        if (
            manifest.get("workdir") != str(workdir)
            or manifest.get("database_url") != os.environ["DATABASE_URL"]
            or not (workdir / "acceptance.db").is_file()
            or not (workdir / "artifacts").is_dir()
        ):
            raise ValueError("workdir is moved or incomplete; preserve it and use --reseed")
        print(f"[seed] reusing existing workdir/seed.json: {seed_file}", flush=True)
        return manifest
    if any(workdir.iterdir()):
        raise ValueError("workdir is not empty and has no seed.json; use --reseed")
    if ARGS.profile == "multi":
        return seed_multi(workdir)
    return seed_single(workdir)


if ARGS.profile == "multi":
    MANIFEST = _load_or_seed(_WORKDIR)
    # 运行时 gated Provider 的载荷：主项目 pending run 的 scene（QUOTE 逐字保真）。
    PROVIDER.bind_payload_factory(lambda: payload_for(_ids(MAIN_PROJECT)))
else:
    MANIFEST = _load_or_seed(_WORKDIR)
    PROVIDER.bind_payload_factory(
        lambda: payload_for(_ids("proj_acc_demo"), bad_quote=(ARGS.scenario == "bad_quote"))
    )


def _build_uvicorn():
    import uvicorn

    config = uvicorn.Config(app, host=ARGS.host, port=ARGS.port, log_level="info")
    return uvicorn.Server(config)


def main() -> int:
    init_storage(os.environ["DATABASE_URL"])
    # lifespan 也会执行 init_db(settings.database_url)，指向同一隔离库，幂等。
    init_db(os.environ["DATABASE_URL"])

    print("=" * 64, flush=True)
    print("ACCEPTANCE BACKEND (test-only, fake Provider)", flush=True)
    print(f"  profile       : {ARGS.profile}", flush=True)
    if ARGS.profile == "single":
        print(f"  scenario      : {ARGS.scenario}", flush=True)
    print(f"  base URL      : http://{ARGS.host}:{ARGS.port}", flush=True)
    print(f"  workdir       : {_WORKDIR}", flush=True)
    print(f"  database      : {MANIFEST['database_url']}", flush=True)
    print(f"  code_sha      : {MANIFEST['code_sha']}", flush=True)
    if ARGS.profile == "multi":
        for env_name, value in MANIFEST["d_env"].items():
            print(f"  {env_name}={value}", flush=True)
        print("  D01 release   : POST /api/_acceptance/release", flush=True)
    else:
        print(f"  run_id        : {MANIFEST['run_id']}", flush=True)
        print(f"  expected      : {MANIFEST['expected_outcome']}", flush=True)
    print(f"  seed manifest : {(_WORKDIR / 'seed.json')}", flush=True)
    print("=" * 64, flush=True)

    server = _build_uvicorn()
    settled = False
    # uvicorn 收尾时会重发捕获到的信号；Windows 上这会直接结束进程，
    # finally 里的 drain 来不及执行（退出码 3）。改为忽略，drain 才能走完。
    for _sig in (signal.SIGINT, getattr(signal, "SIGBREAK", None)):
        if _sig is not None:
            signal.signal(_sig, signal.SIG_IGN)

    async def _serve() -> None:
        nonlocal settled
        try:
            await server.serve()
        finally:
            if isinstance(PROVIDER, GatedReleaseProvider):
                PROVIDER.release()
            print(
                f"[shutdown] waiting up to {ARGS.drain_timeout}s for background jobs…",
                flush=True,
            )
            settled = single_scene_runner.drain_jobs(timeout=ARGS.drain_timeout)
            print(
                "[shutdown] all jobs settled"
                if settled
                else "[shutdown] WARNING: background job still active after timeout",
                flush=True,
            )

    try:
        asyncio.run(_serve())
    except KeyboardInterrupt:
        pass
    return 0 if settled else 1


# ---- 验收辅助端点：运行标识 + Provider 逻辑调用计数 + 慢任务释放（C1 第 7 条）----


@app.get("/api/_acceptance/info")
def acceptance_info() -> dict:
    """测试专用只读端点：D 关联页面操作与后台执行用；生产客户端不应依赖。"""
    from apps.api import single_scene_runner as runner

    info: dict = {
        "profile": ARGS.profile,
        "workdir": str(_WORKDIR),
        "code_sha": MANIFEST["code_sha"],
        "provider_logical_calls": PROVIDER.calls,
        "provider_stages": PROVIDER.stages,
        "started_at": STARTED_AT,
    }
    if ARGS.profile == "multi":
        info.update({
            "runs": MANIFEST["runs"],
            "d_env": MANIFEST["d_env"],
            "d01_release_required": ARGS.slow_seconds <= 0,
            "d01_released": PROVIDER.released,  # type: ignore[attr-defined]
            "d01_job_active": runner.is_job_active(MANIFEST["d_env"]["ACCEPTANCE_RUN_ID"]),
        })
    else:
        info.update({
            "scenario": ARGS.scenario,
            "run_id": MANIFEST["run_id"],
            "project_id": MANIFEST["project_id"],
            "review_id": MANIFEST["review_id"],
            "structure_artifact_id": MANIFEST["structure_artifact_id"],
            "job_active": runner.is_job_active(MANIFEST["run_id"]),
        })
    return info


@app.post("/api/_acceptance/release")
def acceptance_release() -> dict:
    """multi profile：手动释放 D01 受控慢任务；single/slow 由 --slow-seconds 兜底。"""
    if ARGS.profile != "multi":
        return {"released": False, "reason": "single profile uses --slow-seconds"}
    PROVIDER.release()  # type: ignore[attr-defined]
    return {"released": True, "provider_calls": PROVIDER.calls}


if __name__ == "__main__":
    raise SystemExit(main())
