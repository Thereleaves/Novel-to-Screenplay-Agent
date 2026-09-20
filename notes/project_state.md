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
last_updated: 2026-09-20
status: PR21_MERGED_MAIN_VERIFIED / PARALLEL_BATCH_FROZEN / FOUR_BRANCHES_PUBLISHED / MAIN_UNCHANGED
repository:
  github: https://github.com/Thereleaves/Novel-to-Screenplay-Agent
  clone_status: OK
  read_access: VERIFIED
  write_access: VERIFIED_VIA_CONFIGURED_SSH_REMOTE
  push_status: PR18_A5_1A_MERGED / PR19_A5_1B_MERGED / PR20_PROMPT_RUNTIME_MERGED / PR21_VS1A_MERGED
  inspected: true
  default_branch: main
  inspected_branch: origin/main
  working_branch: codex/structure-extract-v02-experiment
  inspected_commit: 8001ad4ab1eb6b8093da355afe8feeeec496be8f
  published_commit: 294431855f7cbf016adc6e87dc058d49ad19d8f6
  remote_branch: origin/codex/structure-extract-v02-experiment
  pr_status: PR_18_A5_1A_MERGED / PR_19_A5_1B_MERGED / PR_20_PROMPT_RUNTIME_MERGED / PR_21_VS1A_MERGED / PR_5_NOT_MERGED
  pr_query_status: PR21_MERGE_COMMIT_AND_MAIN_ANCESTRY_VERIFIED
  pr_creation: NOT_REQUESTED_FROZEN_REFERENCE_BRANCH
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
  status: MERGED_MAIN_VERIFIED
  final_audit: PASSED
  pr: 12
  merge: COMPLETE
  alias_remap: IMPLEMENTED_TESTED
  reassign_speaker: IMPLEMENTED_TESTED
  apply_correction: IMPLEMENTED_TESTED
  review_resolution: IMPLEMENTED_TESTED
  affected_artifacts: IMPLEMENTED_TESTED
  review_to_adapt: IMPLEMENTED_TESTED
  full_a4_complete: false
b_ai_deliverables: MERGED_MAIN_VERIFIED / VS0_FIXTURE_CONSUMED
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
  merge: MERGED_MAIN_VIA_PR_9
  vs0_input: INTEGRATED_MAIN / CONSUMED_BY_VS0_FIXTURE
  vs1_followup: RAW_SCREENPLAY_PAUSE_RESPONSE_CONTRACT
  issue_10_alternative_speakers: RESOLVED_BY_A / SUPERSEDED_DOCUMENTED
  public_release_risk: RIGHTS_SAFE_REPLACEMENT_REQUIRED_BEFORE_PUBLIC_OR_COURSE_RELEASE
pr13:
  branch: fix/b-issues-c1-c4
  previous_audited_commit: 0e18d2a27d20761bf758de3e2fa32af79553bfad
  current_commit: 9a284ba15b4a5bbd5db5d084236d6eab7493177e
  merge_commit: fb9014e8b5f47b5debdd4359ae24e959d3302031
  status: MERGED_MAIN_VERIFIED
  config_key: MAX_SOURCE_HANZI
  legacy_fallback: false
  focused_tests: 35_PASSED
  full_tests: 137_PASSED
  post_merge_regression: PASSED
  merge: COMPLETE
vs0:
  branch: feat/a-vs0-fixture-integration
  base: fb9014e8b5f47b5debdd4359ae24e959d3302031
  merge_commit: 5972ce77dc123ebe9f12285865d90a3ec4fefdc2
  status: MERGED_MAIN_VERIFIED
  main_sync: MERGED_ORIGIN_MAIN / CLEAN
  mode: FIXTURE_DRIVEN
  parser: PASSED
  source_span_count: 219
  source_span_match: PASSED
  story_structure: 12_CHARACTERS / 4_SCENES / 173_DIALOGUES / PASSED
  review_count: 3
  correction_flow: PASSED
  review_to_adapt: PASSED
  screenplay_fixture: TEST_ONLY_VALIDATED / REAL_ADAPT_GENERATION_PENDING
  screenplay_blocks: 11
  evidence: PASSED
  real_llm: NOT_USED
  candidate_normalization: NOT_IMPLEMENTED
  focused_tests: 3_PASSED
  full_tests: 140_PASSED
  pr: 15
  merge: COMPLETE
issue10:
  branch: feat/a-extract-structure-contract
  status: MERGED_MAIN_VERIFIED
  pr: 16
  merge_commit: 5719d165eaeb8be685676fc3757b0bade31c063b
  extract_structure_task: IMPLEMENTED_TESTED
  alternative_speakers: SUPERSEDED_DOCUMENTED
  openapi_impact: VERIFIED
  artifact_schema_version_changed: false
  domain_contract_revision: v0.1.3
  persistence_change: false
  c_production_change: false
  focused_tests: 5_PASSED
  full_tests: 144_PASSED
pr17_b_contract:
  status: MERGED_MAIN_VERIFIED / B_CONTRACT_COMPLETE
  pr: 17
  head: 8aa4d11285e0084dd7f837cefc30d466934ec980
  merge_commit: 9547d7c09b12c1e0f7a9d3ec0a76c154dcbcfbac
a5_1_structure_candidate_normalization:
  a5_1a: MERGED_MAIN_VERIFIED
  a5_1a_pr: 18
  a5_1a_merge_commit: 16eb9326d7494cace3f8acb7e41293896edec823
  branch: feat/a-vs1a-real-structure-v0.1
  base: ba96c6402195711008f540df36a6873155f0155e
  input: STRICT_RAW_STORY_STRUCTURE / SOURCE_SPANS / PROJECT_CONTEXT
  output: CANONICAL_CHARACTERS / SCENES / CAST_IDS / REVIEW_FACTS
  alias_contract: NORMALIZED_WHITESPACE_SCAN / CONFLICT_FILTER_BEFORE_MATERIALIZATION
  source_span_contract: KNOWN / ORDERED / GAPLESS / NONOVERLAPPING / FULL_COVERAGE
  deterministic_ids: PACKAGES_DOMAIN_IDS
  golden_core: 12_CHARACTERS / 4_SCENES / 0_BOSS_LADY_ALIAS_OWNERS / 0_INVALID_REFS
  a5_1a_post_merge_regression: PASSED
  a5_1b: MERGED_MAIN_VERIFIED
  a5_1b_pr: 19
  a5_1b_merge_commit: 39b15ebb340598aa615fc7bc6a9ea7c6ab8393b3
  speaker_resolution: IMPLEMENTED
  dialogue_deterministic_ids: IMPLEMENTED
  dialogue_source_span_validation: IMPLEMENTED
  pending_review_routing: IMPLEMENTED
  story_structure_assembly: IMPLEMENTED
  a4_integration: PASSED
  golden_dialogue_mechanics: 4_SCENES / 173_DIALOGUES / 0_SPEAKER_CAST_VIOLATIONS / 0_INVALID_REFS
  focused_tests: PASSED
  full_tests: 231_PASSED_ON_POST_MERGE_BASELINE
  real_llm: NOT_USED
