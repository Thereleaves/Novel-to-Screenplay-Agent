# A/C/D 执行安排：当前修复验收与单场景生产闭环

日期：2026-10-01  
编制人：A — Tech Lead / Agent & Integration Owner  
文档性质：任务安排与验收计划；不是新功能已经实现的证明。  
正式仓库：`Thereleaves/Novel-to-Screenplay-Agent`

## 0. 一句话安排

**现在通知 C/D 验收并接收已经交付的修复；A 并行准备单场景编排与测试。
当前基线验收合并后，再完成 A/C 的真实执行与结果发布，最后由 A/C/D 联合验收。**

区分两批，不要求 C/D 为接收现有修复而先实现整个系统：

- 第一批：C 后端补丁接收、PR #34 更新；D 前端修复接收与工程回归。
- 第二批：`resume → ADAPT → DERIVE → VERIFY → 发布产物 → 前端真实读取`。

本文件明确 Owner 和交付要求；新增内部接口、运行完成口径、validation 关联方式
须由 A/C 在编码前共同核对并由 A 冻结。本轮文档不新增 API/Domain 字段，不改保真规则。

## 1. 当前事实与领取材料

### 1.1 本次文档生成时的远端核实

| 用途 | 分支 | 已核实 head |
|---|---|---|
| 主线 | `main` | `8f84bb42e639432917fdec597b106e4edecf36de` |
| C PR #34 源分支 | `feat/c-runtime-persistence` | `c580323571171c8de40d45d5a411b99745ad2da6` |
| C 需要接收的 A 后端补丁及联合测试 | `codex/a-single-scene-joint-acceptance-20260930` | `fc2821a34b70d2926cf42ea9c4cb4b19f82cad3b` |
| D 原新交付 | `codex/frontend-integration` | `29a935c3626d1b32383a5bead17375efc29eecc0` |
| D 需要接收的 A 前端修复及交接文档 | `codex/a-d-frontend-audit-20261001` | 本轮写文档前为 `240e46f8291ce0161bc29bb6eed14c6a4893c276` |

前端修复实现提交为 `a2c68e67b978c560e0dc5e30e3dbafb9b4cdf490`；该分支后续
追加分工/交接文档不会改变此已验证实现。每位成员执行前仍须 fetch 并重新确认 refs。

重要依赖：A 前端修复分支已经包含 C/A 的后端联合验收基线，不是只包含 React 修改。
其中 `apps/api`、`packages`、`.github` 相对 `fc2821a` 没有新增实现改动。
D 原新交付相对当时 main 落后 100 commits，不能把其旧快照原样当成主线新基线。

### 1.2 必读材料

- [项目执行约束](../agent.md)、[当前状态](../project_state.md)、[AI 交接入口](../AI_HANDOFF.md)。
- [A 后端单场景联合验收与 C/D 交接](A_SINGLE_SCENE_JOINT_ACCEPTANCE_2026-09-30.md)。
- [A 对 D 新前端的审计与修复](../reviews/A_D_FRONTEND_AUDIT_2026-10-01.md)。
- [既有复核与 Runtime 契约](../requirements/A_P0_REVIEW_RUNTIME_CONTRACT.md)。
- `apps/web/README.md`：实际前端命令、类型来源和能力边界。

这些材料在 A 前端修复分支中齐全。若 C 的当前分支没有新前端报告，可直接阅读 A
分支或本文件；不要为查看文档把整条前端分支合入 C 的后端 PR。

### 1.3 已完成与未完成

已完成并本地验证：

- C/A 合法改派和非法 decision_id 修复、12 项后端离线联合验收。
- D 的正式 OpenAPI、真实复核队列、独立幂等身份、显式 resume、Drawer 循环、
  null validation、异步隔离及角色本导出问题修复。
- A 前端修复分支：186 前端测试、4 Chromium 模拟回归、482 Python passed / 16 skipped；
  lint 零错误/零警告，build、Ruff、compileall、pip check、OpenAPI 稳定性通过，audit 零漏洞。

未完成或未独立证实：

- C/D 对上述修复的正式接收、对应 PR 更新与远端 CI/审批；main 尚未含该联合基线。
- `resume` 自动执行 Provider ADAPT、派生、校验与安全发布。
- validation artifact 的实际物化与 `/results` 返回：当前代码仍固定 `validation=None`。
- 真实后端驱动的浏览器闭环；当前 4 项是 route simulation，不是真实 API 证明。
- 完整章节生成、整章语义质量、进程重启后的自动执行恢复。

