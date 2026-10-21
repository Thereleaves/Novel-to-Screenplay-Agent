# 中期 Demo 启动与演示手册

日期：2026-10-21。负责人：A，由 Codex 执行本轮后续工程工作。C 的本轮交付已接收审计，B、D 不再承担新增 Demo 必做任务；这不改变长期 Owner 分工。

本次展示固定单场景的复核、执行、校验和结果持久化。前端、HTTP、后台执行、SQLite、产物文件均真实运行；小说结构和模型输出为预置测试样例，不调用真实大模型。不要从“导入文本”开始宣称任意小说自动生成已完成。

## 一 版本与依赖

PR #44 已合并到 `main@cf4619b`，包含 C 的验收环境和 A 的启动器修复。
本轮首次加载修复、录像配置及 Windows 启动脚本在
`codex/a-midterm-rehearsal-20261021`；合并前仅拉 main 不包含这些新增内容。
执行前用 `git log -1 --oneline` 记录实际版本。

答辩已确定在 Windows 电脑本地运行，优先使用
[Windows 操作指南](MIDTERM_DEMO_WINDOWS_2026-10-21.md)；下面保留跨平台工程说明。

首次准备，在该分支的仓库根目录执行：

```bash
python -m venv .venv-demo
# Linux/macOS
source .venv-demo/bin/activate
python -m pip install -e '.[dev]'
cd apps/web
npm ci
npx playwright install chromium
```

Windows PowerShell 用 `.\.venv-demo\Scripts\Activate.ps1` 激活；不方便激活时，
在仓库根目录直接用 `.\.venv-demo\Scripts\python.exe` 执行后端命令。
Node 使用 24，Python 使用 3.13，与项目 CI 对齐。安装步骤需要网络；演示前完成。

## 二 启动与入口

终端一，在仓库根目录、已激活 Python 环境下启动：

```bash
python -m tests.acceptance.server --profile multi --slow-seconds 3 --port 8000
```

保留终端显示的 workdir 和 seed.json 路径。默认创建新隔离目录，不清空已有项目。
`--slow-seconds 3` 从首次生成调用开始计时，不从服务启动计时。

终端二，在仓库的 `apps/web` 目录执行：

```bash
npm run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

浏览器入口：

- 现场实时成功流程：`http://localhost:5173/projects/proj_acc/structure?run=run%3Aacc%3Areview`
- 独立失败案例：`http://localhost:5173/projects/proj_acc/screenplay?run=run%3Aacc%3Afailed`
- 已完成结果备用查看：`http://localhost:5173/projects/proj_acc/screenplay?run=run%3Aacc%3Acompleted`
- 空校验报告案例：`http://localhost:5173/projects/proj_acc/structure?run=run%3Aacc%3Anullvalidation`

后端健康检查为 `http://127.0.0.1:8000/health`。前端默认代理后端 8000；两个端口
必须对应同一隔离实例。若代码跑在远程服务器，需将服务器 8000 和 5173 同时转发到
答辩电脑；浏览器中的 localhost 指答辩电脑，不会自动指向服务器。

只用于本机/可信端口转发，不将测试服务暴露公网。`_acceptance` 辅助端点没有鉴权。

## 三 三至五分钟演示顺序

1. 打开实时成功流程入口，说明“固定合成样例、结构已准备、模型为测试替身”。
   原文文件在本轮 workdir 的 `src/proj_acc/normalized.txt`，可提前打开作对照。
2. 查看结构与待复核台词，展示“继续生成”不可用。服务端同样阻挡：未确认时
   `POST /api/runs/run:acc:review/resume` 返回 409，不能靠绕过按钮执行。
3. 进入“评审 (D2)”，对约定台词点击“确认”，本轮不演示改派说话人。
4. 点击“继续生成”再“继续执行”，展示运行中状态，等待真实后台完成。
   202 只表示请求被接受，不表示生成成功。
5. 在运行状态侧栏查看校验报告；关闭侧栏，进入“完整剧本”“角色本”，核对内容。
6. 刷新页面，确认 URL 仍指向同一个 run，结果保持一致。
7. 切换到独立失败入口，说明这是启动时执行过失败分支的案例，展示安全错误和空结果。
   它不是刚才成功 run 的失败重试，不能混用证据。

备用 completed 页面只用于展示已有结果，不能冒充现场实时生成。
一次性闸门由 pending/review 两个 run 共享；正式演示只消费 review run。
不要同时启动同项目的第二个任务；当前发布版本争用会使其中一个任务失败，该并发限制尚未修复。
浏览器自动验收与现场演示使用不同的新服务实例，不能复用已消费的种子。

## 四 停止与重跑

- 停止：分别在两个终端 Ctrl+C。后端会先释放 multi 慢任务，再等待收尾；
  应看到 `all jobs settled`。超时警告或非零退出码不能记作正常完成。
- 全新重跑：重新执行上面的后端启动命令，不加 `--workdir`；自动生成新目录。
  ID 固定不变，但数据库隔离。重新打开演示 URL 或刷新页面，不沿用旧页面内存状态。
- 恢复旧结果：使用 `--workdir <上次启动打印的完整路径>`，保持相同 profile/scenario。
  不要把恢复旧结果当作新一轮成功生成。
- 不使用递归删除重置数据；`--reseed` 也只创建新目录并保留旧目录。
- 如果强制结束后留下 RUNNING，保留旧目录诊断，换新目录重跑。当前工具不声称
  能自动恢复被强杀的运行任务。

## 五 验收与现场准备

工程验证命令及八个环境变量见 `tests/acceptance/README.md`。
真实浏览器验收为 D01–D06 加 A07；A07 证明从待复核状态实际生成并刷新恢复，
不是只读取预置 completed 结果。完整测试需要全新 multi 服务且不加自动释放参数。

答辩电脑仍需由 A 完成以下事项，远程自动测试不能替代：

- 全新启动、确认、生成、查看结果、刷新、停止，连续三轮通过，每轮新种子。
- 检查投影字号、中文显示、本机端口、依赖和浏览器已安装。
- 录制同版本的成功流程与失败案例备用视频，标明测试 Provider；现场失败时明确切换录像。
- 保存实际提交 SHA、每轮 seed.json、截图/录像与异常记录，不放任何密钥。

当前材料是可复现的工程 Demo，不代表任意小说上传、真实模型质量、多章节或完整 P0 已验收。
