# A 对 D 新前端交付的审计与修复

日期：2026-10-01；Owner：A；被审计交付：D。
结论：原交付存在真实接线阻断，不能原样合并。本文列出的前端阻断已修复并通过本地
回归；生产闭环仍受 C/A 基线合并和真实 ADAPT 调度制约，不自动合并 main。

## 1. 可复核基线

| 对象 | 本轮检查到的 revision |
|---|---|
| main | `8f84bb42e639432917fdec597b106e4edecf36de` |
| D 新交付 `codex/frontend-integration` | `29a935c3626d1b32383a5bead17375efc29eecc0` |
| D 旧分支 `feat/frontend` | `77b0de08d4c169370fdaab87897144f540738cd5` |
| C PR #34 源分支 | `c580323571171c8de40d45d5a411b99745ad2da6` |
| A 单场景联合验收分支 | `fc2821a34b70d2926cf42ea9c4cb4b19f82cad3b` |
| B PR #36 源分支 | `0211131b8897c845075a30c69a1734d70f580f8c` |

D 新分支相对 main 为 **100 behind / 4 ahead**；相对 C/A 联合验收分支为
106 behind / 4 ahead。其“已移植到 main”的历史描述不能当作当前基线证明。
本轮通过隔离工作树合并 C/A 联合验收基线，保留 D 页面与 Service/Adapter。
`apps/api`、`packages`、`.github` 相对 A 联合验收分支无额外改动；后端文件数量多
是吸收先决基线，不是本轮重新设计 Domain、Prompt、Storage 或调度。

修复交付分支：`codex/a-d-frontend-audit-20261001`。原工作树未提交的 notes/PDF 等
保留；不覆盖 D/C/B 源分支，不修改 main，不声称发现或创建了 D 的新 PR。
实现提交 `a2c68e67b978c560e0dc5e30e3dbafb9b4cdf490` 已推送并通过 SSH refs 核实；
同时核实 main/D/C/B 源分支仍为表中 revision。后续文档同步不改变已验证代码。

## 2. 发现、影响与修复

### D-1 · P1：生成类型来自自建路由，真实契约未闭合

原 `scripts/gen_openapi_contract.py` 依赖未入库的 `openapi-schema.json`，clean clone
生成失败；脚本用临时 Router 拼响应，SCREENPLAY/ROLEBOOK 大写 envelope 和响应模型
名称也不等于真实 C API。手写 accept 请求重复了正式 schema 的字段。

修复：删除假契约脚本与 `openapi-contract.json`（Git 历史可恢复），恢复真实
`apps.api.main.app.openapi()` 导出和固定版本 openapi-typescript；请求/响应均引用
真实 generated-schema。results 的 ArtifactEnvelope 在 adapter 验证类型及内容槽位，
拒绝把 rolebook 当成 screenplay；不发明新 Domain 字段。

### D-2 · P1：真实复核列表仍走 Mock-only API

原 D2 列表在真实模式返回 501，即使 accept endpoint 已接线，用户也无法走到复核。
队列还会按低 confidence 重新收录已 APPROVED 的行。

修复：以 GET structure 的 canonical `review_status=PENDING` 派生队列，关联真实
SourceSpan；候选只取当前 scene.cast_ids，排除无关角色。APPROVED 低分行不会被
再次要求确认；UNKNOWN 不允许直接 CONFIRM，改派允许 expected_speaker_id=null。
未实现人物/场景级 acceptance 不擅自绕过；服务端 review_required 仍可阻挡 resume。

### D-3 · P1：review 身份与幂等请求身份混用

原页面将列表 decision_id 作为路由 review_id 和请求幂等键，无法区分复核行与一次
用户决定；合法 UNKNOWN 改派被非空 speaker 类型阻挡。FastAPI detail.code 也没被提取。

修复：路由使用 canonical dialogue ID；请求 decision_id 为独立 UUID。同运行、同
review、同 expected version/speaker/action/target 的同会话网络重试复用 UUID，409
后清理旧尝试再刷新。不会把 UUID 派生为 run/review ID；不宣称跨刷新永久复用。
解析 detail.code，保留 409/422/5xx 的失败语义。成功后刷新 authoritative structure
和队列，刷新失败不会被误报成决定未提交；置信度和原文不因批准被更改。

### D-4 · P1：本地修改和“保存并继续”伪装成持久化/重算

原 inline speaker 编辑只改页面数据，保存按钮没有实际 correction API；成功提示
却声称已保存、正在重算。最后一条 review 完成也不能等同生成完成。

修复：停用无后端的 inline 修改，确认/改派只走正式 accept；“继续生成”仅在同项目
ADAPT/PENDING 且无未决 review 时启用，显式调用 resume，显示 202 只是接受执行。
移除旧的“保存修正/影响范围”假预览，防止模态框与真实请求含义冲突。

### D-5 · P1：Drawer results 请求循环

原 effect 依赖整个 currentRun 对象，loadRunResults 又更新 currentRun，每次响应都
可触发下一次请求。修复为依赖 runId/phase/status，报告直接来自响应式 Store，而非
另一份过期 local issues。浏览器测试限制固定状态下 results 请求次数，防止回归。

### D-6 · P1：旧数据和旧异步请求串到新项目/复核后状态

