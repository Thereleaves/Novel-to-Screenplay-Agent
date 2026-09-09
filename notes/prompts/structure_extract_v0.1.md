# structure_extract@v0.1

> Owner: B · Status: `DRAFT_FOR_REVIEW` · Domain Contract: v0.1.2 · 依赖 fixture: `notes/fixtures/golden`

| 项 | 值 |
|---|---|
| `prompt_id` | `structure_extract` |
| `prompt_version` | `0.1` |
| 调用入口 | `await provider.generate_json(stage=..., messages=..., response_model=RawStoryStructure, model_tier="fast")` |
| `stage` | `EXTRACT_STRUCTURE`（见文末「待确认」） |
| `model_tier` | `fast` |
| `temperature` | 0.1 |
| 单次输入上限 | 不超过 provider 上下文的 60%；超过则按场景分批，批间只传前一批的 `scene_id + summary` |

## 1. 职责

从 `SourceSpan[]` 抽取**语义候选**：角色与别名、场景边界与节拍。不输出台词，不做说话人归属（那是 `dialogue_attribute@v0.1`）。

## 2. 输入

```jsonc
{
  "schema_version": "0.1",
  "document_id": "golden_chapter_txt_c95c85b9",
  "source_spans": [                       // 由 C 的 parser 提供，原样透传
    { "id": "src:golden_chapter_txt_c95c85b9:0:0", "chapter_index": 0,
      "paragraph_index": 0, "normalized_text": "……" }
  ],
  "local_canon": {                        // 已确认的别名/角色修正，可为空
    "alias_remaps": [],
    "characters": []
  }
}
```

## 3. 输出（B-owned raw model，**不是** shared Domain Model）

```python
class RawCharacter(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mention: str                      # 文中出现的最完整称呼
    aliases: list[str] = []
    role_type: str | None = None
    traits: list[str] = []
    confidence: float                 # [0,1]
    evidence_span_ids: list[str] = [] # 支撑该角色存在的段

class RawScene(BaseModel):
    model_config = ConfigDict(extra="forbid")
    start_span_id: str
    end_span_id: str                  # 闭区间
    location: str | None = None
    time_of_day: str | None = None    # DAWN/DAY/DUSK/NIGHT/UNKNOWN
    summary: str
    beats: list[str] = []
    boundary_reason: str | None = None
    cast_mentions: list[str] = []
    confidence: float
    evidence_span_ids: list[str] = []

class RawStoryStructure(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: Literal["0.1"] = "0.1"
    characters: list[RawCharacter]
    scenes: list[RawScene]
    unresolved: list[RawUnresolved] = []   # 见 §5
```

`RawUnresolved`：`{ "kind": "ALIAS_CONFLICT" | "ENTITY_UNSURE", "mention": str, "candidates": list[str], "span_ids": list[str], "reason": str }`

## 4. 规范化契约（B 的确定化层负责，不由模型负责）

1. **模型不得输出任何 canonical ID。** `char:` / `scene:` / `line:` / `block:` 全部由应用层 `packages.domain.ids.*` 分配。
2. `mention` → `canonical_name`；`aliases` 去重后写入 `Character.aliases`。
3. **`RawCharacter.confidence` 与 `RawCharacter.evidence_span_ids` 不写入 canonical `Character`**
   （Domain v0.1.2 的 `Character` 不含这两个字段，且 `extra="forbid"`，塞入即 `ValidationError`）。
   二者剥离后保留在 raw/review 元数据层（评测日志 + Review 载荷），供评分与人工复核使用。
   `RawScene.confidence` 可以继续映射到 `Scene.confidence`（该字段存在）。
4. `start_span_id`/`end_span_id` 展开为闭区间内全部 `SourceSpan.id`，写入 `Scene.source_span_ids`。
5. `cast_mentions` 经别名表解析为 `cast_ids`；解析不到则丢弃并生成一条 `unresolved`。
6. 只有规范化后的结果才允许进入 `StoryStructure.model_validate()`。

## 5. 置信度与 Review

