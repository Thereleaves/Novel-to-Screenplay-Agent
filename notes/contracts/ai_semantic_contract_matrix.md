# AI Semantic Contract Matrix

> 状态：`SUPERSEDED_BY_DOMAIN_V0.1.2`（历史 A1.1 review；原 blocker 已通过 PR #1 修复）
> Owner：B（AI / Evaluation）；A 维护 shared Domain Schema。
> 本次审查基于 A1.1 Domain Schema v0.1.1 PR 的实际模型定义；仅审查 B 的 AI Semantic Contract / Evaluation 职责。

## Review Gate

只有同时满足以下条件的字段才能进入 shared Domain Schema：

1. B 将其标记为 `P0_REQUIRED` 并说明对应 AI task 与验证方式；
2. A 确认其属于共享 Domain Contract；
3. C 确认其可稳定进入 API/OpenAPI；
4. fixture、contract test 与受影响文档同步更新。

`P0_OPTIONAL` 不阻塞垂直切片，`P1` 不进入当前实现。raw LLM result 可以包含适配器私有候选信息，但必须经过 deterministic normalization 和 canonical ID assignment 后，才能进入 shared Domain Model。

## Task Matrix

| AI Task | 输入 shared contract | 输出 shared contract | 当前够用？ | P0_REQUIRED 缺口 | P0_OPTIONAL | P1 | B 结论 |
|---|---|---|---|---|---|---|---|
| `extract_story_structure` | `SourceSpan[]`、Local Canon | `StoryStructure` | `NO_CHANGE_REQUIRED` | `NO_CHANGE_REQUIRED` | `P0_OPTIONAL` | `P1` | `NO_CHANGE_REQUIRED` |
| `resolve_characters` | `SourceSpan[]`、角色 mention 候选 | `Character[]`（canonical ID 由应用分配） | `NO_CHANGE_REQUIRED` | `NO_CHANGE_REQUIRED` | `P0_OPTIONAL` | `P1` | `NO_CHANGE_REQUIRED` |
| `split_scenes` | `SourceSpan[]`、`Character[]` | `Scene[]`（canonical ID 由应用分配） | `NO_CHANGE_REQUIRED` | `NO_CHANGE_REQUIRED` | `P0_OPTIONAL` | `P1` | `NO_CHANGE_REQUIRED` |
| `attribute_dialogue` | `SourceSpan[]`、`Scene[]`、`Character[]` | `DialogueLine[]`（canonical ID 由应用分配） | `NO_CHANGE_REQUIRED` | `NO_CHANGE_REQUIRED` | `P0_OPTIONAL` | `P1` | `NO_CHANGE_REQUIRED` |
| `adapt_scene` | `Scene`、`DialogueLine[]`、`Character[]`、`SourceSpan[]` | `ScreenplayScene` | `P0_REQUIRED` | `P0_REQUIRED` | `P0_OPTIONAL` | `P1` | `P0_REQUIRED` |
| `enrich_rolebook` | `RolebookSceneCore`、场景上下文 | `RolebookSceneEnrichment` | `NO_CHANGE_REQUIRED` | `NO_CHANGE_REQUIRED` | `P0_OPTIONAL` | `P1` | `NO_CHANGE_REQUIRED` |
| `semantic_validate` | 顶层 artifacts、`SourceSpan[]` | `ValidationIssue[]` / `ValidationReport` | `NO_CHANGE_REQUIRED` | `NO_CHANGE_REQUIRED` | `P0_OPTIONAL` | `P1` | `NO_CHANGE_REQUIRED` |
| `target_repair` | `ValidationIssue`、目标 artifact、相关证据 | 修复后的目标 shared contract | `NO_CHANGE_REQUIRED` | `NO_CHANGE_REQUIRED` | `P0_OPTIONAL` | `P1` | `NO_CHANGE_REQUIRED` |

## B Review Questions

### DialogueLine

- `alternative_speakers`：`P0_OPTIONAL`
- `review_reason`：`P0_OPTIONAL`

理由：当前 `DialogueLine` 已有 `speaker_id`、`evidence_level`、`confidence`、`review_status`，P0 说话人归属可以通过这些字段表达不确定性。LLM raw result 可以在适配器层保留候选说话人，不要求进入 shared Domain Model。

### Scene

- `boundary_reason` + `beats`：`NO_CHANGE_REQUIRED`

理由：当前 `Scene` 已有 `source_span_ids`、`location`、`time_of_day`、`cast_ids`、`summary`、`beats`、`boundary_reason`、`confidence`，足以表达 P0 单章拆场所需的场景内容、边界理由和不确定性。

### Character

- `role_type` + `traits` 支持 `adapt_scene`：`NO_CHANGE_REQUIRED`

理由：`adapt_scene` 同时接收 `Scene`、`DialogueLine[]`、`Character[]`、`SourceSpan[]`，当前角色的 `role_type` 与 `traits` 足以提供 P0 所需的基础角色语义。项目级人物事实、长期关系和成长线属于 P1。

### ValidationIssue

- `issue_code` + `severity` + `affected_ids` + `repairable`：`NO_CHANGE_REQUIRED`
- `evidence`：`P0_OPTIONAL`
- `repair_target`：`NO_CHANGE_REQUIRED`

理由：`affected_ids` 已可定位受影响 artifact；`semantic_validate` 本身可接收顶层 artifacts 与 `SourceSpan[]` 作为验证上下文。P0 `target_repair` 的输入已经包含 `ValidationIssue`、目标 artifact 与相关证据，因此不需要在 `ValidationIssue` 中重复增加 `repair_target`。

### Rolebook Enrichment

- `objective` + `emotion` + `opponent_cues`：`NO_CHANGE_REQUIRED`

理由：这三项已经覆盖 P0 角色本增强的核心语义；`scene_summary` 同时存在。跨章节人物成长线属于 P1。

## P0 Blocking Issue

### `adapt_scene` / `ScreenplayBlock.speaker_id`

**分类：`P0_REQUIRED`**

**field / contract:**
`ScreenplayBlock.speaker_id` invariant

**用于哪个 AI task:**
`adapt_scene`

**为什么属于 P0_REQUIRED:**
`ScreenplayBlock` 当前允许 `block_type == DIALOGUE` 时 `speaker_id` 为空。这样 `adapt_scene` 即使从 `DialogueLine` 获得了明确的 `speaker_id`，生成的 Canonical Screenplay 仍可能丢失对白说话人语义。P0 完整剧本必须保留对白的说话人归属，且后续 Rolebook Core 依赖完整剧本中的角色与台词引用。

**不加入/不施加该约束会阻塞什么:**
阻塞 `adapt_scene` 的 P0 语义正确性，并可能破坏从 `DialogueLine` 到 Canonical Screenplay 再到 Rolebook 的说话人一致性。

**minimal fix:**
不需要新增字段；增加共享模型 invariant：

`block_type == DIALOGUE` → `speaker_id` 必须为非空字符串。

## Final B Review Result

`BLOCKING_CHANGE_REQUIRED`

当前不建议在该 blocker 修复前给出 `APPROVE`。修复后重新运行 domain model tests / contract tests，并复审 `adapt_scene` 这一项；若该 invariant 已满足且无新的 P0 semantic blocker，则 B 可给出 `APPROVE`。