以上测试计数只是已审计 revision 的历史凭证，不是后续交付必须照抄的计数。

## 2. A/C 后续分工总表

| 任务 | 唯一 Owner | Reviewer / 配合方 | 边界 |
|---|---|---|---|
| 当前后端补丁接收、PR #34 更新 | C | A | C 接收现有修复，不重写复核规则 |
| 当前前端补丁接收与前端 PR | D | A；C 核对 API | D 接收现有修复，不发明第二套契约 |
| 单场景编排输入/输出、阶段与错误契约 | A | C；D 核对展示影响 | 先冻结小接口，不能各自定义状态模型 |
| ADAPT 语义节点接线与严格 normalization | A | B 审查语义边界；C 提供 Provider | 复用 B Prompt 和 C Provider，不调 Prompt、不重做网络层 |
| DERIVE 角色本 deterministic core | A | C | 从同一 canonical screenplay 派生，不再次生成台词 |
| VERIFY 聚合、通过条件与失败分类 | A | C | 复用现有 validators，不自行降低门禁 |
| HTTP resume 的领取、后台启动与失败收尾 | C | A | 不把 202 或 RUNNING 当完成 |
| SQLite/JSON 结果发布、版本检查与清理 | C | A | A 不在编排中直接 commit；C 不复制 Agent 业务逻辑 |
| validation artifact 关联与真实结果响应 | C | A 审定契约；D 消费 | 报告绑定同次执行，不使用项目最新记录碰运气 |
| Provider timeout/retry/cap、调用日志与成本 | C | A | 复用既有实现，调用数如实统计，不记录密钥/原文 |
| 后端联合回归与最终集成门禁 | A | C 提交故障/存储测试；D 提交浏览器测试 | 本地、远端、真实模型证据分别记录 |
| 页面状态/结果/证据与真实 API 浏览器验证 | D | A；C 提供环境 | 无需承担 Agent、Provider 或 DB 实现 |

目录边界：

- A：`packages/agent/`、`tests/agent/`、联合 `tests/integration/`、契约/ADR/集成说明。
- C：`apps/api/`、`packages/infra/`、`packages/storage/`、对应 Runtime/API/Storage tests。
- D：`apps/web/` 与其前端测试；生成类型只能由真实 OpenAPI 再生成。
- B：现行 Prompt 与语义/保真评审；PR #36/Issue #37 重新签字独立等待。

跨 Owner 文件改动先说明原因与范围；共享模型改动须 A 审定并同步 C/D，不能作为
“顺手修复”混入当前 PR。已有人工确认不改变文本、证据、模型 confidence。

## 3. 第一批：C 现在的安排

### 3.1 目标

将 A 已验证的后端修复纳入 PR #34，并返回可复核验收结果。
**拉取最新版不等于接收补丁；本地合入不等于远端 PR 已更新。**

具体接收：

1. `REASSIGN_SPEAKER` 构造规则显式传入必填 `type`。
2. 非法 decision_id 在请求模型层返回 422，不把空 ID 改派变成 500。
3. 联合验收测试与正式 OpenAPI 的对应约束。
4. 保留原子 review 保存、receipt 重放及旧下游产物失效的现有语义。

### 3.2 建议执行步骤

在 C 自己的仓库中操作，先读约束并检查工作树；有未提交文件先停下保护，不自动
stash、reset、checkout 覆盖或强推。以下示例假设本地目标分支已存在且工作树干净：

```bash
git status --short --branch
git fetch origin
git switch feat/c-runtime-persistence
git merge --ff-only origin/feat/c-runtime-persistence
git merge --no-edit origin/codex/a-single-scene-joint-acceptance-20260930
git diff --check
```

若本地分支不存在，可从同名 origin 分支建立 tracking branch；若 fast-forward 失败或
出现冲突，审查实际差异后正常处理，不用 `-X ours` 或 `-X theirs` 批量吞掉他人改动。

使用 C 的项目虚拟环境运行后端全量门禁，并按现有 CI 执行 OpenAPI/前端相关检查。
通过后再执行明确目标的 push：

