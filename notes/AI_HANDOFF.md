# AI 交接 A 候选编排主线同步

更新时间：2026-10-14；Owner：A。

## 当前结论

最新执行入口：[C PR40 修复说明](handoffs/C_PR40_FIX_RECEIPT_2026-10-14.md)。
main@dea2f44 已包含 PR #41。C PR #40@52d6d14 经复审仍有测试串扰、发布校验不完整、
目标类型硬编码三项问题，本轮 A 代修；全量 564 passed / 16 skipped，Ruff、编译、
依赖检查通过。以下 2026-10-09 的候选阶段记录保留作历史，以本段与最新说明为准。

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

核对 PR #40 本轮代修提交与完整 CI，C 接收维护，D 连接真实测试后端执行验收。
本轮三个已复现问题关闭，其他集成验收不因此自动视为完成。

gh 已安装但未登录，本轮不能声称 PR 已创建或远端 CI 已通过；SSH 发布独立分支
不等于合并 main。原工作树用户未提交文件保持不变。

## 下一轮 A 任务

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
