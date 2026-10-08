# C 和 D 下一步工作指导

日期：2026-10-08。发出人：A，Tech Lead 与 Agent 集成负责人。
接收人：C，Backend 与 Runtime；D，Frontend 与 Demo。

本轮目标是先完成现有修复的合并准备，再把 A 已实现的单场景候选编排接入真实
运行与结果读取。C 负责执行、存储和 API；D 负责前端安全门禁、接口消费和浏览器
验收。两人可以并行开发，但不得把候选包生成、resume 返回 202 或浏览器模拟响应
当成生产闭环完成。

## 当前交付和验收结论

以下是 2026-10-08 的已核实基线，开始执行前仍需 fetch 并检查是否出现新提交。

| 对象 | 分支或 PR | 提交 | 已核实结论 |
|---|---|---|---|
| main | main | `8f84bb42e639432917fdec597b106e4edecf36de` | 尚未包含本轮 C 和 D 交付 |
| C | feat/c-runtime-persistence，PR #34 | `4bba4aa47d5cb29eb12c29233fc02daae3277359` | 第一批修复本地验收通过，最新远端 CI 和审批待确认 |
| D | codex/frontend-integration，PR #38 | `b0bd271a78daeb9159bd4f10977f786d3f4b1f9c` | 已接收 A 前端修复，当前依赖审计失败，不宜原样合并 |
| A 编排 | codex/a-single-scene-orchestration-20261001 | `5d1d32a72b1102491ddc0dd550be7447b5a16e49` | 内部候选编排已实现，尚未接入 C 生产 resume |

C 当前包含 A 后端联合验收修复 `9599f57`、`fc2821a`，以及依赖安全修复
`4bba4aa`，不需要重做上一轮的 REASSIGN_SPEAKER type 或 decision_id 校验。
D 当前与 A 前端修复分支完全一致，不需要重新实现已经修好的复核队列和幂等身份。

本地检查结果：

| 检查 | C 当前交付 | D 当前交付 |
|---|---|---|
| Python | 481 passed，16 skipped | 482 passed，16 skipped |
| 前端单元测试 | 27 passed | 186 passed |
| Chromium 浏览器测试 | 3 passed | 4 passed |
| lint 和 build | 通过 | 通过 |
| OpenAPI 重新生成 | 无漂移 | 无漂移 |
| Ruff、compileall、pip check | 通过 | 通过 |
| npm audit | 0 vulnerabilities | 9 个 high 项，退出码为 1 |

D 的 9 个 high 是旧 typescript-eslint 到 braces 依赖链的关联报告项，不代表 9 个
独立业务漏洞。D 锁文件中的 source-map-js 已是 1.2.2，不应把 C 原先的另一项漏洞
也写成 D 当前仍存在的问题。现有 CI 执行全量 `npm audit --audit-level=high`，
开发依赖也参与检查，因此 D 当前无法通过这个门禁。

上述浏览器测试使用合成 API 响应，不是浏览器连接真实 FastAPI 的完整证据。
GitHub 连接器对 PR 和 Actions 查询返回 404；SSH fetch 和提交核实可用。最终合并
必须核对 PR 页面中对应最新 SHA 的 Python、Web 检查及必需审批，不能用本地结果替代。

当前 `POST /api/projects/{project_id}/runs/analyze` 只创建 ANALYZE/RUNNING run，
不执行 VS1A 或绑定结构。
本轮最小真后端验收从已预置的待复核单场景 run 开始，不能声称普通页面导入已自动
完成上游分析。完整导入到 ANALYZE 的生产接线另立任务，由 A 确认范围。

## 分工和并行顺序

| 工作 | C 的职责 | D 的职责 | 可以开始的条件 |
|---|---|---|---|
| 现有 PR 收尾 | 提供 PR #34 最新 CI 证据，处理本范围的反馈 | 修复 PR #38 的依赖安全门禁 | 现在，两人可并行 |
| 基线同步 | PR #34 经 A 最终确认后走正式合并流程 | PR #34 进入 main 后同步 main，解决冲突 | 不自动合并 main |
| 接入方案 | 提交 claim、发布、validation 绑定及最终状态方案 | 对齐已有 results 和未就绪语义 | C 可立即准备方案和独立开发分支 |
| 生产执行 | 接入 A entry，后台执行，原子发布 | 保持真实 API 客户端，不实现后端替代品 | 相关契约经 A/C 确认 |
| 联合验收 | 提供真实 API 和 SQLite 的成功、失败证据 | 浏览器连接测试后端，验证同一 run 的三类产物 | C 接入已可运行 |

