# A 单场景候选编排主线同步 PR 正文

建议标题：feat(agent): integrate verified single-scene candidates on current main

## 内容

基于 `main@62192b3`（已包含 PR #34 和 PR #38），移植 A 单场景
`execute_single_scene()` 及类型化返回模型，补 5 项真实 HTTP/SQLite 接缝测试。
入口完成 ADAPT → DERIVE → VERIFY，只返回可发布候选包，不执行调度或持久化。

- checkpoint 与 canonical PENDING 双门禁；精确结构版本标签匹配。
- 输入 snapshot；一个逻辑 Provider 调用并拒绝第二次调用。
- 严格规范化，所有实际说话角色的确定性角色本，汇总校验报告。
- 失败无候选包，安全错误无原文或 exception 内容，取消传播。
- 成功仍 VERIFY/RUNNING，不虚构新 artifact 指针或 COMPLETED。
- 旧 QUOTE 空白容差、confidence 和非人物台词 ACTION/null 规则保持不变。

## 所有权与契约

生产差异仅为 `packages/agent/`。C/D production、Domain、Prompt、DB schema、
Phase/Task、AgentState 和 OpenAPI 均未修改。C 的并发 claim、原子发布、报告绑定
和发布后状态须单独确认并在 C 接入 PR 中实现，不将本候选 PR 作为生产闭环。

原提交 6004aa9/ac3f035 移植为 8290fcc/242e597；接缝测试提交 f419e4c。
交接见 `notes/handoffs/A_SCENE_CANDIDATE_MAINLINE_2026-10-09.md`。

## 验证

- 主线基线：482 passed / 16 skipped。
- A 候选：45；新接缝：5；完整 Python：532 passed / 16 skipped。
- 前端：186；Chromium：4；lint/build/OpenAPI/Ruff/compileall/pip check 通过。
- npm audit：0 vulnerabilities；diff 检查通过。
- 无付费模型请求。接缝测试显式调用 A，不证明 HTTP 自动执行或事务发布。
- 浏览器测试为合成 route 响应，不是 D 的真后端浏览器验收。
- Node 本地 25.9.0，CI 24；已知大 chunk、Starlette/AnyIO、Ant Design 提示不阻挡本地门禁。

## Reviewer 检查

- [ ] 最新 SHA 的远端 Python/Web CI 已通过。
- [ ] 确认 A 入口参数和三种 outcome，候选不被误当已发布结果。
- [ ] C 四项接入提案另行回执；本 PR 不擅自定稿共享字段或存储实现。
- [ ] 确认单场景范围、不绕过复核、不静默截断多场景、不虚构模型质量通过。
- [ ] 无 C/D owner 实现变更或 native DOCX、SSE、v0.2 等范围扩展。
