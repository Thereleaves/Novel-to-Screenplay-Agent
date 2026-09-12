# B 回执：A5.1 Raw Contract 冻结确认

> 回执方：B — AI / Evaluation · 日期：2026-09-11
> 对应：`docs/B_A5_1_RAW_CONTRACT_HANDOFF.md`
> 结论：**四项 Decision 全部确认，无保留意见；采用 Structure-only + Per-scene Dialogue。**
> 仅做最小 Prompt Contract 文档澄清，未修改 shared Domain，未新增 aggregate raw schema。

## 1. 四项 Decision 确认

| Decision | 内容 | B 确认 |
|---|---|---|
| 1 | `structure_extract@v0.1` 保持 **structure-only**：输出 Character candidate、Scene candidate；不输出 Dialogue、不输出 Speaker Attribution | ✅ 确认 |
| 2 | `dialogue_attribute@v0.1` 保持 **per canonical Scene**：`canonical Scene + canonical cast + relevant SourceSpans → RawDialogueSet` | ✅ 确认 |
| 3 | `RawDialogueLine.speaker_id` 语义唯一：**canonical cast ID 或 null**；不是人物名字、不是 alias；A5.1b 不做二次 name/alias 解析 | ✅ 确认 |
| 4 | Dialogue 与 Scene 的关联来自**调用上下文**；输出不携带 `scene_id` / `scene_link_id` / `dialogue_scene_ref`；不新增 aggregate raw schema | ✅ 确认 |

## 2. 冻结后的边界（与 handoff §3 一致）

```text
structure_extract@v0.1
        ↓  RawStoryStructure（characters / scenes only）
A5.1a Structure Core Normalization
        ↓  canonical Characters / Scenes / cast_ids
for each canonical Scene
        ↓
dialogue_attribute@v0.1
        ↓  RawDialogueSet（lines only）
A5.1b Dialogue Normalization
        ↓  canonical DialogueLine[]
assemble StoryStructure → Human Review / A4
```

职责不重叠的判据：**Dialogue 只可能来自 `dialogue_attribute`，Scene 结构只可能来自 `structure_extract`**；
两侧 raw 模型均不含对方的输出类型。

**对应工程文档 v1.4 §18.1「Raw contract gate」的两个选项，B 明确选择【选项 1】：**
A5.1 只处理 structure raw（= A5.1a），dialogue 继续作为后续的逐场任务（= A5.1b）。
**不采用选项 2**：不定义 aggregate wrapper、不引入 scene linkage 字段、不改写 `speaker_id` 语义。

B 侧同时冻结的 raw-only 剥离清单（A5.1 需剥离，否则 `extra="forbid"` 直接 `ValidationError`）：

| raw-only 字段 | 原因 |
|---|---|
| `RawCharacter.confidence` / `RawCharacter.evidence_span_ids` | canonical `Character` 无这两个字段 |
| `RawScene.evidence_span_ids` | canonical `Scene` **无此字段**（易漏，与 Character 同类） |
| `RawDialogueLine.reasoning` / `alternative_speakers` / `review_reason` | canonical `DialogueLine` 无这三个字段 |

可正常映射的字段（无需剥离）：`RawScene.confidence → Scene.confidence`、
`emotion` / `cue_before` / `evidence_level` / `confidence`（DialogueLine 既有）。

## 3. 本轮对 Prompt 文档做的澄清（最小改动）

检查两份契约后，发现 4 处需要明确的点，已就地补充，均不改变既有行为：

| 文件 | 位置 | 澄清内容 |
|---|---|---|
| `structure_extract_v0.1.md` | §1 | 显式写明 structure-only 冻结边界与"不设计 aggregate raw wrapper"（Decision 1 / 4） |
| `structure_extract_v0.1.md` | 头部 + §10 | `stage = EXTRACT_STRUCTURE` 已对应 Domain v0.1.3 的 `Task.EXTRACT_STRUCTURE`；同一次 structure call 不重复计账，后续逐 Scene dialogue calls 独立记录 `Task.ATTRIBUTE_DIALOGUE`；B 侧 `NO_SHAPE_CHANGE` |
| `dialogue_attribute_v0.1.md` | §3.1（新增） | `speaker_id` 按 `speaker_type` 判定：CHARACTER 必须为 cast ID；UNKNOWN + null → PENDING；NARRATOR/INNER_VOICE + null → NOT_REQUIRED；非法组合 hard normalization error（Decision 3）；输出不携带 scene linkage 字段（Decision 4） |
| `dialogue_attribute_v0.1.md` | §5 硬性要求 2 | 补充"非空但不在 cast 内视为输出失败" |
| 三份契约 + README + eval JSON | 头部/元数据 | Domain Contract 版本引用由 v0.1.2 统一为 **v0.1.3** |

**未改动**：`packages/domain/**`、`packages/agent/**`、C 的 ProviderAdapter、任何 production code。

## 4. handoff §12 Acceptance Criteria 自评

| 判据 | B 侧状态 |
|---|---|
| Raw structure/dialogue boundary 唯一且无歧义 | ✅ §1 与 §3.1 已显式化 |
| 两份 prompt 职责不重叠 | ✅ 无交叉输出类型 |
| non-null `speaker_id` 语义唯一 | ✅ 定义为 canonical cast ID，排除 name/alias |
| Scene association 语义唯一 | ✅ 由调用上下文确定，输出无 linkage 字段 |
| 不需要 A 发明 aggregate Raw schema | ✅ 不需要 |
| 不需要修改 shared Domain | ✅ 未修改（v0.1.3 足够） |
| A 可据此实现 deterministic normalization tests | ✅ §3.1 给出三段判定策略作为测试口径 |
| B 与 A 对四个 Decision 达成一致 | ✅ 本文件即确认 |

## 5. 同步准备的评测材料（handoff §9 建议项）

`notes/eval/failure_cases_v0.1.md` 已按建议扩充为：
`structure_extract` 侧用例、`dialogue_attribute` 侧用例、unresolved speaker 示例、
invalid cast speaker 示例、source evidence missing 示例、第一轮 error analysis 模板。

真实 `actual` 仍待首轮模型运行（handoff §10 明确 real DeepSeek execution 不在本轮 scope）。
