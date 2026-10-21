# A 中期 Demo 彩排验收记录

日期：2026-10-21。负责人：A。部署目标：Windows 答辩电脑本地运行。
本报告记录 Linux 工程验收与 Windows 准备材料，不将服务器通过结果视为 Windows 实机通过。

## 一 版本范围

- PR #44 已由用户合并，Git 核实 `main@cf4619bc087e6c2b0096486307fa238c4e852a11`。
  PR44 两项 CI 通过来自用户截图；未独立核实 main push CI。
- 后续集成：`codex/a-midterm-rehearsal-20261021` 已推送并经 PR #45 合并，
  Git 核实 main 为 `a79ae91c32cbf66620c9847a61cd0a4b43f72c9d`，与 PR head `b2473e8` 零文件差异。
  PR45 两项 CI 通过来自用户截图；Windows 实机验收仍未完成。
- 录像配置提交 `9e0ea5d`；首次加载修复提交 `eb0949d`；最终前端代码提交
  `20ad94d162784b05d963b906bbf8733d9b1146ae`。后续交付提交仅增加启动脚本、文档与忽略规则。
- C 最新提交 `1ea24e3` 的实际依赖与 main 已锁定的 Vite 8.3.5 一致，仅版本声明下限不同；
  A 已将 package.json 和 lock 根声明同步为 `^8.3.5`，未重合并旧 C 分支。

原始工作区的用户未提交内容保持不变。本轮在独立 worktree 执行，不调用真实大模型。

## 二 发现和修复

最初在 `9e0ea5d` 上第一轮 7 项通过，第二轮 6 项通过、D01 失败：
直接进入 structure URL 后页面显示“该功能暂未接通后端”，找不到“继续生成”。
失败证据保留在 `tests/acceptance/.run/midterm-rehearsal-20261021/round-2/browser/`。

根因是项目资料请求和运行恢复共用 workspaceEpoch：URL 中的 run 先恢复时改变 epoch，
迟到的项目资料被丢弃；页面因资料仍为空再次 loadProject，又清掉刚恢复的 run。
修复为项目资料独立请求序号；同项目 run 已恢复时不清空运行或停止轮询；真正切换项目
仍清空旧运行，旧项目响应和错误不能覆盖新项目。成功读取结构后清除两类 NotAvailable 标记。
新增五项 store 回归和一项确定性延迟项目资料的浏览器模拟测试。

录像检查同时发现剧本和角色本页面写死的生成日期、修订说明、作者和 100% 台词覆盖率。
现只显示实际版本与实际台词数量；完成提示改为查看产物和校验报告，不把运行完成等同于全部校验通过。
真实浏览器测试检查这些无依据文案不再出现。

## 三 本地验证

环境：Linux，Python 3.13.5，Node 25.9.0。Windows 指南使用与 CI 对齐的 Python 3.13 / Node 24。

| 检查 | 结果与范围 |
| --- | --- |
| 最终代码 `npm test` | 14 文件、200 项通过 |
| `npm run lint` / `npm run build` | 通过；仍有约 1.26 MB 大 chunk 提示 |
| `npm audit --package-lock-only` | 0 vulnerabilities；仅表示本次已知依赖审计结果 |
| 模拟浏览器 `npm run e2e -- --repeat-each=3 --workers=2` | eb0949d 对应代码 21 项通过，含延迟项目响应；与真实后端验收分开计数 |
| `pytest tests/test_acceptance_server.py -q` | 10 项进程级回归通过；未把此前全量 Python 574/16 记为本轮重跑 |
| `git diff --check` | 通过 |
| Windows CMD 启动脚本 | 静态检查；未在 Windows 执行 |

早期模拟测试的新拦截器误匹配了 `/src/api/` 模块，造成测试页面空白；已限定为 `/api/`
路径后完整重跑上述 21 项。该测试编写问题不与真实后端 D01 的业务状态竞争混为一谈。

## 四 最终同版本三轮真实后端验收

共同代码 SHA：`20ad94d162784b05d963b906bbf8733d9b1146ae`。
每轮新 multi 服务、新目录、新 SQLite 和产物文件；单 worker、零重试，八个 seed 变量齐全。
浏览器不伪造业务响应。D01 完成后再运行 A07，避免同项目并发发布。
录像底部标明 `TEST_ONLY`、固定样例、测试 Provider、真实 API 与存储。

证据根目录：`tests/acceptance/.run/midterm-rehearsal-20261021/`，目录未纳入 Git。

| 轮次目录 | 浏览器结果 | 运行时间 | 停机 |
| --- | --- | --- | --- |
| final-round-1 | 7 passed / 0 skipped | 47.9 秒 | all jobs settled，退出 0 |
| final-round-2 | 7 passed / 0 skipped | 48.7 秒 | all jobs settled，退出 0 |
| final-round-3 | 7 passed / 0 skipped | 50.9 秒 | all jobs settled，退出 0 |

三轮共 21 项全部通过；逐一核对 seed 的代码 SHA 相同、Playwright 最终状态 passed 且无失败项。

各轮 `backend/seed.json` 记录代码 SHA 和种子；`browser/report/index.html` 提供报告及附件；
`browser/test-results/` 保存原始 webm。A07 附件含三类产物 JSON、请求记录和角色本截图。
中途 `fixed-round-1/2` 在 eb0949d 上分别 7 项通过，但随后又修正角色本声明，
故不混入最终同版本三轮统计。最初失败记录也保留，不将失败轮改写为通过。

D01 验证 202 与持续 RUNNING；D02 验证预置失败的安全错误及空结果；D03/D04 验证刷新和项目切换；
D05 验证 null 校验报告不冒充通过；D06 验证无效运行反馈。A07 从真实 REVIEW 开始，
验证未复核时 409、确认后 accept 200、resume 202、最终完成及剧本/角色本/报告可读取并刷新恢复。

## 五 Windows 交付与剩余操作

操作入口：[Windows 中期 Demo 指南](../handoffs/MIDTERM_DEMO_WINDOWS_2026-10-21.md)。
启动脚本为 `scripts/demo/start-backend.cmd` 和 `scripts/demo/start-web.cmd`，
前者每次新建隔离种子并设置三秒测试闸门，后者仅监听 loopback 且端口占用时拒绝偷偷换端口。

`delivery/` 下两份 MP4 转码自 final-round-1 原始录像，内容未改写：

- `TEST_ONLY_Linux_A07_success_20ad94d.mp4`：12.52 秒，自动完成成功链路。
- `TEST_ONLY_Linux_D02_failure_20ad94d.mp4`：3.36 秒，读取独立失败案例。

它们不是三至五分钟讲解视频，不是 Windows 实机证据。正式备用录像仍需结合实际答辩节奏录制。
源码 ZIP 使用 Git 已提交文件导出，不含 `.git`、本地密钥、虚拟环境、node_modules 或运行数据库；
它不是免安装可执行包，安装说明与版本记录方法见 Windows 指南。

下一步：A 在 Windows 电脑执行三轮全新演示、断网运行检查、
中文与投影检查及正常停机，保存 SHA、seed.json 和截图/录像，再冻结答辩版本。无需新增 C/D 必做交付。

尚未解决的范围：同项目并发发布争用、任意小说从导入到生成的完整接线、真实模型质量、
多章节、完整 P0 和前端导出。测试服务不开放公网，不将上述范围说成已验收。
