# C 和 D 单场景联调验收与后续工作指导

日期：2026-10-14。发出人：A。执行人：C、D。验收负责人：A。

PR #40 已合入 main，当前基线为 `785034eb9c4b1980dcc219256698bb9bdbe818b9`。
C、D 下一步共同完成单场景真实后端联调，提交可重放的验收材料。
本轮不再重复修复已关闭问题，也不扩展新功能。

## 1 当前事实与验收范围

- PR #41 的输入异常修复已合入 main。
- PR #40 包含 C 的生产执行链及 A 的代修提交 `e0d9844`；合并后代码树与该提交一致。
- 该修复版本本地 Python 验证为 564 passed、16 skipped；专项 31 项通过，
  原串扰组合连续三轮通过。合并后 CI 应另以 main 的工作流链接记录。
- 已修复后台测试串扰、发布前完整候选校验及项目目标剧本类型硬编码。
  详情见 [修复说明](C_PR40_FIX_RECEIPT_2026-10-14.md)。
- 本轮链路为：已持久化的单场景结构 → 人工复核 → HTTP resume → 后台执行
  → ADAPT → DERIVE → VERIFY → 三类产物发布 → 前端读取。
- 模型使用 test-only fake Provider；HTTP、后台调度、SQLite、文件发布、结果查询
  和浏览器页面必须走真实实现。它验证工程闭环，不证明真实模型生成质量。
- 允许从测试专用、已种入数据库的 REVIEW run 开始。当前不把上传到 ANALYZE 自动
  产出结构列入本轮完成条件，不把手工种入结构称为真实模型分析完成。

尚待交付的关键能力：现有 pytest fixtures 不能直接作为 D 的独立后端服务；
现有前端 README 也明确提示刷新缺少 run discovery。C 需提供可启动的验收后端和种子，
D 需落实可靠的运行定位/刷新恢复。两者都不能直接勾选为已完成。

## 2 责任与执行顺序

| 阶段 | C 负责 | D 负责 | A 验收 |
| --- | --- | --- | --- |
| 同步基线 | 同步 main，核对运行时与存储修复 | 同步 main，检查真实 API 模式 | 确认双方版本兼容 |
| 准备环境 | 独立测试 DB、种子、fake Provider 服务启动器、命令说明 | 准备浏览器脚本与证据目录，列出 run 定位缺口 | 确认测试入口不会替代生产逻辑 |
| 后端自验 | HTTP 链路、并发、失败回滚、报告绑定 | 阅读响应样例，对齐展示预期 | 审核后端证据 |
| 前后端联调 | 保持服务可复现，提供运行标识和安全日志 | 真实请求、状态展示、结果读取、刷新与切换验收 | 审核页面与后端证据的一致性 |
| 交付 | 后端回执、测试及启动材料 | 浏览器回执、自动化脚本及截图 | 决定通过或列出待修项 |

C 可先交付“环境已就绪”，D 随即开始联调；不必等 C 写完全部报告。
D 可在环境到位前准备脚本，但只有连接真实测试服务后的结果才计入本轮验收。

## 3 双方先执行的 Git 操作

先查看本地未提交修改并妥善保存；不得用 reset --hard 或覆盖文件来同步。
建议各自用新 worktree 从最新 main 开始，避免旧分支与未提交修改相互影响。
在正式仓库根目录执行以下公共检查：

```bash
git status --short
git fetch origin
git log -1 --oneline origin/main
git merge-base --is-ancestor 785034eb9c4b1980dcc219256698bb9bdbe818b9 origin/main
```

最后一条应退出 0。若 main 后续前进，以包含该基线的新提交为准并记录完整 SHA。
C 和 D 分别选择自己的命令执行一次；目录或分支已存在时先检查，不重复创建：

```bash
# C
git worktree add -b codex/c-single-scene-acceptance-20261014 ../Novel-C-Acceptance origin/main
# D
git worktree add -b codex/d-single-scene-acceptance-20261014 ../Novel-D-Acceptance origin/main
```

进入自己的新目录后记录 `git rev-parse HEAD` 和 `git status --short`。
各自通过独立 PR 交付新增验收工具和必要修复，不重新移植 e0d9844，不直接写 main。
如果已有未完成任务分支，保留其工作，并在回执中说明实际分支及同步方式。

## 4 C 的具体任务

### C1 提供 D 能独立启动的验收环境

交付一个仓库内的 test-only 启动入口及 README，建议放在 `tests/acceptance/`。
该入口目前是待 C 实现的交付物，不能只把 pytest fixture 名称当作启动命令。

启动入口必须满足：

