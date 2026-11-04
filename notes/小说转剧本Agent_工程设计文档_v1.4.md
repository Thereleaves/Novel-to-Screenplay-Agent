# 小说转剧本 Agent

## v1.4 · P0 Agent Runtime Contract Baseline

| 文档项 | 内容 |
|---|---|
| 版本 | v1.4 · P0 Agent Runtime Contract Baseline |
| 日期 | 2026-09-08 |
| 最近状态复核 | 2026-10-09 · PR #34/#38/#39 已合并；A 输入异常边界修复位于独立分支；C 的 PR #40 按 A 下发的修复指导整改中（基线 main@dea2f44） |
| 上一基线 | v1.3 · P0 Contract Closure Baseline |
| 当前里程碑 | A_CANDIDATE_MERGED_MAIN_VIA_PR39 / C_RUNTIME_INTEGRATION_PR_OPEN / PENDING_A_FREEZE_ON_FOUR_PROPOSALS |
| 用途 | P0 实现、联调、OpenAPI、Golden Fixture 和验收的当前工程基线 |

## 0. 继承与变更边界

**2026-11-03 开发分支增量（未合并 main）：** 本文中的 PR/里程碑状态为历史记录，
当前实现状态以 `project_state.md` 顶部为准。单章多场景链路、项目重入已实现；
结构复核新增版本化私有快照与 GET/accept/continue 接口：别名在已有候选间定归属，
低置信度角色/场景可确认，保留原始置信度和证据。未解决实体/规范名冲突不可直接确认。
复核通过仍停在 REVIEW/PENDING，必须显式继续 ATTRIBUTE_DIALOGUE，再进入既有台词
复核和 ADAPT；不得从无台词的结构核心直接生成剧本。私有快照不修改 canonical Domain，
通过现有 ArtifactDependency 固定绑定，决策/回执/新结构/checkpoint 同事务保存。
本增量按课程功能完善推进，演示材料、生产级恢复、多章节记忆均非近期任务。
原生 DOCX 已用于剧本与角色本的浏览器下载。固定样本离线入口现核验分析、生成、
角色本及源顺序，保存完整历史失败与每样本一份的 11/11 历史结果基线；只读导出统一了
浏览器证据格式，未更改历史库/文件或新增模型调用。人工内容签收和 Windows Office
实际排版仍待验收；重放清单与审计记录见 README 的固定样本评测节。

本版本基于 v1.3。v1.3 中未被本文件修改的产品目标、P0/P1/P2 范围、Domain v0.1.3、
Evidence、Correction、评测指标、团队 ownership 和非功能要求继续有效；发生冲突时以 v1.4
为准。v1.3 保留为历史基线，不回写已经发生的状态变化。

v1.4 的实质变化：

- A1/A1.1/A1.2 Domain Contract v0.1.2 已合并到 `main` 并完成回归验证。
- C parser、ProviderAdapter、SQLite/artifact、`agent_runs` 和 FastAPI skeleton 已合并验证。
- D frontend PR #5 仍为 `BLOCKING_CHANGES_REQUIRED / D_FURTHER_FIX_REQUIRED / NOT_MERGED`，
  不阻塞 A2。
- A2 严格、可序列化的 `AgentState`、`AgentError`、`RunLifecycleStatus` 和 `RunStatus`
  已合并 main。
- REVIEW bypass、VERIFY 分流和外部状态投影已由纯确定性 helper 实现。
- run API 精确方向冻结为直接返回 `RunStatus`，不引入空壳 `RunEnvelope`。
- C 的数据库和 FastAPI 适配及 SQLite compatibility fix 已通过 PR #7 合并 main；长期
  storage/API ownership 已返回 C。
- A4-min correction runtime 已通过 PR #12 合并并在 main 回归验证。
- B Batch 1 已通过 PR #9 合并，Golden/StoryStructure 已被 VS-0 重新消费验证。
- PR #13 runtime fixes 已合并 main；`MAX_SOURCE_HANZI` 配置、Hanzi 阈值及主线回归已验证。
- fixture-driven VS-0 已跑通 parser、StoryStructure、Human Review correction/confirmation、
  REVIEW → ADAPT 与 test-only ScreenplayScene evidence validation；同步 PR #13 后 final gate
  再次通过并已由 PR #15 合并 main，真实模型改编仍待 VS-1。
- Domain Contract v0.1.3 additive extension 增加 `Task.EXTRACT_STRUCTURE`，不改变 artifact
  `schema_version = "0.1"`、Phase、Pydantic artifact fields 或 persistence schema。
- Issue #10 已通过 PR #16 合并；B structure/dialogue/cast/alias contract closure 已通过 PR #17
  合并并验证。