prompt_runtime:
  status: MERGED_MAIN_VERIFIED / APPROVED_FOR_RUNTIME
  pr: 20
  merge_commit: ba96c6402195711008f540df36a6873155f0155e
  structure_extract: APPROVED_FOR_RUNTIME
  dialogue_attribute: APPROVED_FOR_RUNTIME
  prompt_runtime_asset_missing: RESOLVED
  structure_extract_v0_2: LOCAL_EXPERIMENTAL / NOT_WIRED_TO_VS1A
structure_prompt_experiment:
  baseline: ORIGIN_MAIN_8001AD4
  provider_primary: SDU_OPENAI_COMPATIBLE
  sdu_model: SDU-AI/DeepSeek-V4-Flash
  sdu_network: DIRECT_PASS / PROXY_TIMEOUT / RUN_WITH_PROXY_VARS_UNSET
  sdu_minimal_request: HTTP_200_PASS
  sdu_structure: FAIL_APITIMEOUT_300_SECONDS / PROVIDER_CALLS_1
  provider_comparison: DEEPSEEK_OFFICIAL
  official_model: deepseek-v4-flash
  v0_1_raw_validation: PASS
  v0_1_normalization: PASS
  v0_1_quality: CHARACTER_F1_0_667 / ALIAS_F1_0_186 / SCENE_F1_0_333 / ALL_GATES_FAIL
  v0_2_status: LOCAL_EXPERIMENTAL / RAW_PASS / NORMALIZATION_PASS / NOT_RUNTIME_APPROVED
  v0_2_quality: CHARACTER_F1_0_609 / ALIAS_F1_0_529 / SCENE_F1_0_667 / ALL_GATES_FAIL
  v0_2_provider: TTFT_1_938S / WALL_11_542S / TOKENS_16495_3231_19726
  comparison_limit: SINGLE_SAMPLES / V0_1_AND_V0_2_NOT_YET_FAIR_MULTI_RUN_AB
  evaluator: IMPLEMENTED_OFFLINE_TESTED / FAIL_CLOSED_EXPLICIT_EXECUTE
  evaluator_path: scripts/eval_structure_prompt.py
  evaluator_provider_calls_this_step: 0
  evaluator_tests: 72_TARGETED_PASSED / 259_FULL_PASSED / RUFF_PASSED / DRY_RUN_V0_1_V0_2_PASSED
  evaluator_failure_classifier: 12_FIXED_ALLOWLIST_CODES / EXCEPTION_MESSAGE_NOT_EXPOSED
  evaluator_alias_conflict_diagnostics: IMPLEMENTED_OFFLINE / ALWAYS_ON_RAW_VALID / ZERO_MATCH_MULTI_MATCH_COUNTS / RAW_VALUES_EXCLUDED
  evaluator_diagnostic_only_output: IMPLEMENTED_TESTED / QUALITY_LABELS_AND_RAW_VALUES_EXCLUDED
  evaluator_quality_summary_output: IMPLEMENTED_TESTED / NUMERIC_METRICS_ONLY / SEMANTIC_LABELS_EXCLUDED
  evaluator_prompt_fingerprint: SHA256_OF_SCHEMA_INJECTED_SYSTEM_MESSAGE / DRY_RUN_AND_EXECUTE
  evaluator_length_diagnostics: FIELD_COUNTS / SPAN_TOTAL_UNIQUE / JSON_RESTARTS / TOKEN_SATURATION
  evaluator_diagnostic_provider_calls: 2
  historical_failure_detail: UNRECOVERABLE_RAW_DISCARDED / HISTORICAL_VALUEERROR_CODE_UNKNOWN
  controlled_v0_1_diagnostic: STOP / RAW_VALID / NORMALIZATION_FAIL / ALIAS_CONFLICT_CANDIDATE_INVALID
  controlled_v0_1_diagnostic_provider: CALLS_1 / NO_TIMEOUT / TTFT_1_153S / WALL_21_743S
  controlled_v0_1_diagnostic_tokens: PROMPT_16064 / COMPLETION_8103 / TOTAL_24167
  controlled_v0_1_diagnostic_scope: FAILURE_DIAGNOSTIC_ONLY / NOT_QUALITY_RETEST
  alias_subclass_credential_prechecks: 2_CREDENTIALS_MISSING / PROVIDER_CALLS_0
  alias_subclass_preflight: 12_TESTS_PASSED / RUFF_PASSED / COMPILEALL_PASSED
  alias_subclass_diagnostic: STOP / RAW_VALID / NORMALIZATION_FAIL / ALIAS_CONFLICT_CANDIDATE_INVALID
  alias_subclass_diagnostic_provider: CALLS_1 / TTFT_9_017S / WALL_29_138S / NO_TIMEOUT
  alias_subclass_diagnostic_tokens: PROMPT_16064 / COMPLETION_7816 / TOTAL_23880
  alias_subclass_counts: CONFLICTS_1 / CANDIDATES_2 / UNIQUE_1 / ZERO_MATCH_1 / MULTI_MATCH_0
  alias_subclass_conclusion: INVALID_CANDIDATES_ZERO_MATCH_DOMINANT_100_PERCENT / MULTI_MATCH_ABSENT
  candidate_grounding_audit: PROMPT_AND_SCHEMA_UNDERSPECIFIED / NORMALIZER_REQUIRES_EXACT_UNIQUE_OWNER
  candidate_grounding_plan: V0_2_PROMPT_ONLY_HARDENING / IMPLEMENTED_OFFLINE / NO_V0_3
  candidate_grounding_provider_calls: 3
  candidate_grounding_scope: SYSTEM_PROMPT_AND_SYNC_DOC_TESTS_ONLY / V0_1_SCHEMA_NORMALIZER_UNCHANGED
  candidate_grounding_validation: 34_TARGETED_PASSED / 260_FULL_PASSED / RUFF_COMPILEALL_PIP_CHECK_PASSED
  candidate_grounding_diagnostic: STOP / RAW_VALID / NORMALIZATION_PASS / NO_FAILURE_CODE / PATH_NOT_EXERCISED
  candidate_grounding_diagnostic_provider: CALLS_1 / TTFT_0_797S / WALL_10_915S / NO_TIMEOUT
  candidate_grounding_diagnostic_tokens: PROMPT_16559 / COMPLETION_3534 / TOTAL_20093
  candidate_grounding_diagnostic_counts: CONFLICTS_0 / CANDIDATES_0 / UNIQUE_0 / ZERO_MATCH_0 / MULTI_MATCH_0
  conflict_recall_guard: PROVIDER_TESTED / RAW_VALID / CANDIDATE_MULTI_MATCH_FAIL
  conflict_recall_diagnostic: STOP / RAW_VALID / NORMALIZATION_FAIL / ALIAS_CONFLICT_CANDIDATE_INVALID
  conflict_recall_diagnostic_provider: CALLS_1 / TTFT_0_660S / WALL_12_920S / NO_TIMEOUT
  conflict_recall_diagnostic_tokens: PROMPT_16626 / COMPLETION_4171 / TOTAL_20797
  conflict_recall_diagnostic_counts: CONFLICTS_1 / CANDIDATES_2 / UNIQUE_1 / ZERO_MATCH_0 / MULTI_MATCH_1
  owner_table_guard: PROVIDER_TESTED / CONFLICT_RECALL_FAIL / V0_2_FROZEN
  owner_table_guard_validation: 38_TARGETED_PASSED / 264_FULL_PASSED / DRY_RUN_V0_1_V0_2_PASSED / RUFF_COMPILEALL_PIP_CHECK_PASSED
  owner_table_prompt_sha256: bd68892a48d5c2f75429b9c4125fe3e1c82142d930112cb93bc8629a21d97469
  owner_table_diagnostic: STOP / RAW_VALID / NORMALIZATION_PASS / CONFLICT_RECALL_FAIL
  owner_table_diagnostic_provider: CALLS_1 / TTFT_13_694S / WALL_25_876S / NO_TIMEOUT
  owner_table_diagnostic_tokens: PROMPT_16734 / COMPLETION_4171 / TOTAL_20905
  owner_table_diagnostic_counts: CONFLICTS_0 / CANDIDATES_0 / UNIQUE_0 / ZERO_MATCH_0 / MULTI_MATCH_0
  owner_table_gate: FAIL
  v0_2_decision: FROZEN / NO_MORE_PROMPT_RULES_OR_PROVIDER_CALLS / NOT_RUNTIME_APPROVED
  fair_ab_attempt: 3_RUNS_EACH / IDENTICAL_OFFICIAL_PARAMETERS / PROVIDER_CALLS_6
  fair_ab_v0_1: QUALITY_RUNS_0_OF_3 / NORMALIZATION_FAIL_1 / LENGTH_2
  fair_ab_v0_2: QUALITY_RUNS_2_OF_3 / NORMALIZATION_FAIL_1 / ALL_FINISH_STOP
  fair_ab_v0_2_character_f1: MEAN_0_549 / MIN_0_538 / MAX_0_560 / GATE_FAIL
  fair_ab_v0_2_alias_f1: MEAN_0_507 / MIN_0_500 / MAX_0_514 / GATE_FAIL
  fair_ab_v0_2_scene_f1: MEAN_1_000 / MIN_1_000 / MAX_1_000 / GATE_PASS
  fair_ab_decision: INCONCLUSIVE_AB / V0_2_NOT_RUNTIME_APPROVED / ALL_GATES_NOT_STABLY_PASSING
  safe_record: notes/eval/structure_extract_v0.2_experiment.md