```bash
git push origin HEAD:refs/heads/feat/c-runtime-persistence
```

这会更新 PR #34 的 head，不需要另造一个重复后端 PR。若 PR 状态已变化，先核实再
调整，不拿本文件的历史 PR 状态代替远端事实。

### 3.3 C 第一批验收清单

- [ ] CONFIRM 与合法改派都成功；UNKNOWN 不允许直接确认。
- [ ] review 路由身份和 decision_id 区分清楚；相同请求重放不多写结构/receipt。
- [ ] 错版本、非法角色和非法 ID 被明确拒绝，失败不写入部分接受结果。
- [ ] 所有类型的未决 review 保留；队列中未支持的项目不能被擅自清除。
- [ ] 接受后失效旧产物；最后一条复核完成进入 ADAPT/PENDING。
- [ ] 当前 resume=202 只是接受/领取，不报告真实生成完成。
- [ ] 全量门禁通过；反馈真实 commit、PR URL、CI 链接和遗留问题。

第一批不要求 C 同时实现整个第二批调度，否则当前补丁验收和新功能范围会混在一起。

## 4. 第一批：D 现在的安排

### 4.1 目标与领取分支

接收 `codex/a-d-frontend-audit-20261001`，审查修复，确认没有页面回归。
无需重新手工修复 A 已交付的问题，也不是只 `pull` D 自己的旧分支。

先看前端 delta 和后端边界：

```bash
git status --short --branch
git fetch origin
git diff origin/codex/a-single-scene-joint-acceptance-20260930 origin/codex/a-d-frontend-audit-20261001 -- apps/web .gitignore
git diff origin/codex/a-single-scene-joint-acceptance-20260930 origin/codex/a-d-frontend-audit-20261001 -- apps/api packages .github
```

第二条 diff 在本次已验证交付中为空。不能把前端分支中继承的 C/A 文件误认为 D 新实现。

若工作树干净、D 没有额外新提交，可按以下方式接收：

```bash
git switch codex/frontend-integration
git merge --ff-only origin/codex/frontend-integration
git merge --ff-only origin/codex/a-d-frontend-audit-20261001
```

若自己的分支已有额外提交，ff-only 失败是正常保护：审查后正常合并；不 reset、不强推。
接收和测试后，推送 D 的源分支，创建/更新一个明确的前端 PR，报告 head 和 CI。
本文件不自动创建 PR；PR 的 base/依赖必须核对，不直接把混合分支绕过后端审查合进 main。

### 4.2 D 第一批验收清单

- [ ] 真实模式从 canonical PENDING 行生成队列，不调用 Mock-only review-list API。
- [ ] APPROVED 低 confidence 行不再次进入待确认；缺少 confidence 不显示伪造的 1.0。
- [ ] 确认/改派使用 canonical review ID、独立 decision_id、正确版本和 nullable speaker。
- [ ] 网络重试、409 刷新和界面提交状态符合正式 API。
- [ ] 继续生成实际调用 resume；202 不显示已生成/校验通过。
- [ ] Drawer 固定状态下不循环请求；空产物/null validation 与实际请求失败区分展示。
- [ ] 切换项目/运行无旧数据串入；没有后端的功能不声称执行成功。
- [ ] 角色本缺失不误导出剧本；Word 标明 HTML .doc，JSON 标明 ViewModel。
- [ ] clean install、lint、单测、build、OpenAPI drift、audit 和浏览器测试通过。

D 现在可以完成修复接收与模拟浏览器验收；真实执行闭环验收需等第二批 Runtime 可用。
刷新后的 run/source discovery 当前仍未实现，不把该能力写进本轮通过清单。

## 5. 第二批之前：A/C 必须冻结的小接口

这一节是**待 A/C 确认后落地的接线要求**，不是当前已有 API。
在两方各自实现之前，将确认结论写入一份短契约并配 fixture；A 负责最终冻结。

### 5.1 运行范围与完成口径

- 初次成功闭环建议使用只包含一个 canonical Scene 的合成项目，使单场景完成与本次
  run 的实际范围一致，避免把多场景章节的第一场冒称整章完成。
- 若要支持从多场景 StoryStructure 中选一场，A 必须先定义选择规则、范围持久化与
  页面提示；C/D 复核影响。不私自在 resume body 新增 scene_id，也不静默选择第一场。
