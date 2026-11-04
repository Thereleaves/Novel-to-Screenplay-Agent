# Novel-to-Screenplay-Agent

面向小说 IP 改编的结构化、可追溯、可修正剧本生产工作台。

A contract-first agent that converts one novel chapter into a traceable story structure, a canonical screenplay, and derived rolebooks (P0 milestone).

> 课程项目「人工智能应用实践（2026 秋）」。成员 C 负责运行期地基：文件解析、DeepSeek ProviderAdapter、SQLite、FastAPI、任务运行与部署。

## 期末展示：展示什么，怎么操作

当前目标是完整、稳定、可解释的课程项目展示，不是生产级长篇改编平台。
重点讲清楚：**模型负责提取与改编，人负责有歧义的判断，程序负责结构约束、来源追踪与发布检查。**

| 顺序 | 现场操作 | 对应讲解 |
|---|---|---|
| 1 | 首页创建独立演示项目，进入导入页，点击“填入双场样例” | 这里只填入原创原文，没有预置生成结果；单章可有多个场景。 |
| 2 | 点击“开始解析”，查看场景、角色、台词及原文证据 | 将非结构化小说转为可检查的结构，保留台词归属和来源。 |
| 3 | 如有待复核项，确认或改派后再继续 | 不确定的说话人不能直接当作确定结果；没有待复核项则说明本次不需要人工处理。 |
| 4 | 点击“继续生成”，完成后切换两场 | 逐场改编，统一校验与发布；运行中或失败时不展示半套新结果。 |
| 5 | 点击剧本块查看证据，打开角色本和对照视图 | 同一角色跨场使用同一身份；重复台词也有独立 ID，不靠文本去重。 |
| 6 | 导出剧本或角色本，查看校验报告 | 展示可交付成果；报告中的警告仍保留，不能宣称完整语义质量已被自动认证。 |

建议将主流程控制在 5–7 分钟，模型等待时间单独预留。右上角“展示指南”随时可查。
双场样例已有一次真实模型验收，但新一次调用不保证复现同样的分场和措辞；不要为演示
直接跳过复核或修改校验规则。需要专门展示复核阻挡时，使用已准备的复核案例，说明来源。

### 三种展示方式必须区分

- **现场生成**：运行真实后端并配置 Provider；需要网络，可能产生费用，输出存在不确定性。
- **预生成结果**：提前保存的真实结果，通过原运行链接查看。应说明“这是先前生成并保存的结果”，
  保留链接中的 `?run=...`；不要只复制页面路径或冒充现场生成。
- **测试样例**：现有 Windows Demo 启动脚本使用固定样例和 fake Provider，展示真实 API、
  复核、运行与持久化流程，但不是模型现场生成。操作见
  [Windows 演示指南](notes/handoffs/MIDTERM_DEMO_WINDOWS_2026-10-21.md)。

推荐现场生成 + 预生成结果作为主备方案，固定测试流程用于补充演示失败保护。真实后端连接
不代表真实模型调用；不要只凭前端没有 Mock 标志就判断数据来源。

### PPT 与素材准备要点

1. 问题与目标：小说台词归属、改编可追溯、人工复核，避免泛泛介绍“接入大模型”。
2. 流程与架构：前端 → FastAPI → 分析/复核/逐场改编/角色本派生/校验 → SQLite 与版本化文件。
3. 功能展示：沿上表操作，准备结构、双场剧本、角色本、原文证据、报告各一张截图。
4. 验证结果：分别介绍真实双场模型验收与 12 场模拟模型工程测试，不混成“长篇模型质量已通过”。
5. 范围与不足：当前单章节；局部重写、场景合并/拆分、自动断点续跑未实现。当前优先展示包装，
   暂停生产级恢复和私有候选持久化开发。

正式彩排前，在答辩电脑跑通启动与导出；准备一段完整操作录屏、预生成结果链接和导出文件。
截图和录屏不要包含 API key、环境变量或个人账户信息。原中期三轮演示可作备用流程，
但新的多场景版本仍需在 Windows 答辩电脑上单独验收。

## 目录结构

```text
apps/
  api/                 # FastAPI 入口与路由（成员 C）
packages/
  domain/              # Domain Schema v0.1（成员 A，共享契约）
  infra/               # 解析 + LLM ProviderAdapter（成员 C）
  storage/             # SQLite 模型与会话（成员 C）
tests/                 # pytest 单测
data/                  # 运行期产物（已 gitignore）
```

`packages/agent/`（A）、`packages/prompts/`（B）、`apps/web/`（D）均已有实现。
当前开发状态与范围见 [工程交接](notes/AI_HANDOFF.md)。

