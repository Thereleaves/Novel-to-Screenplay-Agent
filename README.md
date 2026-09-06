# Novel-to-Screenplay-Agent

面向小说 IP 改编的结构化、可追溯、可修正剧本生产工作台。

> 课程项目「人工智能应用实践（2026 秋）」。本仓库当前为**运行期地基**，由成员 C 负责：文件解析、DeepSeek ProviderAdapter、SQLite、FastAPI、任务运行与部署。

## 目录结构（当前）

```text
apps/
  api/                 # FastAPI 入口与路由（成员 C）
packages/
  infra/               # 解析 + LLM ProviderAdapter（成员 C）
  storage/             # SQLite 模型与会话（成员 C）
tests/                 # pytest 单测
data/                  # 运行期产物（已 gitignore）
```

后续由其他成员补充：`packages/domain/`（A）、`packages/agent/`（A）、`packages/prompts/`（B）、`apps/web/`（D）。

## 本地运行

```bash
cp .env.example .env          # 填 DEEPSEEK_API_KEY
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
uvicorn apps.api.main:app --reload
# 文档: http://localhost:8000/docs
```

Docker 方式：

```bash
# 可选：如需真实模型调用，先 cp .env.example .env 并填 DEEPSEEK_API_KEY
docker compose up --build
```

## 当前可用的 API

| 方法 | 路径 | 说明 |
|------|------|------|
| GET  | `/health` | 健康检查 |
| POST | `/api/projects` | 创建项目 |
| GET  | `/api/projects` | 项目列表 |
| POST | `/api/projects/{id}/sources` | 上传 txt/docx 并解析为 SourceSpan |

`analyze` / `generate` / `exports` 等接口依赖成员 A 的 Domain Schema 与成员 B 的 Prompt，后续接入。

## 测试

```bash
pytest
```

## 契约边界（成员 C）

- 只负责让系统可靠运行：解析、LLM Runtime、存储、API、部署。
- **不负责**「台词是谁说的」等语义判断（成员 B）。
- 依赖成员 A 的 Domain Schema（`SourceSpan` 字段与 ID 规则已对齐 A 的 v0.1，待 A 的 `packages/domain/` 合入后改为 import）。