- A5.1a 与 A5.1b 已分别通过 PR #18、PR #19 合并 main；B Prompt Runtime 已通过 PR #20
  合并，`structure_extract@v0.1` 与 `dialogue_attribute@v0.1` 均为
  `APPROVED_FOR_RUNTIME`，`PROMPT_RUNTIME_ASSET_MISSING` 已解除。
- VS1A 已实现 `LLMProvider` dependency-injected orchestration、recording-fake S0/S1/FULL、
  完整 Scene spans/cast guard、失败传播、call trace 和 REVIEW/ADAPT routing；真实 Provider
  因 `DEEPSEEK_API_KEY` 缺失尚未验证，VS1B 与 A3 未开始。

## 1. 当前 P0 北极星

```text
Golden Chapter
→ SourceSpan
→ StoryStructure
→ Human Review
→ One Canonical Screenplay Scene
```

当前只构建单章 vertical slice。多章节 Project Memory、Character Knowledge Boundary、通用
artifact DAG、用户主动局部改写、TipTap、迁移框架和生产级恢复仍为 P1 或 Stretch。

## 2. 分层与所有权

| 层 | Owner | 当前职责 |
|---|---|---|
| `packages.domain` | A | 业务 artifact contract；Domain revision v0.1.3 additive patch |
| `packages.agent` | A | runtime state、lifecycle、确定性路由、公共投影 |
| `packages.infra` / `packages.storage` / `apps.api` | C | parser、provider、persistence、FastAPI adapter |
| AI prompts / fixtures / eval | B | 语义任务、Golden 数据、Prompt Contract、指标 |
| `apps.web` | D | UI、生成 OpenAPI 类型、Mock、E2E、Demo |

共享类型必须复用：

```python
from packages.domain import Phase, Task, ValidationIssue
```

不得在 Agent、API、AI 或前端手写第二套 canonical `Phase`、`Task`、
`ValidationIssue` 或 Domain model。

## 3. A2 Agent Runtime Contract v0.1

### 3.1 公共入口

消费者只从稳定入口导入：

```python
from packages.agent import (
    AgentError,
    AgentState,
    RunLifecycleStatus,
    RunStatus,
    needs_review,
    next_phase,
    to_run_status,
)
```

所有模型使用 Pydantic v2、`extra="forbid"`，并可做 JSON dump/roundtrip。列表和字典使用
`default_factory`。Runtime state 不保存数据库 session、ORM object、HTTP request/response、
ProviderAdapter、LLM client、function/tool 或 UI state。

### 3.2 `AgentState` 精确字段

| 字段 | 类型 | 语义 |
|---|---|---|
| `run_id` | non-empty `str` | 一次运行的逻辑 ID |
| `project_id` | non-empty `str` | 所属项目 ID |
| `phase` | `Phase` | 当前工作流阶段；默认 `INGEST` |
| `task` | `Task \| None` | 当前细粒度任务 |
| `lifecycle_status` | `RunLifecycleStatus` | 显式生命周期；默认 `PENDING` |
| `progress` | `float` in `[0, 1]` | UI hint；不参与路由 |
| `source_artifact_id` | non-empty `str` | 当前 run 的源 artifact |
| `structure_artifact_id` | `str \| None` | StoryStructure artifact |
| `screenplay_artifact_id` | `str \| None` | CanonicalScreenplay artifact |
| `rolebook_artifact_ids` | `list[str]` | 派生角色本 artifacts |
| `correction_rule_ids` | `list[str]` | 已应用/关联修正规则 |
| `pending_review_ids` | `list[str]` | 未解决人工确认项；review 唯一来源 |
| `validation_issues` | `list[ValidationIssue]` | 内容/artifact 校验问题 |
| `retry_count` | `dict[str, int >= 0]` | 按 task/tool key 的重试计数 |
| `prompt_versions` | `dict[str, str]` | 本次运行实际使用的 Prompt 版本 |
| `errors` | `list[AgentError]` | runtime/tool/workflow 错误 |

不增加 `current_artifact_id`。外部结果指针按 screenplay → structure → source 的优先级从现有
artifact 字段投影，避免第二 source of truth。

### 3.3 `AgentError`

| 字段 | 类型 |
|---|---|
| `code` | non-empty `str` |
| `message` | non-empty `str` |
| `phase` | `Phase` |
| `task` | `Task \| None` |
| `retryable` | `bool` |
| `detail` | JSON value or `None` |

`ValidationIssue` 表示内容/artifact validation；`AgentError` 表示 runtime、tool 或 workflow
failure。P0 不建立复杂 Exception hierarchy。

### 3.4 生命周期

```text
PENDING
RUNNING
WAITING_REVIEW
COMPLETED
FAILED
```

不变量：

