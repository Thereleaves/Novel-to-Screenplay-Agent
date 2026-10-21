# Windows 中期 Demo 操作指南

日期：2026-10-21。执行人：A。答辩电脑直接运行前端和后端，不依赖远程服务器或端口转发。
本机展示固定样例的人工复核、后台生成、校验、持久化和刷新恢复；使用测试 Provider，不需要模型密钥。
Linux 自动验收不替代本指南末尾的 Windows 实机验收。

## 一 提前安装并记录版本

准备 Git、Python 3.13、Node.js 24，以及 Chrome 或 Edge。软件和依赖安装在答辩前联网完成。
PR #45 已合并，演示业务代码基线为 `main@a79ae91c32cbf66620c9847a61cd0a4b43f72c9d`，
与此前通过三轮验收的 PR head 文件内容完全一致。使用该 main 版本的完整仓库或 A 提供的本轮源码 ZIP，
无需再次寻找、合并 A/C 的旧分支。本指南的后续修订只调整文档，不改变这套业务代码。
ZIP 解压到独立目录（不要覆盖已有工作区），确认目录内有 `pyproject.toml`、`apps`、`tests`、`scripts`。
源码包不含 Python/Node 运行时及依赖，不是免安装程序。
使用已有可信 GitHub 登录方式拉取，不复制服务器 SSH 私钥或任何模型密钥。

若使用 Git 且电脑上尚无仓库，可在空闲目录执行以下命令；若目标目录已存在则停止，
不要覆盖已有文件。使用 ZIP 的同学跳过这一段。

```powershell
git clone https://github.com/Thereleaves/Novel-to-Screenplay-Agent.git
Set-Location Novel-to-Screenplay-Agent
git switch --detach a79ae91c32cbf66620c9847a61cd0a4b43f72c9d
```

detached HEAD 用于固定演示版本，不在此目录继续功能开发。后续需要更新演示版本时由 A 统一确认。

以下命令在 Windows PowerShell、仓库根目录执行。路径用实际下载位置替换：

```powershell
Set-Location 'C:\Projects\Novel-to-Screenplay-Agent'
if (Test-Path .git) { git status --short; git log -1 --oneline }
py -3.13 --version
node --version
npm.cmd --version
py -3.13 -m venv .venv-demo
.\.venv-demo\Scripts\python.exe -m pip install -e '.[dev]'
.\.venv-demo\Scripts\python.exe -m pip check
Push-Location apps\web
npm.cmd ci
npm.cmd run build
Pop-Location
```

每一步成功再继续。记录提交 SHA、Python/Node 版本、安装及构建结果。不必激活虚拟环境；
使用 `npm.cmd` 避免 PowerShell 的 `npm.ps1` 执行策略问题，不需要全局放开脚本策略。
不要把 Linux 的 `.venv` 或 `node_modules` 复制到 Windows 使用。
本项目 Python 依赖尚无完整锁文件，Windows 安装后必须完成下面的实机验收，不能仅凭安装成功冻结版本。
ZIP 不含 `.git`，后端可能显示 `code_sha=unknown`；用源码包文件名中的提交 SHA 关联版本，
同时记录 `Get-FileHash '<源码 ZIP 的实际路径>' -Algorithm SHA256`，不要伪称运行时自动识别到了提交。

## 二 每轮全新启动

1. 双击 `scripts\demo\start-backend.cmd`。等待服务启动，记下打印的 workdir 和 seed.json。
   每次启动创建新的隔离数据库，不会覆盖旧结果。访问 `http://127.0.0.1:8000/health` 确认健康。
2. 双击 `scripts\demo\start-web.cmd`。等待显示端口 5173 的本地地址。
3. 打开下面的实时演示入口。两个命令窗口均保持打开。

| 用途 | 本地地址 |
| --- | --- |
| 从待复核开始实时生成 | `http://localhost:5173/projects/proj_acc/structure?run=run%3Aacc%3Areview` |
| 独立失败案例 | `http://localhost:5173/projects/proj_acc/screenplay?run=run%3Aacc%3Afailed` |
| 已完成结果备用查看 | `http://localhost:5173/projects/proj_acc/screenplay?run=run%3Aacc%3Acompleted` |