parallel_workstreams:
  plan: notes/PARALLEL_WORKSTREAM_PLAN.md
  status: FROZEN_PUBLISHED / AWAITING_COLLABORATOR_REVIEW
  integration_owner: A
  state_docs_owner: A
  shared_contract_gate: A_REVIEW_REQUIRED
  experiment_snapshot:
    branch: codex/structure-extract-v02-experiment
    state: FROZEN_PUBLISHED
    published_commit: 294431855f7cbf016adc6e87dc058d49ad19d8f6
    remote_branch: origin/codex/structure-extract-v02-experiment
    validation: 59_TARGETED_PASSED / 264_FULL_PASSED / DRY_RUN_V0_1_V0_2_PASSED / RUFF_COMPILEALL_PIP_CHECK_DIFF_CHECK_PASSED
    credential_scan: PASSED_NO_SECRET_PATTERN
    allowed: DOCUMENT_RECONCILIATION / OFFLINE_VALIDATION / COMMIT / PUSH
    forbidden: PROMPT_CHANGE / PROVIDER_CALL / EXPERIMENT_EXPANSION / RUNTIME_INTEGRATION
  a_deterministic_core:
    branch: codex/a3-deterministic-core
    base: LATEST_ORIGIN_MAIN
    worktree: /labmount/users/202400390026/projects/Novel-to-Screenplay-Agent-a3
    status: IMPLEMENTED_TESTED / PUBLISHED / REVIEW_NOT_MERGED
    published_commit: 5769a25810d5b8c2adab7cd514bef701d4261b81
    validation: 17_REVIEW_TARGETED_PASSED / 257_FULL_PASSED / RUFF_COMPILEALL_PIP_CHECK_DIFF_CHECK_PASSED
    shared_contract_change: NO
    handoff: PROJECT_STATE_BY_A
  b_prompt_feasibility:
    branch: codex/b-prompt-feasibility
    base: LATEST_ORIGIN_MAIN
    worktree: /labmount/users/202400390026/projects/Novel-to-Screenplay-Agent-prompt-feasibility
    status: COMPLETE / STOP_PROMPT_ONLY / PUBLISHED / NOT_MERGED
    published_commit: 488b233e73978650408da84cc0684acc184b4fb5
    provider_calls: 0
    shared_contract_change: NO
    handoff: notes/handoffs/b-prompt-feasibility.md
    decision_required: CONTINUE_PROMPT_ONLY_OR_STOP_PROMPT_ONLY
  c_provider_runtime:
    branch: codex/c-provider-runtime
    base: LATEST_ORIGIN_MAIN
    worktree: /labmount/users/202400390026/projects/Novel-to-Screenplay-Agent-provider-runtime
    status: IMPLEMENTED_TESTED / PUBLISHED / REVIEW_NOT_MERGED
    published_commit: c4462d2b86b068fc16025c0539bc4d89a040fb5a
    validation: 20_PROVIDER_TESTS_PASSED / 252_FULL_PASSED / RUFF_COMPILEALL_PIP_CHECK_DIFF_CHECK_PASSED
    provider_calls: 0
    contract_audit: ADDITIVE_PROVIDER_CONSTRUCTOR_OPTIONS_AND_TYPED_EXCEPTIONS_REVIEW_REQUIRED
    handoff: notes/handoffs/c-provider-runtime.md
  d_frontend_recovery:
    branch: codex/d-frontend-recovery
    base: LATEST_ORIGIN_MAIN_OR_EXPLICIT_FEAT_FRONTEND_SYNC
    worktree: /labmount/users/202400390026/projects/Novel-to-Screenplay-Agent-frontend-recovery
    status: ENGINEERING_CHAIN_RECOVERED / PUBLISHED / REVIEW_NOT_MERGED
    published_commit: a6c99ee92bf459e3c2104c36c4671c466c932fc3
    validation: NPM_CI_BUILD_PASS / VITEST_27_PASS / PLAYWRIGHT_3_PASS / ESLINT_0_ERRORS / PYTEST_242_PASS / RUFF_COMPILEALL_PIP_CHECK_DIFF_CHECK_PASSED
    openapi_types: GENERATED_FROM_CURRENT_5_PATH_SCHEMA
    blocker: REAL_UI_API_INTEGRATION_WAITING_FOR_STRUCTURE_SCREENPLAY_ROLEBOOK_EXPORT_ENDPOINTS
    dependency_audit: 7_TOTAL / 2_PRODUCTION_MODERATE / 1_DEV_HIGH / 1_DEV_CRITICAL
    main_apps_web: ABSENT_AT_8001AD4
    source_branch: feat/frontend / READ_ONLY_AUDIT_BEFORE_PORT
    handoff: notes/handoffs/d-frontend-recovery.md