- `FAILED` 必须至少包含一个 `AgentError`。
- `WAITING_REVIEW` 必须有非空 `pending_review_ids`。
- `COMPLETED` 不能仍有待审项。
- `phase == EXPORT` 不自动表示完成；完成由 `lifecycle_status` 明确表达。

### 3.5 `RunStatus` 精确字段

| 字段 | 类型 | 来源 |
|---|---|---|
| `run_id` | non-empty `str` | `AgentState.run_id` |
| `project_id` | non-empty `str` | `AgentState.project_id` |
| `phase` | `Phase` | current phase |
| `task` | `Task \| None` | current task |
| `status` | `RunLifecycleStatus` | lifecycle + review projection |
| `progress` | `float` in `[0, 1]` | UI hint |
| `review_required` | `bool` | `needs_review(state)` |
| `result_artifact_id` | `str \| None` | most advanced primary artifact |
| `error` | `AgentError \| None` | latest runtime error |

`RunStatus` 已足以作为 POST/GET response，因此 v0.1 不创建 `RunEnvelope`。

## 4. Deterministic Transition Contract

`next_phase()` 是纯函数，不执行 LLM、tool 或 LangGraph，不修改传入 state。

| 当前 Phase | 条件 | 下一 Phase |
|---|---|---|
| `INGEST` | — | `ANALYZE` |
| `ANALYZE` | pending review 非空 | `REVIEW` |
| `ANALYZE` | pending review 为空 | `ADAPT` |
| `REVIEW` | pending review 非空 | `REVIEW` |
| `REVIEW` | pending review 已清空 | `ADAPT` |
| `ADAPT` | — | `DERIVE` |
| `DERIVE` | — | `VERIFY` |
| `VERIFY` | `has_repairable_issues=True` | `REPAIR` |
| `VERIFY` | `has_repairable_issues=False` | `EXPORT` |
| `REPAIR` | — | `VERIFY` |
| `EXPORT` | terminal/idempotent routing | `EXPORT` |

`ValidationIssue` 当前没有 `repairable` 字段，A2 不修改 Domain。A3/A4 后续计算显式的
`has_repairable_issues` runtime signal。

## 5. Human Review 与 Projection

唯一 review 规则：

```python
needs_review(state) == bool(state.pending_review_ids)
```

`AgentState` 不保存 `review_required`。`to_run_status()` 的确定性优先级：

1. 显式 `FAILED`；
2. 显式 `COMPLETED`；
3. 有待审项则 `WAITING_REVIEW`；
4. 显式 `PENDING`；
5. 其他状态为 `RUNNING`。

## 6. Run API 方向

```text
POST /api/projects/{project_id}/runs/analyze
→ RunStatus

GET /api/runs/{run_id}
→ RunStatus
```

`POST .../runs/analyze` 不返回裸 `StoryStructure`。结构是独立 artifact，通过：

```text
GET /api/projects/{project_id}/structure
```

或后续 artifact endpoint 获取。A2 只冻结契约，不实现 C-owned endpoint。

## 7. C Runtime Compatibility Audit

### 7.1 当前真实 shape

`packages/storage/models.py.AgentRun` 当前包含：

```text
id (primary key / logical run_id)
project_id
stage (string, default INGEST)
status (string, default pending)
checkpoint (Text, JSON comment, default empty)
error (Text, default empty)
created_at
```

当前没有显式 `phase`/`task` 拆分、result/current artifact 字段、typed lifecycle、更新时间/
完成时间，也没有 provisional `RunStatus` response model 或 `/runs` endpoint。这些字段明确是
C runtime skeleton；A2 不修改它们。

### 7.2 Alignment matrix

| C Current | A2 Canonical | Required C Follow-up |
|---|---|---|
| `AgentRun.id` | `AgentState.run_id` / `RunStatus.run_id` | adapter 将 row `id` 作为逻辑 `run_id` |
| `AgentRun.project_id` | `project_id` | 保持命名与非空校验一致 |
| `stage: str` | `phase: Phase` + `task: Task \| None` | 读取时 parse enum；持久化 `.value`；评审是否拆列 |
| `status: str = "pending"` | `RunLifecycleStatus` uppercase values | adapter 显式映射；不得创建第二套 canonical enum |
| `checkpoint: Text` | complete `AgentState` JSON | 使用 `model_dump_json()` / `model_validate_json()`；定义空值策略 |
| `error: Text` | `AgentError` / `RunStatus.error` | JSON adapter；外部投影使用 latest error |
| no result field | artifact IDs + projected `result_artifact_id` | 从 checkpoint 投影或另提 schema change，不复制 current pointer |
| `created_at` only | persistence metadata outside A2 | C 保留；若需 updated/finished 时间另行提案 |
| no response model | `RunStatus` | FastAPI 直接复用 canonical response model |
| no run endpoint | two frozen run routes | C 实现 endpoint 与 contract/integration tests |

