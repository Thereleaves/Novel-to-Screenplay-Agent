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
last_updated: 2026-09-06
status: A1_2_IMPLEMENTED_TESTED / B_RE_REVIEW_PENDING
repository:
  github: https://github.com/Thereleaves/Novel-to-Screenplay-Agent
  clone_status: OK
  read_access: VERIFIED
  write_access: VERIFIED
  push_status: SUCCESS
  inspected: true
  default_branch: main
  inspected_branch: main
  working_branch: feat/a-domain-schema-v0.1
  inspected_commit: 88356602731fc4c0c713fb7af9e2ee25eb5a4405
  published_commit: c7d805bb4d40fe9bc1a1f1eb64bc9cc08f1e7c50
  remote_branch: origin/feat/a-domain-schema-v0.1
  pr_status: OPEN
  pr_query_status: NOT_QUERYABLE_FROM_CODEX
  pr_creation: EXISTING_PR
  a2_ready: false
clarification:
  status: PENDING_PUSH
review:
  b_semantic_matrix: COMPLETE
  b_final_review: BLOCKING_CHANGE_REQUIRED
  c_feedback_audit: COMPLETE
  c_final_review: PENDING
b_review_fix:
  blocking_contract: DIALOGUE_SCREENPLAY_BLOCK_REQUIRES_NON_EMPTY_SPEAKER_ID
  new_field_required: false
  status: IMPLEMENTED_TESTED / RE_REVIEW_PENDING
  contract_revision: v0.1.2
  publication: PENDING_PUSH
contract_clarification:
  agent_state_run_status: DEFERRED_TO_A2 / KNOWN_NEXT_DEPENDENCY
  normalized_document: C_PRIVATE_P0_TYPE / OWNERSHIP_CLARIFIED
  chapter: C_PRIVATE_P0_TYPE / SHARED_MODEL_DEFERRED_TO_P1
  apps_package_discovery: IMPLEMENTED_VERIFIED
  need_new_domain_content: false
  runtime_contract_change: NO_RUNTIME_CONTRACT_CHANGE
