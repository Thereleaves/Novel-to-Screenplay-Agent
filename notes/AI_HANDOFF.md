# AI 交接 A 候选编排主线同步

更新时间：2026-10-28；Owner：A。

## 当前结论

答辩准备已由用户确认完成，不再以等待 Windows 演练或 C/D 答辩交付为下一步。
当前开发基线为 `origin/main@082074b`；工作分支
`codex/a-analyze-integration-20261028`；实现提交 `df045ee` 已通过 SSH 推送到同名远端分支。
本轮复审及 Python/前端测试、lint/build/OpenAPI 一致性检查已通过。没有合并 main。
GitHub 连接器读取仓库仍返回 404，服务器 `gh auth status` 显示未登录，故 PR 尚未创建、
远端 CI 未验证。用户可从 GitHub 的 Compare & pull request 入口建立 PR（base=main）。

本轮补齐真实上传入口：`POST sources → POST runs/analyze → run_vs1a → 结构落盘`，
有台词复核项进入 REVIEW/WAITING_REVIEW，无复核项进入 ADAPT/PENDING，二者都不自动
调用 ADAPT；人工处理复核后显式 resume，复用已有单场景执行和原子结果发布链。
测试 Provider 只在测试中注入，生产仍使用配置的 DeepSeek Provider，没有假成功兜底。

- 单章、单场景边界；多章、多场景及角色/场景结构复核项不支持，明确 FAILED、无新结构。
- 分析快照与 checkpoint 在同一个数据库事务发布；版本文件不覆盖，失败回滚自建文件；
  旧 checkpoint 通过条件更新保护，不覆盖更新后的状态。
- `source_id` 是源文件存储身份，`document_id` 是解析段落身份。上传响应新增前者；
  结构快照新增可选 `source_id`，前端从快照恢复证据绑定，兼容旧 fixture。
  RunStatus / Domain 不变；OpenAPI 与生成的 TypeScript 同步更新。
- 前端等待 ANALYZE 完成才取结构，展示失败；ADAPT/PENDING 停止轮询，等待显式继续。
- 新增 HTTP 集成测试不预置结构或剧本，只替换 Provider，覆盖上传、复核阻挡、成功产物、
  错误脱敏、发布回滚/冲突、旧任务失效和停机取消。另有前端生命周期/证据恢复回归。
- 限制：进程内调度、单服务进程；不是持久队列。强制杀进程可能遗留 RUNNING 或孤儿文件，
  尚无自动恢复；不要宣称支持多 worker、任意长篇或完整 P0。
- 本轮未调用真实付费模型；真实素材质量、耗时与成本验收仍待安排。

本地验证（2026-10-28）：Python **592 passed / 16 skipped**（含新增上传链路 15 项）；
前端 **206 passed**；Chromium route 模拟回归 **7 passed**；Ruff、ESLint、TypeScript/
Vite build、compileall、pip check 通过。OpenAPI 导出与 TypeScript 类型已重生成。
浏览器 7 项是 route 模拟，不是本轮真实模型端到端验收。仍有既有构建大包提示与测试
弃用/组件警告，不作为失败；本轮未重新执行 Windows 演练、未查询新 CI。
发布复查：`npm audit --audit-level=high` 退出 0，但报告 Vitest / @vitest/mocker
测试工具链的 **2 项 moderate**，不是零漏洞；本次未升级依赖，后续单独更新并回归。

建议 PR 标题：`feat: connect uploaded source analysis to single-scene runtime`。
PR 摘要：真实上传至单场景分析落盘，复核/显式 resume 复用现有发布链；补齐源文件身份与
刷新后的证据读取；无 Domain 或数据库迁移；生产仅支持单进程、单章、单场景。
验证数值与非真实模型边界见上文，需等待 PR 的 Python/Web CI，不直接合并。

### 2026年10月21日历史记录

PR #44 已合并，Git 确认 main 为 `cf4619b`。C 的固定样例验收环境和 A 的启动/退出修复
已集成，不再等待 C/D 新交付。A 当前工作分支为 `codex/a-midterm-rehearsal-20261021`，
修复前端首次加载竞争并准备 Windows 本机答辩包；本轮变更仍为本地分支，未推送或合并。
最新操作入口为 [Windows Demo 指南](handoffs/MIDTERM_DEMO_WINDOWS_2026-10-21.md)，
动态结论以 [project_state](project_state.md) 的当前行动为准。
实际答辩电脑三轮验收仍待执行；Linux 自动录像只证明固定样例与测试 Provider 的工程链路。
最终代码 `20ad94d` 的 Linux 三轮验收均为 7 passed / 0 skipped、正常停机，
详见 [A 彩排验收记录](reviews/A_MIDTERM_REHEARSAL_2026-10-21.md)。

### 2026年10月16日历史记录

最新执行入口：[D PR42 修复交接](handoffs/D_PR42_FIX_RECEIPT_2026-10-16.md)。
main@785034e 已包含 PR #40/#41 及 C 的 A 代修结果。D PR #42@f3d3296 的
run URL 覆盖、迟到响应、验收弱断言、流量记录四项问题本轮由 A 代修：
前端 195 单测、6 条 route 模拟浏览器回归通过，lint/build/OpenAPI 零漂移通过。
真实 D01–D06 仍 BLOCKED，等待 C 的独立验收环境与种子；远端 CI 另行核对。
以下候选阶段记录保留作历史，不代表当前生产接线仍未实现。