vs1a_real_structure_extraction:
  status: MERGED_MAIN_VERIFIED / REAL_STRUCTURE_NOT_PASSING
  branch: feat/a-vs1a-real-structure-v0.1
  provider_interface: LLMProvider_DEPENDENCY_INJECTION
  modes: STRUCTURE / ONE_SCENE / FULL
  full_scene_spans: EXACT_COMPLETE_HARD_FAIL
  full_scene_cast: EXACT_COMPLETE_HARD_FAIL
  structure_task: ANALYZE / EXTRACT_STRUCTURE
  dialogue_task: ANALYZE / ATTRIBUTE_DIALOGUE_PER_SCENE
  pending_routing: STABLE_STRUCTURE_THEN_DIALOGUE / REVIEW_OR_ADAPT
  screenplay_calls: 0
  fake_focused_tests: 11_PASSED
  agent_tests: 110_PASSED
  integration_tests: 15_PASSED
  full_tests: 242_PASSED
  independent_audit: PASSED
  audit_scope: SMALL_ORCHESTRATION / TEST_ONLY_FAKE / DYNAMIC_1_PLUS_N / FULL_SCENE_CONTEXT / FAIL_FAST / CANONICAL_ROUTING / NO_SCREENPLAY
  synthetic_merge: PASSED
  cross_owner_diff: ZERO
  real_provider: NETWORK_AUTH_MODEL_PRECHECK_PASS / SDU_STRUCTURE_TIMEOUT
  provider_target: SDU_OPENAI_COMPATIBLE
  provider_base_url: https://xplt.sdu.edu.cn:4000/v1
  provider_model: SDU-AI/DeepSeek-V4-Flash
  provider_precheck: PASS_HTTP_200_WITH_DIRECT_NO_PROXY_PATH
  real_gate: PRECHECK_PASS / STRUCTURE_FAIL_TIMEOUT / ONE_SCENE_NOT_RUN / FULL_NOT_RUN
  structure_real: FAIL_VS1A_STRUCTURE_PROVIDER_FAILED / EXTRACT_STRUCTURE / APITimeoutError
  one_scene_real: NOT_RUN_FAIL_FAST
  full_real: NOT_RUN_FAIL_FAST
  human_review_a4_gate: NOT_SATISFIED
  vs1b: NOT_STARTED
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
- A4-min correction runtime 已通过 PR #12 合并；后续状态同步通过 PR #14 进入
  `main@33e11ed`，主线回归已验证。
- D PR #5 已完成一次 delta re-audit；仅 conflict marker 与 lint blocker 关闭，仍不可合并，
  且不阻塞 A2。
- B P0 AI 修订版已通过 PR #9 合并，Golden、parser、Domain 与引用验证结果已在 VS-0
  fixture slice 中重新消费。rights-safe 替换仍是公开/课程发布前风险，VS-1 仍需明确
  screenplay 暂停响应契约。
- PR #13 已通过 `fb9014e` 合并到 main；`MAX_SOURCE_HANZI` 配置与 Hanzi 阈值回归已验证。
- fixture-driven VS-0 已通过 PR #15 合并到 main 并完成主线回归；它验证真实 parser、Golden
  StoryStructure、三条 review 的确认/修正流程与 test-only ScreenplayScene，但不代表真实
  LLM 改编已完成。
- Issue #10 已通过 PR #16 合并；新增 additive `Task.EXTRACT_STRUCTURE`，冻结 P0 structure
  task 语义并标注 `alternative_speakers` 的 raw/review-only 边界。
- B 的 structure/dialogue/cast/alias 最终 contract 修订已通过 PR #17 合并到
  `main@9547d7c`，`B_CONTRACT_COMPLETE`。
- A5.1a 已通过 PR #18 合并并完成 main 回归；A5.1b 已通过 PR #19 合并；B Prompt Runtime
  已通过 PR #20 合并，两个 runtime assets 均为 `APPROVED_FOR_RUNTIME`。
- VS1A 已实现 recording-fake orchestration、S0/S1/FULL、失败传播、完整 Scene spans/cast 和
  REVIEW/ADAPT routing；真实 Provider 因 `DEEPSEEK_API_KEY` 缺失尚未验证。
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
| Domain Schema | A | MERGED_MAIN_VERIFIED | v0.1.3 | Additive `Task.EXTRACT_STRUCTURE`; artifact schema stays `0.1` |
| Agent Runtime | A | MERGED_MAIN_VERIFIED | v0.1 | `AgentState`, `AgentError`, `RunStatus`, lifecycle and transitions |
| Golden Fixtures | B | MERGED_MAIN_VERIFIED / PUBLIC_RELEASE_RISK | 0.1 candidate | Consumed by VS-0; replace/prove rights-safe data before public/course release |
| OpenAPI | C | MERGED_MAIN_VERIFIED | v0.1 | Canonical RunStatus endpoints |
| Prompt Contract | B | MERGED_MAIN_VERIFIED / VS1_FOLLOWUP | v0.1 candidate | RawCharacter mapping and REVIEW-first fixed; pause response contract remains VS-1 follow-up |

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

状态：`A4_MIN_MERGED_MAIN_VERIFIED`（PR #12；状态同步通过 PR #14 进入 main）。
这不表示 full A4 完成；以下 stretch 仍未实现。

Stretch:

- [ ] Scene merge
- [ ] Scene split

## A5 — Integration

- [x] Consume B golden fixture
- [x] Integrate C parser output
- [ ] Integrate C provider/runtime entry
- [x] Integrate B StoryStructure output
- [x] Integrate Human Review correction
- [ ] Integrate one `adapt_scene`
- [x] Run fixture-driven VS-0 deterministic integration
- [ ] Run real-model VS-1 vertical slice
- [x] Add fixture smoke test / demo script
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
- [x] Merge B Batch 1 through PR #9 and consume it from main in VS-0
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
- [ ] Complete Domain v0.1.3 mock/adapter alignment
- [ ] Complete A2 RunStatus/Task/lifecycle mock alignment
- [ ] Realign mocks after C publishes A2-based OpenAPI
- [ ] Sync current main and request another A integration audit before merge

状态：`BLOCKING_CHANGES_REQUIRED / DELTA_REAUDIT_COMPLETE / D_FURTHER_FIX_REQUIRED /
NOT_MERGED`。复审记录见 `notes/reviews/D_FRONTEND_PR5_DELTA_REAUDIT.md`。这些修复不阻塞
A2；依赖应通过 contract / fixture 并行推进，避免“等别人写完再开始”。

# 7. First Vertical Slice Acceptance

必须满足：

- [x] 固定一章可由真实 C parser 导入
- [x] 输出 219 个稳定且唯一的 SourceSpan IDs
- [x] StoryStructure 通过 Pydantic
- [x] 包含 Character / Scene / Dialogue（12 / 4 / 173）
- [x] 动态发现 3 个低置信度 review item
- [x] 确认一条既有 speaker，并修正两条 Speaker
- [x] correction / confirmation 被 AgentState review bookkeeping 接收
- [ ] 一场 Canonical Screenplay 由真实 ADAPT/LLM 生成（`REAL_ADAPT_GENERATION_PENDING`）
- [x] test-only ScreenplayScene 的 block 具有合法 `source_span_ids`
- [x] 运行过程可看到 REVIEW/ATTRIBUTE_DIALOGUE → ADAPT
- [x] 相关集成测试与 smoke runner 通过
- [x] 主分支可以复现

# 8. P0 System Invariants

这些属于“必须通过”，不作为平均质量指标：

- [x] VS-0 fixture 范围内所有 ID 引用合法
- [x] VS-0 fixture 的 `SourceSpan.id` 唯一
- [ ] Rolebook line coverage = 100%
- [ ] Rolebook same-line text consistency = 100%
- [x] VS-0 test-only ScreenplayScene Evidence references valid = 100%
- [x] ADDITION block 有 rationale
- [x] VS-0 review correction/confirmation flow tests = 100%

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
- A4-min 已通过 PR #12 合并并在最新 main 验证；没有已知 A4-min blocker。
- B Batch 1 已通过 PR #9 合并，Golden/StoryStructure 已由 VS-0 fixture slice 消费。公开/课程
  发布前仍需替换或证明数据 rights-safe，VS-1 仍需解决 schema-valid pause response。
