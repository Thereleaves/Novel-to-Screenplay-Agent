# C PR43 审计与 A 接手记录

审计日期：2026-10-21。C 分支 `codex/c-single-scene-acceptance-20261014`，
PR #43 初审 head `88f22b7a36f9550aff7b89de61959e5860819fe3`；基线 main `9dd540b`。
审计期间 C 追加 `d36de90efb0a75d62d0ae0a3760da31e06cdeacf`，仅修改关闭按钮测试定位，
A 已快进纳入该提交并保留 C 的实现；以下后端发现对最新 head 仍适用。
A 在独立分支 `codex/a-midterm-demo-20261021` 修复，不改 C 分支或 main。

结论：C 已交付可独立运行的 multi 验收环境和六个种子，A 可接手后续 Demo。
原始提交存在启动与退出可靠性问题，不建议不带修复直接作为演示冻结版本。
以下修复属于测试启动器、浏览器验收和本地开发依赖，没有生产 API/Domain 共享契约变更。

## 一 发现与处理

| 严重度 | 原始问题与复现 | A 处理 |
| --- | --- | --- |
| P1 | 新目录启动 `--profile single` 在种子插入时报 `no such table: projects`；建表晚于播种 | 在 single 播种前建表，增加成功/Provider 失败/bad quote 三种真实 HTTP 回归 |
| P1 | multi pending run 阻塞时 Ctrl+C，drain 超时后仍退出 0，遗留 RUNNING | 退出前释放测试闸门，drain 超时退出 1；测试停机收尾、重启保留和超时非零 |
| P2 | 自动释放计时从 Provider 构造开始，点击生成前闸门可能已开；自动释放仍报告 false | 首次生成调用启动计时，释放状态取自实际事件，增加延迟点击回归 |
| P2 | 同 workdir 可误用不同 profile/scenario，或 DB 丢失后继续复用 manifest | 对 profile/scenario、路径、DB、产物目录和无 manifest 残留目录做校验，不覆盖旧数据 |
| P2 | 文档误写五个 run、全新 ID、调用总数始终不超过 1 | 改为六个 run、隔离库复用固定 ID；说明累计计数与共享一次性闸门 |
| P2 | 旧前端模拟测试关闭按钮同时匹配 modal/drawer，存在间歇失败 | C 在 d36de90 限定运行状态 dialog；A 保留该修复并补充等待 modal 隐藏 |
| P2 | 真实浏览器失败后生成的 trace 报告 JS 被 `eslint .` 当作源码扫描 | 仅排除三类 Playwright 生成目录，业务源码和测试源码仍参与 lint |

此外，测试进程禁用 dotenv 加载并明确将 Provider 密钥置空；仍由测试工厂提供固定输出，
不使用真实模型。`started_at` 改为稳定的进程启动时间，而非每次查询时间。
本轮 npm audit 对旧 Vite 8.3.2 报出高危告警，锁文件更新至 8.3.5 及其依赖，
干净安装后的依赖审计为 0 vulnerabilities；未升级其他无关主版本。

## 二 验收证据与口径

C 原始 head 在本环境全量 pytest 为 564 passed / 16 skipped，原有六项真实浏览器用例
通过。这说明 multi 联调可用，不会自动覆盖 single 首次启动和进程退出边界。

A 新增十项进程级回归，覆盖首次启动、真实复核阻挡、成功/失败无产物、延后计时、
停机释放、超时失败、重启保留和错误目录拒绝。A07 真实浏览器用例从 REVIEW 出发，
验证 409 → accept 200 → resume 202（响应 RUNNING）→ COMPLETED → 三类结果 → 刷新一致；
持续 RUNNING 的界面状态由 D01 受控慢任务单独验证。
浏览器请求不使用 `page.route` 伪造业务响应。

最终本地结果（Linux，Python 3.13.5，Node 25.9.0；远端 CI 的 Node 24 仍待核实）：

