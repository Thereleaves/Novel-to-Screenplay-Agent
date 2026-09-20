# 小说转剧本 Agent · 前端

> P0 前端 Foundation — Mock-first 开发中

## 当前状态

| 模块 | 状态 | 说明 |
|------|------|------|
| React + TypeScript + Vite | IMPLEMENTED | 基础框架搭建完成 |
| Ant Design 5 暗色主题 | IMPLEMENTED | 主题配置完成 |
| Zustand 状态管理 | IMPLEMENTED | 全局状态已接入 |
| Mock 数据 | IMPLEMENTED / MOCK | 所有页面均可 mock 浏览 |
| Import / Project 页 | IMPLEMENTED / MOCK | 静态交互可用，未接真实 API |
| Structure Review | IMPLEMENTED / MOCK | 静态交互可用，未接真实 API |
| Screenplay | IMPLEMENTED / MOCK | 静态交互可用，未接真实 API |
| Rolebook | IMPLEMENTED / MOCK | 静态交互可用，未接真实 API |
| Evidence / Export | IMPLEMENTED / MOCK | 浏览器端纯函数实现，未接后端导出 API |
| Domain Types | PROVISIONAL | 使用 Mock types，对齐 v0.1.2 核心字段 |
| RunStatus | PROVISIONAL / WAITING_FOR_A2_OPENAPI | Phase/Task mock，等 A2 正式 contract |
| Real backend integration | NOT_IMPLEMENTED | 待 OpenAPI 接入 |
| Service / Adapter 层 | IMPLEMENTED | Import、Structure、RunStatus 主路径已抽到 service |
| Vitest 单元测试 | IMPLEMENTED | exporter + mock contract 纯函数测试 |
| Playwright E2E | PLANNED | smoke 测试已编写，待浏览器环境就绪 |
| SSE | STRETCH | 已预留接口，P0 不承诺可用 |
| Idempotency | STRETCH | 已预留接口，P0 不承诺可用 |
| TipTap 编辑器 | PLANNED | P1 实现，当前为静态展示 |
| OpenAPI generated types | IMPLEMENTED | 从当前 FastAPI `app.openapi()` 确定性生成 |

## 技术栈

- React 18 + TypeScript
- Vite 5 构建
- Ant Design 5（暗色主题）
- Zustand 状态管理
- React Router 6
- Vitest 单元测试
- Playwright E2E（PLANNED）

## 目录结构

```
apps/web/
├── src/
│   ├── api/              # API 客户端（预留 OpenAPI 接入点）
│   │   └── generated-schema.d.ts # 当前 FastAPI OpenAPI 生成类型
│   ├── components/       # 公共组件
│   ├── layouts/          # 主布局
│   ├── mock/             # Mock 数据 + Provisional types
│   │   ├── types.ts      # Mock/Provisional 类型（非 canonical）
│   │   ├── data.ts       # Mock 数据
│   │   └── __tests__/    # Mock contract 单元测试
│   ├── pages/            # 6 个页面
│   ├── services/         # Service/Adapter 层（当前 → mock，未来 → OpenAPI）
│   ├── store/            # Zustand 全局状态
│   ├── utils/            # 工具函数（exporter 等）
│   │   └── __tests__/    # exporter 单元测试
│   ├── App.tsx           # 路由配置
│   ├── main.tsx          # 入口文件
│   └── index.css         # 全局样式
├── tests/
│   └── e2e/              # Playwright smoke 测试（PLANNED）
├── index.html
├── openapi.json           # 当前 FastAPI schema 快照
├── package.json
├── scripts/export_openapi.py
├── vite.config.ts
├── vitest.config.ts
├── playwright.config.ts
├── tsconfig.json
├── .eslintrc.cjs
└── .gitignore
```

## 快速开始

```bash
# 安装依赖
cd apps/web
npm install

# 启动开发服务器
npm run dev
# → http://localhost:5173

# 构建
npm run build

# Lint
npm run lint

# 单元测试
npm run test

# 从当前 FastAPI 应用重新导出 schema 并生成 TypeScript 类型
# 需要当前 Python 环境已安装项目正式依赖
npm run openapi:generate

# E2E 测试（需安装 Playwright 浏览器）
# npx playwright install chromium
npm run e2e
```

> 当前使用 Mock 数据，无需后端即可浏览全部页面交互。
> 接入真实 API 后，service 层将替换 mock 调用为 OpenAPI client。
> 当前 OpenAPI 仅覆盖 main 已发布的 5 条 API path；结构、剧本、角色本与导出 API 尚未进入
> backend contract，因此生成类型不表示真实后端集成已经完成。

## 页面列表