C 可以先通过 checkpoint adapter 兼容当前 schema。是否拆分列或迁移属于 C 的后续提案，不是
A2 顺手改库表的理由。

### 7.3 Runtime Persistence Compatibility

P0 保持 canonical runtime 与 physical database 分层：

```text
AgentState.phase          → agent_runs.stage
AgentState.lifecycle_status → agent_runs.status
complete AgentState      → agent_runs.checkpoint JSON
latest AgentError        → agent_runs.error JSON / empty string
AgentState.task          → checkpoint only
```

`AgentState` 仍是完整内部状态，API 仍直接投影 canonical `RunStatus`。为兼容现有 SQLite，物理
表继续使用 legacy `stage` 列，不要求 `phase` 或 `task` 列。`stage` 只保存 `Phase.value`，不得
重新混合 Phase 与 Task。P0 不引入 Alembic 或通用 migration framework。

新 canonical row 必须通过 checkpoint 完整往返。没有有效 canonical checkpoint 的旧 run row
可以被明确拒绝；不得通过伪造 Task、source artifact 或其他必填状态来“恢复”。未来如需按 Task
查询、长期保留历史 run，或规范化物理列，由 C 单独提出 migration proposal。

该决策由 ADR-014 记录，并有 legacy-schema regression 与真实 SQLite API smoke 证明：只有
`stage` 的当前 main 数据库可直接运行 POST analyze 和 GET run，不需要 `ALTER TABLE`。

### 7.4 C Handoff / Future Runtime Work

A 因 C 暂时不可投入、PR #7 blocker 阻塞主线而临时修改 C-owned persistence code。PR #7 合并
后，`packages/storage/`、`apps/api/`、run persistence/API 和未来 migration 工作仍归 C。

完整原因、技术债与 C 后续事项见
`notes/handoffs/C_RUNTIME_ALIGNMENT_FOLLOWUP.md`。未来数据库 normalization 不得静默修改
`packages.agent` 的 canonical `AgentState`、`RunStatus`、Phase/Task 或 lifecycle contract。

## 8. B Immediate Deliverables

AI Semantic Contract Matrix 已完成。B 的首次提交已包含：

- Golden Chapter；
- expected `structure.json`；
- 10 annotated snippets；
- `structure_extract@v0.1`；
- `dialogue_attribute@v0.1`；
- `screenplay_generate@v0.1`。

修订版 delta re-audit 已证实 C parser 可稳定生成 219 个合法且唯一的 SourceSpan，
`expected_structure.json` 与 Domain v0.1.3 兼容，且所有 canonical ID 和引用合法。
RawCharacter mapping、screenplay REVIEW-first 和 annotation metadata 已修复，Batch 1
已通过 PR #9 合并并在 VS-0 中消费，不再要求 B 提交该批次修改。

Golden/标注数据的 rights-safe 替换仍是公开或课程发布前风险，但不阻塞内部 P0。
screenplay 在无法解析 speaker 时的 schema-valid pause response 留作 VS-1 follow-up。
全部输出仍必须通过 Domain v0.1.3，不允许 free-form canonical IDs，必须保留 SourceSpan
evidence，低置信度必须进入 review。详细边界与验收见
`notes/requirements/B_P0_AI_DELIVERABLES.md`。

## 9. D Frontend Status

D 的 partial frontend foundation 仍在 `feat/frontend` / PR #5 独立修复，当前未合并。
2026-09-09 delta re-audit 已确认 conflict marker 与 lint blocker 关闭，但 lockfile/`npm ci`、
production build、Vitest、Playwright、Domain v0.1.3 mock alignment 和 A2 runtime mock alignment
仍未通过。当前 synthetic merge 无冲突，D branch 落后 main 两个提交；这不等于 merge-ready。
D 必须继续修复、同步 main、重跑门禁后再次请求审计；A2 不 checkout、不修改、不合并 D
分支。完整动态证据见 `notes/reviews/D_FRONTEND_PR5_DELTA_REAUDIT.md`。

## 10. Stage Dependency

```mermaid
flowchart TD
    A1["A1/A1.2 Domain v0.1.2\nmerged + main verified"] --> A2["A2 Runtime Contract\nimplemented + tested"]
    C0["C Runtime Foundation\nmerged + verified"] --> CR["A/C Runtime Contract Review"]
    A2 --> CR
    CR --> CAPI["C aligns persistence + implements RunStatus APIs"]
    BM["B Semantic Matrix complete"] --> BD["B Batch 1 merged\nmain verified"]
    BD --> VS0["VS-0 fixture slice\nmerged + main verified"]
    VS0 --> I10["Issue #10 / PR #16\nEXTRACT_STRUCTURE merged"]
    I10 --> BC["PR #17\nB contract complete"]
    BC --> NORM["A5.1a structure core\nmerged + main verified"]
    NORM --> DLG["A5.1b dialogue normalization\nmerged + main verified"]
    DLG --> PR20["PR #20 Prompt Runtime\nmerged + approved"]
    PR20 --> VS1A["VS1A fake S0/S1/FULL\nimplemented + tested"]
    VS1A --> VS1REAL["VS1A real S0 → S1 → FULL\ncredential gated"]
    DF["D PR #5 independent fixes"] --> DAPI["D regenerates OpenAPI types"]
    CAPI --> DAPI
    CAPI --> VS0
    DAPI --> VS1REAL
```

