# project_state.md

> 用途：项目唯一的动态状态文件。
> GPT 与 Codex 每次工作前都应读取本文件；每次完成实质任务后只更新与该任务直接相关的条目。
> 本文件必须描述**仓库真实状态**，不能把计划写成已完成。

# 0. Metadata

```yaml
project: novel-screenplay-agent
course: 人工智能应用实践（2026 秋）
owner_role: A - Tech Lead / Agent & Integration
current_scope: P0
last_updated: 2026-09-11
status: A4_MIN_FINAL_AUDIT_PASSED / PR_MANUAL_CREATION_REQUIRED
repository:
  github: https://github.com/Thereleaves/Novel-to-Screenplay-Agent
  clone_status: OK
  read_access: VERIFIED
  write_access: VERIFIED_VIA_CONFIGURED_SSH_REMOTE
  push_status: A4_MIN_BRANCH_PUSHED
  inspected: true
  default_branch: main
  inspected_branch: main
  working_branch: feat/a-corrections-v0.1
  inspected_commit: 595fb6da18fe5064e6cfe293f1fb1b7ea0fb7c4f
  published_commit: A4_MIN_BRANCH_HEAD
  remote_branch: origin/feat/a-corrections-v0.1
  pr_status: PR_7_MERGED_MAIN_VERIFIED / A4_MIN_PR_MANUAL_CREATION_REQUIRED / PR_5_NOT_MERGED
  pr_query_status: PR7_VERIFIED_FROM_MAIN_HISTORY / A4_GH_CLI_UNAVAILABLE
  pr_creation: A4_MIN_PR_MANUAL_CREATION_REQUIRED
  a2_ready: true
  a2_status: MERGED_MAIN_VERIFIED
clarification:
  status: MERGED_MAIN_VERIFIED
review:
  b_semantic_matrix: COMPLETE
  b_final_review: MERGE_GATE_SATISFIED / APPROVAL_DETAILS_NOT_INDEPENDENTLY_QUERIED
  c_feedback_audit: COMPLETE
  c_final_review: PR7_MERGED_MAIN_VERIFIED
b_review_fix:
  blocking_contract: DIALOGUE_SCREENPLAY_BLOCK_REQUIRES_NON_EMPTY_SPEAKER_ID
  new_field_required: false
  status: MERGED_MAIN_VERIFIED
  contract_revision: v0.1.2
  publication: MERGED_VIA_PR_1
contract_clarification:
  agent_state_run_status: IMPLEMENTED_TESTED / CANONICAL_RUNTIME_CONTRACT_V0_1
  normalized_document: C_PRIVATE_P0_TYPE / OWNERSHIP_CLARIFIED
  chapter: C_PRIVATE_P0_TYPE / SHARED_MODEL_DEFERRED_TO_P1
  apps_package_discovery: IMPLEMENTED_VERIFIED
  need_new_domain_content: false
  a1_1_runtime_contract_change: NO_RUNTIME_CONTRACT_CHANGE
  a2_runtime_contract: IMPLEMENTED_TESTED_V0_1
a2:
  agent_state: IMPLEMENTED_TESTED
  agent_error: IMPLEMENTED_TESTED
  run_status: IMPLEMENTED_TESTED
  phase_task: IMPLEMENTED_TESTED
  transitions: IMPLEMENTED_TESTED
  review_bypass: IMPLEMENTED_TESTED
  c_alignment: MERGED_MAIN_VERIFIED
c_runtime_alignment:
  branch: feat/c-runtime-align
  pr: 7
  implementation: IMPLEMENTED
  persistence_compatibility: FIXED_BY_A_CROSS_OWNER
  tests: PASSED
  main_sync: COMPLETE
  merge: COMPLETE
  ownership_after_merge: C
cross_owner_fix:
  actor: A
  reason: C_UNAVAILABLE / MAINLINE_BLOCKER
  scope: C_RUNTIME_PERSISTENCE_COMPATIBILITY
  handoff: notes/handoffs/C_RUNTIME_ALIGNMENT_FOLLOWUP.md
  status: COMPLETE
a4_min:
  status: IMPLEMENTED_TESTED / FINAL_AUDIT_PASSED / PR_MANUAL_CREATION_REQUIRED
  final_audit: PASSED
  pr: MANUAL_CREATION_REQUIRED
  merge: PENDING
  alias_remap: IMPLEMENTED_TESTED
  reassign_speaker: IMPLEMENTED_TESTED
  apply_correction: IMPLEMENTED_TESTED
  review_resolution: IMPLEMENTED_TESTED
  affected_artifacts: IMPLEMENTED_TESTED
  review_to_adapt: IMPLEMENTED_TESTED
  full_a4_complete: false
b_ai_deliverables: REVISION_DELTA_AUDITED / BATCH1_MERGE_READY_WITH_VS1_FOLLOWUP
b_ai_audit:
  branch: B
  previous_audited_commit: 1f4581eb35f0b1ccf2123d3f51bdc7c1ff828c93
  audited_commit: 864bf32c95c6b77fe1b42c221957cfb286d6dfae
  previous_commit_ancestor: true
  behind_main: 0
  ahead_main: 2
  golden_changed: false
  golden_domain_validation: PASSED_INHERITED_REVALIDATED
  source_span_validation: 219_VALID_UNIQUE / 0_INVALID
  expected_structure: 12_CHARACTERS / 4_SCENES / 173_DIALOGUES / 0_INVALID_REFERENCES
  raw_character_mapping: FIXED
  screenplay_review_first: FIXED
  annotation_metadata: FIXED
  technical_blockers: []
  merge: READY_FOR_BATCH1_MERGE
  vs0_input: TECHNICALLY_READY_AFTER_MERGE
  vs1_followup: RAW_SCREENPLAY_PAUSE_RESPONSE_CONTRACT
  issue_10_alternative_speakers: DEFERRED_TO_A / NO_B_ACTION
  public_release_risk: RIGHTS_SAFE_REPLACEMENT_REQUIRED_BEFORE_PUBLIC_OR_COURSE_RELEASE
d_frontend:
  branch: feat/frontend
  pr: 5
  previous_audited_commit: cc1ee5c32e99af2db68598c474838c9bf09d8f5f
  current_audited_commit: 4829f1f2997ac718d96e5e6818b4dd854b688a0b
  status: BLOCKING_CHANGES_REQUIRED / DELTA_REAUDIT_COMPLETE / D_FURTHER_FIX_REQUIRED
  behind_main: 2
  ahead_main: 4
  merge_conflict: false
  closed_blockers: [B1_CONFLICT_MARKERS, B4_LINT]
  open_blockers: [B2_LOCKFILE, B3_BUILD, B5_VITEST, B6_PLAYWRIGHT, B7_REPRODUCIBLE_INSTALL]
  partially_fixed: [B8_DOMAIN_MOCK_CONTRACT, B9_AGENT_RUNTIME_MOCK_CONTRACT]
  review_record: notes/reviews/D_FRONTEND_PR5_DELTA_REAUDIT.md
  merged: false
  blocks_a2: false
```

