# D 侧验收报告 — 单场景真实后端联调（2026-10-14）

2026-10-16 A 代修更新：PR #42 的 URL 覆盖、迟到响应、弱断言和 HTTP 记录问题已修复。
当前前端门禁为 195 单测 / 6 条 route 模拟浏览器回归通过，真实 D01–D06 仍 BLOCKED。
下文第 1–6 节的环境、数量和日志为 D 在 10 月 14 日的历史记录；最新修复、种子要求、
未覆盖变体见 [修复交接](../../handoffs/D_PR42_FIX_RECEIPT_2026-10-16.md)。

## 1. 执行人、日期、版本与 SHA

| 项目 | 值 |
| --- | --- |
| 执行人 | D（前端执行侧） |
| 执行日期/时区 | 2026-10-14（Asia/Shanghai，GMT+8） |
| 基线 SHA | `785034eb9c4b1980dcc219256698bb9bdbe818b9`（= `785034e`，PR #40/#41 已合入 main 的当前 HEAD） |
| 前端 SHA | 分支 `codex/d-single-scene-acceptance-20261014`（worktree 起于基线 `785034e`，含 D2 运行定位修复与真实后端验收脚本，提交记录见本 PR） |
| 后端 SHA | `785034e`（main 基线；C 侧验收环境 `tests/acceptance/` 尚未合入任何分支，见第 3 节） |
| PR 链接 | 本报告所在独立 PR（base = main），待 A 复审，不自行合并 |

## 2. 操作系统与依赖版本

| 项目 | 值 |
| --- | --- |
| 操作系统 | Windows（win32 x64，本地桌面环境） |
| Node | v22.22.3（指南建议 Node 24；CI 对齐后续可升级，本轮以 v22 实测为准） |
| npm | 10.9.8 |
| Python | 3.13.13（用于 OpenAPI 导出与零漂移核验） |
| 前端安装命令 | `cd apps/web && npm ci`（353 packages，44s，exit 0） |
| 前端启动命令 | `npm run dev`（Vite 默认 5173，`/api` 代理 `http://localhost:8000`） |
| 服务端口 | 前端 5173；后端 8000（本轮未启动——C 环境未交付，见第 3 节） |

## 3. 测试模式与替换点声明

- **模式：真实 API 门禁 + route 模拟既有测试（不充当验收凭证）。**
- 前端 `USE_MOCK_API=false`（`apps/web/src/api/client.ts` 默认值），无 in-memory 兜底。
- 既有 `npm run e2e`（4 passed）为 **route 模拟**（`page.route` 拦截 /api），仅验证前端路由与页面流，**明确不充当真实后端凭证**，与本报告第 7 节矩阵判定无关，单独报告。
- 本轮新增 `npm run e2e:acceptance`（Playwright 真实后端验收脚本）为真实 HTTP 用例入口：baseURL `http://localhost:5173`，真实 API 基址 `http://localhost:8000`，case 通过环境变量注入 project/run 标识，**不拦截、不伪造任何结构/复核/resume/results 响应**。
- **替换点**：无。本轮 C 侧 test-only fake Provider 服务未交付，故 D01–D06 真实联调按指南标记 `BLOCKED`，证据与解除条件见第 7 节，恢复执行的独立命令见第 8 节。

## 4. 数据集与标识

- 本轮 C 侧未交付种子清单；D 侧真实后端用例所需标识由环境变量注入（见第 8 节），种子字段（project_id / run_id / source_id / scene_id / structure_artifact_id / review_id / expected_speaker_id）来自 C 环境就绪回执，当前全部 **BLOCKED 待 C 交付**。
- 临时目录：前端无临时数据写入；如后续真实联调，SQLite 与产物目录由 C 的 `tests/acceptance/` 启动器隔离，D 不直接读写后端存储。
- 不提交任何密钥、Cookie、Authorization；不提交完整 SQLite 或带凭据的 HAR。

## 5. 完整测试命令、退出码与数量

命令在 worktree `codex/d-single-scene-acceptance-20261014` 的 `apps/web` 下执行（Python 命令在仓库根）。