## 11. A2 Milestone Status

| Item | Status |
|---|---|
| AgentState | `IMPLEMENTED_TESTED` |
| AgentError | `IMPLEMENTED_TESTED` |
| RunLifecycleStatus | `IMPLEMENTED_TESTED` |
| RunStatus | `IMPLEMENTED_TESTED` |
| Phase/Task reuse | `IMPLEMENTED_TESTED` |
| deterministic transitions | `IMPLEMENTED_TESTED` |
| REVIEW bypass | `IMPLEMENTED_TESTED` |
| VERIFY routing | `IMPLEMENTED_TESTED` |
| public import contract | `IMPLEMENTED_TESTED` |
| C persistence/API alignment | `MERGED_MAIN_VERIFIED` |
| LangGraph/tools | `OUT_OF_A2_SCOPE` |
| A3 | `PR24_MERGED / DETERMINISTIC_VALIDATORS_AND_DERIVE_IMPLEMENTED / A_CANDIDATE_MERGED_MAIN_VIA_PR39 / C_PRODUCTION_PUBLICATION_PR_OPEN` |
| A4-min correction runtime | `MERGED_MAIN_VERIFIED / PR_12` |
| A5 | `A5_1A_MERGED_MAIN_VERIFIED / A5_1B_MERGED_MAIN_VERIFIED / NORMALIZATION_COMPLETE` |
| Prompt Runtime | `PR_20_MERGED_MAIN_VERIFIED / APPROVED_FOR_RUNTIME` |
| VS1A | `AUDIT_PASS / MERGE_READY / REAL_PROVIDER_CREDENTIALS_MISSING` |
| VS1B | `NORMALIZER_AND_DIAGNOSTIC_MAIN / A_CANDIDATE_MERGED_MAIN_VIA_PR39 / C_PRODUCTION_RESUME_PR_OPEN / REAL_PROVIDER_NOT_VERIFIED` |

## 12. Quality Gates

A2 acceptance requires:

```text
tests/agent
tests/domain
full pytest
ruff check .
compileall packages apps
pip check
git diff --check
```

The dynamic command results, branch, commit, PR, and blocker state are recorded only in
`notes/project_state.md`.

## 13. Architecture Decisions

- ADR-011 freezes P0 Domain Contract closure.
- ADR-012 freezes the dialogue-block speaker invariant.
- ADR-013 freezes the Agent Runtime Contract described here. The number is ADR-013 because ADR-012
  was already occupied; historical ADRs are not overwritten.
- ADR-014 freezes the P0 runtime persistence compatibility decision: physical `stage` is retained,
  Task remains checkpoint-only, and a migration framework stays deferred.

## 14. Next Engineering Gate

创建并合并 VS1A PR。提供现有 `DEEPSEEK_API_KEY` 后严格按 real S0 → S1 → FULL 执行；
FULL 通过后才消费 real pending reviews、进入 Human Review/A4。VS1B one-scene adaptation、
A3 deterministic validation 与 stretch correction types 仍是后续独立任务。

## 15. A4-min Correction Runtime

P0 Human Review 使用已有 typed `CorrectionRule` 驱动纯确定性应用：

```text
StoryStructure
  ↓ apply_correction(ALIAS_REMAP | REASSIGN_SPEAKER)
corrected StoryStructure
  ↓ record_correction_resolution(review_id, rule.id)
pending_review_ids
  ↓ needs_review / next_phase
REVIEW（仍有待审）或 ADAPT（全部清空）
```

`ALIAS_REMAP` 验证 source/target Character 和 stale source，移动指定 alias，不改变 Character ID、
canonical name、Scene、Dialogue 或 provenance。未提供 source 时不猜测 alias 全局唯一，只确保
target 包含 alias。

`REASSIGN_SPEAKER` 验证 DialogueLine、source/target Character 和 stale speaker，把目标 line 的
`speaker_id` 指向 target 并设为 `CHARACTER`；line ID、text、scene、evidence、confidence 和其他
dialogue 保持不变。两类 correction 重复应用均产生相同语义结果。

Review resolution 只移除指定 `pending_review_id` 并去重记录 `correction_rule_id`，不直接改变
phase 或 lifecycle。既有 `needs_review()`/`next_phase()` 决定多 review 保持 REVIEW、最后一个
review 清空后进入 ADAPT。