说明：

- 2026-09-04 已实际检查正式 Git repository；基线 `main` 仅有两行 README。
- 正式仓库检查时没有 packages/apps/tests、项目配置或其他成员代码。
- A0 治理基线与 A1/A1.1/A1.2 Domain Schema v0.1.2 已通过 PR #1 合并到 `main`。
- C Runtime Foundation 已通过 PR #2 合并；PR #3 修复重复上传与 SQLite 目录问题，
  PR #4 修复 PR #2 引入的 16 条 Ruff errors。
- 临时目录只保留迁移前成果，不再作为正式 source of truth。
- `notes/README.md` 已建立文档索引；工程设计 v1.4 为当前 P0 Agent Runtime Contract 基线。
- 2026-09-09 已验证 `main@595fb6d` 包含 PR #7 runtime alignment 与 PR #8 A2 contract。
- PR #7 post-merge regression 全部通过，C storage/API ownership 已返回 C。
- A4-min correction runtime 已实现并通过最终范围、契约与全量回归审计；由于当前环境
  缺少 `gh`，独立 PR 需手工创建，之后仍需 review/merge。
- D PR #5 已完成一次 delta re-audit；仅 conflict marker 与 lint blocker 关闭，仍不可合并，
  且不阻塞 A2。
- B P0 AI 修订版已完成 delta re-audit，RawCharacter mapping、screenplay REVIEW-first 和
  annotation metadata 均已修复；Batch 1 技术上可合并。rights-safe 替换是公开/课程发布前
  风险，VS-1 还需明确 screenplay 暂停响应契约，二者不阻塞内部 P0 Batch 1 merge。
- 下列 `[ ]` 表示尚未验证完成。

# 1. Current North Star

第一阶段唯一验收目标：

```text
Golden Chapter
  ↓
SourceSpan
  ↓
StoryStructure
  ↓
Human Review
  ↓
One Canonical Screenplay Scene
```

当前原则：

> 先完成垂直切片，再扩展完整 P0。

# 2. Active Scope

## P0 Runtime / End-to-End Capability

本节 checkbox 表示能力是否已经进入可运行的端到端系统，不表示对应 Domain Schema 是否
已经定义。Domain contract 的实现与 review 状态见 A1/A1.1。

- [ ] txt runtime input
- [ ] docx runtime input
- [ ] SourceSpan runtime generation
- [ ] Character runtime extraction
- [ ] Alias runtime resolution
- [ ] Scene runtime extraction
- [ ] Dialogue runtime attribution / Speaker confidence
- [ ] Human Review runtime
- [ ] Local Canon / Correction Rules runtime
- [ ] Canonical Screenplay runtime generation
- [ ] Rolebook deterministic core runtime
- [ ] Rolebook enrichment runtime
- [ ] Evidence Mapping
- [ ] Deterministic Validator
- [ ] Semantic Validator
- [ ] Automatic Target Repair
- [ ] Markdown export
- [ ] Word export
- [ ] Docker startup
- [ ] B0/B1/B2 minimal evaluation

## Stretch

- [ ] Scene merge/split
- [ ] SSE
- [ ] Idempotency
- [ ] expected_version / 409
- [ ] stronger checkpoint recovery

## P1 — Hold

- [ ] Multi-chapter
- [ ] Project Memory
- [ ] Character Knowledge Boundary
- [ ] User-triggered Local Rewrite
- [ ] Generic artifact dependency DAG
- [ ] Vector retrieval
- [ ] TipTap rich editor
- [ ] Schema migration framework