本机方案不需要公网 IP、服务器密码或模型 API Key。不要开放 8000/5173 到公网，
测试辅助端点没有鉴权。若系统询问防火墙权限，不必为了 localhost 演示开放公用网络。

## 三 三至五分钟演示

1. 开场说明：“这是固定单场景的工程闭环演示，模型用测试替身；接口、复核、执行、数据库和结果文件真实运行。”
2. 对照本轮 workdir 下 `src\proj_acc\normalized.txt`，查看结构与待复核台词。
3. 展示“继续生成”被复核条件阻挡；进入“评审 (D2)”，确认待复核台词。
4. 点击“继续生成”并确认“继续执行”，展示运行中状态，等待完成。
   启动脚本设置首次 Provider 调用后约三秒释放测试闸门；202 是接受请求，不是成功结果。
5. 查看校验报告、完整剧本、角色本；刷新后仍能读取同一运行的结果。
6. 打开独立失败案例，展示失败原因与空结果。说明它在启动播种时执行过失败链路，
   不是刚才成功运行的重试，也不是现场新触发的失败。

只执行一个实时 review 任务，不并发操作同项目另一个运行。并发发布版本争用尚未解决。
不展示未验收的任意小说导入全流程；不把固定输出说成真实模型质量证明。
页面上的导出按钮不属于本轮已验收流程，不安排现场导出操作。

## 四 停止和重跑

在后端窗口按一次 Ctrl+C，等待 `all jobs settled` 和退出码 0；前端窗口也按 Ctrl+C。
前端若提示是否终止批处理，输入 Y。不要直接关后端窗口或强杀进程。
非零退出、超时或遗留 RUNNING 算失败：保留旧目录诊断，不用旧种子证明新一轮成功。

下一轮重新启动两个脚本，刷新或重新打开实时入口。不要给后端传旧 `--workdir`，
不要删除数据库来“复位”。固定 run ID 会在新的独立数据库中复用，这是预期行为。

## 五 Windows 实机验收记录

以下表格由 A 在答辩电脑填写，目前均待执行。每轮必须使用新种子，自动测试不得与现场流程共用一轮。

| 轮次 | 提交 SHA 和 seed 路径 | 复核阻挡 | 生成及三类结果 | 刷新一致 | 中文与投影 | 正常停止 | 结论 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 待填写 | 待执行 | 待执行 | 待执行 | 待执行 | 待执行 | 待验收 |
| 2 | 待填写 | 待执行 | 待执行 | 待执行 | 待执行 | 待执行 | 待验收 |
| 3 | 待填写 | 待执行 | 待执行 | 待执行 | 待执行 | 待执行 | 待验收 |

安装完后可临时断开网络再做一轮现场路径，确认无需下载依赖或调用外部模型。
保留成功与失败案例的录像、关键截图、seed.json、提交 SHA 和异常日志；录像应标明固定样例/测试 Provider。
服务器上的自动验收短录像可以做技术证据，但不能冒充 Windows 录屏或完整答辩讲解。

## 六 常见问题与交回材料

- 端口占用：不要随意结束未知进程。先检查此前启动的 Demo 窗口是否仍在运行，正常退出后再试。
  前端使用 strictPort，不会悄悄切换到 5174。后端启动失败时不要使用碰巧能访问的旧服务。
- 页面无数据或按钮未出现：核对后端健康、URL、是否为本轮实例，并保留截图与浏览器控制台错误。
- 安装失败：保留首个报错、完整命令、Python/Node 版本；不要自行换无关主版本或跳过构建错误。
- 中文显示或投影不清楚：提前调整浏览器缩放和窗口尺寸，重新检查角色本与校验报告是否完整可见。
- 演示故障：明确告知切换到同版本备用录像；已有 completed 页面只能展示结果，不称为现场生成成功。

交回 A/Codex：三轮表格、`git log -1 --oneline`、版本信息、失败命令和日志、对应 seed 路径与截图。
不要发送 `.env`、访问令牌、SSH 私钥或包含凭证的终端输出。