PR #34 和 PR #38 已合入 main@62192b3，通过提交祖先关系核实。
A 候选编排已通过 PR #39 合入 main@4a1d6f2。
C 的生产调度、原子发布和报告绑定在该 main 基线上仍待接入。
合并后异常边界修复位于 `codex/a-scene-input-boundary-fix`：损坏结构/span
返回零调用 FAILED；无效 checkpoint 抛出安全 SingleSceneInputError，C 须条件化收尾。

新增接口为 `execute_single_scene()`、`SingleSceneCandidate` 和
`SingleSceneExecutionResult`。校验通过的 outcome 为 `READY_TO_PUBLISH`，
状态仍 VERIFY/RUNNING；不发布结果、不标记完成、不新增共享字段或 HTTP 类型。

## 已验证的内容

- A 候选含异常边界回归 48 项、主线 HTTP/SQLite 接缝 5 项，共 53 项 focused 通过。
- 修复后全量 Python：535 passed / 16 skipped；PR #39 基线为 532 passed / 16 skipped。
- PR #39 基线前端 186、Chromium 4、lint/build/OpenAPI/compileall/pip check 通过，audit 0；
  本轮仅修改 Agent 和文档，重新执行 Python 全量、Ruff 和 diff check 通过。
- C/D production、Domain、Prompt、DB schema 和 CI 相对 main 基线无变化。
- 接缝测试手动调用 A，证明输入兼容和无发布副作用，不证明生产 HTTP 自动调度。
- 浏览器仍是合成 route 测试，没有真实模型调用。

## 交接入口

- [最新状态](project_state.md)
- [候选契约](contracts/single_scene_execution_candidate_v0.1.md)
- [本轮主线同步与 C 四项回执模板](handoffs/A_SCENE_CANDIDATE_MAINLINE_2026-10-09.md)
- [可复制 PR 正文](handoffs/A_SCENE_CANDIDATE_PR_BODY_2026-10-09.md)

原 D 审计历史保留在 reviews/A_D_FRONTEND_AUDIT_2026-10-01.md，不继续把已关闭
的依赖漏洞或 PR #38 未合并当作当前阻挡。

## 唯一 Next Action

为已推送的本轮上传到分析接线分支创建 PR、等待远端 CI；当前 API 授权不足，
可由用户在网页创建 PR，或在服务器完成 gh 登录后再继续自动操作。
合入后在独立测试项目使用获授权的一份单章单场景素材进行小预算真实 Provider 验收，
记录模型、输入规模、调用次数、耗时、复核项、三类结果和质量问题，再决定多场景扩展。
已有答辩 Demo 保留为回归基线；原工作树未提交文件不动。不要因本地测试通过声称远端
CI 已通过，也不要把 fake Provider 验收写成真实模型质量验证。

## 历史下一轮 A 任务

> 核对最新 main 和 PR #40。PR #39/#41 已合并，检查代修提交和远端 CI；
> 审计实际 HTTP resume 是否只调用一次、复核和版本变化是否阻止
> 发布、失败是否没有新半套结果、新 Session 是否读取同 run 三类产物。不扩大到
> 全章、ANALYZE 自动接线、v0.2 或通用队列；不改用户未提交文件或直接合并 main。

## 2026-10-14（D 侧追加）— run 定位修复与真实后端验收脚本已交付，矩阵 BLOCKED

执行入口：[D 侧验收报告](notes/acceptance/single-scene-2026-10-14/D_REPORT.md)，
分支 `codex/d-single-scene-acceptance-20261014`（基线 785034e，PR 待审核）。

- D1 前端门禁全过：lint 0/0、vitest 14 files / 190 passed、build PASS、npm audit 0、
  OpenAPI 零漂移（LF 归一后复核）、Node v22.22.3 / npm 10.9.8 / Python 3.13.13。
  既有 route 模拟 e2e 4 passed 单独标注，不充当真实后端凭证。
- D2 修复已实锤缺口（URL 无 run_id、currentRun 无持久化、刷新后 runId 为空）并交付
  最小方案：MainLayout 把 `?run=<runId>` 写入 URL，刷新后经真实 GET
  `/api/runs/{id}` 恢复并校验项目归属；无效/跨项目/404/网络失败均有明确提示并清
  URL，不盲回放。新增 4 条组件测试；无 shared contract change，OpenAPI 零漂移。
- 新增真实后端验收工具 `npm run e2e:acceptance`（6 用例 D01-D06，env 驱动、
  BLOCKED 语义）；修复 vitest 配置排除 `tests/e2e-acceptance/**`（否则误收集
  Playwright spec，修复后全量 190 passed）。
- 矩阵 D01-D06 全部 **BLOCKED**：C 的 `tests/acceptance/` 启动器/种子/fake Provider
  服务在 origin/main、远端分支、本地均未交付，本机 8000 无监听。解除条件=C 环境
  就绪回执（代码 SHA、启动命令、seed 清单、服务地址、成功/失败运行方式）；环境
  就绪后按 D_REPORT 第 8 节命令原样复跑补真实证据。
- 本轮无新增共享 API/字段；不直接合并 main，等待 A 复审。