D 不必等待 C 完成调度才修依赖、同步基线和完善合成响应测试。
C 不必等待 D 完成全部页面才准备接入方案和后端集成测试。
只有最终真后端浏览器验收依赖 C 的可运行交付。

C 的新增实现限定在 `apps/api/`、`packages/storage/`、必要的 Provider 注入适配、
后端 tests 和交接文档；`packages/agent/` 只接收 A 已交付代码，改变共享模型先交 A。
D 的新增实现限定在 `apps/web/`、其前端和浏览器测试及交接文档，不修改 C 的执行
逻辑、共享 Domain 或 B 的 Prompt。发现跨 owner 问题先给 A 具体证据和所需变更。

## C 第一项工作是收尾 PR 34

1. fetch 后核对 PR #34 的最新 SHA，确认仍包含 `9599f57`、`fc2821a` 和安全修复。
2. 提供该 SHA 的 Python 和 Web CI 链接或截图，包含 Playwright 和 npm audit 的结果。
3. 清理动态文档中仍指向 A 旧工作分支的当前元数据，历史记录不删除。
4. 将 PR 提交给 A 最终确认；通过必需审批后按团队流程合并。C 的 Agent 不自行
   push main 或开启未经授权的自动合并。
5. 不把第二批生产调度塞进已准备收尾的 PR #34。下一项运行接入使用独立 feature PR，
   便于分别验收、安全回退和交给 D 对接。

截至本指导，PR #34 第一批范围没有新发现的本地技术阻挡。它没有实现真实 resume
调度和 validation 物化，这是明确保留的第二批工作，不是要求 C 返工第一批。

## C 第二项工作是接入 A 的单场景编排

### 接收现有 A 代码

先读这些文件，不重新写 normalizer、角色本派生或确定性 validators：

- `notes/contracts/single_scene_execution_candidate_v0.1.md`
- `notes/handoffs/A_SINGLE_SCENE_ORCHESTRATION_2026-10-01.md`
- `packages/agent/single_scene_execution.py`
- `tests/agent/test_single_scene_execution.py`
- `tests/fixtures/single_scene_execution/context.json`

这些材料在 A 编排分支中。新增功能提交是 `6004aa9`，调用计数和单次调用保护补丁
是 `ac3f035`。只吸收前一个会漏掉调用计数修复。

在干净工作树上可按下面方式开始独立分支；如果分支已存在，继续使用，不重复创建：

```bash
git status --short
git fetch origin
git switch -c codex/c-single-scene-runtime-20261008 origin/feat/c-runtime-persistence
git merge origin/codex/a-single-scene-orchestration-20261001
```

这是 C 自己新工作分支上的集成，不是合并 main。合并后保留 C 最新依赖修复、A 的
候选编排和真实动态状态；notes 冲突按事实整合，不整份选 ours 或 theirs。
如果选择 cherry-pick，先核对已有祖先，只接收 `6004aa9` 和 `ac3f035` 的新增代码，
同时取得相应契约和 fixture；不要重复引入已接收的第一批后端补丁。

### 实施前向 A 回复四个明确方案

A 已确定本轮只接单场景，不扩展整章、多场景自动聚合或 v0.2 呈现选项。
C 在修改共享接口前，应给 A 一条集中反馈，说明：

1. 如何原子 claim 一个 ADAPT/PENDING run，如何记录并比较本次领取的版本。
2. 如何一次性绑定 screenplay、全部 rolebooks、validation 和最终 checkpoint，
   以及文件或数据库失败时的回滚办法。
3. validation 如何精确属于当前 run 的当前剧本，不使用项目最新报告作为 fallback。
4. 发布后使用哪个 Phase 和 lifecycle；如何区分单场景生成完成、导出完成和项目完成。

当前候选契约仅冻结 A 返回 `VERIFY/RUNNING`，并未冻结 C 发布后的完成状态。
最终状态与报告绑定方案经 A/C 定稿后，D 按正式 OpenAPI 对接。
C 可以并行准备模块、fixture 和测试，不需要先等待 D 改页面。