### Affected artifact policy

P0 使用固定 mapping，不建立 generic DAG：source 与当前 structure 不作为下游 stale artifact；
若已物化，则按 screenplay → rolebooks 原顺序返回并去重。`get_affected_artifacts()` 只识别 ID，
不删除数据库记录、不重写 artifact、不调用 C API。真正 invalidation/re-run 由 A5 integration
消费这些 stale IDs。

## 16. VS-0 Fixture-driven Vertical Slice

VS-0 使用合并到 main 的真实 C parser、B Golden fixture 和 A4-min correction runtime，建立
可重复的确定性联调路径：

```text
Golden Chapter
  → parse_text()
  → exact Golden SourceSpans (219 unique)
  → expected StoryStructure (12 Characters / 4 Scenes / 173 Dialogues)
  → AgentState(REVIEW, ATTRIBUTE_DIALOGUE)
  → 3 fixture PENDING reviews
  → 1 confirmation + 2 REASSIGN_SPEAKER corrections
  → pending_review_ids cleared
  → next_phase() == ADAPT
  → test-only ScreenplayScene validation
```

已验证：parser 输出精确匹配、Domain schema、fixture 内 ID 引用、A4 correction 的保护字段、
逐条 review bookkeeping、REVIEW → ADAPT，以及 11 个 test-only screenplay blocks 的 speaker
和 SourceSpan evidence 不变量。

在 PR #13 合并后，VS-0 分支已无冲突同步最新 main，并重新通过 semantic、demo、focused、
full regression、Ruff、compileall、依赖完整性与 diff gate；同步没有引入 Domain、C production、
D frontend 或 B fixture mutation。VS-0 随后通过 PR #15 合并 main，并在主线复现通过。

未验证：真实 LLM/Provider、API/DB orchestration、candidate normalization、真实
`adapt_scene`、模型输出 repair 和 CanonicalScreenplay 生成。test-only
ScreenplayScene 明确不是模型输出，因此不得将 VS-0 解释为真实 ADAPT 或完整 First Vertical
Slice 已完成；这些能力属于后续 VS-1 gate。

## 17. Issue #10 Shared Structure Task Contract

P0 runtime 将 `structure_extract@v0.1` 冻结为一次 monolithic AI structure extraction：

```text
SourceSpan[]
  → phase = ANALYZE
  → task = EXTRACT_STRUCTURE
  → prompt_version = structure_extract@v0.1
  → raw semantic structure candidate
  → A5.1a deterministic structure-core normalization（MERGED_MAIN_VERIFIED）
  → A5.1b deterministic dialogue normalization / assembly（MERGED_MAIN_VERIFIED）
  → StoryStructure
  → REVIEW or ADAPT
```

同一次 Provider 调用只记录一个 `EXTRACT_STRUCTURE` task。`RESOLVE_CHARACTERS`、
`SPLIT_SCENES`、`ATTRIBUTE_DIALOGUE` 不删除，保留为 future fine-grained orchestration、
alternative pipeline 和 debug/eval decomposition；当前 monolithic route 不重复执行或记录这些
task，避免 latency、token/cost、retry_count 与 AgentState.task 重复计账。

`alternative_speakers` 是 raw/review-only metadata，不是 canonical `DialogueLine` 字段。候选可在
raw/review/eval 层保留，但必须在 canonical normalization 前剥离；共享层用 `review_status` 和
pending review workflow 表达歧义。历史 v1.3 原文保留并附 `SUPERSEDED` 注释。

### B/C/D impact

| Owner | Required change | Effect |
|---|---|---|
| B | `NO_SHAPE_CHANGE` | `structure_extract@v0.1` 映射 `Task.EXTRACT_STRUCTURE`；当前 Prompt 无需修改 |
| C | `NO_IMPLEMENTATION_CHANGE / NO_DB_CHANGE` | 未来调用传 task/prompt_version；Task 仍仅在 checkpoint JSON |
| D | 当前无需修改 | 下次基于 OpenAPI regenerate types 时自动获得 `EXTRACT_STRUCTURE` |

Domain Contract revision 为 v0.1.3；所有 artifact `schema_version` 保持 `"0.1"`，无需 migration。
PR #16 已合并 Issue #10，PR #17 已合并 B contract closure，PR #18 已合并 A5.1a，PR #19
已合并 A5.1b，PR #20 已合并 B Prompt Runtime。A5.1 deterministic normalization 已完成。

## 18. A5.1a Deterministic Structure-Core Adapter

公共入口位于 `packages.agent`：严格的 `RawCharacter`、`RawScene`、`RawUnresolved`、
`RawStoryStructure` 以及 `normalize_structure_core()`。Raw 类型是 B prompt 与应用层之间的
adapter contract，不是第二套 shared Domain schema。