| 检查 | 结果 |
| --- | --- |
| `python -m pytest -o addopts='' -q` | 574 passed / 16 skipped；含新增 10 项启动器回归 |
| `python -m ruff check .` | PASS |
| `python -m compileall -q apps packages scripts tests` / `python -m pip check` | PASS |
| OpenAPI 导出与已提交 JSON 比对 | 零差异 |
| 干净 `npm ci --ignore-scripts` | 成功，0 vulnerabilities |
| `npm test` | 14 文件 / 195 tests passed |
| `npm run lint` / `npm run build` | PASS；构建仍有大 chunk 提示，未将其隐藏 |
| `npm run e2e -- --repeat-each=3 --workers=2` | 18 passed，包含 C 最新 d36de90 的定位修复 |
| 全新 multi 种子 `npm run e2e:acceptance`（8 个变量齐全） | 最终 7 passed / 0 skipped；单任务串行前置条件见下节 |
| `git diff --check` | PASS |

新增进程级测试依赖 POSIX SIGINT，Windows 会明确 skip；Windows 停机/彩排仍须
实机执行，不能拿 Linux 的通过数冒充 Windows 结果。其他既有 16 skipped 不计 PASS。
真实浏览器报告位于 `apps/web/playwright-acceptance-report/index.html`，A07 附件含
实际产物 bundle JSON 和角色本截图；运行报告是本地生成文件，不纳入源码提交。

### C 历史报告的解释

`notes/acceptance/single-scene-2026-10-14/C_REPORT.md` 中“13 failed 且退出码 0”
不能作为全量测试通过的证明；分组重跑通过也不能单独证明全部失败仅由环境引起。
保留历史原文，但本轮以 A 实际复跑为准，不追认未经完整失败日志验证的根因。

六个终态/初态种子中，completed/failed 在播种阶段调用执行/发布函数生成；其结果读取
证明投影和展示，不等于经 HTTP 实时派发。A07 单独补足后者。既有 pytest 的故障注入
不记作新一轮 HTTP C08 注入通过；D04 延迟旧响应和 D06 断网等未新增的扩展场景也不
写作本轮真实浏览器覆盖。

## 三 合并与后续

### 尚未修复的同项目并发发布限制

一轮追加验收中，D01 的 pending job 尚未收尾，A07 又发起 review job；共用闸门
释放后同时发布，后端日志出现 `FileExistsError`，review run 收尾为
`FAILED / SINGLE_SCENE_EXECUTION_FAILED`，pending run 成功。
`publish_candidate` 在各自事务中按已有索引分配下一版本，再独占创建同名文件，
两个 run 可争用同一项目版本。这是现有生产发布边界，不是 Vite 更新引起的前端错误。

本轮不扩展为同项目并发生成治理：Demo 只消费一个 review run；验收 D01 在断言
RUNNING 后释放并等待完成，再进入 A07。此调整是明确单任务验收前置条件，
不是证明并发缺陷已修复。失败证据保留在本地隔离目录
`tests/acceptance/.run/20261021-090908-7488a7`；后续开放同项目多任务前须单独修复
版本分配与冲突处理，并补确定性并发回归。未向组员自动发送 issue。

Git SSH 已能读取 PR head，但当前 GitHub API 权限未能核实远端 checks/reviews，
本地通过不能替代 PR 门禁。未执行合并、未改写 C 远端分支。

后续提交状态：A 修复 `730bdf5` 已通过 SSH 推送至
`codex/a-midterm-demo-20261021`，远端已核对。再次查询 PR 和 workflow 接口仍返回
404，`gh auth status` 显示未登录，故未创建 A 集成 PR、未核实 CI。
仓库工作流仅监听 PR 和 main push，需先创建 A → main 的 PR 才能触发本次 PR 检查。
可粘贴正文见 `notes/handoffs/A_MIDTERM_DEMO_PR_BODY_2026-10-21.md`。

A 接管剩余 Demo 工作，使用本轮修复分支与
`notes/handoffs/MIDTERM_DEMO_RUNBOOK_2026-10-21.md` 准备演示。
后续需核对最终分支 CI/评审后集成，再由 A 在实际答辩电脑连续三轮重跑、录制备用视频。
B、D 无新增必做交付；无需继续等待 C 提供第二套相同环境。