validation 绑定优先评估复用现有 `ArtifactDependency` 的固定关联：checkpoint 指向
唯一有效 screenplay，validation 与该 screenplay 精确关联。若采用此方案，需确保
项目一致、关联唯一，缺失时返回 null、歧义时明确失败；旧剧本失效后不可再把旧报告
作为当前结果。这里只讨论固定绑定，不开发通用 DAG 或调度框架。

这不是已经批准的存储实现。若 C 认为必须增加 `AgentState.validation_artifact_id`
或其他共享字段，先列出理由和 A、D 的同步工作，由 A 负责共享模型变更；不要在
C 的分支中直接添加未知 checkpoint 字段，也不要另造一套共享 AgentState。

### 执行链的具体要求

接入目标为：

```text
POST resume
→ 检查复核及阶段
→ 原子 claim 并提交
→ 用新的 Session 读取精确输入
→ execute_single_scene
→ 按 outcome 分流
→ 重新核对领取版本及复核状态
→ 一次可见的结果发布
→ GET results 返回同一 run 的结果
```

1. **复核先于生成。** 检查 checkpoint pending IDs，也检查绑定结构中 canonical
   DialogueLine 的 PENDING，不能只看前端 pendingCount。存在未决复核时 Provider
   调用数为 0；不得把已 APPROVED 的低 confidence 行重新入队或提高 confidence。
2. **原子领取。** 用数据库条件更新或等价机制，确保只有一个执行者领取成功。
   单纯 load 后调用当前 `persist_run()` 不是原子 claim。领取提交失败时不发模型请求；
   重复 HTTP resume 和重复后台执行都不能额外调用 Provider。
3. **Session 隔离。** 后台任务创建自己的 Session；不把请求 Depends 注入的 Session
   传给任务继续使用，不在网络调用期间持有 SQLite 写事务。
4. **精确输入。** 从 checkpoint 的 structure artifact ID 加载，不用 latest structure。
   核对 run、artifact、source 的项目归属和源版本，加载完整有效 SourceSpans。
   整个输入结构必须恰好一个 canonical scene，不能悄悄拿多场景中的第一场。
5. **调用 A 入口。** 由 C 注入 Provider，使用项目真实 target_format，不硬编码模型、
   场景或格式。领取后的 state 应满足 ADAPT/RUNNING、task=null、旧结果指针已失效。
6. **结果分流。** BLOCKED_REVIEW 不发布；FAILED 只落安全错误和诊断；
   READY_TO_PUBLISH 只是获得候选包，不立即声称 COMPLETED。
7. **发布前版本核对。** 比较本次 claim 的 checkpoint 或已确认的等价版本标识，
   并确认结构、source 和 pending 没有变化。生成过程中纠错或新复核，应拒绝旧候选。
   失败状态写回同样受此限制，不能覆盖较新的或已完成的 run。
8. **完整发布。** screenplay、候选包中的全部角色本、验证报告及 run 的绑定状态
   在同一次数据库事务中变为可见。不能循环调用会各自 commit 的 `save_artifact()`
   和 `persist_run()`，假装获得了整体原子性。
9. **文件失败清理。** 独占暂存、不覆盖既有版本；发布中途失败不留下可读半套索引。
   清理仅限本次创建的文件，不删除旧产物或其他任务的文件。文件先准备、数据库统一
   绑定的设计需说明可见性和回滚边界，不承诺跨文件系统与数据库的分布式事务。
10. **结果真实性。** GET results 从当前 run 的有效绑定读取三类产物；不猜 artifact ID，
    不取 project latest 报告，不在异常时返回 fixture 或假通过。WARNING 要保留，ERROR
    不能发布为成功结果。失败诊断不是成功报告产物。
11. **任务结束。** 异常、超时和取消有安全状态及资源清理；日志不包含密钥、完整原文
    或原始模型响应。进程被强杀后的完整自动恢复不扩展为本轮队列项目，但须说明如何
    识别遗留 RUNNING 和安全人工重新发起运行，不自动重试付费调用并宣称 exactly-once。

A 入口示例：

```python
from packages.agent import execute_single_scene

result = await execute_single_scene(
    provider,
    exact_structure,
    source_spans,
    state=claimed_checkpoint,
    structure_artifact_id=loaded_structure_artifact_id,
    scene_id=selected_scene_id,
    target_format=project.target_format,
)
```

### C 交付的验收证据