确定性流水线冻结为：

```text
RawStoryStructure + SourceSpan[] + project/chapter context
  → strict raw validation
  → exact SourceSpan reference and scene-coverage validation
  → RawCharacter grouping
  → normalized-whitespace alias ownership scan
  → ALIAS_CONFLICT detection
  → conflict alias filtering
  → canonical Character materialization
  → normalized exact cast resolution
  → canonical Scene materialization
  → StoryStructure(dialogues=[])
```

所有 Character/Scene ID 复用 `packages.domain.ids`。alias normalization 只执行首尾 whitespace
移除与内部连续 whitespace 折叠；multi-owner 或显式 conflict alias 在人工/Local Canon 明确解决
前不得进入任何 `Character.aliases`。unknown cast 被丢弃并生成 `ENTITY_UNSURE` diagnostic；
conflict cast 不任意选择 owner。低置信度实体及受歧义影响的 canonical artifacts 进入
`pending_review_ids`，normalizer 本身不推进 lifecycle。

场景边界必须引用已提供的 SourceSpan，连续、互不重叠并完整覆盖输入；unknown/stale span
hard fail。Raw-only metadata 在 materialization 时剥离，输入保持不变，结果可重复。fixture
regression 机械消费现有 B Golden，验证 12 Characters、4 Scenes、canonical IDs/cast_ids、
`老板娘` canonical alias owners = 0 与 invalid refs = 0，未修改 Golden。

明确不在 A5.1a：RawDialogueSet、DialogueLine、ATTRIBUTE_DIALOGUE runtime、真实 Provider/LLM、
repair、storage/DB/API/frontend、LangGraph、通用 entity resolution。A5.1a 已通过 PR #18 合并
main，其 Character/Scene/cast 输出是 A5.1b 的唯一 canonical authority。

## 19. A5.1b Deterministic Dialogue Adapter and Assembly

A5.1b 按 canonical Scene 逐场处理，不引入 aggregate raw schema 或第二套 Scene authority：

```text
RawDialogueSet + canonical Scene/Characters + SourceSpan[]
  → strict raw/source/speaker validation
  → earliest evidence rank + raw-order tie-break
  → make_dialogue_line_id(scene.id, ordinal)
  → DialogueLine[] + canonical pending_review_ids
  → assemble onto unchanged A5.1a structure core
  → StoryStructure
```

Speaker policy 冻结为：`CHARACTER` 必须指向当前 Scene cast 内 canonical Character；
`UNKNOWN` 必须为 null 并进入 PENDING；`NARRATOR`/`INNER_VOICE` 必须为 null 且
NOT_REQUIRED。任何越界 speaker、unknown/stale/cross-scene SourceSpan 或非法组合均 hard fail，
不自动扩大 cast、不回退 alias lookup、不编造 evidence。

Raw `reasoning`/`alternative_speakers`/`review_reason` 仅保留在 adapter-local review payload，
不进入 shared Domain。pending identity 使用最终 DialogueLine ID，因此可直接复用 A4
`REASSIGN_SPEAKER`；待审清空后既有 `next_phase()` 进入 ADAPT。assembly 只附加
DialogueLine，不重建 Character/Scene、不修改 cast 或 alias。

A5.1b 已通过 focused、A5.1a regression、A4 bridge、B contract、VS-0、Golden mechanical 和
full quality gates，且未修改 Domain、Prompt、Golden、C/D production code；当前状态为
`MERGED_MAIN_VERIFIED`。

## 20. VS1A Provider Orchestration

VS1A 只贯通真实 structure pipeline 所需的最小 A-owned orchestration，不实现通用 pipeline
engine、LangGraph、storage/API run orchestration 或 screenplay generation：

```text
SourceSpan[]
  → B structure_extract runtime
  → LLMProvider.generate_json(EXTRACT_STRUCTURE)
  → RawStoryStructure → A5.1a
  → canonical Characters / Scenes / cast_ids
  → per canonical Scene:
      full cast + full Scene SourceSpans
      → B dialogue_attribute runtime
      → LLMProvider.generate_json(ATTRIBUTE_DIALOGUE)
      → RawDialogueSet → A5.1b
  → assemble_story_structure
  → pending_review_ids → REVIEW or ADAPT
```

公共入口与 VS1A-local result/trace types 位于 `packages.agent`。structure、one-scene、full 三种
checkpoint 模式复用同一实现；one-scene 稳定选择第一个至少有两个 cast 的 Scene，否则选择
第一个 Scene。full 的 dialogue 调用数来自实际 canonical Scene 数量，不写死 Golden 4。