- PR #13 已通过 `fb9014e` 合并到 main；配置键、真实 Settings 读取、Hanzi 阈值和主线回归
  均已通过，没有遗留 PR #13 blocker。
- VS-0 fixture slice 已通过 PR #15 合并到 `main@5972ce7` 并完成回归；它未调用真实 LLM/API/DB，
  未实现 candidate normalization 或真实 ADAPT。
- Issue #10 已通过 PR #16 合并，B contract closure 已通过 PR #17 合并并完成 main 回归。
- A5.1a 与 A5.1b 已分别通过 PR #18、PR #19 合并并完成 main regression；B Prompt Runtime
  已通过 PR #20 合并，`PROMPT_RUNTIME_ASSET_MISSING` 已解除。
- VS1A fake-provider orchestration 与 smoke runner 已通过 PR #21 合并并完成全量回归。真实凭据、
  直连网络与正式 SDU 模型均已验证；当前 real gate 阻塞于完整 STRUCTURE 在 300 秒内超时，
  ONE_SCENE/FULL 按 fail-fast 未运行，尚未进入 Human Review/A4 或 VS1B。
- D PR #5 delta re-audit confirmed that install/build/Vitest/Playwright and shared-contract blockers
  remain. Its branch is behind main by two commits but has no current synthetic merge conflict. D
  must continue independently; this does not block A2 contract review.

已验证的 repository inspection：

```text
Formal repository: /labmount/users/202400390026/projects/Novel-to-Screenplay-Agent
Remote: git@github-novel-screenplay:Thereleaves/Novel-to-Screenplay-Agent.git
Base: origin/main @ 8001ad4ab1eb6b8093da355afe8feeeec496be8f
Working branch: codex/structure-extract-v02-experiment
Python: 3.13.5
Project dependency: Pydantic >=2.10,<3 (tested with 2.13.5)
Domain tests: included in full main regression
Baseline full tests: 140 passed on main after PR #15
A4-min focused tests: 23 passed
A2 + A4-min + Issue #10 agent tests: 63 passed
Domain tests: 30 passed
Run API tests: 10 passed
VS-0 focused integration tests: 3 passed
VS-0 main full tests: 140 passed with one upstream Starlette deprecation warning
VS-0 smoke runner: PASS
Lint: ruff 0.16.6, passed
Dependency integrity: pip check passed
Run compatibility: fresh DB and legacy physical stage-schema DB passed; POST/GET SQLite smoke passed
Existing teammate code at inspection: C runtime alignment merged through PR #7; B Batch 1 merged
through PR #9; A4-min merged through PR #12; D PR #5 not merged
Existing conflicting domain models: none
B revision delta audit: origin/B @ 864bf32, previous audited 1f4581e is an ancestor
B branch relation at audit time: behind main 0 / ahead main 2 / synthetic merge conflict none
B Golden validation: 219 parser spans, 12 characters, 4 scenes, 173 dialogues, 0 invalid refs
B fixed items: RawCharacter mapping / screenplay REVIEW-first / annotation metadata
B integration: merged through PR #9 and consumed by VS-0 from main
PR #13: merged through fb9014e; 35 focused / 137 full post-merge tests passed
VS-0: real parser 219/219 spans; StoryStructure 12/4/173; 3 reviews resolved; REVIEW → ADAPT
VS-0 screenplay evidence: TEST_ONLY ScreenplayScene with 11 blocks passed; real generation pending
VS-0 main sync: clean merge from origin/main; relation changed from behind/ahead 3/3 to 0/4
VS-0 merge: PR #15 / main@5972ce7 / post-merge regression passed
Issue #10: Task count 13 → 14; EXTRACT_STRUCTURE serialization/state/projection/checkpoint/OpenAPI passed
Issue #10 branch tests: 5 focused / 30 Domain / 63 Agent / 10 run API / 144 full passed
PR #16: Issue #10 merged through 5719d16
PR #17: B contract closure merged through 9547d7c; head 8aa4d11 is an ancestor
A5.1a: PR #18 merged at 16eb932; post-merge 19 focused / 9 B contract / 3 VS-0 /
30 Domain / 170 full tests passed
A5.1b: focused, A5.1a regression, A4 bridge, B contract and VS-0 regressions passed;
99 Agent / 30 Domain / 15 integration / 192 full tests passed
A5.1b Golden mechanics: 4 Scenes / 173 Dialogues / exact IDs / 3 dynamic pending reviews /
0 speaker-cast violations / 0 invalid SourceSpan refs
A5.1b scope: packages.agent + tests + three state/design docs; Domain/C/D/DB/API/Prompt/Golden unchanged
PR #19: A5.1b merged through 39b15eb and ancestry verified on current main
PR #20: Prompt Runtime merged through ba96c64; both assets APPROVED_FOR_RUNTIME
VS1A baseline: 39 Prompt / 9 B contract / 17 A5.1a / 21 A5.1b / 1 A4 bridge /
3 VS-0 / 30 Domain / 231 full passed
VS1A branch: 11 focused / 110 Agent / 15 integration / 242 full passed
VS1A audit: 9 focused review items passed / synthetic merge passed
VS1A quality: Ruff / compileall / pip check / diff check passed
PR #21: VS1A merged through 8001ad4 and verified as current origin/main
VS1A SDU precheck: direct network / credential / official model request passed; proxy path timed out
VS1A SDU structure: one Provider call timed out with LLM_TIMEOUT_SECONDS=300; no raw output persisted
VS1A real gate: PRECHECK PASS / STRUCTURE FAIL / ONE_SCENE NOT_RUN / FULL NOT_RUN
Official DeepSeek comparison: v0.1 and local experimental v0.2 both passed raw validation and normalization,
but neither passed frozen Character/Alias/Scene quality gates
VS1A scope: Agent orchestration + tests + runner + state/design docs; Domain/Prompt/C/D/Golden unchanged
```

# 13. Next Action

> **本轮状态已冻结，等待其他合作者接续。main 仍为 `8001ad4`，四条远端分支均未合并、未创建 PR。
> 后续由合作者分别审查 A `5769a25`、B `488b233`、C `c4462d2`、D `a6c99ee`；A 作为 integration
> owner 决定受控合并顺序。B 的冻结决策为 `STOP_PROMPT_ONLY`，不得继续修改 v0.2、创建 v0.3 或
> 追加 Provider 调用。合并前必须复核 shared contract、同步最新 main，并在合并后运行全量回归。**

# 14. Update Log

## 2026-09-20

- 并行批次完成并冻结：A3 deterministic core 发布到 `5769a25`（257 full tests）；B 离线评审发布
  到 `488b233`，决策 `STOP_PROMPT_ONLY`、Provider calls=0；C Provider/runtime 发布到 `c4462d2`
  （20 focused / 252 full、Provider calls=0）；D 前端工程链发布到 `a6c99ee`（npm ci/build、27 Vitest、
  3 Playwright、242 Python tests）。四个 worktree 和对应远端分支均 clean/synchronized，main 未修改，
  未创建 PR。剩余风险记录在各 handoff；状态冻结等待其他合作者接续。