P1 条目不能在 P0 vertical slice 完成前进入 active。

# 3. Team Ownership

| Owner | Role | Owned areas |
|---|---|---|
| A | Tech Lead / Agent / Integration | Domain Schema, AgentState, Graph, Corrections, Deterministic Validation, CI, ADR, integration |
| B | AI / Evaluation | Prompts, AI semantics, annotations, eval, error analysis |
| C | Backend / Runtime | Parser, ProviderAdapter, FastAPI, SQLite, artifacts, logging, cost, Docker |
| D | Frontend / Demo / QA | React, review UI, screenplay/rolebook UI, evidence UI, exporters UX, Playwright |

# 4. Shared Contracts

| Contract | Owner | Status | Current version | Notes |
|---|---|---|---|---|
| Domain Schema | A | MERGED_MAIN_VERIFIED | v0.1.2 | PR #1 merged; latest main baseline verified |
| Agent Runtime | A | MERGED_MAIN_VERIFIED | v0.1 | `AgentState`, `AgentError`, `RunStatus`, lifecycle and transitions |
| Golden Fixtures | B | BATCH1_MERGE_READY / PUBLIC_RELEASE_RISK | 0.1 candidate | Technical validation passed; replace/prove rights-safe data before public/course release |
| OpenAPI | C | MERGED_MAIN_VERIFIED | v0.1 | Canonical RunStatus endpoints |
| Prompt Contract | B | BATCH1_MERGE_READY / VS1_FOLLOWUP | v0.1 candidate | RawCharacter mapping and REVIEW-first fixed; pause response contract remains VS-1 follow-up |

任何 shared contract breaking change：

```text
proposal
→ impact list
→ owner approval
→ fixture update
→ contract tests
→ merge
```

# 5. A Workstream

## A0 — Repo / Governance

- [x] Inspect temporary workspace
- [x] Inspect formal GitHub repository
- [x] Confirm repository structure
- [x] Confirm `.gitignore`
- [x] Confirm `.env.example`
- [x] Protect / document `main` workflow
- [x] Create PR template or equivalent checklist
- [x] Create `docs/adr/`
- [x] Add notes document index and current design baseline
- [x] Create A feature branch
- [x] Push A feature branch
- [x] Create first PR
- [ ] Complete team Git/PR practice
- [ ] Practice one merge conflict intentionally

Exit criteria:

```text
all 4 members can branch → commit → push → PR → review → merge → pull
```

## A1 — Domain Schema v0.1

- [x] Define `SourceSpan`
- [x] Define `Character`
- [x] Define `Scene`
- [x] Define `DialogueLine`
- [x] Define `StoryStructure`
- [x] Define `ScreenplayBlock`
- [x] Define `ScreenplayScene`
- [x] Define `CanonicalScreenplay`
- [x] Define `Rolebook`
- [x] Define `CorrectionRule`
- [x] Define `ValidationIssue`
- [x] Define `ValidationReport`
- [x] Define enums
- [x] Add JSON examples
- [x] Add Pydantic validation tests

Important decisions:

```text
SourceSpan uses one key: id
Phase and Task are separate
CanonicalScreenplay is the only screenplay source of truth
Rolebook dialogue text references CanonicalScreenplay
```

Exit criteria:

- B fixture can validate；
- C API types can import/reuse；
- D mock JSON can follow the same contract。

## A1.1 — P0 Contract Closure

- [x] Add deterministic canonical entity ID helpers and ownership contract
- [x] Replace untyped CorrectionRule payload with typed discriminated variants
- [x] Add `schema_version = "0.1"` to all required top-level artifacts
- [x] Enforce `CHARACTER → non-empty speaker_id`
- [x] Enforce `ScreenplayBlock DIALOGUE → non-empty speaker_id`
- [x] Extend package discovery to future `apps*`
- [x] Create AI Semantic Contract Matrix
- [x] B completes task-by-task semantic decisions
- [x] Merge gate satisfied; review approval details were not independently queried
- [x] Publish A1.1 commits
- [x] Merge PR and pass main regression

Implementation boundary:

```text
NormalizedDocument = C private P0 parser type
Chapter shared model = deferred to P1
AgentState / RunStatus code = A2, MERGED_MAIN_VERIFIED
AI semantic review = COMPLETE / NO_NEW_FIELDS_REQUESTED
```

C feedback audit：

```text
AgentState / RunStatus = CANONICAL_RUNTIME_CONTRACT_V0_1 / C_ALIGNMENT_TESTED
NormalizedDocument = C_PRIVATE_P0_TYPE / OWNERSHIP_CLARIFIED
Chapter = C_PRIVATE_P0_TYPE / SHARED_MODEL_DEFERRED_TO_P1
apps* package discovery = IMPLEMENTED_VERIFIED
Need New Domain Content = NO
Runtime Contract Change = NO_RUNTIME_CONTRACT_CHANGE
```

AgentState 未实现曾不属于 A1.1 blocking defect；A2 现已冻结并合并 canonical runtime contract。
C alignment 已通过 PR #7 合并并完成 main regression。

## A1.2 — B Blocking Review Fix