1. 使用真实 FastAPI app、resume 路由、后台任务与存储实现。
2. 明确注入 test-only Provider；不读取密钥后自动回退到真实 DeepSeek。
   即使开发者机器配置了真实密钥，验收入口也不能发出真实模型请求。
3. 使用明确隔离的临时 SQLite 与产物目录，不写开发/演示的已有数据库。
4. 种入 Project、SourceDocument、SourceSpan、结构 artifact 和可复核 run，
   绑定关系一致。重建种子生成新目录或新 ID，不用清空整个项目目录的方式重置。
5. fake 输出仍经过 A 的原始输出模型、normalize、derive 和 verify，
   不直接伪造 READY_TO_PUBLISH、结果指针或 GET results 响应。
6. 至少提供 success、slow/gated、provider failure、bad quote 四种情形；
   仅由测试启动配置或测试脚本选择，不新增可被正常客户端调用的生产开关。
7. 输出安全的运行标识及 Provider 逻辑调用计数，支持 D 关联浏览器操作与后台执行。
8. 说明如何停止服务、等待任务结束和再次启动；重启不得静默清空已有测试结果。

C 交付 README 必须写明：Python 版本、依赖安装、完整启动命令、端口、数据库和
产物目录、切换场景方式、seed 输出位置、停止命令、结果保留方式及一轮验收示例。
建议与 CI 对齐 Python 3.13；启动单进程服务，避免本轮超出既定调度范围。
不能要求 D 修改生产源码中的 Provider 工厂或手动执行数据库 SQL 才能完成正常用例。

种子清单至少提供以下字段：

| 字段 | 用途 |
| --- | --- |
| project_id、target_format | 项目归属与目标类型 |
| run_id、source_id、scene_id | 页面定位、证据与结果查询 |
| structure_artifact_id | 复核时使用的确切版本 |
| review_id、expected_speaker_id、可改派角色 ID | CONFIRM 和 REASSIGN_SPEAKER 操作 |
| 场景名称、预期 outcome、调用上限 | success/slow/failure 等用例的判断依据 |

### C2 先完成后端自验

沿用现有项目 Python 环境，或在新工作树建立隔离环境后安装开发依赖。
在仓库根目录运行并记录结果：

```bash
python -m pip install -e '.[dev]'
python -m pytest -o addopts='' -q
python -m pytest tests/integration/test_single_scene_runtime_chain.py tests/integration/test_single_scene_claim_and_error_safety.py -q
python -m ruff check .
python -m compileall -q apps packages scripts tests
python -m pip check
```

新增环境工具需有最小可用验证。补齐第 6 节中并发、文件/提交失败、跨 run 报告绑定
等尚无充分证据的用例；不能以普通成功路径替代故障注入。断言应覆盖数据库、文件与
HTTP 可见结果，旧产物必须保持可读。

### C3 向 D 交付环境并配合排障

先发出“环境就绪回执”：代码 SHA、启动命令、seed 清单、服务地址、成功/失败运行方式。
若 C 与 D 不在同一机器，需要双方确认连接方式；不要默认 D 的 localhost 指向 C。
前端默认代理使用本机 8000 端口；跨机联调时明确代理调整或安全的连接方案。
问题报告必须带 run_id、请求时间和请求结果；C 用同一 run 的日志和持久化状态排查。

## 5 D 的具体任务

### D1 同步前端并启用真实 API

在前端目录执行：

```bash
cd apps/web
npm ci
npm run lint
npm test
npm run build
npm run dev
```

建议 Node 24，与 CI 对齐。Vite 默认 5173，`/api` 代理到 `http://localhost:8000`。
确认 `USE_MOCK_API=false`。本轮新增真实后端用例中，不拦截或伪造结构、复核、resume、
results 响应；已有 route 模拟测试可保留，但须单独标注，不能算真实后端凭证。

### D2 明确 run 定位和刷新恢复

当前不能假定刷新后 store 会自动恢复 currentRun/source。D 先验证实际行为，并交付
最小可用的运行定位方式：优先在页面 URL 保存 run_id，通过已有真实接口重取结构、
状态和结果，校验返回项目与当前页面一致。沿用现有 source 信息获取路径；若缺少
可从 run 获取 source_id 的公开字段，向 C/A 明确提出最小缺口，不猜 ID、不读取私有 DB。

不把 cached screenplay/validation 当作刷新后已验证结果。恢复时显示加载或缺失状态，
以服务器响应决定结果；无效 ID、跨项目 ID、404 和网络失败均须有明确反馈。
需要新增共享 API/字段时先提交具体方案给 A 定稿，再由 C 定义、D 消费。
临时人工注入前端 store 可用于定位问题，但不能算刷新恢复通过。

### D3 实际完成页面验收

