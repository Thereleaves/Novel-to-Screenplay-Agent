# screenplay_generate@v0.1

> Owner: B · Status: `DRAFT_FOR_REVIEW` · Domain Contract: v0.1.3 · 依赖 fixture: `notes/fixtures/golden`

| 项 | 值 |
|---|---|
| `prompt_id` | `screenplay_generate` |
| `prompt_version` | `0.1` |
| 调用入口 | `await provider.generate_json(stage=..., messages=..., response_model=RawScreenplayScene, model_tier="quality")` |
| `stage` | `ADAPT_SCENE`（与 `packages.domain.Task.ADAPT_SCENE` 一致） |
| `model_tier` | `quality` |
| `temperature` | 0.5 |
| 调用粒度 | **一次一个场景**，P0 不要求一次生成整章 |

## 1. 职责

一个已确认的 `Scene` → 一个 `ScreenplayScene`。输出必须**块级可追溯**：每块要么引用 `source_span_ids`，要么是 `ADDITION` 且带 `rationale`。

**入场门禁（REVIEW-first）**：只对已完成 Human Review 的 Scene 进入 screenplay generation。
若输入的 dialogues 中仍存在未解决的 speaker review item，**暂停该 Scene 的 ADAPT**，
不产出任何 block，也**不得**把对白自动改写为其他 block type（见 §4）。

## 2. 输入

```jsonc
{
  "schema_version": "0.1",
  "target_format": "short_drama",
  "scene": { "scene_id": "…", "location": "…", "time_of_day": "DAY",
             "summary": "…", "beats": ["…"] },
  "cast": [ { "character_id": "…", "canonical_name": "…", "aliases": [], "role_type": "…", "traits": [] } ],
  "dialogues": [   // 已确认的 DialogueLine；review_status=PENDING 的会带 flagged=true
    { "line_id": "…", "speaker_id": "…", "speaker_type": "CHARACTER",
      "text": "…", "emotion": "…", "cue_before": "…", "source_span_ids": ["…"],
      "confidence": 0.35, "flagged": true }
  ],
  "source_spans": [ /* 本场 span */ ],
  "local_canon": { "style": "忠实原著", "constraints": [] },
  "neighbor_summary": { "prev": "…", "next": "…" }
}
```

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

`reasoning` 与 dialogue prompt 同理，属 raw-only 字段，进 shared model 前必须剥离（`extra="forbid"`）。

## 4. REVIEW-first 门禁（P0 硬性行为）

Domain v0.1.3：**`block_type = DIALOGUE` → `speaker_id` 必须非空。**
而 `DialogueLine` 允许 `speaker_type = UNKNOWN` 且 `speaker_id = null`（当前片段标注有 3 条；
Golden 当前为 0 条 UNKNOWN、3 条非空 speaker 的 PENDING review）。

P0 流程是 **REVIEW-first**：

```text
PENDING / UNKNOWN speaker
→ REVIEW
→ REASSIGN_SPEAKER
→ review cleared
→ ADAPT
→ screenplay generation
```

据此，本 prompt 的入场条件与处理规则：

0. **门禁：只对已完成 Human Review 的 Scene 进入 screenplay generation。** 若输入的
   `dialogues` 中仍存在 `flagged = true` 且未解决的 speaker review item（`speaker_id = null`），
   则**暂停该 Scene 的 ADAPT**：`blocks = []`，并说明暂停原因是 unresolved speaker review。
   **不得**把对白自动改写成 `ACTION` / `PARENTHETICAL` 等其他 block type——那会改变原始语义。
1. `flagged = false` 的台词 → 正常生成 `DIALOGUE`，`speaker_id` 直接取 `DialogueLine.speaker_id`。
2. `flagged = true` 但**输入已给出 `speaker_id`**（人工已通过 `REASSIGN_SPEAKER` 指派的无名实体）→
   生成 `DIALOGUE`，照抄其 `speaker_id`，`confidence ≤ 0.70`。

被门禁暂停的 Scene，待人工 `REASSIGN_SPEAKER` 清除 review 后重新进入本 prompt；
受影响 `line_id` 记入 Review 载荷供追踪。

