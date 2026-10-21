"""test-only 验收后端（成员 C，验收指导 C1）。

单文件启动入口：真实 FastAPI app + 真实后台执行链 + test-only fake Provider。

关键约束（对照 C_D_ACCEPTANCE_GUIDE_2026-10-14.md §4 C1）：
1. 使用真实 apps.api.main.app、resume 路由、后台任务与存储实现。
2. 明确注入 test-only Provider；无论机器是否配置真实密钥，绝不发出真实模型请求。
3. 隔离的临时 SQLite 与产物目录；不触碰开发/演示数据库。
4. 种入 Project / SourceDocument / SourceSpan / structure artifact / REVIEW run。
5. fake 输出仍走 A 的原始输出模型 → normalize → derive → verify 全链。
6. 四种情形由启动参数选择：success / slow / failure / bad_quote。
7. 暴露 /api/_acceptance/* 只读端点：运行标识与 Provider 逻辑调用计数。
8. 重启不清空已有测试结果；重建种子用 --reseed 生成全新目录与 ID。

启动：  python -m tests.acceptance.server --scenario success --port 8000
停止：  Ctrl+C（后台任务由 --drain-timeout 收尾，见 README）
"""

from __future__ import annotations

import argparse
import asyncio
import json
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
        "--scenario",
        choices=["success", "slow", "failure", "bad_quote"],
        default="success",
        help="fake Provider 行为（对应验收矩阵 C09 / D01 / C06 / C06-QUOTE）",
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
        help="生成全新种子目录与全新 ID，不清空旧目录（旧结果保留可查）",
    )
    parser.add_argument(
        "--slow-seconds",
        type=float,
        default=15.0,
        help="slow 情形 Provider 阻塞时长（供 D 捕捉“运行中”页面）",
    )
    parser.add_argument(
        "--drain-timeout",
        type=float,
        default=30.0,
        help="Ctrl+C 时等待后台任务收尾的最长秒数",
    )
    return parser.parse_args(argv)


ARGS = parse_args()

# ---- 隔离目录与全新种子 ID（必须在导入 apps.api.config 之前写环境变量）----
_RUN_ROOT = REPO_ROOT / "tests" / "acceptance" / ".run"
_WORKDIR = (
    ARGS.workdir.resolve()
    if ARGS.workdir
    else _RUN_ROOT / f"{datetime.now(UTC).strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}"
)
if ARGS.reseed or ARGS.workdir is None:
    _WORKDIR = _RUN_ROOT / f"{datetime.now(UTC).strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}"
_WORKDIR.mkdir(parents=True, exist_ok=True)

import os

os.environ["DATABASE_URL"] = f"sqlite:///{(_WORKDIR / 'acceptance.db').as_posix()}"
os.environ["PROJECT_DATA_DIR"] = (_WORKDIR / "artifacts").as_posix()
# 双保险：即使误配了真实密钥，生产工厂也不会被走到（启动器显式覆盖工厂）。
os.environ.pop("DEEPSEEK_API_KEY", None)

from apps.api import single_scene_runner
from packages.infra import LLMProvider


class ScenarioProvider(LLMProvider):
    """test-only fake：按启动情形返回固定合法载荷 / 失败 / 门控阻塞。

    合法载荷在种子完成、读到真实 structure 后构造（lazy），保证 QUOTE
    文本与 structure 中的台词逐字一致（保真校验要求）。
    """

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


PROVIDER = ScenarioProvider(ARGS.scenario, ARGS.slow_seconds)

# 生产工厂直接替换为 fake：无需密钥、无网络出口。后台线程在 resume 派发时
# 通过 spawn_execution_job 的默认工厂取 Provider，因此替换模块级默认即可。
single_scene_runner._default_provider_factory = lambda: PROVIDER

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from apps.api.main import app, init_db
from packages.agent import AgentState, RunLifecycleStatus
from packages.domain import (
    Phase,
    SourceSpan,
    StoryStructure,
)
from packages.storage.artifacts import save_artifact
from packages.storage.db import Base
from packages.storage.db import init_db as init_storage
from packages.storage.models import (
    AgentRun,
    Project,
    SourceDocument,
)

RUN_ID = "run:acc_demo:0001"
PROJECT_ID = "proj_acc_demo"
SOURCE_ID = "source:proj_acc_demo:001"
STRUCTURE_V1 = "structure:proj_acc_demo:v1"
SCENE_ID = "scene:proj_acc_demo:0001"
CHAR_ONE = "char:proj_acc_demo:0001"
CHAR_TWO = "char:proj_acc_demo:0002"
REVIEW_ID = "line:scene:proj_acc_demo:0001:0002"
NARRATOR_ID = "line:scene:proj_acc_demo:0001:0003"
INNER_ID = "line:scene:proj_acc_demo:0001:0004"

_REVIEW_LINE_TEXT = "你来了。"