- `COMPLETED`、progress=1 和 EXPORT 的含义要有合同与测试；产物可读不等于文件已导出。
  复用现有 Phase 转移，不能把本批次阶段性成功写成整章/P0/自动 REPAIR 全部完成。

### 5.2 A 的编排入口与 C 的适配器边界

逻辑输入采用已有类型：

- `AgentState`，以及该 checkpoint 指向的确切 `StoryStructure` 和 `SourceSpan[]`。
- 经确认的 scene_id、target_format，以及注入的 C `LLMProvider`。

A 的逻辑输出应包含同一次执行的 canonical 剧本、角色本、聚合校验结果及状态变化。
建议为内部 typed result，不增加第二套 public Domain/API schema。函数名和精确签名由
A 提交小契约后冻结，不让 C 从脚本或测试私有 helper 猜调用方式。

A 编排不依赖 FastAPI Request、SQLAlchemy Session，不写文件、不提交 DB、不创建后台
任务；Provider I/O 通过依赖注入完成。C 读取、调度、记录和发布，调用 A 的统一入口。
状态进度若需中途写回，通过明确回调/结果接口交给 C，不能两方竞争覆盖 checkpoint。

### 5.3 校验报告绑定：必须补齐的现有缺口

当前 `AgentState` 有 `validation_issues`，**没有 `validation_artifact_id`**；
`get_run_results()` 仍固定返回 `validation=None`，虽然 ArtifactEnvelope 已支持
ValidationReport 类型。因此，“调用 validator”不等于“前端能读到校验报告”。

A/C 必须确定：

1. 如何给聚合 ValidationReport 分配并保存 artifact。
2. 如何绑定本次 run、结构版本和 screenplay，而不是读取项目任意最新报告。
3. 接受新的复核决定后，旧报告如何失效，不与新结构/新剧本混用。
4. `/results` 如何返回当前同一执行的 validation envelope。

优先复用现有索引/关联和 canonical models；如必须增加 checkpoint 或 API 字段，先由
A 审定最小 additive 契约，C 补兼容及 OpenAPI tests，再由 D 生成类型。文档本身没有
批准任意新增字段或数据库迁移框架。

### 5.4 失败与安全发布

- 非法上下文和待复核项在 Provider 之前拒绝；不能为让流程前进绕过它们。
- Provider/raw/normalization/derive/validation/publish 任一失败，不发布新的成功结果。
- 明确通过条件以现有 report/invariant 为准；不能将 warnings 一概当失败，也不能
  为通过而删除错误、改证据或抬高 confidence。
- 运行失败可保存 FAILED checkpoint、AgentError、调用日志和诊断，不等于成功发布。
- review 已失效并清空的旧指针，不因生成失败重新激活；历史产物保留不代表当前有效。
- 发布前再次核对输入 structure artifact 与领取依据相同，避免提交过时输入的结果。

## 6. 第二批：A 的开发任务

### A-1：编排契约与 deterministic 编排

复用现有：

- `packages/agent/vs1b.py::run_vs1b_one_scene()`：最多一次逻辑 ADAPT 调用与严格规范化。
- `packages/agent/validation/rolebooks.py::derive_rolebook()`。
- `validate_references()`、`validate_rolebook_consistency()`、`validate_evidence_integrity()`。
- `AgentState`、`AgentError`、`next_phase()`、`to_run_status()` 与 Domain models。

实现顺序：

1. 检查本次运行范围、pending review、完整 scene spans/cast 与输入版本依据。
2. 调用既有 VS1B，处理 NOT_RUN/失败，不把没有生成当成功。
3. 构造范围明确的 CanonicalScreenplay，并确定本次角色本集合。
4. 确定性派生角色本，保持 line_id/text/order/cue 与同一剧本一致。
5. 聚合真实校验结果，保留 issue，不捏造空报告或 passed=true。
6. 返回候选结果供 C 发布；发布成功之前不宣称成功完成。

测试先用 recording fake Provider 与合成原文，覆盖成功及每个失败入口。
既有保真规则不变：QUOTE 不能伪造；legacy NARRATOR/INNER_VOICE 保持当前 ACTION/null
呈现，不进入人物角色本；不提前实施 v0.2 VOICE_OVER/profile/inner owner review。

### A-2：交付给 C 的材料