## 5. 改编约束（照 v1.3 附录 B.1）

- 动作使用**可观察**表达；心理描写映射为动作、停顿或旁白。
- 对白保留角色口吻：关键原句 `QUOTE`，改写 `PARAPHRASE`。
- 背景压缩用 `COMPRESS`，心理/描写可视化用 `VISUALIZE`。
- 新增桥接内容必须 `ADDITION` + 非空 `rationale`。
- 只引用输入的 `character_id` / `scene_id` / `source_span_ids`，**不编造任何 ID**。

## 6. 证据与 Repair

- 无 `source_span_ids` 的块必须是 `ADDITION` 且 `rationale` 非空（Domain 强制）。
- 目标：`Evidence Coverage ≥ 0.95`（含来源或 ADDITION 标记的块 / 全部块）。
- repair 提示固定追加：

```text
只输出修正后的 JSON。DIALOGUE 块必须有非空 speaker_id，且来自输入 cast。
没有 source_span_ids 的块必须是 ADDITION 且 rationale 非空。
不得新增任何 ID。
```

## 7. Prompt template（实际下发文本）

**System message：**

```text
你是剧本改编器。任务：把一个已确认的场景（Scene + 已确认台词）改写为短剧剧本场景
（ScreenplayScene），要求块级可追溯。只输出 JSON，不输出任何解释或 Markdown 代码块。

硬性规则：
1. block_type ∈ {SCENE_HEADING, ACTION, DIALOGUE, PARENTHETICAL, TRANSITION}，
   首块必须是 SCENE_HEADING（格式：内景/外景 - 地点 - 时间）。
2. 每块必须带 source_span_ids（只能引用输入中出现过的 span id，不得编造任何 ID）；
   确实无来源的块必须 transformation_type="ADDITION" 且 rationale 非空。
3. block_type="DIALOGUE" 时 speaker_id 必填，且必须来自输入 cast。
   REVIEW-first 门禁：若输入 dialogues 仍含未解决的 speaker review item
   （flagged=true 且 speaker_id=null），输出 blocks=[] 并在 reasoning 说明
   "PAUSED: unresolved speaker review"；不得把台词改写为其他 block type。
4. transformation_type ∈ {QUOTE, PARAPHRASE, VISUALIZE, COMPRESS, ADDITION}：
   关键原句用 QUOTE，改写用 PARAPHRASE，心理/描写转动作用 VISUALIZE，
   背景压缩用 COMPRESS，新增桥接用 ADDITION。
5. 动作描写使用可观察的外部表达；心理活动映射为动作、停顿或旁白。
6. 对白保留角色口吻；输入台词 confidence<0.70（flagged=true）的块，输出 confidence≤0.70。
7. 不输出 Rolebook，不越过本场景范围（neighbor_summary 仅用于衔接语气）。
```

**User message：** §2 输入 JSON 原样下发
（`schema_version / target_format / scene / cast / dialogues / source_spans / local_canon / neighbor_summary`），一次一个场景。

## 8. 回归样例

| 样例 | 期望 |
|---|---|
| Golden 场景 2（`scene:proj_golden:0002`） | 至少 1 个 `SCENE_HEADING`；松野/中冢/笹垣的台词块均带非空 `speaker_id` |
| 含未解决 speaker review 的 Scene（Golden 的 3 条 PENDING 台词所在场景；片段集中 3 条 `UNKNOWN` 台词见 snip-04 与 snip-10） | **不产出任何 block**（暂停 ADAPT，`blocks = []`）；不得转写为 `ACTION` / `PARENTHETICAL`；`REASSIGN_SPEAKER` 清除后重跑才生成 |
| 任一场景新增环境/桥接描写 | `transformation_type = ADDITION` 且 `rationale` 非空 |
| 引用校验 | 全部 `source_span_ids` 存在于输入；全部 `speaker_id` 存在于输入 cast |

失败判据：任一 `DIALOGUE` 块 `speaker_id` 为空 → 该次生成判失败，不进入 `CanonicalScreenplay`。