| 页面 | 路径 | 状态 |
|------|------|------|
| 项目首页 | `/projects` | IMPLEMENTED / MOCK |
| 导入页 | `/import` | IMPLEMENTED / MOCK |
| 结构确认页 | `/structure` | IMPLEMENTED / MOCK |
| 剧本页 | `/screenplay` | IMPLEMENTED / MOCK |
| 角色本页 | `/rolebook` | IMPLEMENTED / MOCK |
| 对照页 / 导出 | `/compare` | IMPLEMENTED / MOCK |

> 路由当前为静态路径，未实现 `:projectId` 参数化路由。
> 接入真实 API 后将改为参数化路由。

## 公共组件

| 组件 | 状态 |
|------|------|
| RunDrawer | MOCK（含 Phase/Task 展示） |
| StageProgress | MOCK |
| ConfidenceBadge | MOCK |
| EvidenceLevelTag | MOCK |
| TransformationBadge | MOCK |
| SourceSpanLink | MOCK |
| VersionMeta | MOCK |
| ImpactPreview | MOCK |
| ExportPanel | MOCK（浏览器端纯函数导出） |

## Service / Adapter 层

| Service | 覆盖页面 | 状态 |
|---------|----------|------|
| projectService | Import, ProjectList | IMPLEMENTED → mock |
| structureService | StructureConfirm | IMPLEMENTED → mock |
| screenplayService | Screenplay, Rolebook, Compare, RunDrawer | IMPLEMENTED → mock |

> 当前 service 层返回 mock 数据，后续接入 OpenAPI 后替换为 generated client 调用。

## Mock 类型说明

### 为什么类型在 `mock/types.ts`？

当前前端类型为 Mock / Provisional，不是 canonical Domain Contract。

- 正式类型将从后端 OpenAPI 生成（FastAPI → openapi.json → TypeScript）
- 当前字段尽量与 Domain Contract v0.1.2 对齐
- 页面通过 service 层消费数据，后续可直接替换为 OpenAPI client
- 所有 Mock 类型保留 `Mock` 前缀，不伪装为 canonical contract

### 已对齐 v0.1.2 的核心字段

- `schema_version = "0.1"`
- `Character.canonical_name`
- `StoryStructure.dialogues`（非 dialogue_lines）
- `ScreenplayBlock.id`（非 block_id）
- `SourceSpan.original_text / normalized_text`
- P0 Correction: `ALIAS_REMAP` / `REASSIGN_SPEAKER`（typed payload）
- `CorrectionRule.payload`: `MockAliasRemapPayload | MockReassignSpeakerPayload`
- DIALOGUE block → `speaker_id` 非空
- Evidence: `source_span_ids` 或 `ADDITION + rationale`
- `ValidationIssue.block_id`（非 id）

### 已对齐 A2 canonical runtime contract 的字段

- `MockRunStatus`: `PENDING | RUNNING | WAITING_REVIEW | COMPLETED | FAILED`
- `MockAgentRun.run_id`（非 id）
- `MockAgentRun.review_required` / `result_artifact_id`
- `MockAgentRun.phase` / `task` 分离
- Phase: `INGEST | ANALYZE | REVIEW | ADAPT | DERIVE | VERIFY | REPAIR | EXPORT`

### Mock / Provisional 的内容

- RunStatus / AgentRun — 等 A2 正式 Phase/Task 设计
- SSE 事件接口 — Stretch，P0 不承诺
- Idempotency-Key — Stretch，P0 不承诺
- 409 / expected_version — Stretch

## 导出功能

**当前状态：IMPLEMENTED / MOCK（浏览器端纯函数实现）**

支持 3 种格式 × 3 种范围：

| 格式 | 范围 | 状态 |
|------|------|------|
| Markdown | 完整剧本 / 角色本 / 全部 | 浏览器端生成 |
| Word (.doc) | 完整剧本 / 角色本 | HTML-based，Word 可打开 |
| JSON | 全部 | 完整结构化数据 |

后端导出 API 接入后，将切换为服务端生成。

## 配色规范

- 置信度：绿 ≥0.85 / 黄 0.70-0.85 / 红 <0.70
- 变换类型：QUOTE 绿 / PARAPHRASE 黄 / VISUALIZE 蓝 / COMPRESS 紫 / ADDITION 红
- 证据等级：E1 深绿 → E5 浅红

## 后续计划

### P0 待接入
- [x] 从当前 FastAPI schema 生成 TypeScript types
- [ ] C/A 发布结构、剧本、角色本与导出 API contract 后扩展 generated types
- [ ] A2 完成 → 正式 Phase/Task 运行状态
- [ ] 替换 service 层 mock 为真实 API 调用
- [ ] Playwright 浏览器环境就绪 → smoke test PASS

### P1
- [ ] TipTap 富文本编辑器集成
- [ ] 用户触发的局部重写
- [ ] 完整 E2E 测试覆盖
- [ ] 项目级记忆 / 跨章节

### Stretch
- [ ] SSE 实时事件
- [ ] Idempotency-Key 幂等
- [ ] 乐观锁 / 409 冲突处理
