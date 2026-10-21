# AI 交接 A 候选编排主线同步

更新时间：2026-10-21；Owner：A。

## 当前结论

PR #44/#45 已合并，Git 确认 main 为 `a79ae91`，文件内容与已验收的 PR45 head `b2473e8`
完全一致。C 的固定样例验收环境、A 的启动/退出和首次加载修复、Windows 启动脚本均已集成，
不再等待 C/D 新交付。当前 `codex/a-windows-demo-handoff-20261021` 仅同步合并后的文档，
不新增业务代码或重新开启开发；文档修订本地保存，未推送。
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

在 Windows 答辩电脑安装依赖、全新重置连续演示三轮并录制备用视频。
不得把自动验收录像标为 Windows 实机通过。A/Codex 当前无 Windows 电脑访问通道，
需要用户执行指南中的本机命令并交回版本、结果与错误信息。

PR45 两项 CI 通过来自用户截图，合并由 Git 核实；未独立查询合并后的 main push CI。
原工作树用户未提交文件保持不变，不扩展同项目并发发布、任意小说上传或完整 P0。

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