- [x] Record B result as `BLOCKING_CHANGE_REQUIRED`
- [x] Require non-empty `speaker_id` when `ScreenplayBlock.block_type == DIALOGUE`
- [x] Reject missing, empty, and whitespace-only `speaker_id`
- [x] Keep non-DIALOGUE blocks unrestricted by this invariant
- [x] Keep artifact `schema_version = "0.1"`
- [x] Pass Domain/full pytest, ruff, compileall, and dependency checks
- [x] Publish fix and merge through PR #1

No field was added. This is a Domain Contract invariant refinement from v0.1.1 to v0.1.2.
PR #1 and post-merge main regression are complete; A2 and C runtime alignment are merged/verified.

## A2 — Agent Contract

- [x] Phase enum contract exists
- [x] Task enum contract exists
- [x] Integrate Phase into AgentState
- [x] Integrate Task into AgentState
- [x] Define strict serializable `AgentState`
- [x] Define `AgentError`, lifecycle and external `RunStatus`
- [x] Define pure deterministic transition helpers
- [x] Define REVIEW condition from `pending_review_ids`
- [x] Implement REVIEW bypass
- [x] Define separate error / validation state
- [x] Add state transition and public-contract tests
- [x] Complete A/C contract review and identify SQLite compatibility blocker
- [x] C aligns persistence and FastAPI run endpoints
- [x] Preserve physical `agent_runs.stage` without a migration framework
- [x] Add fresh/legacy SQLite persistence regression
- [x] Complete PR #7 final manual review, merge and main regression

Target:

```text
INGEST
→ ANALYZE
→ (REVIEW?)
→ ADAPT
→ DERIVE
→ VERIFY
→ (REPAIR?)
→ EXPORT
```

Implementation boundary:

```text
AgentState = internal runtime state
RunStatus = external direct projection (no RunEnvelope)
POST /api/projects/{project_id}/runs/analyze → RunStatus
GET /api/runs/{run_id} → RunStatus
LangGraph / tools / A3 / A4 / A5 = not included
```

## A3 — Deterministic Core

- [ ] `derive_rolebook()`
- [ ] `validate_references()`
- [ ] `validate_rolebook_consistency()`
- [ ] `validate_evidence_integrity()`
- [ ] invalid-ID test
- [ ] rolebook 100% consistency test
- [ ] evidence ADDITION/rationale test

## A4 — Corrections

P0 priority:

- [x] `ALIAS_REMAP`
- [x] `REASSIGN_SPEAKER`
- [x] `apply_correction()`
- [x] `get_affected_artifacts()`
- [x] `record_correction_resolution()`
- [x] fixed correction → affected-artifact mapping
- [x] REVIEW → ADAPT acceptance test
- [x] deterministic propagation tests

状态：`A4_MIN_IMPLEMENTED_TESTED / FINAL_AUDIT_PASSED / PR_MANUAL_CREATION_REQUIRED`。
这不表示 full A4 完成；以下 stretch 仍未实现。

Stretch:

- [ ] Scene merge
- [ ] Scene split

## A5 — Integration

- [ ] Consume B golden fixture
- [ ] Integrate C parser output
- [ ] Integrate C provider/runtime entry
- [ ] Integrate B StoryStructure output
- [ ] Integrate Human Review correction
- [ ] Integrate one `adapt_scene`
- [ ] Run one vertical slice
- [ ] Add smoke test / demo script
- [ ] Update architecture screenshot / logs for course materials

# 6. Dependencies on B / C / D

## Waiting from B

- [x] Issue `notes/requirements/B_P0_AI_DELIVERABLES.md`
- [x] Receive and audit the first Golden Chapter submission
- [x] Receive 10 initial annotated snippets
- [x] Receive `structure_extract@v0.1`
- [x] Receive `dialogue_attribute@v0.1`
- [x] Receive `screenplay_generate@v0.1`
- [x] Validate the first expected `structure.json` against Domain v0.1.2
- [x] Correct the `RawCharacter.confidence/evidence_span_ids` to Domain mapping statement
- [x] Complete B delta re-audit and satisfy the Batch 1 technical merge gate
- [ ] Replace/prove rights-safe Golden and annotation sources before public/course release
- [ ] Define a schema-valid screenplay pause response contract in VS-1

## Dependencies on C

| Capability | Current status |
|---|---|
| txt parser | `INTEGRATED_MAIN / TESTED` |
| docx parser | `INTEGRATED_MAIN / NO_DEDICATED_TEST_FOUND` |
| NormalizedDocument | `INTEGRATED_MAIN / PRIVATE_P0_TYPE` |
| Chapter | `INTEGRATED_MAIN / PRIVATE_P0_TYPE` |
| SourceSpan normalization integration | `INTEGRATED_MAIN / TESTED` |
| storage skeleton | `INTEGRATED_MAIN / TESTED` |
| agent_runs table | `MERGED_MAIN_VERIFIED / LEGACY_STAGE_COMPATIBLE` |
| ProviderAdapter / `generate_json()` | `INTEGRATED_MAIN / UNIT_TESTED_WITH_MOCK` |
| `apps/api` | `RUN_ENDPOINTS_MERGED_MAIN_VERIFIED` |

C-owned runtime foundation 和 PR #7 alignment 已进入 `main` 并完成回归。A 的 cross-owner
compatibility fix 已结束，storage/API/run persistence ownership 已返回 C。A4-min 未修改 C
production code。

## Waiting from D

