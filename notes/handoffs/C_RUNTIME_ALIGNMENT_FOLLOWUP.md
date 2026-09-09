# C Runtime Alignment Follow-up

## Why A touched C-owned code

C 暂时无法投入开发时间，而 PR #7 的 SQLite persistence compatibility blocker 正在阻塞
Runtime Contract 合并和第一条 vertical slice。A 以 Tech Lead / Integration Owner 身份执行本次
cross-owner emergency integration fix；这不是 storage/API ownership 的永久转移。

## Canonical contract

`AgentState`、`RunStatus`、`RunLifecycleStatus` 以及 `Phase`/`Task` 仍由 A-owned
`packages.agent` 和 `packages.domain` 定义。本次没有修改这些 canonical contracts，也没有创建
第二套 runtime response model。

## Persistence decision

P0 保留物理 `agent_runs.stage`，其值映射 `AgentState.phase.value`；不增加物理 `phase` 或
`task` 列。完整 `Task` 和其他 runtime state 只保存在
`AgentState.model_dump_json()` checkpoint 中，读取时使用
`AgentState.model_validate_json()`。P0 不引入 migration framework。

## What C owns after this fix

- `packages/storage/`
- `apps/api/`
- run persistence 和 run API
- 未来数据库 migration/normalization 提案

PR #7 合并后，上述日常 ownership 立即回到 C。

## C future follow-up

1. Review A 本轮 persistence compatibility fix。
2. 接管后续 runtime/storage ownership。
3. 如需长期保留没有 canonical checkpoint 的旧 run rows，单独设计 migration。
4. 如需把数据库规范化为独立 `phase`/`task` 列，单独提出 schema/migration proposal。
5. 继续维护 POST/GET run endpoints。
6. 只在有明确查询或可观察性需求时增加 timestamps/observability。
7. 不复制第二套 `AgentState`、`RunStatus` 或 lifecycle enum。

## Current technical debt

- 物理列仍使用 legacy 名称 `stage`，逻辑语义是 `Phase`。
- P0 无法按 `Task` 物理列建立索引，Task 只在 checkpoint 中。
- 没有 canonical checkpoint 的 legacy run row 不保证能够 hydrate；应明确拒绝，而不是伪造
  `source_artifact_id`、Task 或 artifact IDs。

## Tests

- 新增 `test_legacy_agent_runs_schema_compatibility`，显式建立只有 `stage`、没有
  `phase/task` 的 SQLite 表，验证 persist/load 与 HTTP GET projection。
- Fresh DB run tests：9 passed。
- A2 tests：38 passed；Domain tests：29 passed；full pytest：108 passed。
- Ruff、compileall、pip check 和 `git diff --check` 通过。
- 独立真实 SQLite smoke 完成 project/source → POST analyze → GET run，响应为 canonical
  `RunStatus`，物理列保持七个 legacy 字段。

## Completion status

- PR #7: `MERGED_MAIN_VERIFIED`
- Cross-owner emergency fix: `COMPLETE`
- Storage/API ownership: `RETURNED_TO_C`
- Future migration, storage and Run API: C owner
- A4-min correction runtime does not modify C-owned production code.