| 命令 | 退出码 | 结果 | 证据 |
| --- | --- | --- | --- |
| `git merge-base --is-ancestor 785034e origin/main` | 0 | 基线在前 | — |
| `npm ci` | 0 | 353 packages | — |
| `npm run lint` | 0 | 0 errors / 0 warnings | `evidence/D1-lint.log` |
| `CI=1 npm test`（vitest） | 0 | 14 files / **190 passed**（含新增 MainLayout 4 用例） | `evidence/D1-vitest.log` |
| `npm run build` | 0 | `✓ built`（仅既有 chunk>500k 非阻塞 warning） | `evidence/D1-build.log` |
| `npm run openapi:generate` + `git diff` | 0 | **零漂移**（`openapi.json` LF 归一后无内容差异；`generated-schema.d.ts` 一致） | — |
| `npm audit --audit-level=high --registry=https://registry.npmjs.org` | 0 | **0 vulnerabilities**（默认 npmmirror 端点 404 不支持 audit，故显式指定 registry） | `evidence/D1-audit.log` |
| `npx playwright install chromium` | 0 | 已安装 | — |
| `npm run e2e`（route 模拟） | 0 | 4 passed（稳定性复核 3 连跑均通过，无回归） | `evidence/D1-e2e.log` |
| `npm run e2e:acceptance -- --list` | 0 | 6 tests 列出（D01–D06） | `evidence/D3-acceptance-list.log` |

CI run 链接：本 PR 的 GitHub Actions 记录（A 复审时以 PR commit SHA 关联）。

## 6. D2 运行定位/刷新恢复——核验、修复与测试

**缺口核验（实锤）**：
- `apps/web/src/App.tsx` 路由仅 `/projects/:projectId/...`，URL 无 run_id；
- `src/store/useStore.ts` 的 `currentRun` 为内存态，无 persist；
- 各页面统一以 `currentRun?.projectId === projectId ? currentRun.runId : ''` 取 runId（ScreenplayPage.tsx:57、StructureConfirm.tsx:70 等）；
- 全库无 `URLSearchParams` / `?run=` 用法 → **刷新后 currentRun 归 null，所有页面取到空 runId → D2 缺口成立**（前端 README 的提示属实，不能直接勾选完成）。

**最小修复（D 侧，不改共享契约）**：
- `apps/web/src/layouts/MainLayout.tsx`：① currentRun 存在且属于当前项目时把 `?run=<runId>` 写回 URL（`navigate(pathname?search, {replace:true})`，已有则跳过防循环）；② URL 带 `run` 且 store 未持有该 run 时经**真实接口** `loadCurrentRun(runId)`（GET `/api/runs/{run_id}`）恢复，并按响应核验：恢复失败/ID 失效 → warning 提示并清 URL；恢复结果属于其他项目 → warning 提示、`setCurrentRun(null)`、清 URL；异常 → 安全 warning，不盲回放。
- 恢复成功后 store 内部自动 `loadStoryStructure`/`loadRunResults`/`loadReviewItems` 与 `startRunPolling`（既有路径），页面加载 effect 依赖 `currentRun?.runId` 自动重拉，无需逐页修改。
- 新增 `apps/web/src/layouts/__tests__/MainLayout.test.tsx`（4 条）：① 写入 `?run=`；② 刷新后从 store 经真实 API 恢复并保留；③ 跨项目 run 拒绝；④ 无法恢复时清 URL + warning。
- 无 shared contract change；未新增共享 API 字段。

**验证**：MainLayout 4/4 passed；全量 vitest 190 passed；tsc 0 errors；build PASS；lint 0/0；既有 route 模拟 e2e 4 passed（含重建后连续 3 轮无回归）。

## 7. 验收矩阵 — D 侧行（D01–D06）

所有用例状态只能是 PASS / FAIL / BLOCKED / NOT_RUN。以下均为 **BLOCKED**（依赖 C 交付验收环境），不因前端脚本或 route 模拟而标记通过。

| Case ID | 操作 | 预期 | 实际 | 证据 | 判定 |
| --- | --- | --- | --- | --- | --- |
| D01 | 对无未决 review 的 ADAPT/PENDING run resume，后台受控保持运行 | 202 返回、页面保持运行中，不提前显示完成/伪造报告 | 未执行：C 的 `tests/acceptance/` 服务与种子待交付 | `evidence/D3-acceptance-list.log` 为历史列表，不是通过证据 | **BLOCKED** |
| D02 | 后台失败场景 | 页面显示安全错误，不把旧结果当新结果 | 同上（provider failure 种子未交付） | 同上 | **BLOCKED** |
| D03 | 成功后刷新/重新进入同一 run | 从真实 API 恢复三类结果及状态，run ID 一致 | 同上（`evidence/D03-before-refresh.png` / `D03-after-refresh.png` 待真实环境生成） | 同上 | **BLOCKED** |
| D04 | 切换项目时旧请求较慢 | 旧响应不污染新页面 | 同上（脚本已改 SPA 切项目；受控迟到响应需补场景） | 同上 | **BLOCKED** |
| D05 | validation=null 或关联异常 | 不显示校验通过、不伪造/替换报告 | 同上（脚本含 `validation=null` 用例） | 同上 | **BLOCKED** |
| D06 | API 不可达 / 404 / 版本 409 | 明确错误反馈，冲突后刷新版本，不盲重放 | 同上（脚本覆盖 404；运行中断网和 review 409 仍需另补真实交互证据） | 同上 | **BLOCKED** |

