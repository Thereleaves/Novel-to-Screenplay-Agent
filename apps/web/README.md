# 小说转剧本 Agent · 前端

> P0 前端工程链已恢复 — 当前页面仍为 Mock-first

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
| API Types | GENERATED | 从当前 FastAPI OpenAPI 确定性生成；仅覆盖现有 5 条 path |
| UI Fixture Types | PROVISIONAL / UI-ONLY | 仅用于 mock 页面，不是 Domain/API contract |
| RunStatus | PROVISIONAL / MOCK | A2 已合并；页面尚未接入真实 Run API |
| Real backend integration | NOT_IMPLEMENTED | 待 OpenAPI 接入 |
| Service / Adapter 层 | IMPLEMENTED | Import、Structure、RunStatus 主路径已抽到 service |
| Vitest 单元测试 | IMPLEMENTED | exporter + mock fixture 纯函数测试 |
| Playwright E2E | IMPLEMENTED | Chromium smoke 3 tests PASS |
| SSE | STRETCH / NOT_IMPLEMENTED | 当前 OpenAPI 无该端点 |
| Idempotency | STRETCH / NOT_IMPLEMENTED | 当前不作为前端契约 |
| TipTap 编辑器 | PLANNED | P1 实现，当前为静态展示 |
| OpenAPI generated types | IMPLEMENTED | 从当前 FastAPI `app.openapi()` 确定性生成 |

## 技术栈

- React 18 + TypeScript
- Vite 8 构建
- Ant Design 5（暗色主题）
- Zustand 状态管理
- React Router 7
- Vitest 4 单元测试
- Playwright E2E

## 目录结构

```
apps/web/
├── src/
│   ├── api/              # API 客户端（预留 OpenAPI 接入点）
│   │   ├── client.ts       # 仅供已发布 OpenAPI path 后续接入
│   │   └── generated-schema.d.ts # 当前 FastAPI OpenAPI 生成类型
│   ├── components/       # 公共组件
│   ├── layouts/          # 主布局
│   ├── mock/             # Mock 数据 + Provisional types
│   │   ├── types.ts      # UI-only fixture/view-model 类型（非 canonical）
│   │   ├── data.ts       # Mock 数据
│   │   └── __tests__/    # Mock fixture 内部一致性测试
│   ├── pages/            # 6 个页面
│   ├── services/         # Service/Adapter 层（当前 → mock，未来 → OpenAPI）
│   ├── store/            # Zustand 全局状态
│   ├── utils/            # 工具函数（exporter 等）
│   │   └── __tests__/    # exporter 单元测试
│   ├── App.tsx           # 路由配置
│   ├── main.tsx          # 入口文件
│   └── index.css         # 全局样式
├── tests/
│   └── e2e/              # Playwright Chromium smoke 测试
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
# 按 lockfile 可复现安装依赖
cd apps/web
npm ci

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

当前页面数据类型为 UI-only Mock / Provisional，不是 canonical Domain Contract，也不得直接用于真实
API 请求或响应。

- 正式类型将从后端 OpenAPI 生成（FastAPI → openapi.json → TypeScript）
- 页面通过 mock/service 层消费 UI fixture
- 真实接入必须使用 generated OpenAPI types，并通过显式 adapter 转为 UI view model
- 所有 Mock 类型保留 `Mock` 前缀，不伪装为 canonical contract

### Mock fixture 当前保留的展示字段

- `schema_version = "0.1"`
- `Character.canonical_name`
- `StoryStructure.dialogues`（非 dialogue_lines）
- `ScreenplayBlock.id`（非 block_id）
- `SourceSpan.original_text / normalized_text`
- Correction 示例：`ALIAS_REMAP` / `REASSIGN_SPEAKER`
- 对白展示所需 speaker、evidence、confidence 和 review 状态
- 剧本/角色本/导出页面所需的 UI view-model 字段

这些字段只保证 mock 页面内部一致性；`mock-fixture.test.ts` 不宣称验证 Domain 契约。

### 当前 Run fixture

- A2 已在后端主线实现；当前页面尚未接入真实 Run API。
- Mock 保留 Phase/Task 分离和 UI 进度展示，但不作为 A2 contract 副本。
- 接入时以 `generated-schema.d.ts` 中的 `RunStatus` 为准。

### Mock / Provisional 的内容

- Structure/Screenplay/Rolebook/Export — 等后端发布 OpenAPI endpoints
- SSE 事件接口 — Stretch，当前未实现
- Idempotency-Key — Stretch，当前未实现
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
- [x] A2 canonical runtime contract 已合并
- [x] Playwright Chromium smoke test PASS
- [ ] 使用 generated RunStatus 接入当前 project/source/run API
- [ ] 后端发布其余 endpoints 后，以 generated types + adapter 替换 mock service

### P1
- [ ] TipTap 富文本编辑器集成
- [ ] 用户触发的局部重写
- [ ] 完整 E2E 测试覆盖
- [ ] 项目级记忆 / 跨章节

### Stretch
- [ ] SSE 实时事件
- [ ] Idempotency-Key 幂等
- [ ] 乐观锁 / 409 冲突处理