- [x] Complete PR #5 delta re-audit at `4829f1f`
- [x] Clear conflict-marker blocker
- [x] Make ESLint runnable with zero lint errors
- [ ] Add the single npm lockfile and pass clean `npm ci`
- [ ] Fix production build
- [ ] Fix Vitest imports and execute real tests
- [ ] Fix Playwright config/dependency root and execute smoke tests
- [ ] Complete Domain v0.1.2 mock/adapter alignment
- [ ] Complete A2 RunStatus/Task/lifecycle mock alignment
- [ ] Realign mocks after C publishes A2-based OpenAPI
- [ ] Sync current main and request another A integration audit before merge

状态：`BLOCKING_CHANGES_REQUIRED / DELTA_REAUDIT_COMPLETE / D_FURTHER_FIX_REQUIRED /
NOT_MERGED`。复审记录见 `notes/reviews/D_FRONTEND_PR5_DELTA_REAUDIT.md`。这些修复不阻塞
A2；依赖应通过 contract / fixture 并行推进，避免“等别人写完再开始”。

# 7. First Vertical Slice Acceptance

必须满足：

- [ ] 固定一章可导入
- [ ] 输出稳定 SourceSpan IDs
- [ ] StoryStructure 通过 Pydantic
- [ ] 至少包含 Character / Scene / Dialogue
- [ ] 至少一个低置信度 review item
- [ ] 用户修正一条 Alias 或 Speaker
- [ ] correction 被 AgentState 接收
- [ ] 一场 Canonical Screenplay 生成
- [ ] screenplay block 有 `source_span_ids` 或 `ADDITION`
- [ ] 运行过程可看到 phase/task
- [ ] 相关单元测试通过
- [ ] 主分支可以复现

# 8. P0 System Invariants

这些属于“必须通过”，不作为平均质量指标：

- [ ] 所有 ID 引用合法
- [ ] `SourceSpan.id` 唯一
- [ ] Rolebook line coverage = 100%
- [ ] Rolebook same-line text consistency = 100%
- [ ] Evidence references valid = 100%
- [x] ADDITION block 有 rationale
- [ ] Correction propagation tests = 100%

# 9. P0 AI Metrics

目标值来自工程设计基线，正式门槛需在 golden/eval 数据稳定后再冻结。

```text
Character F1            target ≈ 0.85+
Alias F1                target ≈ 0.85+
Scene Boundary F1       target ≈ 0.75+
Speaker Accuracy        target ≈ 0.85+
Key Event Preservation  target ≈ 0.90+
Evidence Coverage       target ≈ 0.95+
```

当前状态：

- [ ] Dataset ready
- [ ] Metrics script ready
- [ ] Baseline B0 ready
- [ ] Baseline B1 ready
- [ ] Agent B2 ready
- [ ] First error analysis ready

# 10. Decisions / ADR Status

| ADR | Decision | Status |
|---|---|---|
| ADR-001 | Single Orchestrator StateGraph | ACCEPTED_FROM_DESIGN |
| ADR-002 | CanonicalScreenplay is source of truth | ACCEPTED_FROM_DESIGN |
| ADR-003 | SQLite + versioned JSON | ACCEPTED_FROM_DESIGN |
| ADR-004 | Single chapter is P0 unit | ACCEPTED_FROM_DESIGN |
| ADR-005 | P0 Local Canon; Project Memory moves to P1 | ACCEPTED_FOR_IMPLEMENTATION |
| ADR-006 | DeepSeek ProviderAdapter | ACCEPTED_FROM_DESIGN |
| ADR-007 | JSON + Pydantic validation | ACCEPTED_FROM_DESIGN |
| ADR-008 | Phase and Task separated | ACCEPTED_FOR_IMPLEMENTATION |
| ADR-009 | P0 fixed correction propagation mapping | ACCEPTED / IMPLEMENTED_IN_A4_MIN |
| ADR-010 | SSE / migration / rich editor are non-blocking stretch/P1 | ACCEPTED_FOR_IMPLEMENTATION |
| ADR-011 | P0 Contract Closure: deterministic IDs, typed corrections, artifact schema versions, speaker invariant; RunStatus deferred to A2 | ACCEPTED / MERGED_MAIN |
| ADR-012 | Dialogue screenplay block requires non-empty speaker_id | ACCEPTED / MERGED_MAIN |
| ADR-013 | AgentState internal, RunStatus external, explicit lifecycle and deterministic routing | ACCEPTED / IMPLEMENTED_TESTED |

# 11. Risks

| Risk | Current level | Owner | Mitigation |
|---|---|---|---|
| Schema drift | HIGH | A | Domain contract + fixture + review |
| C becomes integration bottleneck | HIGH | A/C | Contract-first + mock-first |
| Prompt output instability | HIGH | B/C | Pydantic + repair + regression |
| Speaker attribution quality | HIGH | B | evidence level + human review |
| Evidence mapping gaps | MEDIUM/HIGH | A/B | invariant + schema |
| Rolebook drift | MEDIUM/HIGH | A/D | deterministic derivation |
| Scope explosion | HIGH | A | P0/P1 gate |
| Team Git mistakes | HIGH initially | A | practice before real coding |

# 12. Current Blockers

