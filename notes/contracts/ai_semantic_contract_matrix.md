# AI Semantic Contract Matrix

> 状态：`PENDING_B_REVIEW`  
> Owner：B（AI / Evaluation）；A 维护 shared Domain Schema。  
> 目的：逐任务确认 P0 AI 语义需求；本文件中的问题不自动构成 Schema 变更。

## Review Gate

只有同时满足以下条件的字段才能进入 shared Domain Schema：

1. B 将其标记为 `P0_REQUIRED` 并说明对应 AI task 与验证方式；
2. A 确认其属于共享 Domain Contract；
3. C 确认其可稳定进入 API/OpenAPI；
4. fixture、contract test 与受影响文档同步更新。

`P0_OPTIONAL` 不阻塞垂直切片，`P1` 不进入当前实现。raw LLM result 可以包含适配器私有
候选信息，但必须经过 deterministic normalization 和 canonical ID assignment 后，才能进入
shared Domain Model。

## Task Matrix

| AI Task | 输入 shared contract | 输出 shared contract | 当前够用？ | P0_REQUIRED 缺口 | P0_OPTIONAL | P1 | B 结论 |
|---|---|---|---|---|---|---|---|
| `extract_story_structure` | `SourceSpan[]`、Local Canon（待独立契约） | `StoryStructure` | `PENDING_B_REVIEW` | `PENDING_B_REVIEW` | `PENDING_B_REVIEW` | 跨章节语义 | `PENDING_B_REVIEW` |
| `resolve_characters` | `SourceSpan[]`、角色 mention 候选 | `Character[]`（canonical ID 由应用分配） | `PENDING_B_REVIEW` | `PENDING_B_REVIEW` | `PENDING_B_REVIEW` | 项目级人物事实/关系 | `PENDING_B_REVIEW` |
| `split_scenes` | `SourceSpan[]`、`Character[]` | `Scene[]`（canonical ID 由应用分配） | `PENDING_B_REVIEW` | `PENDING_B_REVIEW` | `PENDING_B_REVIEW` | 多章节场景连续性 | `PENDING_B_REVIEW` |
| `attribute_dialogue` | `SourceSpan[]`、`Scene[]`、`Character[]` | `DialogueLine[]`（canonical ID 由应用分配） | `PENDING_B_REVIEW` | `PENDING_B_REVIEW` | `PENDING_B_REVIEW` | 跨章节说话风格 | `PENDING_B_REVIEW` |
| `adapt_scene` | `Scene`、`DialogueLine[]`、`Character[]`、`SourceSpan[]` | `ScreenplayScene` | `PENDING_B_REVIEW` | `PENDING_B_REVIEW` | `PENDING_B_REVIEW` | 用户触发任意局部重写 | `PENDING_B_REVIEW` |
| `enrich_rolebook` | `RolebookSceneCore`、场景上下文 | `RolebookSceneEnrichment` | `PENDING_B_REVIEW` | `PENDING_B_REVIEW` | `PENDING_B_REVIEW` | 跨章节人物成长线 | `PENDING_B_REVIEW` |
| `semantic_validate` | 顶层 artifacts、`SourceSpan[]` | `ValidationIssue[]` / `ValidationReport` | `PENDING_B_REVIEW` | `PENDING_B_REVIEW` | `PENDING_B_REVIEW` | 跨章节一致性 | `PENDING_B_REVIEW` |
| `target_repair` | `ValidationIssue`、目标 artifact、相关证据 | 修复后的目标 shared contract | `PENDING_B_REVIEW` | `PENDING_B_REVIEW` | `PENDING_B_REVIEW` | 通用 artifact DAG 修复 | `PENDING_B_REVIEW` |

## B Review Questions

### DialogueLine

- 是否需要 `alternative_speakers`？
- 是否需要 `review_reason`？

### Scene

- `boundary_reason` 与 `beats` 是否足够表达拆场语义？

### Character

- `role_type` 与 `traits` 是否足以支持 `adapt_scene`？

### ValidationIssue

- `issue_code`、`severity`、`affected_ids`、`repairable` 是否足够？
- 是否需要 evidence 或 repair target？

### Rolebook Enrichment

- `objective`、`emotion`、`opponent_cues` 是否足够？

## Required B Output

B 应逐行给出且只使用以下分类：

- `P0_REQUIRED`：缺失会阻塞 P0 task 的理解、输出或验证；
- `P0_OPTIONAL`：有价值但不阻塞当前垂直切片；
- `P1`：多章节或后续质量增强；
- `NO_CHANGE_REQUIRED`：当前 shared contract 足够。

最终 review 结果为 `APPROVE` 或 `BLOCKING_CHANGE_REQUIRED`。在 B 明确结论前，所有语义
字段问题保持 `PENDING_B_REVIEW`。