def build_structure() -> StoryStructure:
    return StoryStructure.model_validate({
        "schema_version": "0.1",
        "characters": [
            {"id": CHAR_ONE, "canonical_name": "林澈", "aliases": [], "role_type": "MAJOR", "traits": []},
            {"id": CHAR_TWO, "canonical_name": "苏晚", "aliases": [], "role_type": "MAJOR", "traits": []},
        ],
        "scenes": [{
            "id": SCENE_ID,
            "chapter_id": "chapter:proj_acc_demo:0001",
            "source_span_ids": ["src:acc:0:0", "src:acc:0:1", "src:acc:0:2"],
            "location": "巷口",
            "time_of_day": "NIGHT",
            "cast_ids": [CHAR_ONE, CHAR_TWO],
            "summary": "巷口相遇",
            "beats": [],
            "boundary_reason": "场景转换",
            "confidence": 0.9,
        }],
        "dialogues": [
            {
                "id": REVIEW_ID,
                "scene_id": SCENE_ID,
                "speaker_id": CHAR_TWO,
                "speaker_type": "CHARACTER",
                "text": _REVIEW_LINE_TEXT,
                "confidence": 0.3,
                "source_span_ids": ["src:acc:0:0"],
                "evidence_level": "E1",
                "review_status": "PENDING",
            },
            {
                "id": NARRATOR_ID,
                "scene_id": SCENE_ID,
                "speaker_id": None,
                "speaker_type": "NARRATOR",
                "text": "巷口的灯还亮着。",
                "confidence": 0.8,
                "source_span_ids": ["src:acc:0:1"],
                "evidence_level": "E1",
                "review_status": "NOT_REQUIRED",
            },
            {
                "id": INNER_ID,
                "scene_id": SCENE_ID,
                "speaker_id": None,
                "speaker_type": "INNER_VOICE",
                "text": "他心想，也许还能赶上。",
                "confidence": 0.8,
                "source_span_ids": ["src:acc:0:2"],
                "evidence_level": "E1",
                "review_status": "NOT_REQUIRED",
            },
        ],
    })


def build_spans() -> list[SourceSpan]:
    return [
        SourceSpan(id="src:acc:0:0", document_id="acc", chapter_index=0,
                   paragraph_index=0, original_text=_REVIEW_LINE_TEXT,
                   normalized_text=_REVIEW_LINE_TEXT),
        SourceSpan(id="src:acc:0:1", document_id="acc", chapter_index=0,
                   paragraph_index=1, original_text="巷口的灯还亮着。",
                   normalized_text="巷口的灯还亮着。"),
        SourceSpan(id="src:acc:0:2", document_id="acc", chapter_index=0,
                   paragraph_index=2, original_text="他心想，也许还能赶上。",
                   normalized_text="他心想，也许还能赶上。"),
    ]


