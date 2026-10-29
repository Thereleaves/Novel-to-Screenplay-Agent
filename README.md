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

## Git workflow

`main` should be protected and remain runnable. Work on a focused feature branch, open a pull request, request at least one review, and merge only after relevant checks pass. Shared-contract changes must state their B/C/D impact and update dependent fixtures and generated types in the same integration cycle.

## 契约边界（成员 C）

- 只负责让系统可靠运行：解析、LLM Runtime、存储、API、部署。
- **不负责**「台词是谁说的」等语义判断（成员 B）。
- `SourceSpan` 字段与 ID 规则已对齐 `packages/domain`（A 的 v0.1）。
