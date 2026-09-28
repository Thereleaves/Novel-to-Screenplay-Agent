# Golden 非人物台词标注口径 v0.1

> Owner: B · 日期: 2026-09-27 · 基线: `main@8076ce9`
> 数据文件：`notes/fixtures/golden/expected_non_character_lines.json`
> 起因：`notes/eval/alias_character_failure_taxonomy_v0.1.md` AC-12——契约要求模型输出旁白/内心活动台词，而 Golden 的 `dialogues` 只有人物台词，两侧口径未对账

## 1. 目的与边界

**目的**：让"非人物台词"这条通道第一次有可核对的期望值，同时**不改动已被 A 的集成测试消费的 `expected_structure.json`**。

**边界**：本文件只解决"哪些原文内容应成为 `NARRATOR` / `INNER_VOICE` 台词"。**不**判定人物台词的归属，**不**覆盖 screenplay 层的期望块，也**不**改变任何 P0 门槛。

## 2. 判据

只标注**具备"发声性质"**的非人物内容——判读方法：**把它换成第一人称，读起来像不像一句"说出来的话"**。

| 类别 | 判据 | `speaker_type` | `evidence_level` |
|---|---|---|---|
| 角色的内心话语 | 有内心动作标记（想 / 心想 / 暗想 / 在心里 / 在内心），或明显的内心推理与判断，且归属于某个具体角色 | `INNER_VOICE` | `E5` |
| 叙述者的声音 | 叙述者越过场景描写，直接作评述、推测、总结或反事实说明 | `NARRATOR` | `E4` |

**标注粒度是 span 内的片段，不是整段**——一个段落可以前一半是动作描写、后一半是心理活动（见 span 67、150、129）。

### 明确不标（反例）

| 反例 | 出处 | 理由 |
|---|---|---|
| 环境 / 动作 / 外貌 / 物件描写 | span 0、2、12、41、83 | 由 screenplay 阶段的 `ACTION` / `VISUALIZE` 直接承载，不需要独立台词行 |
| 对白（含引号） | span 6–19 等 152 个 | 已由 `expected_structure.json` 的 `dialogues` 覆盖 |
| 非对白引号 | span 5（招牌「烤乌贼饼」）、8（报纸标题）、69（店名「桐原当铺」）、151（头衔） | 契约明文规定这类不得输出为台词 |
| 说话人归属线索 | span 6「笹垣出声招呼」、7「中年妇人急忙合起报纸」 | 它们是人物台词的证据（E1 依据），不是独立的旁白内容 |
| 转述性交代 | span 86 前半「据西布施分局调查…」、87「据说…根据记录…」 | 事实交代，不是叙述者在"说话"；同 span 末句的评述另标 |
| 叙述者的认知陈述 | span 23「笹垣这才明白自己站在…」、187「原来如此，笹垣这才明白那扇门的用处」 | 第三人称认知陈述，读起来不是"心里的那句话"；与「心想」类区分 |
| 背景资料 | span 9（水俣病判决）、75（皮带型号） | 交代性文本 |

## 3. 本批标注结果

**全量判读 219 个 span**（不只是未被台词引用的 67 个——已引用段落内同样存在旁白与心理活动，例如 span 67、129、150、179），得出 **12 条**：

| 场景 | 条数 | 分布 |
|---|---|---|
| `scene:proj_golden:0001` | 1 | INNER_VOICE 1 |
| `scene:proj_golden:0002` | 6 | INNER_VOICE 3 / NARRATOR 3 |
| `scene:proj_golden:0003` | 1 | INNER_VOICE 1 |
| `scene:proj_golden:0004` | 4 | INNER_VOICE 4 |

合计 `INNER_VOICE` 9 条、`NARRATOR` 3 条；其中 **borderline 6 条**（无显式内心标记词的内心推理，或自由间接引语的叙述者推测）。

### 为什么不是"把所有叙述都标上"

219 个 span 中约 50 个是纯环境/动作/外貌描写。若把它们全部标成 `NARRATOR`，等于把整章叙述搬进台词表，既无评测意义，也与契约「明确的非人物归属」的意图不符（契约针对的是"这句到底算不算人说的话"）。

### borderline 的处理

- `annotations[line_id].borderline = true` 表示判读存在自由间接引语或缺少显式标记；
- **borderline 是标注维度，不是复核触发条件**：这些行仍按契约记 `review_status = NOT_REQUIRED`（`NARRATOR` / `INNER_VOICE` 不进人工复核队列）；
- 数值体现在 `confidence` 上：有显式标记者 0.90，borderline 者 0.75；
- 评测时 borderline 组单列统计，不混进主口径。

## 4. 与既有 fixture 的关系

```text
全台词 ground truth
  = expected_structure.json 的 dialogues（人物台词，173 条）
  + expected_non_character_lines.json 的 lines（本文件，12 条，合计 185 条）
```

- **ID 规则**：新行在各场景既有最大序号之后接续编号（0001→0012、0002→0053..0058、0003→0034、0004→0078..0081），因此与 `dialogues` 不冲突，且合并不需要重编号；
- **合并规则**：评测时调用 `scripts.eval_golden_dialogues.merge_golden_dialogues()`，按 Golden 场景顺序、首个证据 span 在 `spans.json` 中的位置、标注文本在该 span 内的起始偏移排序；位置完全相同时保持 fixture 原有顺序。`line_id` 只标识台词，不充当阅读顺序。若文本无法在首个证据 span 中定位，合并应报错而不是按 ID 猜测顺序。例如场景 1 的 `0012` 位于 span 10，应排在 span 12 的 `0003` 前；
- **本文件不修改 `expected_structure.json`**：A 的集成测试所依赖的 173 / 52 等计数不受影响；
- 将来若要把 `dialogues` 升级为全台词 ground truth，只需把本文件合并进去并按上表更新计数断言。

## 5. 校验

`tests/test_golden_non_character_lines.py` 强制以下性质：

- 每条都是合法的 canonical `DialogueLine`，且 `speaker_type ∈ {NARRATOR, INNER_VOICE}`、`speaker_id = null`、`review_status = NOT_REQUIRED`；
- ID 不与 `expected_structure.json` 的 `dialogues` 冲突，且严格接续各场景既有最大序号；
- `scene_id` 存在，且 `source_span_ids ⊆ scene.source_span_ids`；
- **标注文本是所引 span 原文的子串**（防止标注与原文漂移）；
- `evidence_level` 约定：`INNER_VOICE → E5`、`NARRATOR → E4`；
- 每条都有 `annotations` 条目，含非空 `reason` 与布尔 `borderline`。
- 合并后的 185 条台词按原文证据顺序排列；新增 ID 不会把中途发生的内心话错误地推到场景末尾。

## 6. 限制与后续

- 本批 12 条为 B 的判读，**需 A 评审后**才作为门禁依据；判据的主观边界（自由间接引语）已用 borderline 显式化。
- `annotated_snippets_v0.1.json`（片段集）暂不补同类标注——等本口径稳定后再统一处理，避免口径未定就重复施工。
- 权利说明：源文本为项目内部 Golden fixture（受版权保护），本文件仅用于离线评测，**不得对外发布**；公开发布前 Golden 本身仍需替换为 rights-safe 素材。