def seed(workdir: Path) -> dict:
    """种入完整可复核 run；返回种子清单（写入 seed.json 供 D 引用）。"""
    db_path = workdir / "acceptance.db"
    data_dir = workdir / "artifacts"
    engine = create_engine(f"sqlite:///{db_path.as_posix()}")
    Base.metadata.create_all(engine)

    structure = build_structure()
    spans = build_spans()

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
        run_id=RUN_ID,
        project_id=PROJECT_ID,
        phase=Phase.REVIEW,
        lifecycle_status=RunLifecycleStatus.WAITING_REVIEW,
        source_artifact_id=SOURCE_ID,
        structure_artifact_id=None,
        pending_review_ids=[REVIEW_ID],
    )

    with Session(engine) as session:
        session.add(Project(id=PROJECT_ID, name="acceptance-demo", target_format="short_drama"))
        session.add(SourceDocument(
            id=SOURCE_ID,
            project_id=PROJECT_ID,
            filename="acceptance.txt",
            sha256="0" * 64,
            text_path=(src_dir / "normalized.txt").as_posix(),
            version=1,
        ))
        session.commit()

        artifact = save_artifact(
            session, project_id=PROJECT_ID, artifact_type="structure",
            data=structure, data_dir=data_dir,
        )
        assert artifact.id == STRUCTURE_V1, artifact.id

        state = state.model_copy(update={"structure_artifact_id": artifact.id})
        session.add(AgentRun(
            id=state.run_id,
            project_id=state.project_id,
            stage=state.phase.value,
            status=state.lifecycle_status.value,
            checkpoint=state.model_dump_json(),
        ))
        session.commit()
    engine.dispose()

    manifest = {
        "workdir": str(workdir),
        "scenario": ARGS.scenario,
        "database_url": os.environ["DATABASE_URL"],
        "data_dir": str(data_dir),
        "project_id": PROJECT_ID,
        "target_format": "short_drama",
        "run_id": RUN_ID,
        "source_id": SOURCE_ID,
        "scene_id": SCENE_ID,
        "structure_artifact_id": state.structure_artifact_id,
        "review_id": REVIEW_ID,
        "expected_speaker_id": CHAR_TWO,
        "reassignable_character_ids": [CHAR_ONE, CHAR_TWO],
        "character_ids": {"lin_che": CHAR_ONE, "su_wan": CHAR_TWO},
        "narrator_line_id": NARRATOR_ID,
        "inner_voice_line_id": INNER_ID,
        "expected_outcome": {
            "success": "COMPLETED + 三类产物",
            "slow": "先 RUNNING（阻塞 --slow-seconds 秒）后 COMPLETED",
            "failure": "FAILED / VS1B_PROVIDER_FAILED，无产物",
            "bad_quote": "FAILED / VS1B_NORMALIZATION_FAILED，无产物",
        }[ARGS.scenario],
        "review_accept_example": {
            "method": "POST",
            "url": f"/api/runs/{RUN_ID}/reviews/{REVIEW_ID}/accept",
            "body": {
                "decision_id": "decision:acc:0001",
                "expected_structure_artifact_id": state.structure_artifact_id,
                "expected_speaker_id": CHAR_TWO,
                "action": "CONFIRM",
            },
        },
    }
    (workdir / "seed.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return manifest


MANIFEST = seed(_WORKDIR)

# fake 合法载荷：与种子 structure 的台词逐字一致（QUOTE 保真）。
def _payload_for_scenario() -> dict:
    blocks: list[dict] = [{
        "block_type": "SCENE_HEADING", "text": "EXT. 巷口 - NIGHT",
        "source_span_ids": ["src:acc:0:0"], "transformation_type": "PARAPHRASE",
    }]
    for line in build_structure().dialogues:
        text = line.text
        if ARGS.scenario == "bad_quote" and line.id == REVIEW_ID:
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
    return {"source_scene_id": SCENE_ID, "blocks": blocks}


PROVIDER.bind_payload_factory(_payload_for_scenario)


def _build_uvicorn():
    import uvicorn

    config = uvicorn.Config(
        app,
        host=ARGS.host,
        port=ARGS.port,
        log_level="info",
    )
    return uvicorn.Server(config)


def main() -> int:
    from fastapi.testclient import TestClient  # noqa: F401  仅文档提示用

    init_storage(os.environ["DATABASE_URL"])
    # lifespan 也会执行 init_db(settings.database_url)，指向同一隔离库，幂等。
    init_db(os.environ["DATABASE_URL"])

    print("=" * 64, flush=True)
    print("ACCEPTANCE BACKEND (test-only, fake Provider)", flush=True)
    print(f"  scenario      : {ARGS.scenario}", flush=True)
    print(f"  base URL      : http://{ARGS.host}:{ARGS.port}", flush=True)
    print(f"  workdir       : {_WORKDIR}", flush=True)
    print(f"  database      : {MANIFEST['database_url']}", flush=True)
    print(f"  data dir      : {MANIFEST['data_dir']}", flush=True)
    print(f"  run_id        : {RUN_ID}", flush=True)
    print(f"  review_id     : {REVIEW_ID}", flush=True)
    print(f"  structure     : {MANIFEST['structure_artifact_id']}", flush=True)
    print(f"  expected      : {MANIFEST['expected_outcome']}", flush=True)
    print(f"  seed manifest : {(_WORKDIR / 'seed.json')}", flush=True)
    print("=" * 64, flush=True)

    server = _build_uvicorn()

    async def _serve() -> None:
        try:
            await server.serve()
        finally:
            print(
                f"[shutdown] waiting up to {ARGS.drain_timeout}s for background jobs…",
                flush=True,
            )
            ok = single_scene_runner.drain_jobs(timeout=ARGS.drain_timeout)
            print(
                "[shutdown] all jobs settled"
                if ok
                else "[shutdown] WARNING: background job still active after timeout",
                flush=True,
            )

    try:
        asyncio.run(_serve())
    except KeyboardInterrupt:
        pass
    return 0


# ---- 验收辅助只读端点：运行标识 + Provider 逻辑调用计数（C1 第 7 条）----


@app.get("/api/_acceptance/info")
def acceptance_info() -> dict:
    """测试专用只读端点：D 关联页面操作与后台执行用；生产客户端不应依赖。"""
    from apps.api import single_scene_runner as runner

    return {
        "scenario": ARGS.scenario,
        "run_id": RUN_ID,
        "project_id": PROJECT_ID,
        "review_id": REVIEW_ID,
        "structure_artifact_id": MANIFEST["structure_artifact_id"],
        "provider_logical_calls": PROVIDER.calls,
        "provider_stages": PROVIDER.stages,
        "job_active": runner.is_job_active(RUN_ID),
        "workdir": str(_WORKDIR),
        "started_at": datetime.now(UTC).isoformat(),
    }


if __name__ == "__main__":
    raise SystemExit(main())