从 C 提供的 REVIEW run 进入结构页，执行确认或改派，再显式点击继续生成。
记录页面发出的真实请求，等待后台完成后查看剧本、角色本及校验报告。
分别执行 slow、失败、成功、刷新、切换项目/运行的用例，按第 6 节逐项回执。

新增 Playwright 真实后端测试须有独立命令或明确项目配置，由 D 在交付 README 中
给出可直接复制的运行方法。不能只交截图而没有测试步骤或复跑入口。
测试结束时先等待/停止后台任务，再释放临时数据库与服务。

现有工程门禁仍需执行：

```bash
npm run lint
npm test
npm run build
npm run openapi:generate
git diff --exit-code -- openapi.json src/api/generated-schema.d.ts
npm audit --audit-level=high
npx playwright install chromium
npm run e2e
```

生成 OpenAPI 时使用已安装后端依赖的 Python，可通过 `PYTHON` 指定解释器。
上面现有 e2e 命令不自动等于新增真实后端测试；两组结果分别报告。
若确有已批准的 API 变更，应提交对应生成文件，在提交后再次检查零漂移。

## 6 必须提交的验收矩阵

所有用例状态只能是 PASS、FAIL、BLOCKED 或 NOT_RUN；空白和“看起来正常”不算通过。
BLOCKED 必须写依赖、负责人和解除条件。

| ID | 场景与操作 | 预期结果 | 主责与证据 |
| --- | --- | --- | --- |
| C01 | 未处理复核时请求 resume | 409，零模型调用，无新结果 | C：请求/响应、调用计数；D：按钮/提示 |
| C02 | 结构含 PENDING、checkpoint 漏列 | A 阻挡，回到 REVIEW/WAITING_REVIEW，零调用 | C：fixture、持久化状态 |
| C03 | 确认与改派分别执行 | 正确版本推进，改派后角色本属于正确角色 | C/D：两次独立运行及最终结果 |
| C04 | slow 模式并发或重复 resume | 一个领取成功，其余拒绝，最多一次逻辑调用 | C：并发脚本；D：重复点击无重复执行 |
| C05 | 领取前后插入新复核/结构版本 | 旧 claim 或候选拒绝，不覆盖新状态 | C：双 Session/门控测试、前后状态 |
| C06 | Provider 失败或 QUOTE 不保真 | FAILED，无半套新产物，安全错误 | C/D：日志、结果响应、页面 |
| C07 | 角色本/候选状态被修改 | 发布前拒绝，无新增文件/索引/指针 | C：现有损坏候选回归 |
| C08 | 写文件或数据库提交中途失败 | 新结果整体不生效，旧产物不删除 | C：两个不同故障点及前后清单 |
| C09 | 成功执行 | VERIFY/COMPLETED、三类结果完整、一次逻辑调用 | C：新 Session 读取；D：三类页面 |
| C10 | 两个 run/项目各自生成结果 | 不串用剧本或校验报告，不按 latest 替代 | C：各自绑定；D：切换前后 |
| C11 | 项目设为 short_drama 与话剧，另测空类型 | 非空类型原样传入；空类型零调用失败 | C：参数捕获与状态；D：配置显示一致 |
| C12 | 取消或派发失败 | 条件化收尾，无误报成功或隐式重复调用 | C：失败状态/领取恢复及调用计数 |
| D01 | 202 返回、后台仍在执行 | 页面显示运行中，不提前显示完成或伪造报告 | D：慢任务录像或连续截图 |
| D02 | 后台失败 | 显示安全错误，不把旧结果当成本次新结果 | D：失败提示、results 响应 |
| D03 | 成功后刷新/重新进入同一 run | 从真实 API 恢复三类结果及状态，ID 一致 | D：刷新前后截图、真实请求 |
| D04 | 切换项目/运行时旧请求较慢 | 旧响应不污染新页面 | D：自动化脚本与状态断言 |
| D05 | validation=null 或关联异常 | 不显示校验通过，不伪造/替换报告 | C/D：受控测试和页面提示 |
| D06 | 实际 API 不可达、404 或版本 409 | 有错误反馈，冲突后刷新版本，不盲重放 | D：请求/页面与重试步骤 |

成功结果中的角色本数量应等于实际 DIALOGUE 角色数，不固定要求只有一本。
旁白/内心话沿用当前 ACTION 规则，不进入角色本，不在本轮变更保真约束。
COMPLETED 只表示本次单场景 run 的三类产物已发布，不表示已导出 Word 或整章完成。

## 7 验收材料目录和格式

建议在各自 PR 中采用以下目录；这是本轮约定的待交付结构，按内容新增文件：