```

说明：

- 2026-09-04 已实际检查正式 Git repository；基线 `main` 仅有两行 README。
- 正式仓库检查时没有 packages/apps/tests、项目配置或其他成员代码。
- A0 治理基线与 A1 Domain Schema v0.1 已迁移到正式 feature branch。
- A1.1 Contract Closure 与 C feedback clarification 已发布到远程 feature branch；本轮
  consistency cleanup 及 B blocking review 修复待发布。
- 临时目录只保留迁移前成果，不再作为正式 source of truth。
- `notes/README.md` 已建立文档索引；工程设计 v1.3 为当前 P0 Contract Closure 基线。
- 本轮开始时本地与远程 feature branch 已核验同步；具体 commit 见 Metadata。
- 用户提供的 C 最新 PR 评论证明原 PR 已存在；PR number/URL 未在本环境查询，A1.1 B/C
  final review 与 merge 尚未完成。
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
| Domain Schema | A | A1_2_IMPLEMENTED_TESTED / B_RE_REVIEW_PENDING | v0.1.2 | B blocking review fix on `feat/a-domain-schema-v0.1` |
| Golden Fixtures | B | NOT_VERIFIED | — | Need golden chapter + expected JSON |
| OpenAPI | C | NOT_VERIFIED | — | Contract-first |
| Prompt Contract | B | NOT_VERIFIED | v0.1 planned | Output schema follows Domain |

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
- [ ] B re-reviews the v0.1.2 blocking fix; C completes final review
- [x] Publish A1.1 commits
- [ ] Merge PR and pass main regression

Implementation boundary:

```text
NormalizedDocument = C private P0 parser type
Chapter shared model = deferred to P1
AgentState / RunStatus code = A2, NOT_IMPLEMENTED
AI semantic review = COMPLETE / NO_NEW_FIELDS_REQUESTED
```

C feedback audit：

```text
AgentState / RunStatus = DEFERRED_TO_A2 / KNOWN_NEXT_DEPENDENCY
NormalizedDocument = C_PRIVATE_P0_TYPE / OWNERSHIP_CLARIFIED
Chapter = C_PRIVATE_P0_TYPE / SHARED_MODEL_DEFERRED_TO_P1
apps* package discovery = IMPLEMENTED_VERIFIED
Need New Domain Content = NO
Runtime Contract Change = NO_RUNTIME_CONTRACT_CHANGE
```

AgentState 未实现不属于 A1.1 blocking defect。C 可继续 parser、provider、基础 storage 与
API skeleton，只需等待 A2 再最终冻结 run-state API/fields。

## A1.2 — B Blocking Review Fix

- [x] Record B result as `BLOCKING_CHANGE_REQUIRED`
- [x] Require non-empty `speaker_id` when `ScreenplayBlock.block_type == DIALOGUE`
- [x] Reject missing, empty, and whitespace-only `speaker_id`
- [x] Keep non-DIALOGUE blocks unrestricted by this invariant
- [x] Keep artifact `schema_version = "0.1"`
- [x] Pass Domain/full pytest, ruff, compileall, and dependency checks
- [ ] Publish fix and obtain B re-review

No field was added. This is a Domain Contract invariant refinement from v0.1.1 to v0.1.2;
A2 remains gated on review, merge, and main regression.

## A2 — Agent Contract

- [x] Phase enum contract exists
- [x] Task enum contract exists
- [ ] Integrate Phase into AgentState
- [ ] Integrate Task into AgentState
- [ ] Define `AgentState`
- [ ] Define transition helpers
- [ ] Define REVIEW condition
- [ ] Implement REVIEW bypass
- [ ] Define error / validation state
- [ ] Add state transition tests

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

- [ ] `ALIAS_REMAP`
- [ ] `REASSIGN_SPEAKER`
- [ ] `apply_correction()`
- [ ] `get_affected_artifacts()`
- [ ] fixed correction → affected-stage mapping
- [ ] deterministic propagation tests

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

- [ ] Golden Chapter
- [ ] 10 initial annotated snippets
- [ ] `structure_extract@v0.1`
- [ ] `dialogue_attribute@v0.1`
- [ ] `screenplay_generate@v0.1`
- [ ] expected `structure.json`

## Dependencies on C

| Capability | Current status |
|---|---|
| txt parser | `C_REPORTED_IN_OWN_BRANCH / NOT_INTEGRATED` |
| docx parser | `NOT_VERIFIED` |
| NormalizedDocument | `C_REPORTED_IN_OWN_BRANCH / PRIVATE_P0_TYPE` |
| Chapter | `C_REPORTED_IN_OWN_BRANCH / PRIVATE_P0_TYPE` |
| SourceSpan normalization integration | `NOT_INTEGRATED` |
| storage skeleton | `C_REPORTED_IN_OWN_BRANCH / NOT_INTEGRATED` |
| agent_runs table | `C_REPORTED_IN_OWN_BRANCH / EXACT_RUNTIME_FIELDS_WAIT_A2` |
| ProviderAdapter / `generate_json()` | `NOT_VERIFIED` |
| `apps/api` | `NOT_FINALIZED / RUN_API_WAITS_A2` |

`REPORTED` 不等于 `INTEGRATED`，`INTEGRATED` 也不等于 `TESTED_ON_MAIN`。A 当前分支不
合并或复刻 C owner 代码。

## Waiting from D

- [ ] Import page mock
- [ ] Structure review page mock
- [ ] UI fields validated against golden fixture
- [ ] basic demo flow

备注：这些依赖应通过 contract / fixture 并行推进，避免“等别人写完再开始”。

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
| ADR-009 | P0 fixed correction propagation mapping | ACCEPTED_FOR_IMPLEMENTATION |
| ADR-010 | SSE / migration / rich editor are non-blocking stretch/P1 | ACCEPTED_FOR_IMPLEMENTATION |
| ADR-011 | P0 Contract Closure: deterministic IDs, typed corrections, artifact schema versions, speaker invariant; RunStatus deferred to A2 | ACCEPTED / REVIEW_PENDING |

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

- B's latest review is `BLOCKING_CHANGE_REQUIRED`; the sole blocking invariant is fixed locally
  and awaits B re-review.
- C final Domain v0.1.2 review is pending.
- PR merge is pending.
- Post-merge main regression is pending.
- owner: B / C / A integration
- impact: A1.1/A1.2 cannot close and A2_READY remains false.
- next action: publish the rebased v0.1.2 fix, then B re-reviews it; C completes final review.

已验证的 repository inspection：

```text
Formal repository: /labmount/users/202400390026/projects/Novel-to-Screenplay-Agent
Remote: https://github.com/Thereleaves/Novel-to-Screenplay-Agent
Base: main @ 88356602731fc4c0c713fb7af9e2ee25eb5a4405
Working branch: feat/a-domain-schema-v0.1
Python: 3.13.5
Project dependency: Pydantic >=2.10,<3 (tested with 2.13.5)
Domain tests: pytest 8.4.2, 29 passed for A1.2
Full tests: pytest 8.4.2, 29 passed for A1.2
Lint: ruff 0.16.6, passed
Existing teammate code at inspection: none
Existing conflicting domain models: none
```

# 13. Next Action

> **Publish the rebased Domain v0.1.2 fix; B re-reviews the fixed invariant; C completes final
> review.**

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