- 一个公开、稳定的内部调用入口与输入/输出/错误说明。
- 可离线运行的单场景合成 fixture 和 recording fake。
- 编排/派生/校验 tests；输入不被修改，未决 review 导致 Provider 零调用。
- 成功候选与失败诊断的示例；阶段性成功与全 run 完成的准确口径。
- 允许 C 用 fake 返回值独立测试 Runtime，不需要复制 A 的生成算法。

### A-3：A 可以现在并行做什么

在独立新开发分支准备契约、fixture、编排与测试；未经确认不编辑 C/D 源码。
新分支可基于已经核实的 A 后端补丁基线，但最终 PR 必须更新到统一主线并重新回归。
不要把新调度代码继续堆进当前修复验收分支；本分工文档是该分支的文档同步而非新实现。

## 7. 第二批：C 的开发任务

### C-1：resume 领取与后台执行

- 保留 HTTP 202 的 accepted 语义，不让请求阻塞到模型生成结束。
- 从可信 run/checkpoint 取输入，检查 project/source/structure 归属与 review。
- 保证同一 run 的首次领取唯一；重复请求不启动第二个 job/第二次逻辑生成。
  这是本切片的最小安全要求，不扩展成 P1 分布式调度系统。
- 后台执行时创建独立 DB Session，不复用生命周期已结束的 request Session。
- 入队/启动失败、执行异常或超时必须收尾为可读失败，不能永久留在 RUNNING。
- 采用现有技术栈的最小实现；不未经讨论新增 Celery、Redis、第二套 Agent framework。
- 复用 Provider cap、finish_reason fail-closed、timeout/retry 和安全 telemetry。

### C-2：原子可见的结果发布

保存的是同一次执行的 screenplay、rolebooks、validation，以及对应的 checkpoint。
关键目标：读者看不到部分发布，checkpoint 不引用未写完或缺失文件。

建议发布边界：

1. 准备并校验不可变候选文件，尚不更新当前成功指针。
2. 在受控提交边界内验证领取/输入版本，保存 artifact 索引与关联，绑定 checkpoint。
3. 成功后统一可见；失败回滚 DB，并处理仅本次尝试产生的不可见候选文件。
4. 用新 Session 和真实 `/results` 读回，验证不是借用内存对象或 fake fixture。

注意：当前 `save_artifact()`、`persist_run()`、`flush_llm_logs()` 各自可能 commit。
顺序调用它们不是整批原子发布，日志 flush 也不能提前提交产物事务。C 提供专用受控
适配器，A 只提供 typed 候选结果。文件系统与 SQLite 不是天然跨介质事务，需明确
临时文件、可见性与失败清理策略；不宣称已经具备全进程崩溃自动恢复。

### C-3：返回真实状态和校验报告

- `/runs/{run_id}` 返回实际阶段、lifecycle 和错误；progress 不伪造完成。
- `/results` 返回同一运行/输入版本的合法 lowercase envelopes。
- 执行前或尚未发布时，保持真实 null/[]；不能塞入 demo 产物。
- 成功发布后 validation 非空且是真实 report，不继续固定 None。
- 失败诊断与成功产物保持语义区分；报告引用、版本和失效方式按 A/C 冻结契约实现。

## 8. 第二批：D 的后续安排

D 第一批验收结束后，先保持既有五端点接线，不为后台“看起来在跑”硬填结果。
收到 A/C 的契约及可运行环境后：

1. 若正式 OpenAPI 变化，重新生成类型，不直接手改 generated-schema。
2. 连接真实 API，使用合成单场景项目完成导入/复核/继续/轮询/读取结果。
3. 记录实际 screenplay、rolebook、validation artifact IDs 与状态变化，验证证据关联。
4. 覆盖后台失败、未决复核、重复点击、报告未就绪和项目切换。
5. 新增后端驱动的浏览器测试/可复现脚本；其请求不得用 page.route 伪造为生产结果。

生产链路回归允许后台注入 test-only Provider，但必须真实经过 HTTP、调度、存储和
读取；记录为“真实 API + fake Provider”。真实模型测试另列，不混写为真实 LLM PASS。

## 9. 联合验收矩阵

