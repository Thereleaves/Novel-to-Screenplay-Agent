# B Handoff — `screenplay_generate@v0.1` Runtime Asset（VS1B）

> Owner: B（AI / Prompt / 评测）· 日期：2026-09-23
>
> 基线：`origin/main@fd66b72`（PR #21–#26 已合并）
>
> 回应评审门：`notes/reviews/A_VS1B_CONTRACT_REVIEW_GATE.md`（分支 `codex/a-vs1b-contract-review`）
>
> Status: `DELIVERED / WAITING_FOR_A_NORMALIZER`

## 1. 交付清单

| 交付物 | 位置 |
|---|---|
| runtime asset | `packages/prompts/screenplay_generate_v0_1.py` |
| 包导出 | `packages/prompts/__init__.py`（`__all__` 增加 `screenplay_generate_v0_1`） |
| B-owned 契约测试 | `tests/prompts/test_screenplay_generate_contract.py` |
| 文档-代码漂移护栏扩展 | `tests/prompts/test_prompt_doc_sync.py`（第三个 asset 纳入 §8 逐字比对与状态头检查） |
| 契约文档修订 | `notes/prompts/screenplay_generate_v0.1.md`（`DRAFT_FOR_REVIEW` → `APPROVED_FOR_RUNTIME`） |

元数据满足评审门 §3 逐字要求：`PROMPT_ID="screenplay_generate"`、`PROMPT_VERSION="v0.1"`、
`MODEL_TIER="quality"`（`ModelTier` Literal 已含 `quality`）、`PHASE=Phase.ADAPT.value`、
`TASK=Task.ADAPT_SCENE.value`、`RUNTIME_STATUS="APPROVED_FOR_RUNTIME"`；
签名 `build_messages(scene, cast_characters, dialogues, source_spans, *, target_format) -> list[dict[str, str]]`。

## 2. omission 语义声明（评审门 §4 留给 B 的表态）

**决定：exactly-once。**

1. 每条进入调用的已 review 输入台词（含 `NARRATOR` / `INNER_VOICE` 旁白）必须**恰好被一个**输出块引用：`line_id` 全覆盖，且每个 `line_id` 在全部输出块中恰好出现一次。
2. 漏写（omission）、拆分（一条台词多个块）、合并（多条台词一个 `line_id`）均判**失败**，不进入 `CanonicalScreenplay`。
3. 该语义同时落两处：prompt 指令（asset `SYSTEM_MESSAGE` 规则 1–3，sync 测试钉住文案）与 A normalizer 的确定性校验建议——`{b.line_id for b in blocks if b.line_id} == set(input line_ids)` 且无重复；无 `line_id` 的块（HEADING/ACTION/TRANSITION/ADDITION）不参与该判定。
4. **理由**：进入本阶段的台词都已人工确认，是可信素材；改编期静默丢弃等于信息丢失。exactly-once 让 Evidence Coverage 与台词覆盖率一一对应，评测口径最干净。删减需求留待后续版本以带 rationale 的显式块类型承载（类似 ADDITION 的做法）。

## 3. pre-Provider REVIEW gate：接受

B **接受**评审门 §2 的裁定：暂停是 Provider 之前的确定性编排，不是模型输出。

- asset 在构造期拒绝 `review_status == PENDING`、`UNKNOWN` 说话人、CHARACTER 缺非空 `speaker_id`、speaker 不在 `Scene.cast_ids` 的输入（`ValueError`，消息只含 ID）。
- 草案中「输出 `blocks=[]` 并说明 PAUSED」的指令已从文档 §4/§8 与 asset 中**删除**；sync 测试断言 `blocks=[]` / `PAUSED` 不再出现在 `SYSTEM_MESSAGE`。
- `pending_review_ids` 非空时停 `REVIEW / WAITING_REVIEW`、`ADAPT_SCENE=NOT_RUN`、Provider 调用数为 0——由 A 的编排层执行；B 的 asset 保证自己的这半边：PENDING 输入根本到不了 Provider。

## 4. 影响注记（相对评审门字面清单的偏离与补充）

评审门 §3 允许「Exact signature details may differ only with an explicit impact note」，以下为注记：