A orchestration 主动确保每次 dialogue builder 收到 `Scene.source_span_ids` 对应的完整、有序
SourceSpan 和与 `Scene.cast_ids` 一一对应的完整 canonical Character；任何 duplicate、missing、
unknown 或 cross-scene 引用 hard fail。speaker name/alias fallback、fuzzy matching、cast expansion、
evidence invention 与坏 Scene 跳过均禁止。structure pending 后接 Scene 顺序 dialogue pending，
稳定去重并写入 AgentState；路由复用既有 `needs_review()`/`next_phase()`。

测试使用 test-only recording fake 实现当前 `LLMProvider` Protocol，覆盖 S0/S1/FULL、动态
`1 + N` 调用、完整上下文、六类 fail-fast、pending merge、REVIEW/ADAPT 与 no-screenplay gate。
runner 只打印 counts、phase 和 Provider 已提供 telemetry，不打印 API key、完整原文或 raw
response；未暴露的 telemetry 保持 `None`，不估算。

当前实现与全量 regression 均通过。独立只读审计进一步确认：orchestration scope、test-only
Recording Fake、canonical Scene 驱动的动态 `1 + N`、完整 Scene spans/cast、fail-fast、既有
transition helper routing 与 no-screenplay boundary 全部满足；synthetic merge 与 cross-owner
scope audit 通过，状态为 `AUDIT_PASS / MERGE_READY`。

以上为 2026-09-19 的 VS1A 审计记录，不覆盖后续 PR #24/#29/#30/#31/#34/#38
以及第 21 节的候选编排进展。本轮不检查模型凭据，也没有真实模型调用；动态质量
门禁以 project_state 和对应诊断报告为准。

## 21. 单场景候选编排与发布边界

2026-10-14 增量：PR #41 已进入 main，PR #40 的 A 代修在发布边界重新解析完整
READY_TO_PUBLISH 契约并使用独立副本；目标类型读取 Project.target_format。
空目标类型零调用失败，测试数据库释放前等待任务结束。验收记录见
`handoffs/C_PR40_FIX_RECEIPT_2026-10-14.md`，本轮不新增共享字段或表结构。

2026-10-09，A 在包含 PR #34/#38 的 main 基线上移植并回归单场景候选入口，
随后通过 PR #39 合入 main@4a1d6f2。后续异常边界修复使损坏的结构/span 返回
零调用 FAILED；无效 checkpoint 抛出安全 SingleSceneInputError，由 C 根据可信
run/claim 条件化收尾，不构造虚假的运行状态。
代码在独立 A feature 分支，不表示已经合并 main 或生产 API 自动调用入口。

```text
C 原子领取并读取精确 checkpoint/structure
→ A execute_single_scene
→ 复核门禁和输入 snapshot
→ ADAPT（一次逻辑调用，严格 normalize）
→ DERIVE（全部实际 DIALOGUE 角色）
→ VERIFY（引用、证据、角色本汇总报告）
→ READY_TO_PUBLISH，仍 VERIFY/RUNNING
→ C 发布前 CAS、完整事务绑定、结果读取
```

A 的候选入口、返回模型及测试已完成；C 的领取、后台 Session、完整发布、
validation/run 绑定和发布后状态仍需适配提案与 A 确认。候选成功不是已持久化、
COMPLETED 或 EXPORT。A 入口没有 SQL、文件或调度副作用，失败没有候选包。

第一版接受整个结构恰好一个 scene，不自动截取多场景的第一场，不把一个场景
完成写成完整章节完成。QUOTE 保真、confidence、非人物台词 ACTION/null 规则不变；
不实施自动 REPAIR、v0.2 或新的共享字段。

接口与 C 回执入口分别见
`notes/contracts/single_scene_execution_candidate_v0.1.md` 和
`notes/handoffs/A_SCENE_CANDIDATE_MAINLINE_2026-10-09.md`。
本轮主线接缝测试由测试手动调用 A，证明兼容和无发布副作用；C 仍须证明实际
HTTP resume 自动触发及原子结果发布。真实分析接线和 D 真后端浏览器验收不冒称完成。

2026-10-09 C 增量：上段"C 仍须证明"的事项已在 `codex/c-single-scene-runtime-20261008`
完成并开 PR——HTTP resume 原子 claim 后自动派发后台任务执行 A 入口；
READY_TO_PUBLISH 候选经发布前 CAS 与单事务绑定三类产物，并按方案四置
VERIFY/COMPLETED；validation 以 `validated_by` 固定关联绑定，`GET /results`
从当前 checkpoint 的 screenplay 指针精确解析。9 项生产链集成测试覆盖自动触发
与原子发布；四项方案待 A 冻结（见
`notes/handoffs/C_INTEGRATION_PROPOSAL_2026-10-09.md`）。真实 Provider 端到端
与 D 真后端浏览器验收仍不在本 PR 范围。