| 场景 | 必须观察到的结果 | 主测试 Owner |
|---|---|---|
| 尚有任一 pending review | 拒绝 resume；不领取 job；Provider 零调用 | A + C |
| 合法继续 | 返回 202 accepted；后台实际开始；202 时不报结果完成 | C |
| 顺序/并发重复继续 | 最多一次领取/一次逻辑生成；其他请求明确冲突/拒绝 | C |
| 非法 scene/cast/span 或输入不一致 | Provider 前拒绝，无新成功结果 | A + C |
| 模型失败/超时/length/raw 不合法 | FAILED/明确诊断，无新成功产物可见 | C + A |
| normalization/QUOTE/引用不合法 | 阻止发布，不删错误、不改原文来凑通过 | A |
| Rolebook 派生 | 约定角色集合的本人台词 coverage/text consistency 为 100% | A |
| VERIFY 不满足通过条件 | 无新成功结果；保存真实 issue/失败诊断 | A + C |
| 写文件或 DB commit 注入失败 | 无部分当前结果、无 checkpoint 悬空引用；只清理本尝试文件 | C |
| 发布前结构依据已变化 | 拒绝提交旧输入结果，不覆盖当前状态 | C |
| 成功后关闭/重开 Session | 剧本、角色本、报告及 checkpoint 仍一致可读 | C + A |
| 新复核决定失效旧结果 | 旧报告/剧本不与新结构混用，不恢复旧失效指针 | C + A |
| 真实 API 前端路径 | 三类结果可展示，证据正确，null/错误/单场景范围不误报 | D |

首次联合验收的 Provider 默认使用 fake。真实付费模型调用另行由 A/C 明确授权、
次数与输入来源；只用合成/有使用权限的材料，不提交密钥、原文或 raw response。
基础持久化读回不等于进程重启自动重新调度；未覆盖的场景必须列为未验证。

## 10. 门禁与合并顺序

### 10.1 现有命令

后端，仓库根目录、已激活项目虚拟环境：

```bash
python -m pytest
python -m ruff check .
python -m compileall -q apps packages scripts tests
python -m pip check
git diff --check
```

前端，`apps/web`：

```bash
npm ci
npm run lint
npm test
npm run build
npm run openapi:generate
git diff --exit-code -- openapi.json src/api/generated-schema.d.ts
npm audit --audit-level=high
npm run e2e
```

OpenAPI 导出需要后端 Python 依赖。若项目环境不是默认 python3，用
`PYTHON=/path/to/.venv/bin/python npm run openapi:generate`。先提交正确的生成产物，再
重生成检查 drift；不能把合法首次更新误记成漂移，也不能在检查后悄悄接受未知 diff。
浏览器环境需先安装 Chromium；本地 Node 25 的通过不替代远端 Node 24 CI。

现有 CI workflow 触发为 pull_request 和 push-to-main；普通 feature push 不构成该
workflow 的通过证据。截图检查栏为空时，不能写“CI 已通过”。

### 10.2 推荐合并顺序

```text
C 接收 A 后端修复 → 更新 PR #34 → A 审查 / CI 通过 → 经明确授权合并后端
                                      ↓
D 接收 A 前端修复 → 更新到新 main → A/D 审查 / CI 通过 → 经授权合并前端
                                      ↓
A 编排契约与测试 → C 调度/安全发布 → A/C 集成与 D 真实 API 验收 → 后续独立 PR
```

C/D 可以现在并行接收、审查、测试；前端进入 main 的依赖顺序不能倒置。
第二批 A/C 可先在独立分支并行编排/适配器测试，但涉及共同接口要先冻结，最终在
相同基线验收。计划文件不代表授权成员直接合并 main，更不允许为了消除冲突恢复旧 API。

## 11. 交付反馈模板

每位成员回复以下内容，避免只说“改好了/拉了/已 merge”：

```text
成员与任务批次：
源分支与 base commit：
接收的 A 分支/commit：
本次交付 head commit：
PR URL 与目标分支：
允许修改目录及实际修改范围：
执行的测试命令、通过/失败/跳过数量：
OpenAPI 是否变化及是否同步生成：
CI URL、实际检查状态：
验收类型：纯函数 / fake Provider / 真实 API / route simulation / 真实模型
尚未实现、尚未验证及下一依赖：
是否可合并、依据和需要 A 决定的事项：
```

截图可辅助说明，但不能替代 revision、日志与 CI 链接。A 按最新 head 复审，反馈后
再次更新提交时，旧 head 的通过证据不能自动覆盖新 head。

