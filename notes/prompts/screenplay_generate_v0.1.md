# screenplay_generate@v0.1

> Owner: B · Status: `APPROVED_FOR_RUNTIME` · Domain Contract: v0.1.3 · VS1B 契约: `notes/reviews/A_VS1B_CONTRACT_REVIEW_GATE.md`

| 项 | 值 |
|---|---|
| `prompt_id` | `screenplay_generate` |
| `prompt_version` | `v0.1` |
| 调用入口 | `await provider.generate_json(stage=..., messages=..., response_model=RawScreenplayScene, model_tier="quality")` |
| `stage` | `ADAPT_SCENE`（与 `packages.domain.Task.ADAPT_SCENE` 一致） |
| `model_tier` | `quality` |
| 调用粒度 | **一次一个场景**，P0 不要求一次生成整章 |

## 1. 职责

一个已确认的 `Scene` → 一个 `ScreenplayScene`。输出必须**块级可追溯**：每块要么引用 `source_span_ids`，要么是 `ADDITION` 且带 `rationale`。

**omission 语义（B 表态，VS1B）**：**exactly-once** —— 每条已 review 的输入台词（含旁白）必须恰好被一个输出块引用：`line_id` 全覆盖且各恰好出现一次；漏写、拆分、合并均判失败。该语义同时约束本 prompt 的模型指令与 A normalizer 的确定性校验（声明见 `notes/handoffs/B_VS1B_SCREENPLAY_GENERATE_HANDOFF.md`）。

## 2. 输入

VS1B 修订：移除 v0.1 草案中的 `local_canon` / `neighbor_summary` / `flagged` —— 三者均不在评审门冻结签名内（`build_messages(scene, cast_characters, dialogues, source_spans, *, target_format)`）；暂停已前移到 Provider 之前，`flagged` 不再有语义。

```jsonc
{
  "schema_version": "0.1",
  "target_format": "short_drama",
  "scene": { "scene_id": "…", "location": "…", "time_of_day": "DAY",
             "summary": "…", "beats": ["…"] },
  "cast": [ { "character_id": "…", "canonical_name": "…", "aliases": [],
              "role_type": "…", "traits": [] } ],
  "dialogues": [   // 已 review 的 DialogueLine；PENDING 在构造期已拒绝
    { "line_id": "…", "speaker_id": "…", "speaker_type": "CHARACTER",
      "text": "…", "emotion": "…", "cue_before": "…",
      "source_span_ids": ["…"], "confidence": 0.86 }
  ],
  "source_spans": [ { "id": "…", "chapter_index": 0, "paragraph_index": 20,
                      "normalized_text": "…" } ]
}
```

排序（确定性，与入参排列无关）：`cast` 按 `character_id`、`dialogues` 按 `line_id`（canonical ID 分配顺序即叙事顺序）、`source_spans` 按 `(chapter_index, paragraph_index)`。

## 3. 输出（B-owned raw model）

```python
class RawBlock(BaseModel):
    model_config = ConfigDict(extra="forbid")
    block_type: str          # SCENE_HEADING / ACTION / DIALOGUE / PARENTHETICAL / TRANSITION
    speaker_id: str | None = None
    line_id: str | None = None            # 引用输入 dialogues 的 line_id
    text: str
    source_span_ids: list[str] = []
    transformation_type: str              # QUOTE/PARAPHRASE/VISUALIZE/COMPRESS/ADDITION
    confidence: float | None = None
    rationale: str | None = None
    reasoning: str | None = None          # raw-only，规范化时剥离

class RawScreenplayScene(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: Literal["0.1"] = "0.1"
    source_scene_id: str
    blocks: list[RawBlock]
```

`reasoning` 属 raw-only 字段，进 shared model 前必须剥离（`extra="forbid"`）。模型不得输出任何 ID（`block:` ID 由 A 的 normalizer 确定性分配）；`source_scene_id` 只能照抄输入 `scene_id`。

## 4. 入场门禁与本地拒绝（VS1B）

**暂停是 Provider 之前的确定性编排**（评审门 §2）：

```text
任一当前场景 DialogueLine.review_status == PENDING
或任一 review ID 仍在 AgentState.pending_review_ids
  → 停在 REVIEW / WAITING_REVIEW
  → ADAPT_SCENE = NOT_RUN
  → Provider 调用数 = 0
```

因此 runtime asset（`packages/prompts/screenplay_generate_v0_1.py`）在构造期对以下输入本地拒绝（`ValueError`，错误信息只含 ID，不含原文）：

| 拒绝条件 | 说明 |
|---|---|
| 空 / 重复 / 越界 / 缺失 / 混合 document_id 的 SourceSpan | 与 `Scene.source_span_ids` 精确一一对应，且来自同一源文档（双向；严格度高于评审门字面清单，见 handoff 影响注记） |
| cast 越界 / 缺失 / 重复 | 与 `Scene.cast_ids` 精确一一对应 |
| 台词来自其他 Scene | `DialogueLine.scene_id != scene.id`，或 canonical `line_id` 内嵌的 Scene ID 与当前 Scene 不一致 |
| PENDING 台词 | 停在 REVIEW，零 Provider 调用 |
| UNKNOWN 说话人 | 应先经 REASSIGN_SPEAKER 清除 |
| CHARACTER 台词缺非空 speaker_id | Domain 硬不变量的构造期兜底 |
| speaker 不在 `Scene.cast_ids` 内 | 防说话人漂移 |
| NARRATOR / INNER_VOICE 台词带非空 speaker_id | 上游数据缺陷（canonical 形状即 null） |
| 台词引用本场之外的 span | 防证据越界进入 payload |
| 混合不同 project 的实体 | 防御性检查（Scene 的 `chapter_id` 及 cast/line ID 的 project 段比对） |
| `target_format` 为空 | 非空字符串才可调用 |