- 从最新 `origin/main@8001ad4` 创建并核验四个 clean worktree：
  `codex/a3-deterministic-core`、`codex/b-prompt-feasibility`、`codex/c-provider-runtime` 和
  `codex/d-frontend-recovery`。四条工作流均为 `WORKTREE_READY / NOT_STARTED`；未修改原有工作树、
  未实现功能、未创建远端工作分支。
- Stage 0 冻结实验已提交为 `294431855f7cbf016adc6e87dc058d49ad19d8f6` 并推送到
  `origin/codex/structure-extract-v02-experiment`。该远端分支是 B 的可复现证据快照，不是默认生产
  合并候选；未创建 PR。并行工作流状态进入 `READY / NOT_STARTED`。
- Stage 0 冻结快照门禁完成：确认当前分支与最新 `origin/main@8001ad4` 同基线且远端尚无同名分支；
  v0.1/v0.2 dry-run 均未调用 Provider，v0.2 fingerprint 与真实诊断记录一致。59 项定向、264 项全量
  pytest、Ruff、compileall、pip check、diff check 和凭据模式扫描通过。仅修正文档格式与冻结状态，
  未修改冻结 Prompt、未调用 Provider；快照进入 commit/push 待发布状态。
- 将冻结 Prompt 实验后的工作拆分为四条可独立推进的工作流：A 负责 A3 deterministic core 与最终
  集成，B 负责 Prompt-only 可行性决策，C 负责 Provider/runtime 稳定性，D 负责前端工程链恢复。
  新增 `notes/PARALLEL_WORKSTREAM_PLAN.md`，冻结 owner 边界、branch/worktree 策略、handoff 路径、
  state-doc 单写者、shared contract gate、凭据规则和受控合并顺序。本步骤只更新文档，四条工作流
  均为 `PLANNED_NOT_STARTED`，当前唯一动作是发布冻结实验快照；未调用 Provider、未修改生产代码。

- 基于 `origin/main@8001ad4` 的独立 worktree 验证 SDU 平台网络分层：DNS 与直连 TCP/TLS/HTTP
  正常，代理路径超时；后续请求仅在子进程中临时取消代理变量，未修改系统代理配置。
- 确认 SDU 正式模型 ID 为 `SDU-AI/DeepSeek-V4-Flash`。最小 Chat Completions 返回 HTTP 200，
  说明网络、凭据与模型访问均可用；真实 VS1A STRUCTURE 在一次调用、300 秒 timeout、零阶段重试
  下仍以 `APITimeoutError` 失败。ONE_SCENE/FULL 按 fail-fast 未运行，Git 保持无运行产物。
- 离线统计真实 STRUCTURE 输入为 219 SourceSpans、schema 注入后 36,655 chars / 53,065 UTF-8
  bytes；官方 token usage 显示约 16k prompt tokens。现有 Provider 未显式设置 output token cap、
  response format 或 thinking 参数。
- DeepSeek Official `deepseek-v4-flash` 对 v0.1 完整请求可自然完成并通过 RawStoryStructure validation
  与 normalization，但单样本质量为 Character F1 0.667、Alias F1 0.186、Scene Boundary F1 0.333，
  三个冻结 gate 全部失败。
- 新增未接入 orchestration 的 `structure_extract@v0.2` 实验资产，只强化正文内 canonical mention、
  未具名角色、全章 alias 回扫/冲突和制作级 Scene 合并规则；输入 payload 与 Raw schema 不变。
  Official exactly-once 结果通过 raw/normalization，Character F1 0.609、Alias F1 0.529、Scene F1
  0.667，仍全部未过 gate。该结果仅为单样本方向性证据，不能作为生产升级依据。
- 当前唯一 Next Action 改为先建立不保存 raw response 的可重复 A/B 评估器，再以同参数多次比较
  v0.1/v0.2；本轮不接入 VS1A、不运行 dialogue/one-scene/full、不进入 VS1B/A3。
- 已实现 `scripts/eval_structure_prompt.py`：支持 v0.1/v0.2 真实 runtime 输入、显式
  `--dry-run`/`--execute` 边界、固定请求参数、内存内 validation/normalization、冻结质量 gate、
  安全差异摘要与多次运行聚合；不输出或持久化 key、原文、完整 Prompt、schema 或 raw response。
- v0.1/v0.2 dry-run 均复用 219 SourceSpans；Ruff 通过，Prompt/evaluator/normalization 定向回归
  67 passed，全量回归 253 passed。本步骤 Provider calls=0，下一步公平多次 A/B 仍需单独明确授权。
- 获得明确授权后，以 DeepSeek Official 完全相同参数对 v0.1/v0.2 各运行三次。v0.1 为一次
  stop+Raw VALID 但 normalization FAIL、两次 8192-token length，quality runs=0/3；v0.2 三次均
  stop+Raw VALID，其中 normalization PASS 2/3。六次均未 timeout，未保存 raw response。
- v0.2 两次可计分结果：Character F1 mean/min/max `0.549/0.538/0.560`，Alias F1
  `0.507/0.500/0.514`，Scene Boundary F1 `1.000/1.000/1.000`。Scene gate 通过，但 Character、
  Alias 失败，且 normalization 成功率不足；不能批准 runtime，也不能形成完整公平 A/B 结论。
- evaluator 新增 12 个固定 allowlist normalization failure codes，内部异常 message 不进入公开
  报告；`finish_reason=length` 时只输出 content chars、completion/max token 饱和比例、Raw schema
  字段名计数、SourceSpan ID total/unique 与 JSON 根对象疑似重启次数，不输出匹配值或正文。
- 本轮仅离线实现：Provider calls=0；v0.1/v0.2 dry-run PASS，定向回归 70 passed，全量回归
  256 passed，Ruff、diff check、compileall 与凭据扫描通过。历史 A/B raw response 已按安全策略
  丢弃，因此不能追溯判断历史两个 `ValueError` 的具体 failure code。
- 随后按明确授权只执行一次 v0.1 Official 同参数诊断：finish reason `stop`、Raw VALID、
  normalization FAIL，classifier 返回 `ALIAS_CONFLICT_CANDIDATE_INVALID`；TTFT 1.153s、wall
  21.743s、tokens `16,064 / 8,103 / 24,167`，无 timeout。Provider calls=1，未运行 v0.2 或
  VS1A，未输出或保存异常正文/raw response；该结果不作为 quality retest。
- 离线实现 alias-conflict candidate 基数诊断：完全复用 normalizer 的 whitespace-only semantic
  owner 规则，只输出 conflict/candidate 总数与 unique、zero-match、multi-match 计数；公开报告不含
  候选词、角色名、SourceSpan、原文、raw response 或 key。新增 helper 与完整 execute path 的安全
  回归；72 项定向、259 项全量测试、Ruff、compileall、diff check、v0.1/v0.2 dry-run 全部通过。
  本步骤 Provider calls=`0`，历史响应不可恢复，因此真实 zero/multi 分布仍未知。
