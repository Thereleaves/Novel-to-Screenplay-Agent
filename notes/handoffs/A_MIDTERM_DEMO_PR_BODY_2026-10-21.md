# A 中期 Demo 集成 PR 提交说明

目标分支：`main`。来源分支：`codex/a-midterm-demo-20261021`。

建议标题：`fix: integrate C acceptance delivery for single-run midterm demo`

下方“概要”起可直接粘贴到 PR 正文。本分支已包含 C PR #43 至 `d36de90` 的交付，
加上 A 修复 `730bdf5`，不是仅含一个独立补丁的分支。无需先单独合并未带 A 修复的
PR #43；对 C 原 PR 的关闭或其他处理由维护者在集成后决定，本轮不自动操作它。

## 概要

接收 C 的独立验收服务和六个种子，补齐固定单场景中期 Demo 的运行可靠性与浏览器证据。
保持 C 原分支和 main 不变；本 PR 通过检查与评审后再合并。

- 修复 single profile 首次启动缺少建表的问题。
- 慢任务从首次生成开始计时；停止 multi 服务时先释放闸门，收尾超时返回非零退出码。
- 拒绝不同 profile/scenario、缺失数据或迁移路径的旧目录误复用，不覆盖旧结果。
- 添加十项进程级回归和 A07 真实浏览器复核到发布、结果读取及刷新恢复测试。
- 保留 C 最新关闭按钮定位修复；补 modal 隐藏等待，排除 Playwright 生成报告的 lint 扫描。
- 更新 Vite 补丁版锁文件，整理审计记录和 Demo 启动手册。

无生产 API、Domain 或 OpenAPI 共享契约变更；不调用真实付费模型。

## 已完成的本地验证

以下为修复代码在 Linux / Python 3.13.5 / Node 25.9.0 的验证，不能替代 GitHub CI
使用 Node 24 的检查。本轮提交说明更新仅涉及文档，没有重新宣称执行一次全量测试。

- Python：574 passed / 16 skipped，包括新增十项回归。
- 前端：195 单测通过；模拟浏览器用例连续三轮共 18 项通过。
- 真实 HTTP 浏览器验收：全新种子，7 passed / 0 skipped，不伪造业务响应。
- Ruff、lint、build、compileall、pip check、OpenAPI 零差异检查通过。
- 干净依赖安装通过，依赖审计 0 vulnerabilities。

新增进程级测试使用 POSIX 信号，Windows 会明确跳过；答辩电脑仍需实测。
构建仍有大 chunk 提示，不影响本轮构建通过，但未声称已完成前端性能优化。

## 已知边界

本次只验收固定样例、测试 Provider、单任务的工程闭环，不声称任意小说上传后自动生成、
完整 P0 或真实模型质量已验收。

**同项目多任务并发发布仍有版本争用问题。** 已复现一条任务成功，另一条因
`FileExistsError` 安全失败。本 PR 没有修复该生产并发边界；D01 收尾后才执行 A07，
正式演示仅消费一个 review run。开放同项目并发前需单独治理并增加确定性回归。

## 合并前检查

- [ ] 本 PR 最新提交的 Python、Web CI 均通过。
- [ ] Reviewer 确认测试启动器修复和单任务 Demo 边界。
- [ ] 核对无意外共享契约或生产接口变更。
- [ ] 确认已知并发限制不被当作已解决能力宣传。

合并后由 A 完成答辩电脑三轮全新种子彩排、屏幕/端口检查和备用录像；不再等待 B/D 新交付。

材料：`notes/reviews/C_PR43_A_TAKEOVER_2026-10-21.md`、
`notes/handoffs/MIDTERM_DEMO_RUNBOOK_2026-10-21.md`、`tests/acceptance/README.md`。