```text
notes/acceptance/single-scene-2026-10-14/
  C_REPORT.md
  D_REPORT.md
  CASE_MATRIX.md
  environment.md
  evidence/
    C01-request-response.json
    C09-results.json
    C08-rollback-summary.md
    D01-running.png
    D03-before-refresh.png
    D03-after-refresh.png
```

C/D 各自维护自己的报告；共享矩阵指定一人汇总，另一人引用，避免互相覆盖。
大体积视频和 Playwright trace 上传为 CI artifact 或团队可访问附件，在报告中给出
链接、有效期和对应 case ID。小型、无敏感信息的合成样例可入仓库。

每份报告必须包含：

1. 执行人、执行日期/时区、前端 SHA、后端 SHA、PR 链接及基线 SHA。
2. 操作系统、Python/Node/npm 版本、安装与启动命令、服务端口。
3. 测试模式为真实 HTTP/真实存储/fake Provider；列出替换点，避免隐藏 Mock。
4. 数据集来源、project/run/source/structure 标识，临时目录用途；不提交真实密钥。
5. 完整测试命令、退出码、通过/失败/跳过数量、CI run 链接及对应 SHA。
6. 每个 case 的操作、预期、实际、证据路径、判定，以及失败/阻挡负责人。
7. 新增修复提交、剩余问题、是否存在 shared contract change。

单用例记录使用以下模板：

```text
Case ID:
执行人 / 时间（Asia/Shanghai）:
前端 SHA / 后端 SHA:
project_id / run_id / structure_artifact_id:
前置条件与种子场景:
操作或可重放命令:
预期:
实际 HTTP 状态 / outcome / 页面结果:
Provider 逻辑调用次数（或对应 C 证据链接）:
screenplay / rolebook / validation artifact IDs:
证据路径或链接:
结论: PASS | FAIL | BLOCKED | NOT_RUN
问题负责人及下一步（非 PASS 时必填）:
```

请求材料保留方法、路径、状态码、错误码和必要绑定字段；移除 Authorization、Cookie、
API key、真实用户数据和私密原文。日志不要恢复为原始异常全文。
完整 SQLite 文件、.env、带凭据的 HAR 不提交到仓库；需要保留浏览器 trace 时先检查敏感内容。

## 8 缺陷处理与再次提交

- C 负责 API、Provider 注入、线程/任务收尾、SQLite、artifact 发布和关联。
- D 负责真实请求接线、加载/错误/完成状态、运行定位、刷新恢复及浏览器脚本。
- A 负责 Domain/Agent 契约、保真规则、跨端接口决定与最终验收。
- 发现问题先记录 case ID 和可复现证据；不得用 mock fallback、删断言或提高置信度
  让用例变绿。共享接口有缺口时给 A 提交最小方案，独立用例可继续推进。
- 修复后重跑失败用例及相关回归；变更涉及共享状态/持久化时跑全量 Python，
  涉及前端/API 契约时跑前端门禁和 OpenAPI 漂移检查。
- 推送各自 PR，说明修复前后行为和验证结果；待 A 复审，不自行合并。

## 9 本轮结束条件和后续阶段

C 的环境能由另一人按 README 独立启动，矩阵中的后端用例有可重放证据；D 的浏览器
真实后端用例通过，刷新恢复不依赖人工注入内存状态；最新提交 CI 通过；无未关闭的
发布一致性、复核绕过、结果串用、敏感错误或运行状态阻挡问题，才进入 A 联合验收。

原子发布或真实浏览器用例未执行时应保留 NOT_RUN/BLOCKED，不能仅凭此前 564 项
测试通过宣称全部完成。A 审核材料后给出明确的通过/退回结论。

联合验收通过后，再由 A 安排一次受控真实模型单场景验证，事先确定样例、凭据、
调用预算和结果质量检查；随后再规划完整上传分析链路、更多场景或其他功能。
C、D 本轮无需等待真实模型授权，也不要自行扩大模型调用或功能范围。

## 10 给两位 Agent 的执行指令

C：阅读仓库执行约束、本指导和修复说明；从包含 785034e 的 main 开始，保护本地
修改。先交付独立 test-only 后端启动器和 seed 清单，再跑后端验收矩阵并补齐故障注入
证据，提供环境给 D。提交 C_REPORT 和测试工具到独立 PR，说明剩余问题，不直接合并。

D：阅读仓库执行约束和本指导；从相同 main 开始，保护本地修改。保持真实 API 模式，
准备真实后端浏览器测试，落实 run 定位/刷新恢复；共享 API 缺口先给 A 最小方案。
拿到 C 环境后执行矩阵，提交 D_REPORT、脚本和必要修复到独立 PR，不以 route 模拟
或截图替代真实请求证据，不直接合并。