- A2 已合并 main，没有已知 contract blocker。
- C runtime alignment 已通过 PR #7 合并并完成 main regression；没有已知 runtime blocker。
- A4-min 已实现、通过最终审计并推送 feature branch。当前环境缺少 `gh`，
  需手工创建 PR，然后完成 review、merge 和 main regression。
- B revision delta was audited at `origin/B@864bf32`. RawCharacter mapping, REVIEW-first behavior
  and annotation metadata are fixed; Golden/StoryStructure checks remain valid and no Batch 1
  technical blocker remains. Merge is still pending. Replace/prove rights-safe data before public
  or course release, and resolve the schema-valid pause response contract in VS-1.
- D PR #5 delta re-audit confirmed that install/build/Vitest/Playwright and shared-contract blockers
  remain. Its branch is behind main by two commits but has no current synthetic merge conflict. D
  must continue independently; this does not block A2 contract review.

已验证的 repository inspection：

```text
Formal repository: /labmount/users/202400390026/projects/Novel-to-Screenplay-Agent
Remote: git@github-novel-screenplay:Thereleaves/Novel-to-Screenplay-Agent.git
Base: main @ 595fb6da18fe5064e6cfe293f1fb1b7ea0fb7c4f
Working branch: feat/a-corrections-v0.1
Python: 3.13.5
Project dependency: Pydantic >=2.10,<3 (tested with 2.13.5)
Domain tests: included in full main regression
Baseline full tests: 108 passed on main after PR #7
A4-min focused tests: 23 passed
A2 + A4-min agent tests: 61 passed
Domain tests: 29 passed
Run API tests: 9 passed
Feature-branch full tests: 131 passed with one upstream Starlette deprecation warning
Lint: ruff 0.16.6, passed
Dependency integrity: pip check passed
Run compatibility: fresh DB and legacy physical stage-schema DB passed; POST/GET SQLite smoke passed
Existing teammate code at inspection: C runtime alignment merged through PR #7; D PR #5 delta
re-audited at 4829f1f and not merged
Existing conflicting domain models: none
B revision delta audit: origin/B @ 864bf32, previous audited 1f4581e is an ancestor
B branch relation at audit time: behind main 0 / ahead main 2 / synthetic merge conflict none
B Golden validation: 219 parser spans, 12 characters, 4 scenes, 173 dialogues, 0 invalid refs
B fixed items: RawCharacter mapping / screenplay REVIEW-first / annotation metadata
B audit decision: BATCH1_MERGE_READY_WITH_VS1_FOLLOWUP / no required B changes before merge
```

# 13. Next Action

> **A manually creates, reviews and merges the A4-min PR, then merges B Batch 1 and runs main
> regression plus fixture validation before creating the VS-0 branch; D independently continues
> PR #5 fixes.**

# 14. Update Log

## 2026-09-04

- Created initial GPT/Codex collaboration context for member A.
- P0/P1 boundary set to Local Canon vs Project Memory.
- A owns corrections / deterministic validation.
- Phase / Task separation adopted.
- Inspected repository: only `notes/` existed; no Git metadata or implementation was present.
- Added minimal Python project, governance baseline, PR checklist, and ADR directory.
- Implemented and tested Domain Schema v0.1 in `packages/domain/`.
- Added strict evidence validation and Rolebook internal line-text consistency.
- Domain pytest: 14 passed; ruff and compile checks passed.
- Git branch/status/diff and team PR workflow remain blocked until repository initialization.
- Formal repository migration attempted: HTTPS clone failed because no credentials were available.
- SSH access also failed with `Permission denied (publickey)`; formal repository remains uninspected.
- A1 status changed to `IMPLEMENTED_TESTED_LOCAL_ONLY`; no formal branch, commit, push, or PR was created.
- Formal repository successfully inspected at `main` commit `8835660`; only README existed.
- Created `feat/a-domain-schema-v0.1` from clean `main` and migrated the scoped A0/A1 files.
- Preserved the formal README content and merged development/governance guidance instead of overwriting it.
- A1 revalidated in a fresh formal-repository environment: Domain/full pytest 14 passed; ruff, compileall, and pip check passed.
- A2 status wording corrected: Phase/Task enum contracts exist, while AgentState integration and transitions remain not started.
- Created local commit `c50eccb` (`feat(domain): add P0 domain schema v0.1`).
- Push to `origin/feat/a-domain-schema-v0.1` failed because the environment had no usable HTTPS GitHub credentials; PR was not created.
- Interactive HTTPS push later succeeded; remote branch `origin/feat/a-domain-schema-v0.1` was created at `858d6c6`.
- GitHub write access is VERIFIED and A1 status is now `A1_PUBLISHED / PR_PENDING`.
- Added `notes/README.md` to define document precedence and prevent v1.1/v1.2 ambiguity.
- Preserved engineering design v1.1 as history and added v1.2 as the current P0 engineering baseline.
- Added the team ownership supplement and updated stable/dynamic context to reference the formal notes set.

## 2026-09-05

