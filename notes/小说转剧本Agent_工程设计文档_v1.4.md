# 小说转剧本 Agent

## v1.4 · P0 Agent Runtime Contract Baseline

| 文档项 | 内容 |
|---|---|
| 版本 | v1.4 · P0 Agent Runtime Contract Baseline |
| 日期 | 2026-09-08 |
| 最近状态复核 | 2026-09-11 · VS-0 与 Issue #10 merged/main verified; A5.1 raw contract blocked |
| 上一基线 | v1.3 · P0 Contract Closure Baseline |
| 当前里程碑 | A5.1 `RAW_STRUCTURE_CONTRACT_BLOCKER` / 等待 B 冻结可规范化的 raw 边界 |
| 用途 | P0 实现、联调、OpenAPI、Golden Fixture 和验收的当前工程基线 |

## 0. 继承与变更边界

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
- Issue #10 已通过 PR #16 合并并在最新 main 完成全量回归。
- A5.1 实现前审计确认：`structure_extract@v0.1` 不输出 dialogue，而
  `dialogue_attribute@v0.1` 是独立逐场 contract，且 `speaker_id` 已要求为输入 cast 中的
  canonical ID。在 B 冻结两类 raw 结果的组合/场景关联及 speaker reference 语义前，
  A 不猜测新 raw shape，A5.1 状态为 `RAW_STRUCTURE_CONTRACT_BLOCKER`。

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
    VS0 --> I10["Issue #10\nEXTRACT_STRUCTURE task"]
    I10 --> NORM["A5.1 candidate normalization"]
    NORM --> VS1A["VS1A real structure extraction"]
    VS1A --> HR["Human Review + A4 correction"]
    HR --> VS1B["VS1B real screenplay adaptation"]
    DF["D PR #5 independent fixes"] --> DAPI["D regenerates OpenAPI types"]
    CAPI --> DAPI
    CAPI --> VS0
    DAPI --> VS1B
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
| A3 | `NOT_STARTED` |
| A4-min correction runtime | `MERGED_MAIN_VERIFIED / PR_12` |
| A5 | `VS0_MERGED_MAIN_VERIFIED / ISSUE10_MERGED_MAIN_VERIFIED / A5.1_RAW_CONTRACT_BLOCKED` |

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

Issue #10 已合并且 main regression 已通过。下一 gate 是由 B 冻结 A5.1 可消费的
raw contract：明确 structure/dialogue 组合与场景关联，并统一 speaker reference 是
canonical ID 还是待解析的语义称呼。解除 `RAW_STRUCTURE_CONTRACT_BLOCKER` 后再实现
A5.1，随后依次进入 VS1A、Human Review/A4 和 VS1B。D 独立清理 PR #5 blockers，
不阻塞 A5.1/VS1A；A3 只在 VS1B 成功后启动。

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
  → A5.1 deterministic normalization（NOT_STARTED）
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
A5.1 只定义为 raw candidate + SourceSpan + deterministic ID context → canonical
`StoryStructure` 的下一阶段，负责剥离 raw metadata、分配 deterministic IDs、解析引用、验证
SourceSpan、生成 review candidates 和执行 canonical Pydantic validation；本轮未实现。

## 18. P0 Model-driven Mainline Plan

P0 模型驱动主线固定为：

```text
VS-0
MERGED_MAIN_VERIFIED
  ↓
Issue #10
MERGED_MAIN_VERIFIED
  ↓
A5.1
Structure Candidate Normalization
  ↓
VS1A
Real Structure Extraction
  ↓
Human Review + A4 Correction
  ↓
VS1B
Real Screenplay Adaptation
  ↓
P0-MVP
  ↓
A3
Rolebook / Deterministic Validator
  ↓
Repair / Export / Evaluation
  ↓
P0-RC
```

### 18.1 A5.1 Structure Candidate Normalization

Input：

- B 冻结的 `RawStoryStructure` candidate；
- `list[SourceSpan]`；
- `project_id` / deterministic ID context。

Output：canonical `StoryStructure` 与可从最终 canonical entity ID 定位的 review routing
information。review 信息不升级为 shared Domain artifact，也不成为第二个 canonical source
of truth。

Responsibilities：

- 使用严格 Pydantic v2 `Raw*` adapter model 验证 raw semantic shape；
- 拒绝模型提供或控制 canonical Character/Scene/DialogueLine ID；
- 剥离 raw-only confidence/evidence/reasoning/alternative metadata；
- 使用 `packages.domain.ids` 确定性分配 Character、Scene 和 DialogueLine ID；
- 建立 exact normalized-whitespace canonical-name / alias lookup，不做拼音、fuzzy 或
  embedding merge；
- 按首个有效 evidence SourceSpan 的 `(chapter_index, paragraph_index)` 排序 Character，
  raw input order 作 tie-break；
