# D PR42 修复交接说明

执行人：A，按用户要求代修 D；日期：2026-10-16。修改基于 D 分支
`codex/d-single-scene-acceptance-20261014@f3d3296`，基线 main 为 `785034e`。
代码维护责任仍归 D。本次不修改后端、共享契约或数据库，也不代替真实联调验收。

## 已修复的问题

| 问题 | 修复 | 回归覆盖 |
| --- | --- | --- |
| URL 指定新 run 时，被内存中的旧 run 覆盖 | 仅在 URL 没有 run 参数时写回；显式 URL 优先，加载新 run 前清理旧结果和轮询 | 组件测试；剧本页和结构页的真实路由、真实 store 浏览器回归 |
| 离开页面后旧恢复请求仍跳回旧路径，或写入旧状态 | effect 清理时失效上下文；store 在提交响应或启动轮询前检查上下文和 workspaceEpoch，并核对项目/运行 ID | 卸载、原组件内切换 URL、迟到响应、跨项目响应测试 |
| 验收断言过弱，未读到真实数据也可能通过 | D01 核对 POST 202 和 RUNNING；D02 核对 FAILED、错误及空产物；D03 比较刷新前后三类产物并检查实际展示；D04 在同一 SPA 切项目；D05 要求真实 results 200 且 validation=null；D06 核对真实 404 和反馈 | 本轮验证缺种子/后端不可达不会误报 PASS；完整场景仍等 C 环境 |
| 流量证据为空或重复请求状态串位 | 按 `/api/` 路径捕获 Vite 代理请求，按请求对象关联响应，用例结束后序列化为附件 | 浏览器回归检查刷新前后同 URL 多次 GET 均独立保留状态 |

另修正带图标按钮的浏览器定位；删除验收自动重试，避免重复使用已消费的 D01 seed。
URL 恢复失败时只清除 run 参数，保留其他查询参数。

## 本轮验证

环境：Linux，Node 25.9.0，npm 11.19.0；远端 Node 24 CI 需单独确认。

| 命令或检查 | 结果 |
| --- | --- |
| `npm test` | 14 files / 195 passed |
| `npm run lint` | PASS |
| `npm run build` | PASS；既有大体积 chunk 警告仍在 |
| `npm run e2e` | 6 passed；均为 route 模拟回归，不是 C 真实后端验收 |
| `PYTHON=/path/to/.venv/bin/python npm run openapi:generate` 后检查生成文件差异 | 零漂移 |
| 不提供验收种子运行 `npm run e2e:acceptance` | 6 skipped，原因 BLOCKED；不是 6 passed |
| 提供测试项目/null-report ID，但后端不可达，单跑 D05 | 1 skipped，原因 BLOCKED；原先可误报 PASS 的路径已封住 |

新增 5 条单元/组件回归和 2 条浏览器回归。HTTP 记录器由真实浏览器请求事件覆盖，
但这些浏览器回归的响应由 route 模拟；不能将记录器测试当成 C 发布事务的证据。
本轮未改 Python 代码，未重跑后端全量测试，也未调用付费模型。

## C 需要交付什么

C 提供可独立启动的 test-only 后端、隔离数据库/产物目录、fake Provider 和 seed 清单。
不能以 pytest 内部 fixture 或真实模型密钥代替启动器。

种子必须区分以下用途，不能用同一个 RUNNING run 冒充所有场景：

- 主项目的 ADAPT/PENDING、无未决 review 的可消费 run：用于 D01。提供保持 RUNNING 的受控慢任务，以及释放、停止、重新播种方法。
- 主项目已完成的成功 run：用于 D03、D04，包含有台词的剧本、角色本及通过的校验报告。
- 主项目的 FAILED run：用于 D02，带安全错误且没有本次新发布的产物。
- 主项目的 validation=null run：用于 D05，其 results 接口必须实际返回 200。
- 第二项目已完成的成功 run：用于 D04，与主项目 run/产物 ID 不同。

种子清单同时附 project_id、run_id、source_id、scene_id、structure_artifact_id、
review_id、expected_speaker_id、预期状态、Provider 调用上限与代码 SHA。
run URL 恢复不等于 source discovery；刷新后的原文证据定位缺口仍需单独确认。

## D 接收与复跑步骤

1. 确认本地无未提交改动，再 fetch 并 fast-forward 接收本分支修复；不要强制覆盖本地工作。
2. 按 C README 启动后端，确认 `/health` 正常。前端默认在 5173，`/api` 代理到 8000。
3. 将下列占位值替换成 C 回执里的真实 ID。单独 `npm run dev` 可省略，Playwright 会启动前端。

```bash
cd apps/web
npm ci
export ACCEPTANCE_PROJECT_ID='主项目ID'
export ACCEPTANCE_RUN_ID='主项目待执行runID'
export ACCEPTANCE_COMPLETED_RUN_ID='主项目已完成runID'
export ACCEPTANCE_FAILED_RUN_ID='主项目失败runID'
export ACCEPTANCE_NULL_VALIDATION_RUN_ID='主项目null报告runID'
export ACCEPTANCE_SECOND_PROJECT_ID='第二项目ID'
export ACCEPTANCE_SECOND_RUN_ID='第二项目已完成runID'
npm run e2e:acceptance
```

4. 检查 `apps/web/playwright-acceptance-report/`。每例有 `http-traffic.json` 附件；D03 成功执行到截图步骤后有刷新前后截图。跳过用例可能只有空流量，不能作为通过证据。
5. D01 会消费 pending seed；复跑前按 C 方法重新播种。测试后先停止/等待后台任务，再清理验收目录。
6. 把真实请求、截图、执行 SHA、退出码和数量摘要补到 `D_REPORT.md` / `CASE_MATRIX.md`，由 A 复核。

若后端改用其他端口，`ACCEPTANCE_API_URL` 的预检地址与 Vite `/api` 代理必须同步，
只改环境变量不会自动改变浏览器代理。

## 不得提前勾选的验收项

D01–D06 目前仍为 **BLOCKED**。脚本六例不是原验收矩阵所有变体的完整覆盖：

- D04 当前脚本验证 SPA 切项目，但没有制造“旧请求晚于新请求返回”。C 提供受控延迟条件后，D 还须补该场景证据。
- D05 自动化覆盖 null 报告；关联异常的安全降级仍需 C 种子和响应证据。
- D06 自动化覆盖失效 run 404；运行中断网和 review 版本 409 后刷新、不盲重放仍需另补真实交互证据。

缺失配置、服务不可达时使用 BLOCKED；已配置的 seed 不存在、响应不符或页面断言失败则为 FAIL。
Playwright 因 skipped 返回 0 不代表验收 PASS。远端 CI 也必须绑定修复后的提交单独检查。