**模型输出不存在 `blocks=[]` 暂停路径**：v0.1 草案中「输出 `blocks=[]` 并说明暂停」的指令已删除。

## 5. 改编约束（照 v1.3 附录 B.1）

- 动作使用**可观察**表达；心理描写映射为动作、停顿或旁白。
- 对白保留角色口吻：关键原句 `QUOTE`，改写 `PARAPHRASE`。
- 背景压缩用 `COMPRESS`，心理/描写可视化用 `VISUALIZE`。
- 新增桥接内容必须 `ADDITION` + 非空 `rationale`。
- 旁白/内心独白台词（`NARRATOR` / `INNER_VOICE`，`speaker_id=null`）输出为 `ACTION` 块（旁白/画外音），`line_id` 照引、`speaker_id=null`——Domain 硬性规定 DIALOGUE 块必须有非空 `speaker_id`，旁白不得占用 DIALOGUE。
- 只引用输入的 `character_id` / `scene_id` / `line_id` / `source_span_ids`，**不编造任何 ID**。

## 6. 证据与 Repair

- 无 `source_span_ids` 的块必须是 `ADDITION` 且 `rationale` 非空（Domain 强制）。
- exactly-once 之下，台词覆盖率与 Evidence Coverage 一一对应：漏一条台词即失败。
- repair 提示固定追加：

```text
只输出修正后的 JSON。每条输入台词的 line_id 都必须恰好被一个块引用。
DIALOGUE 块必须有非空 speaker_id 且来自输入 cast；NARRATOR / INNER_VOICE 台词
只能是 ACTION 块且 speaker_id 为 null。没有 source_span_ids 的块必须是
ADDITION 且 rationale 非空。不得新增任何 ID。
```

## 7. 回归样例

| 样例 | 期望 |
|---|---|
| Golden 场景 2（`scene:proj_golden:0002`） | 首块 `SCENE_HEADING`；松野/中冢/笹垣的台词块均带非空 `speaker_id`；已确认台词的 `line_id` 全部出现且各恰好一次 |
| 含 `NARRATOR` 台词的场景 | 旁白台词输出为 `ACTION` 块（`line_id` 照引，`speaker_id=null`），不得输出为 DIALOGUE |
| 输入仍含 PENDING 台词 | **构造期 `ValueError`，零 Provider 调用**（暂停在编排层，不在模型输出） |
| 台词漏写 / 拆分 / 合并 | 违反 exactly-once，判失败，不进入 `CanonicalScreenplay` |
| 任一场景新增环境/桥接描写 | `transformation_type = ADDITION` 且 `rationale` 非空 |
| 引用校验 | 全部 `source_span_ids` 存在于输入；全部 DIALOGUE `speaker_id` 存在于输入 cast |

失败判据：任一输入 `line_id` 未被恰好一个块引用（缺失或重复）→ 该次生成判失败，不进入 `CanonicalScreenplay`。

## 8. Prompt template（实际下发文本）

**System message：**

```text
你是剧本改编器。任务：把一个已完成人工确认的场景（Scene + 已确认台词）转写为
target_format 指定形态的剧本场景（ScreenplayScene），要求块级可追溯。
只输出 JSON，不输出任何解释或 Markdown 代码块。

台词覆盖硬规则（exactly-once）：
1. 输入的每一条台词都必须恰好被一个输出块引用：全部 line_id 都要出现，且每个
   line_id 在全部输出块中恰好出现一次；不得漏写、拆分或合并台词。
2. speaker_type=CHARACTER 的台词 → 输出 DIALOGUE 块：speaker_id 与 confidence
   原样照抄输入值，line_id 引用该台词，不得改动或另指他人。
3. speaker_type=NARRATOR / INNER_VOICE 的台词（speaker_id 为 null）→ 输出 ACTION
   块（旁白/画外音），line_id 引用该台词，speaker_id 必须为 null；禁止把这类
   台词输出为 DIALOGUE 块。

输出结构硬规则：
4. block_type ∈ {SCENE_HEADING, ACTION, DIALOGUE, PARENTHETICAL, TRANSITION}，
   首块必须是 SCENE_HEADING（格式：内景/外景 - 地点 - 时间）。
5. 每块必须带 source_span_ids（只能引用输入 source_spans 中出现过的 span id，
   不得编造任何 ID）；确实无来源的块必须 transformation_type="ADDITION" 且
   rationale 非空。
6. transformation_type ∈ {QUOTE, PARAPHRASE, VISUALIZE, COMPRESS, ADDITION}：
   关键原句用 QUOTE，改写用 PARAPHRASE，心理/描写转动作用 VISUALIZE，
   背景压缩用 COMPRESS，新增桥接用 ADDITION。
7. 动作描写使用可观察的外部表达；心理活动映射为动作、停顿或旁白。
8. 对白保留角色口吻；只输出本场景内容，不输出 Rolebook，不发明任何 ID。
```

**User message：** §2 输入 JSON 原样下发
（`schema_version / target_format / scene / cast / dialogues / source_spans`），一次一个场景。