**BLOCKED 依赖与解除条件**：
- 依赖：C 交付“环境就绪回执”——代码 SHA、`tests/acceptance/` 启动命令（真实 FastAPI app + resume 路由 + 后台任务 + 隔离临时 SQLite/产物目录 + test-only fake Provider）、seed 清单（至少 project_id、run_id、source_id、scene_id、structure_artifact_id、review_id、expected_speaker_id、场景名、预期 outcome、调用上限）、服务地址、success/slow/failure/bad-quote 四情形选择方式。
- 负责人：C（D 在环境就绪前已备好脚本与证据目录，见第 8 节）。
- 解除条件：C 环境就绪回执 + 本机可由 README 独立启动服务后，执行第 8 节命令补真实证据，矩阵按实际结果重判 PASS/FAIL。

## 8. 真实后端验收复跑入口（C 环境就绪后）

```bash
# 1) 由 C 启动验收后端（按其 README，服务监听 8000）
# 2) 安装前端依赖并启动 dev
cd apps/web
npm ci
npm run dev   # 5173，/api 代理到 8000

# 3) 运行真实后端验收矩阵（环境变量缺失时对应 case 自动 skip 并附 BLOCKED 原因）
ACCEPTANCE_PROJECT_ID=<project_id> \
ACCEPTANCE_RUN_ID=<run_id> \
ACCEPTANCE_COMPLETED_RUN_ID=<completed_run_id> \
ACCEPTANCE_SECOND_PROJECT_ID=<second_project_id> \
ACCEPTANCE_SECOND_RUN_ID=<second_completed_run_id> \
ACCEPTANCE_FAILED_RUN_ID=<failed_run_id> \
ACCEPTANCE_NULL_VALIDATION_RUN_ID=<null_validation_run_id> \
  npm run e2e:acceptance
```

- 上述尖括号为文档占位值，运行前必须替换；可直接编辑的 export 命令见最新修复交接。D01 使用 pending 慢任务 seed，D03/D04 使用独立 completed seed；D01 复跑前必须重新播种，已关闭自动重试。
- 脚本：`apps/web/tests/e2e-acceptance/single-scene-acceptance.spec.ts`。每例结束时将最终请求状态附为 `http-traffic.json`；D03 截图作为 `before-refresh` / `after-refresh` 附件保存到 Playwright 报告，不再写到仓库 evidence 目录。预检不通过/缺种子为 BLOCKED skip，配置后的 seed/响应/页面错误为 FAIL。
- 独立配置：`apps/web/playwright.acceptance.config.ts`（testDir 独立、baseURL 5173、独立 html 报告目录，与 route 模拟 e2e 互不干扰）。
- 测试结束先等待/停止后台任务，再释放临时数据库与服务（由 C 启动器负责收尾）。

## 9. 新增修复提交、剩余问题与共享契约

- **新增修复提交**：D2 运行定位/刷新恢复（MainLayout.tsx 重写 + MainLayout.test.tsx 新增），以及 vitest 配置排除 `tests/e2e-acceptance/**`（避免 Playwright spec 被 vitest 误收集，修复后 vitest 14 files / 190 passed / exit 0）。
- **新增验收工具**：`playwright.acceptance.config.ts`、`tests/e2e-acceptance/single-scene-acceptance.spec.ts`、`package.json` script `e2e:acceptance`、验收材料 `notes/acceptance/single-scene-2026-10-14/`。
- **剩余问题**：D01–D06 真实后端证据缺失（BLOCKED，依赖 C），各扩展变体见最新修复交接；远端 Node 24 CI 单独确认。URL 可恢复指定 run，但不会自动发现 source ID，不能宣称原文证据也已恢复。
- **shared contract change**：无。未新增/修改任何后端 API 字段或 OpenAPI 契约（零漂移验证通过）；不需要 C 侧配合改接口。
