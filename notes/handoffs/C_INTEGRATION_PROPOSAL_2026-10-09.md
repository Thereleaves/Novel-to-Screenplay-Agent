# C → A：单场景执行接入方案（四项确认）

日期：2026-10-09。发出人：C。回复对象：`notes/contracts/single_scene_execution_candidate_v0.1.md` §4
与 `C_D_NEXT_STEPS_2026-10-08.md` §「实施前向 A 回复四个明确方案」。
集成基线：`codex/c-single-scene-runtime-20261008`（`4bba4aa` + A 编排分支 `6004aa9`/`ac3f035`，合并提交 `5c2a412`）。

> **状态更新（2026-10-09 第二轮）**：A 已在 `C_PR40_FIX_GUIDANCE_2026-10-09.md`
> 就本文的四项方案给出定稿决定（见文末「A 的决定」），并指出 PR #40 的两个
> 阻挡问题与一个全量稳定性问题。本文保留为设计依据；**实现状态与验收结论以
> 文末「PR #40 修复轮实现状态」为准**，旧段落中的“待 A 决定”“无 C 生产改动”
> 等表述已过期。基线：`main@dea2f44`（含 PR #39 与 PR #41）。

## 方案一：原子 claim 与版本标识

**Claim 动作**：`POST /resume` 在校验复核与阶段后，用**单条条件 UPDATE** 原子领取：

```sql
UPDATE agent_runs SET checkpoint = :claimed_checkpoint_json
WHERE id = :run_id AND checkpoint = :loaded_checkpoint_json
```

- `:loaded_checkpoint_json` 是本次请求读到的完整 checkpoint 字符串。SQLite 对同一
  `agent_runs` 行的写锁串行化两个并发 resume：只有一个 UPDATE `rowcount == 1`，另一个
  返回 0 → HTTP 409 `RESUME_ALREADY_CLAIMED`。
- claimed checkpoint 内容 = 读到的 state + `phase=ADAPT`、`lifecycle_status=RUNNING`、
  `task=None`、`screenplay_artifact_id=None`、`rolebook_artifact_ids=[]`（旧指针失效，
  满足 A 契约的 claim 前置）。`structure_artifact_id` / `source_artifact_id` 不变——
  它们就是本次执行的**版本标识**。
- **版本比较标识**：`(structure_artifact_id, source_artifact_id, checkpoint 原串)`。
  发布与失败写回都用同一条件 UPDATE 语义（WHERE checkpoint == claim 时的串），
  checkpoint 已变即拒绝，不覆盖较新的状态。
- 单行事务即领有提交边界；claim 提交失败（连接/锁超时）→ 不发任何模型请求。
- 重复 HTTP resume：第二个请求读到 RUNNING checkpoint → 409 `RESUME_ALREADY_RUNNING`。
  重复后台派发由任务注册表（进程内 `dict[run_id, task]` + 单进程前提）拒绝二次入队。

## 方案二：一次性事务发布与回滚

**发布写集**（一个 `session.commit()`，参照 `persist_review_acceptance` 的既有模式）：

1. `artifacts` 行 ×(1 screenplay + N rolebooks + 1 validation)，版本号在同一事务内分配；
2. `artifact_dependencies` 固定关联行（见方案三）；
3. `agent_runs.checkpoint` 条件更新为发布后状态（含各产物指针），WHERE 仍为 claim 串；
4. 旧产物不加删除标记——失效语义由"checkpoint 指针已换新"表达（与 PR #34 已交付
   的失效方式一致），历史行保留只读。

**文件策略**：所有 JSON 先写独占临时文件（`tempfile.NamedTemporaryFile` + `os.link`
原子发布，同 `4bba4aa` 已验证的 `_write_structure_file` 模式），**全部文件就绪后才开
始数据库事务**；事务失败则仅删除本次创建的文件（以"本次 version 是否已存在"判定，
不删他人产物）。不承诺跨文件系统/DB 的分布式事务；崩溃后可能残留未被引用的孤儿文件，
可由后续清理任务按"artifacts 表无对应行"识别。

**失败收尾**：FAILED / BLOCKED_REVIEW / 取消也走同一条件 UPDATE 写回（错误 checkpoint），
同样绑定 claim 串；claim 已失效则放弃写回（避免覆盖新状态），诊断日志不落原文与密钥。

## 方案三：validation 与 run/剧本的精确绑定（无新共享字段）

**采用 C 私有 `ArtifactDependency` 固定关联，不新增 `AgentState.validation_artifact_id`**：

- 发布时写两行关联（`relation` 用现有列存语义）：
  - `screenplay artifact → validation artifact`，`relation="validated_by"`；
  - `structure artifact → screenplay artifact`，`relation="derived_from"`；
  每次发布 (upstream, downstream, relation) 唯一，项目归属由 artifacts 行的
  `project_id` 间接保证。
- `GET /results` 的 validation 投影：从 **当前 checkpoint 的 screenplay_artifact_id**
  出发查 `validated_by` 下游，恰好一行 → 返回该 envelope；0 行 → `null`（真实未就绪）；
  >1 行 → 500 `VALIDATION_BINDING_AMBIGUOUS`（明确失败，不猜 latest）。
- 旧剧本失效后其指针已不在 checkpoint，旧 validation 自然不可达——满足"不作 fallback"。
- 不开发通用 DAG；`relation` 取值固定枚举，仅此两种。
- **[需 A 冻结]** 若 A 判定未来需要 checkpoint 直读 validation（无 screenplay 中转），
  再由 A 统筹 additive `validation_artifact_id`；本方案在"validation 必须跟随 screenplay"
  的语义下不需要新字段。

## 方案四：发布后的 Phase / lifecycle 口径

