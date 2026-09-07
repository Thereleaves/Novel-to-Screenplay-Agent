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

后续由其他成员补充：`packages/agent/`（A）、`packages/prompts/`（B）、`apps/web/`（D）。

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

`analyze` / `generate` / `exports` 等接口依赖成员 A 的 Domain Schema 与成员 B 的 Prompt，后续接入。

## Git workflow

`main` should be protected and remain runnable. Work on a focused feature branch, open a pull request, request at least one review, and merge only after relevant checks pass. Shared-contract changes must state their B/C/D impact and update dependent fixtures and generated types in the same integration cycle.

## 契约边界（成员 C）

- 只负责让系统可靠运行：解析、LLM Runtime、存储、API、部署。
- **不负责**「台词是谁说的」等语义判断（成员 B）。
- `SourceSpan` 字段与 ID 规则已对齐 `packages/domain`（A 的 v0.1）。