| 用例 | 必须验证的结果 |
|---|---|
| checkpoint 有 pending | 拒绝生成，Provider 零调用，无新结果 |
| canonical 有 PENDING，但 checkpoint 漏列 | 不绕过复核，Provider 零调用 |
| 错项目、错结构版本、缺 evidence、多场景输入 | 明确拒绝，不取 latest 或截取第一场 |
| 两个请求并发 resume | 一个领取者；重复请求不产生第二个调用 |
| 重复派发同一后台任务 | 不产生第二个 Provider 调用 |
| Provider、raw、normalizer、derive、verify 失败 | 安全失败状态，无新可读半套产物 |
| 生成期间纠错或新增复核 | 旧候选发布被拒绝，新 checkpoint 不被覆盖 |
| 发布中途文件或数据库错误 | 数据库绑定整体回滚，旧文件完好 |
| 成功发布 | 新 Session 的 GET results 能读同 run 的三类产物 |
| 复核成功导致旧结果失效 | 旧剧本、角色本、报告均不再作为当前结果返回 |
| 两个 run 或项目交错完成 | 每个 run 读取自己的产物，不串版本 |
| 无人物台词、只有旁白 | 允许合法空 rolebooks，不创建假角色本 |
| 超时或取消 | 不假成功，不遗留仍被自动重试的任务 |

测试必须从实际 HTTP resume 触发生产执行入口，使用 test-only fake Provider；不能
在 resume 之后由测试手动调用 A entry，再手动保存产物，替代生产链验收。
使用临时数据库和合成文本，不改真实项目数据，不发付费模型请求。

C 提交自己的新 PR 时，附 branch、head SHA、基线、契约确认记录、上述矩阵结果、
Python 门禁和真实 HTTP 响应脱敏样例。结果须可由新 Session 读回，不仅是内存对象。
同时提供仅用于测试的初始化方法：在临时数据库建立同项目的 source、已绑定的
单场景 structure 和 REVIEW run，以及相关 SourceSpans。不得让生产 analyze 路由
在未执行分析时自动返回固定结构；初始化材料供 D 从真实复核入口开始验收。

## D 第一项工作是关闭依赖安全门禁

PR #38 已接收 A 的前端修复。当前不要求重写复核、Compare 或 Store，先处理
仍保留的 typescript-eslint 7.18.0 依赖链。

1. 在 D 自己的分支中参考 C `4bba4aa` 的依赖修复，把 parser 和 eslint-plugin
   同步到 C 已验证的 `^8.71.1`。不要只升级其中一个。
2. 保留 D 的 testing-library、现有 Vite/Vitest、真实 API client 和测试，不把 C 的
   整份 package.json 或 package-lock.json 覆盖过来。
3. source-map-js 当前已是 1.2.2；同步 C 的 override 时保留这个修复，不降级。
4. 从修改后的 package.json 生成唯一锁文件，再 clean install，并验证 lint、测试、
   build、OpenAPI、audit 和 e2e。不要用 `npm audit fix --force` 盲目升级全栈，
   不改 CI 为忽略 high 或排除 dev 以绕过门禁。
5. 将依赖修复及必要状态记录提交到 D 的工作分支，让 PR #38 重新跑 CI。

package.json 中需对齐的两项是：

```json
{
  "@typescript-eslint/eslint-plugin": "^8.71.1",
  "@typescript-eslint/parser": "^8.71.1"
}
```

这是 devDependencies 的局部示例，不是要替换整个 package.json。
该修复现在即可开始，不依赖 C 的调度开发或 PR #34 已合并。

## D 第二项工作是同步基线并收尾 PR 38

C PR #34 经正式流程进入 main 后，D 再同步最新 main。当前模拟 C/D 合并已经确认
`apps/web/package-lock.json` 和 `notes/project_state.md` 有内容冲突，不应期待自动合并。

锁文件处理原则：先整合 package.json，保留 C 的安全修复和 D 的测试依赖，再使用
项目锁文件对应的 npm 流程重新生成 lock；不得整份取 C lock 或整份取 D lock。
动态文档同时反映 C 已完成第一批、D 已关闭安全门禁、生产调度是否真实实现，不能
将旧的“C/D 未交付”或尚未完成的计划当作当前事实。

在干净 D 工作树可按以下顺序操作：

```bash
git status --short
git fetch origin
git switch codex/frontend-integration
git merge origin/main
```

如果有未提交文件，先保留并处理，不 reset、不清空工作树。如果改用独立 D 修复分支，
从最新 D source 创建，提交 PR 时说明和原 PR #38 的关系，不制造两个相互覆盖的集成 PR。

