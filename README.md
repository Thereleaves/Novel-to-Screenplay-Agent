# Novel-to-Screenplay-Agent

面向小说 IP 改编的结构化、可追溯、可修正剧本生产工作台。

A contract-first agent that converts one novel chapter into a traceable story structure, a canonical screenplay, and derived rolebooks (P0 milestone).

> 课程项目「人工智能应用实践（2026 秋）」。成员 C 负责运行期地基：文件解析、DeepSeek ProviderAdapter、SQLite、FastAPI、任务运行与部署。

## 目录结构

```text
apps/
  api/                 # FastAPI 入口与路由（成员 C）
packages/
  domain/              # Domain Schema v0.1（成员 A，共享契约）
  infra/               # 解析 + LLM ProviderAdapter（成员 C）
  storage/             # SQLite 模型与会话（成员 C）
tests/                 # pytest 单测
data/                  # 运行期产物（已 gitignore）
```

`packages/agent/`（A）、`packages/prompts/`（B）、`apps/web/`（D）均已有实现。
当前开发状态与范围见 [工程交接](notes/AI_HANDOFF.md)。

## Development

Python 3.11 or newer is required.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
.venv/bin/python -m pytest
.venv/bin/python -m ruff check .
```

Windows: `.venv\Scripts\activate`

### 本地运行

```bash
cp .env.example .env          # 填 DEEPSEEK_API_KEY
uvicorn apps.api.main:app --reload
# 文档: http://localhost:8000/docs
```

Docker 方式：

```bash
# 可选：如需真实模型调用，先 cp .env.example .env 并填 DEEPSEEK_API_KEY
docker compose up --build
```

Domain Schema v0.1 is exported from `packages.domain`. It is the shared Python contract for prompts/fixtures, API payloads, and frontend-generated types. See `packages/domain/README.md` for examples.

## 当前可用的 API

| 方法 | 路径 | 说明 |
|------|------|------|
| GET  | `/health` | 健康检查 |
| POST | `/api/projects` | 创建项目 |
| GET  | `/api/projects` | 项目列表 |
| POST | `/api/projects/{id}/sources` | 上传 txt/docx 并解析为 SourceSpan |
| POST | `/api/projects/{id}/runs/analyze` | 分析上传文本，异步生成并持久化单场景结构 |
| GET | `/api/runs/{id}` | 查询阶段、复核状态与安全错误 |
| GET | `/api/runs/{id}/structure` | 当前结构快照与源文件绑定 |
| GET | `/api/projects/{id}/sources/{source_id}/spans` | 读取原文证据 |
| POST | `/api/runs/{id}/reviews/{review_id}/accept` | 接受或改派台词复核 |
| POST | `/api/runs/{id}/resume` | 显式启动单场景改编、派生、校验与发布 |
| GET | `/api/runs/{id}/results` | 读取当前有效剧本、角色本和校验报告 |

分析入口目前限定单章、单场景；多场景或非台词类结构复核会明确失败，不截断输入。
有待复核台词时必须先复核；没有待复核项也需显式 `resume` 才生成剧本。
生产启动需配置真实 Provider；缺少配置返回失败，不替换成演示输出。前端导出在客户端完成，
没有通用服务端 `generate` / `exports` 接口。此链路已由测试 Provider 验证工程接线，
不代表任意小说质量验收通过。保持单服务进程运行；进程崩溃恢复与持久队列仍未实现。

## 隔离真实模型验收（开发分支）

`scripts/run_real_upload_acceptance.py` 默认只 dry-run。以下命令在仓库根目录执行，
假设已激活本仓库虚拟环境；设置 `PYTHONPATH=.`，避免共享虚拟环境的 editable install
误导入另一个 worktree。`analyze` 和普通 `resume` 使用真实 Provider，会产生费用。
证据写入独立的 `data/real_acceptance/single-scene-*`，不操作演示/用户项目。

```bash
PYTHONPATH=. python scripts/run_real_upload_acceptance.py --sample dark_archive
PYTHONPATH=. python scripts/run_real_upload_acceptance.py --execute --step analyze --sample dark_archive
```

记下命令输出的 `workdir`。核对 `analyze-quality.json`、结构与原文；若不是预期的
`REVIEW/WAITING_REVIEW`，停止并保留证据，不修改输出/标准答案或不断重试。
以下 `<workdir>` 必须替换为本次输出的路径，不能填生产目录：

```bash
# 只检查阻挡与 UNKNOWN 不可直接确认，不修改复核状态、不调用模型
PYTHONPATH=. python scripts/run_real_upload_acceptance.py --execute --step review-probe --workdir <workdir>
# 仅针对该原创测试文本，按调用前固定的作者设定改派；不代表原文推断或人工验收
PYTHONPATH=. python scripts/run_real_upload_acceptance.py --execute --step review --apply-synthetic-review --workdir <workdir>
# 确认仍不自动生成；显式 resume 后才调用真实模型
PYTHONPATH=. python scripts/run_real_upload_acceptance.py --execute --step resume --workdir <workdir>
```

确认脚本同时检查重复决定重放、不同内容复用决定 ID、过期结构版本。不要用它自动
确认真实用户台词。`resume-input-check.json` 必须通过，生成才会开始。

另起一次 `--sample packing_room --step analyze --execute`，核对分析通过后，在其
**新目录**执行失败隔离验收（不要对已成功或失败的目录重复 resume）：

```bash
PYTHONPATH=. python scripts/run_real_upload_acceptance.py --execute --step resume --inject-provider-failure --workdir <new-workdir>
```

这一步使用本地故障注入，零 ADAPT 网络调用；退出 0 表示“失败隔离检查通过”，
不是生成成功。应得到 `FAILED/VS1B_PROVIDER_FAILED` 和 `fault-check.json`，
剧本/角色本/报告为空且无对应数据库记录或文件。不要把它计为真实服务商故障。
每步保存调用/代码来源；步骤已留下状态证据时拒绝覆盖重跑。运行时产物被 Git 忽略；
可分享的结论和哈希见 [复核与失败验收报告](notes/reviews/A_REVIEW_FAILURE_ACCEPTANCE_2026-11-03.json)。
这些是 TestClient API 验收，不替代 Windows 或浏览器人工验收，也不证明任意小说质量。

## Git workflow

`main` should be protected and remain runnable. Work on a focused feature branch, open a pull request, request at least one review, and merge only after relevant checks pass. Shared-contract changes must state their B/C/D impact and update dependent fixtures and generated types in the same integration cycle.

## 契约边界（成员 C）

- 只负责让系统可靠运行：解析、LLM Runtime、存储、API、部署。
- **不负责**「台词是谁说的」等语义判断（成员 B）。
- `SourceSpan` 字段与 ID 规则已对齐 `packages/domain`（A 的 v0.1）。