## Development

Python 3.11 or newer is required.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
.venv/bin/python -m pytest
.venv/bin/python -m ruff check .
```

Windows: `.venv\Scripts\activate`

### 本地运行

```bash
cp .env.example .env          # 填 DEEPSEEK_API_KEY
uvicorn apps.api.main:app --reload
# 文档: http://localhost:8000/docs
```

Docker 方式：

```bash
# 可选：如需真实模型调用，先 cp .env.example .env 并填 DEEPSEEK_API_KEY
docker compose up --build
```

Domain Schema v0.1 is exported from `packages.domain`. It is the shared Python contract for prompts/fixtures, API payloads, and frontend-generated types. See `packages/domain/README.md` for examples.

## 当前可用的 API

| 方法 | 路径 | 说明 |
|------|------|------|
| GET  | `/health` | 健康检查 |
| POST | `/api/projects` | 创建项目 |
| GET  | `/api/projects` | 项目列表 |
| POST | `/api/projects/{id}/sources` | 上传 txt/docx 并解析为 SourceSpan |
| POST | `/api/projects/{id}/runs/analyze` | 分析单章上传文本，异步生成并持久化多场景结构 |
| GET | `/api/runs/{id}` | 查询阶段、复核状态与安全错误 |
| GET | `/api/runs/{id}/structure` | 当前结构快照与源文件绑定 |
| GET | `/api/projects/{id}/sources/{source_id}/spans` | 读取原文证据 |
| POST | `/api/runs/{id}/reviews/{review_id}/accept` | 接受或改派台词复核 |
| GET | `/api/runs/{id}/structure-review` | 读取版本绑定的角色／别名复核快照 |
| POST | `/api/runs/{id}/structure-review/accept` | 保存别名归属或确认低置信度结构项；不调用模型 |
| POST | `/api/runs/{id}/structure-review/continue` | 全部结构待审项解决后，显式继续台词分析 |
| POST | `/api/runs/{id}/resume` | 显式启动逐场改编、派生、校验与统一发布 |
| GET | `/api/runs/{id}/results` | 读取当前有效剧本、角色本和校验报告 |

分析入口目前限定单章，支持多场景。角色／别名冲突和低置信度结构先暂停并保存快照；
在结构确认页处理后，点击“继续台词分析”，不重新抽取结构，不直接跳到改编。
支持冲突别名在已有候选角色间定归属，以及低置信度角色／场景确认；未知实体、新增角色、
规范名冲突与实体合并暂不支持，页面明确阻挡，不能以“确认”绕过。
有待复核台词时必须先复核；没有待复核项也需显式 `resume` 才生成剧本。
生产启动需配置真实 Provider；缺少配置返回失败，不替换成演示输出。前端导出在客户端完成，
没有通用服务端 `generate` / `exports` 接口。已有固定双场样例的真实模型验收，
以及 12 场模拟 Provider 工程测试，不代表任意小说质量验收通过。保持单服务进程运行；
已有运维工具可显式终止孤立运行，但自动恢复、持久候选断点续跑与持久队列未实现。

项目首页根据最新运行显示状态并恢复对应结果，不需要手工保存 run 链接。
本地结构复核浏览器回归：在 `apps/web` 执行
`PYTHON=/path/to/venv/bin/python npx playwright test --config playwright.structure-review.config.ts`。
它使用独立临时库、真实 API/存储及 **test-only fake Provider**，不会调用真实模型；
使用回环端口 18000/15173，已被占用时会拒绝复用。证据保存在 `data/structure-review-acceptance/`。

## 隔离真实模型验收（开发分支）

`scripts/run_real_upload_acceptance.py` 默认只 dry-run。
新增独立实验样本 `--sample tide_ledger`（3029 汉字、4 场、8 条对白），原文与预期
在 `notes/fixtures/original/tide_ledger_20261104.*`。它不改变既有 11 样本历史基线。
当前真实验收记录见 `notes/reviews/A_MAINLINE_REAL_ACCEPTANCE_2026-11-04.json`，
包含改进前的失败与最终通过，不能将选定样例的通过率当成泛化准确率。
以下命令在仓库根目录执行，假设已激活本仓库虚拟环境；设置 `PYTHONPATH=.`，避免共享虚拟环境的 editable install
误导入另一个 worktree。`analyze` 和普通 `resume` 使用真实 Provider，会产生费用。
证据写入独立的 `data/real_acceptance/single-scene-*`，不操作演示/用户项目。

结构复核独立样例：`--sample shared_shopkeeper`（别名冲突）、`--sample uncertain_hour`
（时段不确定，可能不触发低置信度复核）。仅在真实停于 `REVIEW/EXTRACT_STRUCTURE`
且与冻结预期相符时，执行下面两个独立步骤；第一个只应用预先声明的样例作者决定，
不调用模型，第二个会调用真实模型继续台词分析。分析通过后才允许普通 `resume`。
未触发时记录覆盖缺口，不改 confidence 或候选来模拟真实触发。

```bash
PYTHONPATH=. python scripts/run_real_upload_acceptance.py --execute --step structure-review --apply-synthetic-review --workdir <workdir>
PYTHONPATH=. python scripts/run_real_upload_acceptance.py --execute --step structure-continue --workdir <workdir>
```

原始 analyze 证据保留；后续证据另存为 `structure-review-*` / `structure-continue-*`。
离线复评验证回执、原文及运行归属后使用继续分析结果，未完成继续的记录为 INCOMPLETE。
实际覆盖与失败见 `notes/reviews/A_STRUCTURE_REVIEW_REAL_ACCEPTANCE_2026-11-04.json`。

```bash
PYTHONPATH=. python scripts/run_real_upload_acceptance.py --sample dark_archive
PYTHONPATH=. python scripts/run_real_upload_acceptance.py --execute --step analyze --sample dark_archive
```

记下命令输出的 `workdir`。核对 `analyze-quality.json`、结构与原文；若不是预期的
`REVIEW/WAITING_REVIEW`，停止并保留证据，不修改输出/标准答案或不断重试。
以下 `<workdir>` 必须替换为本次输出的路径，不能填生产目录：

```bash
# 只检查阻挡与 UNKNOWN 不可直接确认，不修改复核状态、不调用模型
PYTHONPATH=. python scripts/run_real_upload_acceptance.py --execute --step review-probe --workdir <workdir>
# 仅针对该原创测试文本，按调用前固定的作者设定改派；不代表原文推断或人工验收
PYTHONPATH=. python scripts/run_real_upload_acceptance.py --execute --step review --apply-synthetic-review --workdir <workdir>
# 确认仍不自动生成；显式 resume 后才调用真实模型
PYTHONPATH=. python scripts/run_real_upload_acceptance.py --execute --step resume --workdir <workdir>
```

确认脚本同时检查重复决定重放、不同内容复用决定 ID、过期结构版本。不要用它自动
确认真实用户台词。`resume-input-check.json` 必须通过，生成才会开始。

另起一次 `--sample packing_room --step analyze --execute`，核对分析通过后，在其
**新目录**执行失败隔离验收（不要对已成功或失败的目录重复 resume）：

```bash
PYTHONPATH=. python scripts/run_real_upload_acceptance.py --execute --step resume --inject-provider-failure --workdir <new-workdir>
```

这一步使用本地故障注入，零 ADAPT 网络调用；退出 0 表示“失败隔离检查通过”，
不是生成成功。应得到 `FAILED/VS1B_PROVIDER_FAILED` 和 `fault-check.json`，
剧本/角色本/报告为空且无对应数据库记录或文件。不要把它计为真实服务商故障。
每步保存调用/代码来源；步骤已留下状态证据时拒绝覆盖重跑。运行时产物被 Git 忽略；
可分享的结论和哈希见 [复核与失败验收报告](notes/reviews/A_REVIEW_FAILURE_ACCEPTANCE_2026-11-03.json)。
这些是 TestClient API 验收，不替代 Windows 或浏览器人工验收，也不证明任意小说质量。

### 真实模型浏览器复核与重启读回

这套测试与旧 `e2e:acceptance` 的测试 Provider 场景分开，默认不进入 `npm test` 或
`npm run e2e`。它使用 Linux Chromium、真实 API/存储和真实模型，但改派选择是原创
样本在调用前固定的测试作者设定，**不是真人复核或 Windows 验收**。

#### 从空项目开始的完整上传流程（推荐）

在仓库根目录、已配置真实 Provider 的虚拟环境里执行：

```bash
PYTHONPATH=. python scripts/serve_real_acceptance.py --execute --fresh-upload
```

服务器打印新的 `data/real_acceptance/browser-upload-*` 绝对路径。在另一个终端进入
`apps/web`，将下列占位路径替换为刚打印的路径：

```bash
REAL_ACCEPTANCE_EXECUTE=1 REAL_ACCEPTANCE_MODE=upload REAL_ACCEPTANCE_WORKDIR=<absolute-workdir> npx playwright test --config=playwright.real-model.config.ts
```

测试实际操作浏览器创建项目、选择 `.txt` 文件、点击开始解析，再做 UNKNOWN 阻挡、
改派、显式继续、剧本/角色本/报告与刷新检查；不预先插入项目、分析结果或产物。
使用独立的 `dark_archive_browser_20261103` 原创扩展样本，满足现有前端 300 汉字
最低要求；旧短样本和标准答案不变。这是同一情节的扩展，不算新的独立剧情覆盖。
源文与标准答案在调用前固定哈希，HTTP 上传后核对哈希；标准答案不发给模型。

专用后端仅允许一个项目、一份源文、一次分析及该运行的复核/继续；拒绝重复创建/
上传/分析、其他运行写入及源文哈希不符的分析。写入串行检查，分析/复核后按固定
样本标准核对再允许继续，最多两次 Provider 实例化（分析与改编各一次），不是两个
HTTP 模型请求的硬上限。实际分析包含 EXTRACT/ATTRIBUTE，改编仍遵守生产修正预算。
这层隔离是验收辅助器，**不是生产权限系统或通用语义验证器**。

通过后按下方第 4 步停服、以 `--read-only --workdir` 重启，并用 `readback` 检查；
只读检查还会点击改派后的台词，验证证据面板与本次上传文件的 SourceSpan 一致。
不要对已创建项目的目录重新执行 `upload`，也不要重置库或反复生成直到通过。
失败时先检查保存的报告、identity 与模型调用记录；`--fresh-upload` 不允许同时
指定 `--workdir` 或 `--read-only`，省略 `--execute` 不创建目录、不启动服务。

#### 仅复核既有新鲜分析，以及重启读回

1. 按上文另起一次 `dark_archive` 的真实 `analyze`，检查标准答案通过且状态为
   `REVIEW/WAITING_REVIEW`。不要先执行脚本 `review`/`resume`，让浏览器消费这个新运行。
2. 在仓库根目录启动专用后端（虚拟环境已激活）：

   ```bash
   PYTHONPATH=. python scripts/serve_real_acceptance.py --execute --workdir <workdir>
   ```

   仅监听 `127.0.0.1:18000`，只允许指定运行的复核/继续写入；其他写操作返回 403。
   使用生产 Provider，最多创建一个实例，不提供测试 release 接口或伪造结果。
   现有 Demo 的 8000 端口不受影响。命令省略 `--execute` 仅 dry-run。

3. 另一个终端进入 `apps/web`，执行（把路径替换为本次 workdir 的绝对路径）：

   ```bash
   REAL_ACCEPTANCE_EXECUTE=1 REAL_ACCEPTANCE_WORKDIR=<absolute-workdir> npx playwright test --config=playwright.real-model.config.ts
   ```

   测试自行启动 `127.0.0.1:15173` 的隔离 Vite，不复用已有服务。会实际点击改派、
   继续生成，并检查门禁、未生成时的空结果、剧本/角色本/报告和刷新一致性；普通
   resume 会产生真实模型费用。自动重试为 0，开始前必须仍为待复核状态。
4. 确认运行已结束后用 Ctrl+C 停止专用后端；以只读模式重新启动：

   ```bash
   PYTHONPATH=. python scripts/serve_real_acceptance.py --execute --read-only --workdir <workdir>
   ```

   然后在 `apps/web` 执行：

   ```bash
   REAL_ACCEPTANCE_EXECUTE=1 REAL_ACCEPTANCE_MODE=readback REAL_ACCEPTANCE_WORKDIR=<absolute-workdir> npx playwright test --config=playwright.real-model.config.ts
   ```

   此模式仅检查已完成运行的读回，所有写操作被禁止，Provider 不可实例化。
   结束后停止本次专用服务。不要在生成进行中关服务，也不要重置数据库重新刷通过。

每次浏览器尝试使用新 `browser-upload-*` / `browser-review-*` / `browser-readback-*` 子目录，保留失败记录、
截图、报告、最终结果与代码哈希；不覆盖旧报告。后端调用计数在 `browser-server-calls.json`，
只读服务器单独记录。浏览器流量记录仅含方法/路径/状态，不采集请求头或密钥，trace/video 关闭。
若脚本定位失败，先确认状态未被消费、没有新模型调用；已生成的运行只能用 readback，
不能重复 review。文体提示语与顺序检查覆盖限制仍需另行评估，页面成功不等于完整保真。

### 固定样本离线质量评测

```bash
# 每个样本一份明确选定的历史验收结果（本机保留对应证据时可运行）
PYTHONPATH=. python scripts/evaluate_fixed_samples.py --selection notes/fixtures/fixed_sample_baseline_20261103.json

