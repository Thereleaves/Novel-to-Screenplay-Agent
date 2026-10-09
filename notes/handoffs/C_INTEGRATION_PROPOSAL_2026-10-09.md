# C → A：单场景执行接入方案（四项确认）

日期：2026-10-09。发出人：C。回复对象：`notes/contracts/single_scene_execution_candidate_v0.1.md` §4
与 `C_D_NEXT_STEPS_2026-10-08.md` §「实施前向 A 回复四个明确方案」。
集成基线：`codex/c-single-scene-runtime-20261008`（`4bba4aa` + A 编排分支 `6004aa9`/`ac3f035`，合并提交 `5c2a412`）。

本文件是 C 的接入提案；四项方案中标注 **[需 A 冻结]** 的条目在 A 确认前不进入生产代码。
当前分支已只包含 A 的候选编排代码（45 项 A 测试与全量 526 passed），无 C 生产改动。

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

## 需 A 拍板的最小集合

1. 方案一/二的条件 UPDATE + claim 串作为版本标识：是否接受为定稿语义；
2. 方案三的 `ArtifactDependency` 固定关联（不新增共享字段）：是否批准；
3. 方案四的 COMPLETED 口径（单场景 run 完成即 COMPLETED、EXPORT 另立）：是否批准；
4. FAILED 时 validation 诊断（A 返回的 `result.validation`）是否允许持久化为
   **非结果产物**的关联行（供 D 展示失败原因），还是仅留在日志。C 倾向后者（更简单）。

4. FAILED 时 validation 诊断（A 返回的 `result.validation`）是否允许持久化为
   **非结果产物**的关联行（供 D 展示失败原因），还是仅留在日志。C 倾向后者（更简单）。
5. **（新增，本轮实测产生）** `POST /resume` 现已真实派发生成任务，A 的联合测试
   `tests/integration/test_runtime_single_scene_acceptance.py` 中"显式调用 VS1B 前后
   checkpoint 不变"的断言会与后台任务竞争（无 `DEEPSEEK_API_KEY` 时任务安全失败、
   checkpoint 被写为 FAILED）。C 在该文件加了 autouse `_no_production_dispatch`
   （屏蔽 `spawn_execution_job`）以保留 A 的原始验证范围，生产调度改由 C 的
   `tests/integration/test_single_scene_runtime_chain.py` 覆盖。**该文件属 A，
   请 A 确认此处理，或改为由 A 按新语义重写用例。**

## 本轮实现状态（C 已完成，待 A 复核）

- 方案一~四已按上文落地：`packages/storage/single_scene_runtime.py`、
  `apps/api/single_scene_runner.py`，`POST /resume` 接通 A 的 `execute_single_scene`。
- 实测 A 侧失败分类：Provider 异常 → `VS1B_PROVIDER_FAILED`（`detail.cause_type` 保留
  异常类名，文案为通用安全文案）；伪造台词 → `VS1B_NORMALIZATION_FAILED`；
  C 侧输入装载失败（多场景等）→ `SINGLE_SCENE_EXECUTION_FAILED`。三者均 FAILED
  且不发布任何产物。
- 后台任务的关键约定：HTTP 层 claim 提交后的 checkpoint 串即后台任务的 CAS 基线；
  `data_dir` 由 HTTP 层显式传入，避免后台线程另取全局 settings。
- 门禁：551 collected / 0 failed、Ruff、compileall、pip check 通过。