## 12. 可直接发到工作群的通知

### 给 C

> @C，请先验收并接收 `codex/a-single-scene-joint-acceptance-20260930` 的后端补丁，
> 将合法改派、decision_id 校验和联合测试纳入 `feat/c-runtime-persistence`，推送更新
> PR #34，反馈 head、测试及 CI 链接。本批不要求把下一阶段全部实现后才交付。
> 随后按本文件与 A 冻结小接口：A 负责单场景编排/派生/校验；C 负责 resume 后台执行、
> Provider 运行边界、状态落库、安全发布和 validation 结果关联。不要复制 A 的业务
> 流程或自行更改 Domain。新功能用独立 PR，不混入已经验收的修复范围。

### 给 D

> @D，请验收并接收 `codex/a-d-frontend-audit-20261001` 的修复，先读 A 的前端审计
> 报告。本地回归已通过，请复核真实队列/幂等身份/显式 resume/Drawer/null/异步隔离/
> 导出行为，反馈接收后的 head、测试结果和 PR/CI。无需手工重做修复，不强推覆盖自己
> 的新提交。正式合并等待 C/A 后端基线；当前浏览器 route simulation 不等于真实生成。
> 第二批 Runtime 可用后，再连接真实 API 验收剧本、角色本和校验报告。

### A 的同步说明

> A 现在并行准备编排契约、单场景 fixture 和失败门禁测试。当前修复验收与下一阶段
> 开发分开；A/C 接口先冻结，后台执行与结果发布完成后，由 A/C/D 做第二次联合验收。
> 不提前实施 v0.2，不抬高 confidence，不把 202 或一场通过当作整章/P0 已完成。

## 13. Agent 执行提示词

### C Agent：第一批接收

> 先完整阅读仓库执行约束、当前 project_state 和本文件。检查 Git 工作树、fetch 后
> 核实 PR #34 源分支及 A 后端补丁 revision，保护未提交文件。仅接收当前改派/
> decision_id/OpenAPI/联合测试补丁到 C 源分支，不夹带第二批生产调度，不合入 A
> 前端分支。测试通过后推送源分支更新 PR #34，按第 11 节反馈。不直接合并 main，
> 不强推、不降低复核和证据门禁，不把本地通过写成远端 CI。

### D Agent：第一批接收

> 先读执行约束、状态、本文件和 A 前端审计报告。保护工作树，fetch 核实 A 修复分支，
> 审查相对 fc2821a 的 frontend delta，接收后跑既有前端与 OpenAPI 门禁。若有额外
> 新提交，正常处理差异，不 reset 或强推。不得重新手写 Domain、伪造产物/校验通过
> 或实现未授权的 P1；真实闭环未通时如实标记。推送交付并按第 11 节反馈，不直接
> 合并 main；合并前确认 C/A 先决代码与远端 CI。

### A Agent：下一阶段准备

> 本轮若被明确要求开始开发，只在独立新分支完成单场景编排接口、合成 fixture 和
> fake-first 测试；复用 VS1B、Rolebook 和三类 validator。先与 C 确认第 5 节范围、
> 状态完成口径、输入快照、validation 绑定与发布接口，不擅自写 C API/DB 或 D 页面。
> 不实现队列框架、整章、v0.2 或无界 repair。按第 9 节证明失败不产生成功候选，
> 更新交接材料并报告准确边界。本文件生成本身不代表编排已开始或已实现。

## 14. 完成定义与本轮文档边界

第一批完成：成员接收修复，最新 head 有审查/门禁凭证，按依赖和授权进入 main。
第二批完成：真实 resume 触发执行，同次产物经过校验和安全发布，真实 API/存储读回
与前端展示均通过，不依赖测试代码手工跑编排或 route 伪造结果。

仍需明确区分：单场景系统链路通过、真实模型语义质量通过、完整章节/P0 完成。
自动 Target Repair、整章循环、native DOCX、SSE、刷新 discovery 与重启恢复不因
本次计划被自动标记完成；后续独立排期，不以跳过测试充当验收。

本轮仅生成/同步这份任务文档及索引与状态，不修改 runtime/frontend 代码，不代发
工作群消息，不创建/合并 PR，不覆盖 C/D 源分支。真实执行状态以最新 refs 与反馈为准。