1. **span 覆盖双向严格**：除评审门字面的 empty/duplicate/unknown/cross-scene 外，还拒绝**缺失**（少传 `Scene.source_span_ids` 的 span）。理由与 cast 同：少传会拉低 Evidence Coverage 天花板。正常调用恒传全量场景 span，此严格度不咬合任何合法调用。
2. **cast 重复项拒绝**；**台词重复 `line_id` 拒绝**。
3. **`NARRATOR` / `INNER_VOICE` 台词带非空 `speaker_id` 拒绝**——canonical 形状（`dialogue_attribute@v0.1` 输出契约）即 null，带值属上游数据缺陷。
4. **台词引用本场之外的 span 拒绝**——防越界证据 ID 进入 payload 被模型回显。
5. **混合 project 防御性检查**：按 canonical ID 的 project 段（`char:`/`scene:`/`chapter:` 第 2 段、`line:` 第 3 段）比对 scene；非 canonical 形状跳过。
6. **空 `dialogues` 允许**（纯动作场景可改编）；exactly-once 只作用于实际传入的台词。
7. **payload 移除** `local_canon` / `neighbor_summary` / `flagged`——均不在冻结签名内；`flagged` 在暂停前移后无语义。cast 投影含 `role_type` / `traits`（保留口吻需要人物设定，草案 §2 原有）。
8. **DIALOGUE 块 confidence 指令为照抄输入台词值**（确定性）；其余块 confidence 可空。
9. 文档元数据表移除 `temperature: 0.5` 行——P0 的 `generate_json()` 不传 temperature（C 侧控制，未接线），不文档化不存在的旋钮。
10. 复审补强：拒绝同一调用混合 `document_id` 的 SourceSpan、`line_id` 内嵌 Scene ID 与 `DialogueLine.scene_id` 不一致，以及 Scene 的 `chapter_id` 跨 project；对应 B-owned 回归测试已加入。

## 5. B-owned 测试覆盖（对照评审门 §5）

| 评审门要求 | 测试 |
|---|---|
| metadata and import/export contract | `test_metadata` / `test_prompt_version_string_matches_record_convention` / `test_model_tier_is_a_real_provider_tier` / `test_exported_from_package_root` |
| deterministic payload/message order | `test_same_input_produces_exact_same_messages` / `test_serialization_is_order_independent` / `test_dialogues_projection_and_order` |
| exact Scene spans and exact cast coverage | `test_rejects_*_span_*`（4 条）/ `test_rejects_mixed_source_documents` / `test_rejects_cast_outside_scene_cast_ids` / `test_rejects_incomplete_cast_coverage` / `test_rejects_duplicate_cast_entries` |
| PENDING/non-canonical dialogue rejected before Provider | `test_rejects_pending_dialogue` / `test_rejects_unknown_speaker_dialogue` / `test_rejects_character_line_missing_speaker` / `test_rejects_speaker_outside_cast` / `test_rejects_narrator_with_speaker_id` / `test_rejects_cross_scene_dialogue` / `test_rejects_line_id_encoding_another_scene` / `test_rejects_chapter_from_foreign_project` |
| no source text, Prompt or schema is printed | `test_error_does_not_leak_span_text` / `test_error_does_not_leak_dialogue_text` / `test_error_does_not_leak_prompt_or_schema` |
| no transport import, API key read or Provider call | `test_no_network_no_api_key_no_provider` / `test_module_has_no_transport_imports` / `test_asset_defines_no_raw_schema` |

另有语义钉子：`test_exactly_once_rule_is_in_system_message` / `test_no_pause_instruction_in_system_message` / `test_narrator_rule_is_in_system_message`。

## 6. 移交 A 的后续

1. `RawScreenplayScene` / `RawBlock` raw 模型与 raw→canonical normalizer（评审门 §4 十条不变量 + §2 exactly-once 判定）——raw 模型形状以修订后 `notes/prompts/screenplay_generate_v0.1.md` §3 为准。
2. 未解决 review 的 `ADAPT_SCENE=NOT_RUN` 编排与零 Provider 调用测试（A-owned）。
3. 契约关闭后的一次 bounded fake-first VS1B 集成（独立 PR，真实 Provider 调用单独授权）。

## 7. 本地验证

- `pytest tests/prompts/`：83 passed（含新增 asset 契约测试与扩展后的 sync 护栏）。
- 全量门禁见 PR 描述（pytest / ruff / compileall / pip check）。