- Verified local HEAD and `origin/feat/a-domain-schema-v0.1` both point to `775ef80`.
- Marked notes and status synchronization as published; no local commits were pending at inspection time.
- Added the next-stage decision gate: finish PR review/merge before starting A2.
- Recorded A2 as the next candidate only after Domain v0.1 is merged and revalidated on `main`.
- Re-audited the A1 branch against `origin/main`: 18 expected files changed, no B/C/D owner directories, and `git diff --check` passed.
- Re-ran formal-repository regression: Domain pytest 14 passed, full pytest 14 passed, ruff/compileall/pip check passed.
- Re-verified frozen Domain v0.1 fields and enum contracts by runtime introspection; no contract/documentation mismatch found.
- PR status could not be queried from Codex because no authenticated PR tool is available; PR remains `PENDING` and requires user action.
- Implemented A1.1 deterministic ID helpers, typed CorrectionRule payload variants, top-level
  artifact schema versions, CHARACTER speaker invariant, and future `apps*` package discovery.
- Added the AI Semantic Contract Matrix with all unconfirmed semantic decisions marked
  `PENDING_B_REVIEW`; no speculative AI fields were added.
- Created engineering baseline v1.3 and ADR-011; retained v1.1/v1.2 as historical baselines.
- Revalidated A1.1 locally: Domain/full pytest 25 passed; ruff, compileall, pip check, editable
  install, and git diff check passed.
- A2 AgentState/RunStatus implementation remains not started and gated on A1.1 review/merge/main regression.

## 2026-09-06

- Audited C's latest three review comments against the actual A1.1 branch.
- Classified AgentState/RunStatus as `DEFERRED_TO_A2 / KNOWN_NEXT_DEPENDENCY`, not an A1.1
  Domain defect.
- Verified `packages*` + `apps*` discovery and the prior successful editable install;
  no pyproject change was required.
- Clarified NormalizedDocument and P0 Chapter as C-owned private parser types, with shared
  Chapter modelling deferred to P1.
- Recorded `NO_NEW_DOMAIN_CONTENT` and `NO_RUNTIME_CONTRACT_CHANGE`; Domain v0.1.1 runtime
  files and tests were not modified.
- Added B/C dependency matrices, review closure checklists, and stage dependency graphs to v1.3.
- Aligned PR state by marking the existing first PR without marking review/merge workflow complete.
- Split repository push status, clarification publication status, and B/C review states into
  independent fields.
- Reframed P0 checkboxes as runtime/end-to-end capabilities rather than Domain definitions.
- Recorded C own-branch work as reported but not integrated or tested on main.
- Clarified Domain Contract revision v0.1.1 versus artifact `schema_version = "0.1"` and artifact
  revision `version`.
- Recorded B's final review result as `BLOCKING_CHANGE_REQUIRED` with one blocking item and no
  requested field additions.
- Added the `ScreenplayBlock` invariant
  `block_type == DIALOGUE → non-empty speaker_id`, including missing/empty/whitespace rejection
  and a positive contract test.
- Advanced the Domain Contract revision to v0.1.2 while keeping artifact
  `schema_version = "0.1"`; A2 remains not started.
- Revalidated the formal repository: Domain/full pytest 29 passed; ruff, compileall, and pip
  dependency checks passed. B re-review is still required.
- Integrated B's remote `ebf5f55` semantic matrix completion by rebasing the two local commits;
  the matrix is now `COMPLETE`, while B's recorded final result remains
  `BLOCKING_CHANGE_REQUIRED` until the v0.1.2 fix is re-reviewed.

## 2026-09-07

- Verified PR #1 merged A1/A1.1/A1.2 Domain Contract v0.1.2 into `main` at `1f34c02`.
- Verified PR #2 merged C Runtime Foundation into `main` at `7d1a501`.
- Audited the 16 Ruff failures at `7d1a501`: Domain scope passed; every failing line was introduced
  by PR #2; pre-PR main passed under the same Ruff executable and current configuration.
- Verified PR #3 merged duplicate-upload handling and SQLite parent-directory fixes at `3d281f6`.
- Verified PR #4 merged the 16-error Backend/Runtime lint fix at `523ea1c`.
- Configured the repository remote to use the repository-scoped SSH deploy-key alias and completed
  an authenticated `git fetch origin main`.
- Fast-forwarded local `main` to `523ea1c`; local HEAD and `origin/main` matched with a clean tree.
- Revalidated `main@523ea1c` in a detached worktree: Ruff 0.16.6 passed, full pytest reported
  57 passed, and `pip check` reported no broken requirements.
- Closed the A1 merge/main-regression gate and marked A2 ready but not started.

## 2026-09-08

- Verified that PR #6 merged the prior state-sync documentation; fast-forwarded `main` to
  `9d82102` and passed the 57-test, Ruff, and dependency baseline gate.
