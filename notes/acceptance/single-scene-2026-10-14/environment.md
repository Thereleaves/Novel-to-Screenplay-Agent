# 验收环境说明 — 单场景真实后端联调（D 侧）

## 环境概况

| 项目 | 值 |
| --- | --- |
| 操作系统 | Windows（win32 x64，本地桌面环境） |
| Node | v22.22.3（指南建议 Node 24；本轮以实测为准，后续建议 CI 对齐） |
| npm | 10.9.8 |
| Python | 3.13.13（用于 OpenAPI 导出/零漂移核验） |
| Shell | Git Bash（MSYS POSIX） |

## 前端依赖与服务

```bash
cd apps/web
npm ci                 # 353 packages，44s
npm run dev            # Vite dev，默认 5173；/api 代理 http://localhost:8000
```

Vite dev 代理确认：`apps/web/vite.config.ts` 中 `/api` 代理到 `http://localhost:8000`。真实 API 模式 `USE_MOCK_API=false` 为 `apps/web/src/api/client.ts` 默认值（经确认，无 in-memory 兜底）。

## 测试模式

- 前端门禁：真实 npm 命令（lint/vitest/build/audit/openapi）。
- 既有 `npm run e2e`：**route 模拟**（Playwright `page.route` 拦截 /api），仅验证前端路由与页面流转，**不作为真实后端凭证**；两组结果分别报告（指南第 5 节要求）。
- 新增 `npm run e2e:acceptance`：真实后端验收；baseURL `http://localhost:5173`，真实 API `http://localhost:8000`，不拦截伪造响应。

## 验收脚本配置

- 配置文件：`apps/web/playwright.acceptance.config.ts`
  - `testDir: './tests/e2e-acceptance'`
  - `baseURL: http://localhost:5173`
  - `webServer: npm run dev`（vite）
  - reporter：list + html（`playwright-acceptance-report/`）
- 用例文件：`apps/web/tests/e2e-acceptance/single-scene-acceptance.spec.ts`（D01–D06，6 条）
- npm script：`npm run e2e:acceptance` → `playwright test --config=playwright.acceptance.config.ts`

## 环境变量（真实联调时注入）

| 变量 | 用途 |
| --- | --- |
| `ACCEPTANCE_PROJECT_ID` | 主项目 ID（REVIEW run 所属） |
| `ACCEPTANCE_RUN_ID` | 主 run ID（resume / 刷新恢复） |
| `ACCEPTANCE_SECOND_PROJECT_ID` | 切换目标项目（D04 泄漏断言） |
| `ACCEPTANCE_FAILED_RUN_ID` | 失败 run ID（D02） |
| `ACCEPTANCE_NULL_VALIDATION_RUN_ID` | validation=null 的 run ID（D05） |

缺失的环境变量对应用例 `test.skip` 并附加 BLOCKED 原因，保证脚本可在环境就绪前入库、之后原样复跑。

## 本机监听端口（2026-10-14 验收时）

`netstat` 检查 8000 / 8001 / 8080 / 5173 / 3000 / 5000：**无 C 侧后端或前端 dev 服务监听**。C 的验收后端环境（`tests/acceptance/` 启动器 + seed + fake Provider 服务）截至本轮在 origin/main、远端分支、本地均未交付。

## OpenAPI 生成与零漂移

```bash
cd apps/web
npm run openapi:generate   # openapi:export（Python） + openapi:types
git diff -- exit-code -- apps/web/openapi.json apps/web/src/api/generated-schema.d.ts
```

- `openapi.json` 已统一为 LF 行尾；对 CRLF/LF 差异做 `git diff --ignore-cr-at-eol` 复核后为**零漂移**。
- 本轮无 API 契约变更。

## 安全审计

```bash
npm audit --audit-level=high --registry=https://registry.npmjs.org
# 0 vulnerabilities（默认 npmmirror 端点对 audit 返回 404，需显式指定官方 registry）
```