刷新 OpenAPI 时，必须来自该集成基线中的真实 `apps.api.main.app.openapi()`；
不恢复自建路由、手写 Domain 类型或假响应模型。确认依赖基线及最新远端门禁后，
交 A 最终审计。D 的 Agent 不直接合并 main。

## D 第三项工作是真后端浏览器验收

在 C results 发布可运行后，用同一合成项目和单场景数据连接真实 FastAPI。
Vite 当前将 `/api` 代理到 `http://localhost:8000`，页面路径使用项目参数，
例如 `/projects/<project-id>/import`，不要恢复旧的无项目静态路由。

使用测试环境、临时 SQLite 和 C 的 test-only Provider 注入，不配置生产模式下的
fixture fallback。调用真实 HTTP 路由，不能以 Playwright `page.route()` 拦截结果
来声称完成真后端联调。现有 route 模拟测试仍应保留为独立快速回归。

### 必须保留的前端行为

- 复核队列由 canonical PENDING 派生，候选限当前 scene.cast_ids；UNKNOWN 不能直接确认。
- review_id 是 canonical dialogue ID，decision_id 是独立 UUID；同会话同内容重试复用
  请求身份，冲突后刷新真实版本；不得回退到二者混用的实现。
- 接受复核成功后刷新 authoritative structure，清空已失效结果；低 confidence 但
  APPROVED 的行不重新入队，也不伪造更高 confidence。
- 继续生成仅在同项目、无未决复核、ADAPT/PENDING 时启用；202 只表示请求被接受。
- 服务端有非台词未决 review 时，不能因为 UI 台词队列为空而绕过 review_required。
- screenplay 和 validation 为 null、rolebooks 为空时显示真实未就绪；null validation
  不显示“通过”，也不阻挡已就绪剧本的展示。
- 结果读取失败显示失败并清理旧结果，不把 500 当成尚未就绪，不补 Mock 数据。
- 切项目、换 run 和接受复核后，旧异步读回或旧轮询不能覆盖当前工作区。
- RunDrawer 不因 currentRun 对象更新而重复请求；验证固定状态下请求次数有界。
- 角色本台词逐行等于 canonical screenplay，对照使用真实 source_span_ids；
  scene_order 的零基值只在展示时转成一基编号，不修改 shared 数据。
- 角色本未就绪不导出整份剧本冒充角色本。当前 Word 导出是 HTML `.doc`，
  JSON 是页面 ViewModel，不宣传为 native DOCX 或 canonical artifact。

### D 新增的联合验收路径

1. 使用 C 提供的 test-only 初始化方法，取得临时 SQLite 中真实的 source、结构和
   REVIEW run；D 的测试入口加载这些真实 ID。可独立验证真实上传，但不把尚未
   接通的生产 ANALYZE 当作已完成；不在生产页面硬编码测试 ID。
2. 出现 PENDING 时确认继续生成不可用；完成 CONFIRM 和 UNKNOWN 改派各至少一个用例。
3. 确认最终复核后进入 ADAPT/PENDING，显式调用 resume，202 后只展示执行中。
4. 成功运行后读取同一 run 的剧本、角色本和真实校验报告，核对台词及证据对应。
5. 注入 C 提供的失败用例，确认没有新结果、没有假通过或旧角色本导出。
6. 在请求未结束时切换项目或 run，确认旧响应不会串入当前页面。
7. 保留 null validation、空角色本、409、422、5xx 的独立回归；合法纯旁白场景允许
   没有角色本，但不得给用户提供不存在的角色本。

D 附加浏览器视频或截图、网络请求与 run ID 的对应说明、测试环境配置和门禁结果。
必须标明哪些用例是合成响应、哪些用例是实际 HTTP 后端，不能把两者混写。
刷新后的 run/source discovery 不是当前已完成能力；如验收要求完整刷新恢复，
先由 C/D 提出接口安排，交 A 确认，不通过硬编码 ID 补功能。

## 两人的测试命令和交付清单

各自使用自己的干净集成基线和虚拟环境，不从另一位成员的工作树借入未提交代码。
工具链与 CI 对齐：Python 3.13、Node 24。以下命令不代表已经在你们的新提交上通过。

后端在仓库根目录：

```bash
python -m pytest
python -m ruff check .
python -m compileall -q apps packages scripts tests
python -m pip check
git diff --check
```

前端在 `apps/web`：