- Created `feat/a-agent-state-v0.1` from the clean, verified main baseline.
- Audited C's current runtime shape read-only: `AgentRun.id/project_id/stage/status/checkpoint/error/
  created_at`, no phase/task split, no typed run response, and no `/runs` endpoint.
- Implemented strict Pydantic v2 `AgentState`, `AgentError`, `RunLifecycleStatus`, `RunStatus`, public
  imports, deterministic review/projection helpers, and all P0 phase routes.
- Reused Domain `Phase`, `Task`, and `ValidationIssue`; Domain, C runtime, and D frontend files were
  not modified.
- Added ADR-013 because ADR-012 was already occupied by the dialogue-block speaker invariant.
- Created the v1.4 Agent Runtime Contract baseline and issued B's P0 AI deliverables handoff.
- Recorded D PR #5 as `BLOCKING_CHANGES_REQUIRED / D_FIX_IN_PROGRESS / NOT_MERGED`; it remains an
  independent frontend gate and does not block A2.
- Passed all A2 completion gates: agent 38 passed, Domain 29 passed, full pytest 95 passed, Ruff,
  compileall, pip check, and `git diff --check`.

## 2026-09-09

- Refreshed `origin/main` and `origin/feat/frontend`; audited D PR #5 at `4829f1f` from a detached
  temporary worktree without modifying D, main, or A2.
- Verified the previous audit SHA is still an ancestor; D added one fix commit and is currently two
  commits behind and four ahead of main. Synthetic merge inspection found no conflict.
- Closed B1 conflict markers and B4 lint. Lint passed with 25 warnings.
- Kept B2/B7 open because no lockfile exists and `npm ci` failed; kept B3 open because production
  build still fails TypeScript/Vite configuration checks.
- Kept B5 open because two Vitest suites fail import resolution and execute zero tests; kept B6 open
  because the Playwright script/config/dependency roots do not produce a runnable smoke test.
- Marked B8 and B9 partially fixed: provisional labels and some core names improved, but Domain
  v0.1.2 and A2 lifecycle/Task/RunStatus incompatibilities remain.
- Verified the dev server and seven SPA routes returned HTTP 200 shells; browser visual/runtime
  review remains required, and the stale `structure.dialogue_lines` access is a likely runtime error.
- Recorded the complete evidence and required D fixes in
  `notes/reviews/D_FRONTEND_PR5_DELTA_REAUDIT.md`.
- Verified `origin/main@f6a40ca` contains A2 through PR #8 and merged latest main into
  `feat/c-runtime-align` without conflict; no A2 or Domain code was changed.
- Reproduced the PR #7 blocker against the legacy physical `agent_runs.stage` schema, then retained
  that physical column, mapped it only to `AgentState.phase`, and kept Task checkpoint-only.
- Added a legacy-schema regression covering physical column inspection, canonical persist/load and
  HTTP GET projection; fresh run tests reported 9 passed.
- Passed A2 38 tests, Domain 29 tests, full pytest 108 tests, Ruff, compileall, pip check and diff
  checks. A separate real SQLite smoke passed project/source → POST analyze → GET run and confirmed
  the canonical OpenAPI schemas.
- Added ADR-014 and `notes/handoffs/C_RUNTIME_ALIGNMENT_FOLLOWUP.md`; storage/API ownership returns
  to C after PR #7 merge. B delivery and D blocker states were left unchanged.
- Pushed the synchronized compatibility fix, regression test and documentation commits to the
  existing `origin/feat/c-runtime-align` branch so PR #7 can enter final manual review.
- Verified PR #7 merged into `main@595fb6d`; post-merge A2 38, Domain 29, run API 9 and full 108
  tests passed with Ruff, compileall, pip check and diff checks.
- Marked the cross-owner runtime fix complete and returned storage/API ownership to C.
- Created `feat/a-corrections-v0.1` from verified main and implemented pure deterministic
  `apply_correction()`, `get_affected_artifacts()` and `record_correction_resolution()` helpers.
- Added ALIAS_REMAP, REASSIGN_SPEAKER, stale-input, idempotence, review bookkeeping, fixed affected
  artifact mapping, multi-review and final REVIEW → ADAPT tests.
- Passed 23 focused correction tests, 61 agent tests, 29 Domain tests, 9 run API tests and 131 full
  tests; Ruff, compileall, pip check and diff checks passed. Domain and C production code were not
  modified.
- Pushed `feat/a-corrections-v0.1` to origin; A4-min now awaits PR creation and final review.
- Re-fetched `origin/main` and `origin/feat/a-corrections-v0.1`; confirmed A4-min is based on the
  latest main with `behind=0`, `ahead=4`, no Domain or C/D production changes, and a clean scope.
- Re-ran the A4-min final gate: 23 correction tests, 61 Agent tests, 29 Domain tests, 9 run API tests
  and 131 full tests passed; public imports, Ruff, compileall, pip check and diff checks also passed.
- Confirmed the local and remote A4 heads both point to `27eafa9`. The environment has no `gh`
  executable, so PR creation remains manual; no PR number or merge state was fabricated.
- Synchronized the completed read-only B first-submission audit into project context without
  modifying branch B: its Golden parser/Domain/reference checks passed, while rights-safe data and
  the `RawCharacter` mapping statement remain merge blockers pending B's independent revision.

## 2026-09-11

- Completed the read-only B revision delta audit from `1f4581e` to `864bf32`; the previous audited
  commit is an ancestor, and B is behind main by zero and ahead by two commits with no synthetic
  merge conflict.
- Confirmed only the three reviewed prompt/annotation files changed; Golden, source spans and
  expected structure remained unchanged and their parser, Domain, reference and deterministic-ID
  checks were revalidated.
- Closed the RawCharacter-to-Domain mapping, screenplay REVIEW-first and annotation metadata
  blockers. The decision is `BATCH1_MERGE_READY_WITH_VS1_FOLLOWUP`, with no required B change
  before Batch 1 merge.
- Reclassified rights-safe replacement as a public/course release risk rather than an internal P0
  technical blocker. Kept the schema-valid screenplay pause response as a VS-1 follow-up and
  deferred Issue #10 alternative-speaker handling to A without requesting B changes.