- `confidence ∈ [0,1]`，**阈值 0.70**。
- `RawScene.confidence`：规范化后写入 `Scene.confidence`，并由应用层判定是否进入 `AgentState.pending_review_ids`。
- `RawCharacter`：confidence / evidence_span_ids **保留在 raw/review 元数据**，不进 canonical 实体；
  低置信度角色由应用层据此生成 review candidate。
- 别名指向多个实体（如本章 `老板娘` 同时指摊贩妇人与当铺老板之妻）**必须**进 `unresolved`，`kind = ALIAS_CONFLICT`，不得任选一个静默归并。
- **禁止**为了让 JSON 看起来完整而编造角色或场景：没有依据就留空列表。

## 6. 证据行为

- 每条 `RawCharacter` / `RawScene` 至少 1 个 `evidence_span_ids`。
- 只允许引用输入中出现过的 `SourceSpan.id`；**编造 span id 视为输出失败**。
- 场景区间必须连续、互不重叠，并覆盖全部输入 span（参考：本章 219/219）。

## 7. 失败与 repair

C 的 `generate_json()` 会做一次 repair（把 `ValidationError` 回喂模型）。本 prompt 的 repair 提示固定追加：

```text
只输出修正后的 JSON，不要任何解释。不得新增、删除或改写 source span id。
```

两次都失败 → 抛错，由 A 的 AgentState 记 `AgentError(code="STRUCTURE_EXTRACT_FAILED", retryable=True)`，不产出半成品 artifact。

## 8. Prompt template（实际下发文本）

**System message：**

```text
你是剧本改编流水线中的结构抽取器。任务：从给定的小说段落（SourceSpan 列表）中抽取
语义候选：角色（含别名）与场景边界。只输出 JSON，不输出任何解释或 Markdown 代码块。

硬性规则：
1. 只输出符合 RawStoryStructure 结构的对象，多余字段会被拒绝。
2. 不得输出任何 canonical ID（char:/scene:/line:/block: 等前缀一律禁止）。
3. 每个角色、每个场景必须给 evidence_span_ids，且只能引用输入中出现过的 span id；
   编造 span id 视为本次输出失败。
4. 场景区间必须连续、互不重叠，并覆盖全部输入 span。
5. 同一实体的不同称呼写入该实体的 aliases，不拆成多个角色；一个称呼指向多个实体时，
   写入 unresolved（kind="ALIAS_CONFLICT"），不得任选其一。
6. 无法确定就降低 confidence 如实输出；禁止为凑数编造角色或场景，没有依据就留空列表。
7. confidence 取 [0,1]；低于 0.70 的条目在规范化后进入人工复核。
```

**User message：** §2 输入 JSON 原样下发（`schema_version / document_id / source_spans / local_canon`）。

## 9. 回归样例

| 样例 | 输入 | 期望 |
|---|---|---|
| R1 | Golden Chapter 烤乌贼饼店场景 | 角色表中出现 `笹垣润三`，`aliases` 含 `笹垣` |
| R2 | Golden Chapter 全章 | `中年妇人 / 妇人 / 老板娘` 归并为同一 `RawCharacter` |
| R3 | Golden Chapter 车站→废楼转场 | 边界切在 `…:0:19` 与 `…:0:20` 之间 |
| R4 | Golden Chapter 跨场景称谓 | 产出 `unresolved[].kind = ALIAS_CONFLICT`，mention = `老板娘` |
| R5 | `notes/eval/snippets/` 的 snip-01/04/05/07/10 | `月亮兔 / 鱼松 / 浪矢杂货店 / 富士川 / 车钥匙` 等 11 条非对白引号**不进入** characters |
| R6 | `snip-05 / snip-06` | `雄治 / 爸爸 / 我父亲` 归并为 `浪矢雄治`，`unresolved` 为空 |
| R7 | `snip-08` | 全文仅以「男人」指称的已知角色建立独立实体（不并入其他角色），confidence 相应降低 |

判定口径：`Character F1 ≥ 0.85`、`Alias F1 ≥ 0.85`、`Scene Boundary F1 ≥ 0.75`（允许 ±1 段容差）。

## 10. 待确认

`stage` 取值 `EXTRACT_STRUCTURE` 不在 `packages.domain.Task` 枚举内。当前 `stage` 是自由字符串，不影响调用；已列入给 A 的修改意见，建议补进 Task 枚举。
