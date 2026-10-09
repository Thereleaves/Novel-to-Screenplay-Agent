# AI 交接 A 候选编排主线同步

更新时间：2026-10-09；Owner：A。

## 当前结论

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

完成异常边界修复分支的 PR 和 Reviewer/CI 门禁，同时核查 C 最新提交的领取版本、完整发布、
validation/run 绑定和最终状态四项方案；A 收到后定稿。没有 C 回执时不新增共享
字段或抢改 C storage/API。D 同步 main 并准备真后端用例，C 接通后再执行。

gh 已安装但未登录，本轮不能声称 PR 已创建或远端 CI 已通过；SSH 发布独立分支
不等于合并 main。原工作树用户未提交文件保持不变。

## 下一轮 A 任务

> 核对最新 main 和本分支。PR #39 已合并，完成异常边界修复 PR 的审查门禁，收到 C 四项方案后按
> 候选契约定稿；审计实际 HTTP resume 是否只调用一次、复核和版本变化是否阻止
> 发布、失败是否没有新半套结果、新 Session 是否读取同 run 三类产物。不扩大到
> 全章、ANALYZE 自动接线、v0.2 或通用队列；不改用户未提交文件或直接合并 main。
