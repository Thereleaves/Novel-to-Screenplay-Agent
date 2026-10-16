# 验收环境说明 — 单场景真实后端联调（D 侧）

## 环境概况

以下是 D 在 2026-10-14 的环境记录。A 在 2026-10-16 的修复回归环境为 Linux /
Node 25.9.0 / npm 11.19.0，见 [修复交接](../../handoffs/D_PR42_FIX_RECEIPT_2026-10-16.md)。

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
| `ACCEPTANCE_PROJECT_ID` | 主项目 ID |
| `ACCEPTANCE_RUN_ID` | D01：无未决 review 的 ADAPT/PENDING 慢任务 run，复跑须重新播种 |
| `ACCEPTANCE_COMPLETED_RUN_ID` | D03/D04：主项目已完成的 run，有三类产物及角色台词 |
| `ACCEPTANCE_SECOND_PROJECT_ID` | 切换目标项目（D04 泄漏断言） |
| `ACCEPTANCE_SECOND_RUN_ID` | D04：第二项目已完成的 run |
| `ACCEPTANCE_FAILED_RUN_ID` | 失败 run ID（D02） |
| `ACCEPTANCE_NULL_VALIDATION_RUN_ID` | validation=null 的 run ID（D05） |
| `ACCEPTANCE_API_URL` | 可选，预检地址默认 `http://localhost:8000`；修改后还须同步 Vite 代理地址 |

缺变量或后端 health 不可用时 `test.skip` 并附 BLOCKED 原因，退出码 0 不代表验收 PASS。
配置完成后 seed 404、响应不符或页面断言失败均为 FAIL。D01 禁止盲重试同一个已消费种子。

每例结束后，`playwright-acceptance-report/` 中有最终 `http-traffic.json` 附件，
保留浏览器 `/api/` 路径、方法及独立请求状态，不包含请求头或响应正文。
D03 执行到截图步骤后有 `before-refresh` / `after-refresh` 附件。BLOCKED 时空流量是正常的，不是成功凭证。

## 本机监听端口（2026-10-14 验收时）

`netstat` 检查 8000 / 8001 / 8080 / 5173 / 3000 / 5000：**无 C 侧后端或前端 dev 服务监听**。C 的验收后端环境（`tests/acceptance/` 启动器 + seed + fake Provider 服务）截至本轮在 origin/main、远端分支、本地均未交付。

## OpenAPI 生成与零漂移

```bash
cd apps/web
npm run openapi:generate   # openapi:export（Python） + openapi:types
git diff --exit-code -- openapi.json src/api/generated-schema.d.ts
```

- `openapi.json` 已统一为 LF 行尾；对 CRLF/LF 差异做 `git diff --ignore-cr-at-eol` 复核后为**零漂移**。
- 本轮无 API 契约变更。

## 安全审计

```bash
npm audit --audit-level=high --registry=https://registry.npmjs.org
# 0 vulnerabilities（默认 npmmirror 端点对 audit 返回 404，需显式指定官方 registry）
```