- **发布成功**：`phase=VERIFY`，`task=None`，`lifecycle_status=COMPLETED`，
  `progress=1.0`，checkpoint 携带 screenplay/rolebook/validation 指针。
  **单场景生成完成 = 本次 run COMPLETED**；该 run 的范围就是这一场（输入约束已保证
  整结构单场景），因此不把一场冒称整章——多场景输入在 claim 前即拒绝。
- **EXPORT（Markdown/Word）不在本轮**：`EXPORT` phase 与文件导出属独立任务；COMPLETED
  语义=「本 run 的三类产物已发布且可读」，页面不得宣称"已导出文件"。
- **项目完成**：以「项目唯一 run COMPLETED 且无未决复核」为准，由 D 按页面对 run 状态
  投影展示；C 不新增 project 级状态字段。
- BLOCKED_REVIEW 写回：`REVIEW/WAITING_REVIEW`（A 已返回的 state 原样落库）；
  FAILED 写回：`ADAPT/FAILED`（`errors[-1]` 保留安全 AgentError）。两者都不是完成。

## A 的决定（2026-10-09 定稿；替代上文所有「需 A 冻结 / 拍板」条目）

来源：`C_PR40_FIX_GUIDANCE_2026-10-09.md` §「A 对接入方案的决定」。批准设计方向
**不表示 PR #40 当时实现已通过验收**，仅表示以下约束取代本文旧待决条目：

1. 接受完整 checkpoint **原串**作为条件更新依据：只读一次原串，从它解析状态、
   校验资格并构造领取状态；条件更新比较的必须也是这份原串。
2. 接受三类产物及运行结果指针在同一数据库事务提交；文件不覆盖已有版本；
   失败只清理本次创建的文件；任何失败不得出现半套可读新结果。
3. 接受 C 私有固定关联 `screenplay → validation`（`validated_by`），**不新增**
   `AgentState` 字段；报告必须同项目且类型正确，关联歧义明确失败，不回退
   project latest；发布成功的 run 必须可读唯一报告。
4. 单场景成功发布后采用 `VERIFY / COMPLETED`、`task=None`、`progress=1.0`；
   这只表示本 run 的三类结果已发布，**不表示已导出文件或整个项目已完成**。
5. FAILED 的校验诊断保留在 A 返回的 `state.validation_issues`，随失败 checkpoint
   条件化写回；**本轮不创建失败 validation 结果产物**（即上文旧条目 4 按 A 决定
   定为"不落产物"）；对外错误保持安全文案。
6. 同意 A 原有手动调用接缝测试屏蔽生产派发以保留其验证范围；C 的新增链路测试
   必须执行真实 HTTP → 后台任务 → 持久化 → 新 Session 读回，不能屏蔽此链路。

## PR #40 修复轮实现状态（C 已按 A 指导整改，待 A 复审）

基线 `main@dea2f44`（PR #39 + PR #41 已合入）；分支
`codex/c-single-scene-runtime-20261008`。

**必修一 · 领取一致性**（`apps/api/routers/runtime.py` 的 `resume_run`）
- 只读一次 checkpoint 原串，state 由该串解析；pending/阶段/状态校验与
  `claimed_state` 构造全部基于这一快照；CAS 的 expected 也是这份原串。
- 冲突与数据库故障分离：`ClaimStaleError` → 409 `RESUME_ALREADY_CLAIMED`（不派发、
  零模型调用）；其余 → 500 `RESUME_PERSISTENCE_FAILED`；两者都先 `rollback()`。

**必修二 · 异常脱敏**（`apps/api/single_scene_runner.py`）
- 错误消息改为固定文案表（`_FAILURE_MESSAGES`），不再截断 `str(exc)`；
  日志只记录 run / 受控错误码 / `type(exc).__name__`；`%r`、`str(exc)`、
  异常载荷、traceback 一律不记录、不持久化。
- 接入 PR #41 的 `SingleSceneInputError` → `SINGLE_SCENE_STATE_INVALID`；用可信
  claim 状态收尾，无有效 checkpoint（claim 串解析失败）时不伪造写回。
- 取消（`CancelledError`）完成条件化清理后继续传播，不转成功、不隐式重试。

**必修三 · 后台任务生命周期**
- 注册表改为**启动前占位**（`_Dispatching`），启动后替换为真实句柄；回收按句柄
  身份比较（`_release`），旧任务收尾不会误删新任务登记。
- 派发失败/被拒且无在途任务时，条件化还原为领取前快照（`_release_claim`），
  run 不永久停在 RUNNING；已在途时保持 claim 不变并返回 409。
- 测试侧新增 `drain_jobs()`：收尾前等待本用例线程结束，再恢复 Provider/注册表；
  纯 HTTP schema 用例（`tests/test_runtime_openapi_contract.py`）显式注入不执行
  的派发器，链路测试仍真实执行。

**回归测试**：新增 `tests/integration/test_single_scene_claim_and_error_safety.py`
（领取时序注入、并发 resume、Provider 工厂/输入解析/失败清理的敏感标记、派发失败
收尾、取消收尾）；`tests/integration/test_single_scene_runtime_chain.py` 保留真实
HTTP → 后台 → 持久化 → 新 Session 读回的链路覆盖。

**仍需 A 复审/验收**：A 按新 head 重跑审计（尤其并发复核覆盖、敏感错误、后台任务
收尾）；`tests/integration/test_runtime_single_scene_acceptance.py` 与
`test_single_scene_candidate_mainline.py` 中 C 加的 `_no_production_dispatch`
仍属 A 文件，需 A 确认；远端 CI（web lint/build/vitest、OpenAPI drift、audit、
Playwright）以 GitHub 结果为准。
