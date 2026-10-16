# 验收矩阵 — C/D 单场景真实后端联调（2026-10-14）

基线：`785034eb9c4b1980dcc219256698bb9bdbe818b9`。本矩阵由双方各自维护自己的行；D 侧行（D01–D06）由 D 维护，C 侧行（C01–C12）以 C 的 `C_REPORT.md` 为准。状态取值：PASS / FAIL / BLOCKED / NOT_RUN。

## C 侧行（C01–C12）

由 C 在 `notes/acceptance/single-scene-2026-10-14/C_REPORT.md` 中汇总。D 引用其结论，不重复填写。

## D 侧行（D01–D06）

2026-10-16 更新：A 已修复 PR #42 的四项审计问题，前端 195 单测 / 6 条 route 模拟
浏览器回归通过；下列真实验收仍 BLOCKED。具体交接见
[D PR42 修复说明](../../handoffs/D_PR42_FIX_RECEIPT_2026-10-16.md)。

D 侧真实联调依赖 C 交付可独立启动的验收后端（`tests/acceptance/` + seed + test-only fake Provider，监听 8000）。截至 2026-10-14 本轮，`origin/main` 与远端分支均无该目录，本机无监听端口，故 D01–D06 全部 **BLOCKED**。前端侧脚本与 D2 运行定位修复已就绪（`npm run e2e:acceptance` 可复跑，环境就绪后注入环境变量即可执行）。

| ID | 场景与操作 | 预期结果 | 主责与证据 | 状态 |
| --- | --- | --- | --- | --- |
| D01 | 202 返回、后台仍在执行 | 页面显示运行中，不提前显示完成或伪造报告 | D：慢任务录像或连续截图（待环境）→ 脚本 D01 未执行 | **BLOCKED** |
| D02 | 后台失败 | 显示安全错误，不把旧结果当成本次新结果 | D：失败提示、results 响应（待环境）→ 脚本 D02 未执行 | **BLOCKED** |
| D03 | 成功后刷新/重新进入同一 run | 从真实 API 恢复三类结果及状态，ID 一致 | D：Playwright 报告的 before-refresh / after-refresh 截图附件及 HTTP 证据（待环境） | **BLOCKED** |
| D04 | 切换项目/运行时旧请求较慢 | 旧响应不污染新页面 | D：脚本已改 SPA 切项目；尚需 C 受控延迟条件补旧响应迟到场景 | **BLOCKED** |
| D05 | validation=null 或关联异常 | 不显示校验通过，不伪造/替换报告 | D：受控测试与页面提示（待环境）；脚本 D05 未执行 | **BLOCKED** |
| D06 | 实际 API 不可达、404 或版本 409 | 有错误反馈，冲突后刷新版本，不盲重放 | D：脚本目前覆盖 404；运行中断网和 review 409 需另补真实交互证据 | **BLOCKED** |

### BLOCKED 依赖与解除条件

- 依赖（负责人：C）：环境就绪回执，包含代码 SHA、`tests/acceptance/` 启动命令（真实 FastAPI app + resume 路由 + 后台任务 + 隔离 SQLite/产物目录 + test-only fake Provider，不读密钥不回退真实模型）、完整 seed 清单（project_id / target_format / run_id / source_id / scene_id / structure_artifact_id / review_id / expected_speaker_id / 场景名 / 预期 outcome / 调用上限）、服务地址（8000）、success / slow / failure / bad-quote 四情形选择方式、停止与重启说明。
- 解除条件：C 环境就绪回执后，在 `apps/web` 下按 `environment.md` 注入环境变量执行 `npm run e2e:acceptance`（6 用例），D01–D06 依据真实 HTTP 结果重判 PASS/FAIL，并补齐 D03 刷新前后截图证据。
- D 侧已交付真实后端脚本入口、独立配置和材料。A 本轮修复及新增回归不能替代上述真实矩阵；D05 关联异常同样仍需补证，不能仅凭 null 用例关闭整行。
