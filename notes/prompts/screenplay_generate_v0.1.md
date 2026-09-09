# screenplay_generate@v0.1

> Owner: B · Status: `DRAFT_FOR_REVIEW` · Domain Contract: v0.1.2 · 依赖 fixture: `notes/fixtures/golden`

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

## 4. 说话人不变量（最容易踩的一条）

Domain v0.1.2：**`block_type = DIALOGUE` → `speaker_id` 必须非空。**

而 `DialogueLine` 允许 `speaker_type = UNKNOWN` 且 `speaker_id = null`（本章有 2 条）。两者组合出的硬约束是：

> **`speaker_id = null` 的 DialogueLine，不能直接翻成一个 DIALOGUE block。**

本 prompt 的处理规则，按优先级：

1. `flagged = false` 的台词 → 正常生成 `DIALOGUE`，`speaker_id` 直接取 `DialogueLine.speaker_id`。
2. `flagged = true` 但**输入已给出 `speaker_id`**（如无名同僚刑警实体）→ 仍然生成 `DIALOGUE`，照抄其 `speaker_id`，`confidence ≤ 0.70`。
3. `flagged = true` 且 `speaker_id = null` → **不得输出 DIALOGUE block**。二选一：
   - 转成 `PARENTHETICAL` 或 `ACTION`，把台词内容化为动作/提示，并引用同一批 `source_span_ids`；或
   - 保留为 `DIALOGUE` 但**先由人工在 Review 中指派 speaker**；在人工指派完成前，本场景不产出该块。

P0 采用第 3 条的第一选项（转 `PARENTHETICAL`/`ACTION`），以避免阻塞；同时把受影响 `line_id` 记入 Review 载荷，人工指派后可触发 `REASSIGN_SPEAKER` 重算。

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
3. block_type="DIALOGUE" 时 speaker_id 必填，且必须来自输入 cast；
   speaker_id 为 null 的台词不得生成 DIALOGUE 块——改写为 PARENTHETICAL 或 ACTION。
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
| Golden `expected_structure.json` 的 2 条 UNKNOWN 台词，及片段集 10 条 PENDING（snip-04/05/10） | **不出现** `block_type = DIALOGUE` 且 `speaker_id = null` 的块；按 §4 规则 3 转 `PARENTHETICAL` 或 `ACTION` |
| 任一场景新增环境/桥接描写 | `transformation_type = ADDITION` 且 `rationale` 非空 |
| 引用校验 | 全部 `source_span_ids` 存在于输入；全部 `speaker_id` 存在于输入 cast |

失败判据：任一 `DIALOGUE` 块 `speaker_id` 为空 → 该次生成判失败，不进入 `CanonicalScreenplay`。
