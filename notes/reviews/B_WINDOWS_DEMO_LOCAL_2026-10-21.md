# B 本地 Windows 实机验收记录

日期：2026-10-21。执行人：B（杨佳昊）。对象：A 的中期 Demo（固定样例 + 测试 Provider）。
本记录只回答「在 B 这台 Windows 机器上能不能装起来、能不能连续跑三轮」，
不替代 A 在答辩电脑上的验收，也不改变各 owner 的长期分工。

## 一 版本与环境

- 基线：`main@a79ae91`（PR #45 合并后）
- 本轮补丁：`fix(acceptance): keep the shutdown drain alive on Windows`（见第四节）
  三轮实际的 `seed.json` 记的是改写提交作者时的临时 SHA `dd23f57`，推送用的提交为
  `a656cab`，两者代码树相同（`8376429`），只差作者邮箱
- 系统：Windows 11 专业版 10.0.26200
- Python 3.13.14（`.venv-demo`，`pip install -e '.[dev]'`，`pip check` 无冲突）
- Node 22.22.2 / npm 10.9.7；指南要求 Node 24，本机没有 24，`npm ci`、`npm run build`
  （含 `tsc --noEmit`）均通过，构建产物 1.26 MB chunk 提示与 A 的 Linux 记录一致
- Playwright 1.63.0 + Chromium 153 headless shell
- 后端每次启动新建隔离 workdir，未复用旧库；三轮均未出现端口占用

## 二 三轮全新启动

| 轮次 | workdir（`tests/acceptance/.run/`） | 浏览器 | 运行 | 停机 | 结论 |
| --- | --- | --- | --- | --- | --- |
| 1 | `20261021-142950-b1ac5c` | 7 passed / 0 failed | 17.0 秒 | all jobs settled，退出 0，端口释放 | 通过 |
| 2 | `20261021-143011-c2c085` | 7 passed / 0 failed | 16.4 秒 | all jobs settled，退出 0，端口释放 | 通过 |
| 3 | `20261021-143031-dc908b` | 7 passed / 0 failed | 15.7 秒 | all jobs settled，退出 0，端口释放 | 通过 |

三轮使用同一份代码，每轮 `seed.json` 记录的 `code_sha` 一致。
每轮跑的是 `npm run e2e:acceptance`（D01–D06 + A07），即指南里的同一条链路：
D01 复核前 409 与 RUNNING、D02 失败案例的安全错误与空结果、D03 刷新恢复同一份产物、
D04 项目切换不串数据、D05 校验报告为 null 不冒充通过、D06 无效 run 的 404 反馈、
A07 从真实 REVIEW 状态确认台词 → resume 202 → 生成完成 → 剧本/角色本/报告可读且刷新后不发散。
浏览器不替换任何业务响应。

另做人工核对：进入三个演示入口，中文全部正常显示，无缺字方框；剧本页的台词、
角色本、校验报告内容与固定样例一致。

## 三 与 A 的 Linux 记录的差异

| 项目 | A（Linux） | B（本机 Windows） |
| --- | --- | --- |
| 单轮耗时 | 47.9 / 48.7 / 50.9 秒 | 17.0 / 16.4 / 15.7 秒 |
| 停机 | 未记录问题 | 基线版本退出码 3、无 settled；打补丁后退出 0 |
| Node | 25.9.0（指南写 24） | 22.22.2 |

耗时差异来自机型与磁盘，不作为性能结论。

## 四 本轮发现

### 1 停机在 Windows 上走不到 drain（已修）

基线 `a79ae91` 上三轮浏览器结果同样是 7 项全过，但每轮停止时退出码为 3，
`[shutdown] waiting … / all jobs settled` 一句都不打印，只有 uvicorn 自己的
`Application shutdown complete`。也就是说「正常停止」这一栏在 Windows 上过不了。

原因在 uvicorn：`Server.capture_signals()` 在优雅收尾后会
`signal.raise_signal(captured_signal)` 把捕获到的信号重发一次。Linux 上重发的 SIGINT
会变成 `KeyboardInterrupt`，被 `main()` 的 `except` 接住，`finally` 里的 drain 已先执行；
Windows 上重发的 SIGINT/SIGBREAK 交给系统默认处理，进程直接结束，`finally` 里的
`drain_jobs()` 和 settled 提示都没机会跑。

补丁（`a656cab`，只动 `tests/acceptance/server.py` 的 `main()`）在 `asyncio.run(_serve())`
之前把这两个信号置为忽略，uvicorn 收尾时再重发就是空操作，drain 正常执行。
改完三轮均退出 0，`seed.json` 和 SQLite 都完整保留。

### 2 剧本页「场次目录」条目被裁掉一行（未修，交 D）

`apps/web/src/pages/ScreenplayPage.tsx:164` 的菜单项是两行标签（「第 N 场」+ 场景 heading），
但 antd `Menu` 的 item 高度固定 40px，第二行只露出一半，投影上会更难读。
建议给 items 加 `style={{ height: 'auto', lineHeight: 1.4, paddingTop: 4, paddingBottom: 4 }}`，
或在标签里把 heading 截断成单行。属展示问题，不影响生成与校验。

## 五 未覆盖

- 断网一轮、投影字号与现场环境
- 备用录像（A 已在 Linux 侧转码两份，正式录像仍按答辩节奏另录）
- 任意小说从导入到生成、真实模型质量、多章节
- 并发：三轮都是单任务串行，同项目并发发布的争用没有碰

## 六 证据

三轮的 `seed.json`、`backend.log`、`browser/e2e.log` 与 Playwright HTML 报告
保留在 `tests/acceptance/.run/<上表 workdir>/`（该目录被 `.gitignore` 忽略，
只在本机）。需要复核时打开 `browser/report/index.html`，附件里有请求记录与截图。
后续再重启后端不要传 `--workdir` 复用这三份，否则会覆盖本轮种子。