- 按最早 scene SourceSpan 的原文顺序排序 Scene，raw input order 作 tie-break；
- 解析 scene cast 和 dialogue speaker reference，且不得从歧义候选中任意选一个；
- 对输入 SourceSpan ID 去重检查，并拒绝所有未知 provenance reference；
- 以最终 canonical DialogueLine ID 路由 speaker ambiguity/unresolved review；
- 构建 `schema_version = "0.1"` 的 `StoryStructure` 并执行 canonical Pydantic 与
  normalization-local cross-reference validation。

Non-goals：real LLM execution、Prompt tuning、screenplay generation、semantic repair loop、A3
validator、DB/API orchestration、LangGraph 和 P1 能力。

#### Raw contract gate

2026-09-11 审计发现当前 B contracts 不能唯一确定上述 input：

- `structure_extract@v0.1` 的 `RawStoryStructure` 仅有 `characters / scenes / unresolved`，
  且明确不输出台词或说话人归属；
- `dialogue_attribute@v0.1` 单独输出 `RawDialogueSet.lines`，每次只处理一个已有
  canonical `scene_id` 的 Scene，输出中没有 scene association 字段；
- 其 `RawDialogueLine.speaker_id` 必须是输入 cast 中的 canonical Character ID 或
  `null`，与“按 canonical name / alias 解析 semantic speaker ref”不是同一语义。

因此 A 不得自行发明 aggregate wrapper、scene linkage 或改写 `speaker_id` 语义。B 需要在不
修改 shared Domain 的前提下冻结唯一 raw adapter boundary，包括：

1. A5.1 是否只处理 structure raw，dialogue 继续作为后续逐场任务；或
2. 如 A5.1 同时处理 dialogue，则必须定义 structure/dialogue 的聚合方式、场景关联和
   speaker reference 语义。

本 gate 状态为 `RAW_STRUCTURE_CONTRACT_BLOCKER`；解除前不实现 Raw models 或
normalization code。

### 18.2 VS1A Real Structure Extraction

```text
Golden Chapter
→ parse_text()
→ SourceSpan[]
→ ANALYZE / EXTRACT_STRUCTURE
→ ProviderAdapter.generate_json()
→ structure_extract@v0.1
→ RawStoryStructure
→ A5.1 normalization
→ StoryStructure
→ REVIEW or ADAPT
```

Acceptance：real provider executed，`prompt_version` 与 token/latency 实际记录，raw output
通过严格 adapter validation，canonical output 通过 `StoryStructure` validation，模型不能控制
final IDs，SourceSpan references 全部合法，review items 可观测。VS1A 只产出真实
canonical structure，**不生成 screenplay**。

### 18.3 VS1B Real Screenplay Adaptation

```text
StoryStructure
→ Human Review
→ A4 corrections
→ pending_review_ids == []
→ ADAPT
→ screenplay_generate@v0.1
→ raw screenplay candidate
→ canonical ScreenplayScene
→ Evidence validation
```

Review-first 是必须的 workflow gate：只要 `pending_review_ids != []`，Agent 就保持
`REVIEW` 且 **DO NOT CALL screenplay model**。`pause_reason`、`reasoning` 或其他 model
text 不承担 workflow control。全部 review 通过 A4 修正/确认并清空后，才能进入
ADAPT。

### 18.4 A5 / VS1 Team Handoff

| Owner | 负责 | 不负责 / 边界 |
|---|---|---|
| A | A5.1 normalization、deterministic IDs、reference resolution、AgentState integration、review routing、VS1 orchestration 与 integration gate | 不调 Prompt，不实现 Provider 运输 |
| B | `structure_extract` / `screenplay_generate` Prompt 维护、raw semantic contract、failure cases、quality evaluation 与 first error analysis | 不分配 canonical IDs，不实现 normalization infrastructure |
| C | ProviderAdapter、`generate_json`、prompt-version 日志、token/latency/cost 和 runtime Provider integration | 不定义 semantic normalization policy |
| D | OpenAPI/runtime 稳定后 regenerate types，对接 Human Review 与 artifact UI | 当前 frontend blocker 不阻塞 A5.1/VS1A |

### 18.5 Mainline Gates

| Gate | 通过条件 |
|---|---|
| A5.1 | Raw fixture → canonical `StoryStructure`；deterministic，0 invalid refs，0 raw-only leakage，no model-owned final IDs |
| VS1A | real Provider → Raw → normalization → canonical `StoryStructure`；记录 prompt/model telemetry |
| VS1B | reviews cleared → real adaptation → canonical `ScreenplayScene` → valid Evidence |
| P0-MVP | VS1B 真实单场改编通过，且 review-first 与 evidence gate 可重现 |
| A3 | 只在 VS1B 成功后启动 Rolebook deterministic core 与 deterministic validator |
| P0-RC | A3 后再完成 Repair / Export / Evaluation 与 release-candidate 回归 |