- 本轮拟执行一次 v0.1 alias-conflict 子分类诊断。调用前 evaluator 测试 12 passed，Ruff 与
  compileall 通过；随后只检查当前进程凭据存在性，结果为 `CREDENTIALS_MISSING`，因此立即停止。
  Provider calls=0，未复用旧凭据、未切换 Provider/模型、未运行 v0.1/v0.2 或任何下游阶段；
  zero-match/multi-match 真实分布仍未知，长期模型质量结论未变。
- 再次按相同授权重试前置流程：指定文件和分支核验通过，evaluator 测试 12 passed，Ruff 与
  compileall 通过；当前执行进程仍为 `CREDENTIALS_MISSING`。按相同边界再次停止，累计本阶段
  Provider calls 仍为 0，未读取磁盘凭据，也未产生任何新的模型结果。
- 凭据进入当前执行环境后，按同参数只运行一次 v0.1 Official 子分类诊断：finish reason `stop`、
  Raw VALID、normalization FAIL、failure code `ALIAS_CONFLICT_CANDIDATE_INVALID`；TTFT 9.017s、
  wall 29.138s、tokens `16,064 / 7,816 / 23,880`。安全聚合为 conflicts=1、candidates=2、
  unique=1、zero-match=1、multi-match=0；无效 candidate 中 zero-match 占 100%。未运行 v0.2 或
  任何下游阶段，未输出或保存具体 candidate、角色、span、异常正文或 raw response。
- 离线完成 candidate-grounding 契约审计：Raw schema 只验证 conflict candidate 数量，v0.1 Prompt
  未定义 candidate 与已输出 RawCharacter 的引用关系，而 normalizer 要求 candidate 经 whitespace
  normalization 后唯一匹配 mention/alias，且 conflict 至少覆盖两个实体。该跨层前置条件缺失与
  已观测 zero-match 一致。已形成最小实验方案：只强化现有 v0.2 实验 Prompt，要求 candidates
  逐字复制不同的 `characters[].mention` 并自检唯一匹配；不改 schema/normalizer、不创建 v0.3。
  本步骤 Provider calls=`0`，尚未实施 Prompt 改动或真实调用。
- 按审计方案只强化隔离的 v0.2 system Prompt：conflict candidates 必须逐字复制不同角色的
  `characters[].mention`，不得使用 alias、未输出的人名/描述或歧义称谓本身；输出前按
  whitespace-only 规则自检唯一 owner 与至少两个不同实体。同步更新 Prompt 文档与契约测试，
  v0.1、payload/schema、normalizer、Golden、Provider 参数均未变化。34 项定向、260 项全量测试、
  v0.1/v0.2 dry-run、Ruff、compileall、pip check 与 diff check 全部通过；Provider calls=`0`。
- `notes/agent.md` 增加持续推进规则：唯一 Next Action 在既有授权内、安全可回退且不产生新外部
  费用或共享契约变更时直接继续；新的 Provider 调用、凭据边界、破坏性操作及生产/shared contract
  升级仍需明确授权。
- 按明确授权对 candidate-grounding 版 v0.2 执行一次 Official failure diagnostic：finish reason
  `stop`、TTFT 0.797s、wall 10.915s、tokens `16,559 / 3,534 / 20,093`、Raw VALID、normalization
  PASS、无 failure code。本次安全结果为 alias conflicts=0、candidates=0，故 candidate-grounding
  路径未被覆盖，结论为 `INCONCLUSIVE`；未追加调用，也未据此批准 v0.2。
- 随后仅做离线增强：evaluator 对所有 Raw VALID 结果始终附加 conflict/candidate 纯计数；v0.2
  Prompt 明确禁止将歧义称谓建成合并多个实体的 RawCharacter，并要求只有全章回扫未发现跨上下文
  多实体称谓时才允许没有 `ALIAS_CONFLICT`。当前版本尚未调用 Provider。34 项定向、260 项全量、
  v0.1/v0.2 dry-run、Ruff、compileall、pip check 与 diff check 全部通过。
- evaluator 新增 `--diagnostic-only` allowlist 输出模式，PASS 结果也不会公开角色、alias、prompt、
  原文、异常正文或 raw response，只保留请求配置、时延/token、validation/normalization 状态和安全
  conflict/candidate 计数；19 项调用前测试通过。
- 按继续授权对 conflict-recall guard 版 v0.2 恰好执行一次 Official diagnostic：finish reason
  `stop`、TTFT 0.660s、wall 12.920s、tokens `16,626 / 4,171 / 20,797`、Raw VALID、normalization
  FAIL、failure code `ALIAS_CONFLICT_CANDIDATE_INVALID`。安全聚合为 conflicts=1、candidates=2、
  unique=1、zero-match=0、multi-match=1；本次覆盖了 conflict 路径，但暴露 multi-owner candidate。
- 未追加 Provider 调用；随后只在 v0.2 实验 Prompt 中增加 owner-table 预检，要求 candidate 在所有
  mention+aliases 中 `owner_count == 1`，否则先修正角色/alias 归属。35 项定向、261 项全量、两个
  dry-run、Ruff、compileall、pip check 与 diff check 全部通过；当前版本尚未真实验证。
- evaluator 增加对 schema-injected 实际 system message 的 SHA-256 fingerprint，并在 dry-run 与
  execute 报告中公开；同时增加与 diagnostic-only 互斥的 quality-summary-only allowlist，只允许
  数值 TP/FP/FN、P/R/F1、count 与 gate，不公开任何语义标签。调用前 38 项定向测试通过。
- 按明确授权对 owner-table guard 版 v0.2 恰好执行一次 Official diagnostic：Prompt SHA-256
  `bd68892a48d5c2f75429b9c4125fe3e1c82142d930112cb93bc8629a21d97469`，finish `stop`、TTFT 13.694s、
  wall 25.876s、tokens `16,734 / 4,171 / 20,905`、content chars 9,134、Raw VALID、normalization
  PASS。安全计数 conflicts=0、candidates=0，因此按预设规则判定 `CONFLICT_RECALL_FAIL` 和
  Owner-table gate FAIL。未追加调用、未修改 Prompt；v0.2 冻结，下一步转为离线 Prompt-only 可行性评估。
  最终 38 项定向、264 项全量测试、Ruff、compileall、pip check、两个 dry-run、YAML 与 diff check
  全部通过。

## 2026-09-19

- 在独立 detached worktree 对 `origin/feat/a-vs1a-real-structure-v0.1@adf04ce` 完成只读审计；
  `origin/main@ba96c64` 是其直接基线，分支 ahead 4 / behind 0，synthetic merge 无冲突。
- 九项重点全部通过：`run_vs1a()` 保持最小 orchestration；Recording Fake 仅存在 tests；FULL
  动态执行 `1 + N` 次调用且 N 来自 canonical Scenes；完整 Scene spans/cast 精确传入并拒绝
  duplicate/missing；失败 fail-fast；pending 复用 `needs_review()`/`next_phase()`；production 无
  screenplay dependency。
- 复验 11 VS1A focused、110 Agent、15 integration、242 full tests 全部通过；Ruff、compileall、
  pip check、diff check 与 cross-owner scope audit 全部通过。唯一 warning 为上游 Starlette/AnyIO
  deprecation warning。
- 远端分支已发布，但 `refs/pull/*/head` 未检测到该 HEAD，因此状态为
  `VS1A_AUDIT_PASS / MERGE_READY / PR_NOT_CREATED`；本轮未修改或合并 main。

## 2026-09-15