原切换项目、运行或读取失败时会保留旧 source/run/results；旧请求与 poll 回调可
覆盖新页面。修复引入 workspace epoch，切换时清理状态和 loading，丢弃切换前的
结果、结构、spans、队列、启动/恢复/状态请求和轮询。accept/resume 成功也使先前
读请求失效，防止把 ADAPT/PENDING 回退到旧 WAITING_REVIEW 或恢复失效产物。
结果读取失败清空旧产物并展示错误，不把真实 500 当作“尚未就绪”。
这些回归覆盖明确的异步交错，不是任意并发、服务端调度领取安全或后台恢复证明。

### D-7 · P2：合法 null 结果被误当加载失败

Compare 原要求 validation 必须非空；C 可以在 screenplay/rolebooks 已有而 validation
未生成时返回 null。修复允许展示已有剧本和证据，明确“校验报告尚未就绪”，不显示
通过。空结果显示未就绪；缺少 confidence 显示未提供而非填 1.0；rolebook 的
零基 scene_order 转成一基展示编号，不出现“场景 0”。

### D-8 · P1/P2：工程门禁和前端假能力

原 npm audit：32 vulnerabilities（29 moderate、2 high、1 critical）。恢复 main/recovery
的 Vite 8 / Vitest 4 / Router 7 工程链，移除无使用的 P1 TipTap，重新生成唯一 lockfile
并 npm ci；最终 npm audit 为 0。原 smoke 仍访问旧静态路由，已改用参数化项目路径
和合成项目响应；清理 lint unused 警告。保留版权素材与 .workbuddy 的 ignore 防线，
不让旧分支快照抹掉 main 的保护规则。

真实模式删除项目、无接口的合并/拆分场景和重试失败阶段禁用；不会对未调用后端的
操作给成功凭证。角色本未就绪时导出不会悄悄回退为整份剧本，UI 接收全部角色本
候选。Word 明示 HTML .doc；JSON 明示页面 ViewModel，不冒充 DOCX/canonical artifact。

## 3. 验证结果与边界

环境：Python 3.13.5、Node 25.9.0；远端 CI 配置为 Node 24，远端状态未独立查询。

| 门禁 | 本地结果 |
|---|---|
| 原 D baseline Vitest / build / lint | 151 passed；build PASS；0 errors / 21 warnings |
| 修复后 Vitest | 186 passed / 13 files |
| production build | PASS；保留约 1.26 MB 大 chunk 警告 |
| ESLint | PASS / 0 errors / 0 warnings |
| Playwright Chromium | 4 passed：3 smoke + 1 runtime 浏览器路径 |
| 全量 Python | 482 passed / 16 skipped；1 上游 Starlette deprecation warning |
| Ruff / compileall / pip check | PASS |
| OpenAPI 生成 / 稳定性 | PASS；真实 app 导出，生成产物不漂移 |
| npm audit | 0 vulnerabilities |
| diff whitespace | PASS |

新增 `runtime-review.integration.test.ts` 16 项通过真实 client/service/store + fetch fixture
覆盖队列、nullable speaker、独立请求 ID、重试重放、lowercase envelope、版本后读
隔离、跨项目启动/恢复/状态隔离、失败清理和缺失角色本导出拒绝。
Compare 另覆盖 null validation 与实际请求失败。

合成 JSON：`apps/web/tests/fixtures/runtime.json`。Python 测试将同一数据送入真实 C 的
五个响应模型和 A 的引用、证据、角色本一致性 validators，不只用 TypeScript 自证。
Playwright 路由提供这些响应，验证导入→复核→显式 resume→null validation 对照。
**浏览器测试未连接真实后端；没有使用付费 Provider 或提交真实小说内容。**

## 4. 接收步骤与仍在范围外的工作

1. C 先接收 A 联合验收分支 `fc2821a` 的改派/decision_id 修复，经 PR #34 门禁进入
   main；不能只合并原 `c580323` 而漏掉已发现的修复。
2. D 审查本修复分支相对 A 联合验收基线的 frontend delta。可在确认后 fast-forward
   自己的分支，或由 A/D 创建依赖已闭合的集成 PR；本轮不强推 D 或直接合并 main。
3. 若 C/A 先合并，更新前端集成分支基线，重新跑 `npm ci`、lint/test/build/e2e、
   OpenAPI drift check、npm audit 与 Python 全量门禁，取得远端 CI 凭证再合并。
4. C/A 的后续唯一实现重点：把 resume 接到真实单场景 ADAPT→DERIVE→VERIFY 调度与
   原子结果发布；然后用真实 API 做同路径前端验收。当前 C resume 只是标记 RUNNING。
5. B PR #36/Issue #37 的重新签字独立等待。本轮不实现 VOICE_OVER、inner owner review、
   目标类型 profile 或新的 v0.2 模型，不修改现行保真规则。

尚未关闭：真实调度与发布、刷新后的 run/source discovery、远端 PR/CI 审批，以及既有
真实语义/整章质量门禁。SSE、P1 富文本、native DOCX、bundle 性能为后续事项。
当前结论为 FRONTEND_LOCAL_ACCEPTANCE_PASS / PRODUCTION_E2E_NOT_PROVEN。