```bash
npm ci --registry=https://registry.npmjs.org
npm run lint
npm test
npm run build
npm run openapi:generate
git diff --exit-code -- openapi.json src/api/generated-schema.d.ts
npm audit --audit-level=high --registry=https://registry.npmjs.org
npm run e2e
```

若新增后端共享模型使 OpenAPI 改变，先提交经确认的生成文件，再重新生成并检查
稳定性；不得用“预期变化”解释未提交的漂移。若当前环境的 python3 不在项目虚拟
环境，设置 npm 生成步骤使用的 `PYTHON` 到该虚拟环境解释器。

两人提交时均提供：

- [ ] 工作分支、最新完整 SHA、PR 链接和集成基线。
- [ ] 实际完成项、明确未完成项、是否修改共享契约。
- [ ] 测试命令、实际 passed/skipped 数、失败或 warning 说明。
- [ ] 最新 SHA 的远端 Python/Web CI 证据和必需审批情况。
- [ ] 所有权边界说明及 A 需要复审的文件。
- [ ] 更新本分支的 project_state、交接入口及任务 handoff，保持事实与代码一致。

## A 的责任和验收顺序

A 负责候选编排与共享模型，审阅 C 的四项接入方案并将决定写入契约；共享字段如
确需变化由 A 统筹，不把决策责任含糊地留给 C 或 D。A 也负责对最新 SHA 的代码、
本地证据和远端门禁进行最终复核，决定是否进入正式合并流程。

建议合并与验收顺序：PR #34 第一批 → D 依赖修复及基线同步 → PR #38 → C 新运行
接入 PR → D 真后端验收增量。C 新 PR 和 D 修复可以提前并行准备；顺序不是要求
停止开发等待另一位成员。各阶段需满足自己的门禁，不要求 PR #38 为等待新调度
而继续带着漏洞阻挡停留。

不批准本轮顺便实施 VOICE_OVER/profile、全章聚合、自动 REPAIR、富文本、SSE、
通用队列或 DAG 框架、native DOCX、跨章节记忆。真实付费模型的质量验收另行授权；
fake Provider 的系统正确性通过不等于模型语义质量通过。

## 可直接交给 C 的 Agent 任务

> 你作为 C，先核对 PR #34 最新 SHA 和 CI，确认第一批修复已接收，不重做旧补丁，
> 不自动合并 main。读取本指导和 single_scene_execution_candidate_v0.1 契约，
> 从 C 最新基线建立独立 runtime 分支，吸收 A 的 6004aa9 与 ac3f035 代码及 fixture。
> 先向 A 提交原子 claim、事务发布、validation/run 绑定和发布后状态四项方案。
> 未确认前可准备模块与测试，不新增共享字段。确认后在 C 的 storage/runtime/API
> 接入 execute_single_scene；不用 latest、不绕过 canonical pending、不重复调用
> Provider、不组合逐次 commit 冒充原子发布。测试从真实 HTTP resume 触发生产执行，
> 使用 test-only fake Provider、临时 DB，证明失败不发布、版本变化不发布和新 Session
> 可读三类结果。提供 D 可用的 test-only REVIEW run 初始化；不冒充上游 ANALYZE
> 已生产接通。保留 A 的 normalizer/derive/validators；不改 D 页面、不发付费调用。
> 运行门禁，提交自己的 feature PR，附新 SHA、契约确认和验收矩阵。

## 可直接交给 D 的 Agent 任务

> 你作为 D，核对 PR #38 的最新基线。当前 b0bd271 已接收 A 前端修复，但 npm audit
> 有 9 个 high 关联项。先在 D 工作分支对齐 C 已验证的 parser/eslint-plugin ^8.71.1，
> 保留 D 的 testing-library 等依赖，整合 package.json 后重新生成 lock；不整份复制
> C lock，不执行 audit fix --force，不跳过安全门禁。PR #34 经正式流程进入 main 后，
> 同步 main，处理 lock 和 project_state 冲突，重跑全部门禁和真实 OpenAPI 生成。
> 不重写已修好的复核身份、Store 隔离或 null validation 口径。C 运行接入完成前保留
> 未就绪语义，不补假结果；接通后用测试环境真实 FastAPI 与 test-only Provider 做
> 浏览器联合验收，区分 route 模拟和真实 HTTP 证据。不改 shared Domain、后端调度或
> B Prompt，不实现 v0.2，不自行合并 main。提交自己的增量和实际验证结果给 A 复审。