# 完整保留 30 次历史尝试，包含失败、旧版本问题和不完整证据
PYTHONPATH=. python scripts/evaluate_fixed_samples.py --selection notes/fixtures/fixed_sample_runs_20261103.json

# 也可以明确指定一个或多个目录
PYTHONPATH=. python scripts/evaluate_fixed_samples.py --run-dir <历史验收目录>
```

JSON 报告输出到标准输出；读取原文、结构、生成结果、角色本及来源证据，不调用模型。
核验原文/oracle 哈希、运行归属、台词逐次身份、角色本齐全性与内容、报告状态和源顺序。
`status=PASS` 要求分析与生成均通过；单独分析通过、生成失败不会计作完整通过。
缺失或无效证据不计入覆盖。同一运行的拷贝不能重复计数。
全部指定结果通过且 11 个样本齐全时退出码为 0；缺失、失败或证据无效时为 1。
因此完整历史尝试清单返回 1 是预期的审计结果，不能据此把旧失败当作当前代码回归。

本机历史结果基线为 11/11 通过；其中 `dark_archive_browser` 是 `dark_archive` 的扩展文本。
原始运行目录保存在本机忽略的 `data/` 下，不随 Git 分发；其他电脑缺少文件时会明确
报告缺失。可提交的审计记录见 `notes/reviews/A_FIXED_SAMPLE_BASELINE_2026-11-03.json`，
全部尝试见 `A_FIXED_SAMPLE_EVALUATION_2026-11-03.json`，逐项内容阅读见
`A_FIXED_SAMPLE_CONTENT_REVIEW_2026-11-03.json`。这些记录对应各自的历史代码与输出；
剧情保真、可演性、内心话呈现和跨场连续性的人工签收仍待完成。

### 剧本与角色本的本地导出

在完成生成的运行中，打开“完整剧本 → 导出剧本”或“角色本 → 导出角色本”；
“对照视图 → 导出剧本/角色本”也使用同一面板。角色本页默认导出当前角色，切换
角色会重置面板，避免沿用上一个角色的预览。选择格式后可预览，再点击下载。

- Markdown `.md`：带格式的阅读副本；原文符号经过转义，渲染后显示原文字面内容。
- Word `.docx`：原生 OOXML 阅读副本，支持剧本和角色本；按需加载生成模块。
  页面预览仍为 HTML 文本，不代表 Word 排版。已测试文件包结构，Windows Office
  实际排版仍需另验；不要关闭 Office 安全保护。
- JSON `.json`：完整页面展示模型与导出上下文，**不是 canonical artifact，也不是
  可恢复项目的备份**。不要将它直接送回运行接口或当作数据库/原文归档。

下载要求当前项目匹配、运行 `COMPLETED`、不再需要复核、校验报告明确通过且没有
ERROR。报告未到达、失败或状态不一致时，仍可查看已有页面，但不能预览/下载。
WARNING 不被当作失败或隐藏：运行 ID、运行结果产物 ID 与校验提示始终写入文件，
即使关闭可选文档头元数据也保留；`passed` 不代表完整语义保真。
证据开关仅控制剧本阅读副本中的引用 ID，不是打包原文；JSON 保留全部展示字段。
文件名包含版本/运行标识并做 Windows 文件名清理，下载不修改后端状态或旧产物。
页面显示“已发起下载”只说明请求交给浏览器，请在下载目录确认文件。

导出自动测试包括单测、模拟 API 的浏览器实际下载，以及既有真实产物的只读下载。
若原验收目录已保存过只读服务日志，可显式指定一个新标签保留本次证据：

```bash
PYTHONPATH=. python scripts/serve_real_acceptance.py --execute --read-only --readback-label export-check --workdir <workdir>
```

再按上文 `REAL_ACCEPTANCE_MODE=readback` 命令运行浏览器测试。标签不能重复覆盖日志，
仅支持小写字母/数字/连字符且只允许在只读模式使用。测试会保存实际下载文件，
检查剧本正文、角色切换、运行信息和校验提示；不重新生成，不调用模型。

## Git workflow

`main` should be protected and remain runnable. Work on a focused feature branch, open a pull request, request at least one review, and merge only after relevant checks pass. Shared-contract changes must state their B/C/D impact and update dependent fixtures and generated types in the same integration cycle.

## 契约边界（成员 C）

- 只负责让系统可靠运行：解析、LLM Runtime、存储、API、部署。
- **不负责**「台词是谁说的」等语义判断（成员 B）。
- `SourceSpan` 字段与 ID 规则已对齐 `packages/domain`（A 的 v0.1）。