- 验证 PR #18/A5.1a、PR #19/A5.1b、PR #20/Prompt Runtime 均已进入
  `origin/main@ba96c64`；两个 B runtime assets 均为 `APPROVED_FOR_RUNTIME`。在 clean detached
  baseline worktree 通过 231 项 full regression，未触碰原有脏工作区。
- 从该 main 创建 `feat/a-vs1a-real-structure-v0.1`，新增基于 `LLMProvider` dependency injection
  的最小 VS1A orchestration：structure 单次调用、canonical Scene 逐场 dialogue 调用、完整 spans/
  cast hard gate、A5.1a/A5.1b assembly、稳定 pending 合并和既有 `needs_review()/next_phase()` 路由。
- 新增 test-only recording fake 与 structure/one-scene/full smoke runner；11 个 focused 用例覆盖
  S0/S1/FULL、动态 `1 + N` 调用、无 screenplay、六类失败传播及 REVIEW/ADAPT。
- VS1A 分支通过 110 Agent、15 integration、30 Domain、242 full tests，以及 Ruff、compileall、
  pip check 和 diff check；Domain、Prompt、C/D production、Golden 与 screenplay 均未修改。
- credential gate 确认当前没有 `DEEPSEEK_API_KEY`，所以没有发起真实 Provider 请求、没有保存
  raw response，也没有声称 S0/S1/FULL real PASS；状态为
  `VS1A_IMPLEMENTED_TESTED / REAL_PROVIDER_CREDENTIALS_MISSING`。

## 2026-09-14

- 确认 A5.1a head 已通过 PR #18 合入 `origin/main@16eb932`；在独立 clean worktree 完成
  post-merge focused/full regression，未触碰原 A 工作区的未提交 notes。
- 从该 main 创建并发布 `feat/a-dialogue-normalizer-v0.1`。新增 strict per-scene
  `RawDialogueSet` adapter、speaker/cast policy、当前 Scene SourceSpan 边界验证、稳定排序、
  canonical DialogueLine ID、pending review routing 与 StoryStructure assembly。
- raw `reasoning`、`alternative_speakers`、`review_reason` 只保留为 adapter-local review payload，
  canonical `DialogueLine` 无 metadata leakage；Character、Scene、cast 与 shared Domain 未修改。
- A5.1b → A4 `REASSIGN_SPEAKER` → pending 归零 → `ADAPT` bridge 通过；Golden mechanical
  regression 精确复现 4 Scenes / 173 Dialogues / existing IDs 和动态 pending review。
- 通过 99 Agent、30 Domain、15 integration、192 full tests，以及 Ruff、compileall、pip check、
  diff check；未调用 LLM/Provider，VS1A 保持 `NOT_STARTED`。

## 2026-09-12

- 验证 PR #17 head `8aa4d11` 已通过 merge commit `9547d7c` 进入 `origin/main`；B focused、
  VS-0、Domain、full regression、Ruff、compileall 与 pip check 全部通过，状态记为
  `PR17_MERGED_MAIN_VERIFIED / B_CONTRACT_COMPLETE`。
- 从该 main 在独立 clean worktree 创建 `feat/a-structure-core-normalizer-v0.1`，未 stash、reset、
  clean 或修改原 A 工作区的未提交文件。
- 在 `packages.agent` 增加 strict B raw models 与纯确定性的 A5.1a structure-core normalizer：
  复用 Domain ID helper，严格验证 SourceSpan，先扫描/filter alias conflict，再 materialize
  Character/Scene/cast_ids，并保留 unresolved/pending-review facts；不生成 DialogueLine。
- 新增 raw shape、deterministic ID、输入不可变、SourceSpan、cast 与 alias A-E focused regression，
  并机械投影现有 B Golden 做 fixture-driven core 验证；Golden 文件未修改。
- A5.1a 通过 19 focused、9 B contract、3 VS-0、30 Domain、170 full tests，以及 Ruff、
  compileall、pip check、diff check；A5.1b、LLM、C/D、DB/API、Domain 均未实现或修改。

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
- Verified B Batch 1 merged through PR #9, A4-min merged through PR #12, and the subsequent A4/B
  state reconciliation merged through PR #14 into `main@33e11ed`.
- Temporarily took over PR #13 and fixed its C3 environment-key drift by documenting
  `MAX_SOURCE_HANZI`; added config parsing and API Hanzi-threshold coverage. The branch head
  `9a284ba` passed 35 focused and 137 full tests and is awaiting delta review/merge.
- Created `feat/a-vs0-fixture-integration` from `main@33e11ed` and implemented a deterministic,
  fixture-driven VS-0: real C parser → exact 219 Golden spans → Domain-valid StoryStructure → three
  actual pending reviews → confirmation/two speaker corrections → REVIEW to ADAPT.
- Added a test-only 11-block `ScreenplayScene` fixture with valid evidence/reference checks and a
  concise smoke runner. No real LLM/API/DB, candidate normalization, Issue #10 handling or real
  ADAPT generation was implemented or claimed.
- VS-0 passed 3 focused integration tests, 61 Agent tests, 29 Domain tests, 9 run API tests and 134
  full tests, plus Ruff, compileall, pip check and diff checks before documentation reconciliation.
- Verified PR #13 is present in `main@fb9014e`; `MAX_SOURCE_HANZI`, real `Settings.from_env()`,
  Hanzi-threshold behavior, 35 focused tests and the 137-test main regression all passed.
- Merged `origin/main@fb9014e` into VS-0 without conflicts. Its main relation changed from
  behind/ahead 3/3 to 0/4 before this documentation commit, with no new production-scope delta.
- Revalidated the VS-0 semantics: exact 219 spans; 12 characters, 4 scenes and 173 dialogues with
  no invalid references; three reviews resolved as one confirmation and two corrections; final
  REVIEW to ADAPT; 11 TEST_ONLY screenplay blocks with valid speaker/evidence references.
- Passed 3 focused integration tests, 61 Agent tests, 29 Domain tests, 9 run API tests and 140 full
  tests after the main sync, plus the smoke runner, Ruff, compileall, pip check and diff checks.
- No existing VS-0 PR was discoverable and `gh` is unavailable, so PR creation remains a manual
  action. VS-0 itself remains unmerged.
- Verified VS-0 merged through PR #15 into `main@5972ce7`; the main baseline passed its 3 focused
  integration tests, smoke runner, 29 Domain tests, 61 Agent tests, 9 run API tests and 140 full tests.
- Created `feat/a-extract-structure-contract` from the clean verified main baseline and added the
  additive `Task.EXTRACT_STRUCTURE` value without adding a Phase, field, API enum or database column.
- Verified Task serialization/parsing, AgentState and checkpoint JSON roundtrips, RunStatus
  projection and generated OpenAPI enum impact. Existing Task values remain unchanged.
- Documented `structure_extract@v0.1` as one P0 monolithic `ANALYZE / EXTRACT_STRUCTURE` call;
  fine-grained structure tasks remain reserved and are not double-counted.
- Marked the v1.3 `alternative_speakers` requirement as superseded: it remains raw/review-only
  metadata and is not a canonical `DialogueLine` field. Artifact `schema_version` remains `"0.1"`.
- Issue #10 passed 5 focused, 30 Domain, 63 Agent, 10 run API and 144 full tests, plus Ruff,
  compileall, pip check and diff checks before final documentation reconciliation.
