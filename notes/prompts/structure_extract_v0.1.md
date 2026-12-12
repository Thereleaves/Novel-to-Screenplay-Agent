# structure_extract@v0.1.9

> Owner: B · Status: `APPROVED_FOR_RUNTIME` · Domain Contract: v0.1.3 · 依赖 fixture: `notes/fixtures/golden`

v0.1.9（2026-12-05，A 集成修订）：明确区分原文有依据的无名人物与纯说话人歧义，补角色表/现场人物/概述之间的完整性自检，禁止群体别名绑定到单人；补不同地点事件合场的正反例。未改 Domain/输入输出、置信复核阈值或自动接受机制。首次失败响应仍保留；离线提示契约通过不代表模型必然遵从，真实复测另行冻结和记录，不注入具体作品答案。

v0.1.8（2026-11-29，A 集成修订）：万字自然文本试跑首单元出现批末节标记遗漏、场景证据越界，以及同地点跨日事件合并。明确批末纯标题的区间覆盖、闭区间证据自检，补跨日与连续转述的反例。影响仅为提示词内容/版本，不改变输入输出或 Domain 字段；严格规范化不放宽、不自动补区间。此版本尚未真实模型复测，旧原始响应、预算、STOP 和签收材料不改写。

v0.1.7（2026-11-26）：针对保存候选的场内跨时空合并、关系称谓误合并和谈及人物误列在场，补逐场内部转场、亲属归属及 cast 自检；同 span 内无法表达的真实转场进入低置信复核。只是提示词约束，未以新真实调用验证质量改善；旧冻结试验与 STOP 保持原样。

v0.1.6（2026-11-26）：保留背景概述、惯常情况、回忆与本次事件的区别；不把背景人物自动列入现场，不把意图改成完成。正反例约束不等于确定性语义验证。历史冻结证据保持原版本，新调用须重新冻结。

v0.1.5（2026-11-15）：明确别名冲突必须涉及至少两个不同实体；同一角色的姓名和别名不能充当冲突双方。跨章身份未确定时使用 ENTITY_UNSURE，不为凑冲突格式虚构人物。保留原始失败证据，尚未以真实模型验证此版本改善效果。

v0.1.4（2026-11-04）：补离场收尾反例与相邻边界自查；相同地点不代表必须合并。

v0.1.3（2026-11-04）：同地连续动作不因段落换行或工作步骤变化拆场。

v0.1.2（2026-11-04）：纯台词说话人歧义交给 ATTRIBUTE_DIALOGUE；真正实体或别名歧义仍复核。

> Runtime asset: `packages/prompts/structure_extract_v0_1.py`（`build_messages()`，`B-P0.1 Prompt Runtime Freeze`）

2026-11-02 A 集成修订：真实原创样本中出现模型将章节标题单独分场的失败。
v0.1.1 明确纯标题不构成剧情场景，保留全部 span 覆盖和真实转场；不删原文、不在
应用层自动合并模型场景、不放宽生产单场景限制。输入/输出及 Domain schema 不变。

| 项 | 值 |
|---|---|
| `prompt_id` | `structure_extract` |
| `prompt_version` | `0.1.9` |
| 调用入口 | `await provider.generate_json(stage=..., messages=..., response_model=RawStoryStructure, model_tier="fast")` |
| `stage` | `EXTRACT_STRUCTURE`（与 `packages.domain.Task.EXTRACT_STRUCTURE` 一致，Domain v0.1.3 已补入） |
| `model_tier` | `fast` |
| `temperature` | 0.1 ⚠️ 声明值 —— 当前 `packages/infra/llm.py` 未透传任何采样参数，实际走 API 默认值；见 `notes/handoffs/B_PROMPT_RUNTIME_HANDOFF.md` §5 G-1（C 侧） |
| 单次输入上限 | 不超过 provider 上下文的 60%；超过则按场景分批，批间只传前一批的 `scene_id + summary` |

## 1. 职责（A5.1 contract freeze：structure-only）

从 `SourceSpan[]` 抽取**语义候选**：角色与别名、场景边界与节拍。**不输出台词，不做说话人归属。**

冻结边界（A5.1 Decision 1）：

```text
SourceSpan[]
→ RawStoryStructure
  ├── characters   （Character candidate：mention / aliases / role_type / traits）
  └── scenes       （Scene candidate：边界 / 地点 / 时段 / summary / beats / cast_mentions）
```

- 本 prompt 为 **structure-only**：Dialogue 与 Speaker Attribution 一律不在本环节产出；
- 下游按 canonical Scene 逐场调用 `dialogue_attribute@v0.1` 处理台词与归属；
- 不设计 aggregate raw wrapper——Dialogue 与 Scene 的关联由下游调用上下文确定（A5.1 Decision 4）。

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
2. `mention` → `canonical_name`；无冲突的 `aliases` 去重后写入 `Character.aliases`。在去重与
   canonical materialization 之前，必须先执行以下 alias ownership scan 与 conflict filter。

   **normalized-whitespace** 在本契约中只表示：去除首尾 whitespace，并将内部连续
   whitespace 折叠成一个空格（等价于 `" ".join(value.split())`）。本轮不增加 Unicode
   normalization 或 case folding 规则。

   ```text
   Raw mentions
   → RawCharacter grouping
   → normalized alias ownership scan
   → ALIAS_CONFLICT detection
   → conflict alias filtering
   → canonical Character materialization
   → Human Review / Local Canon resolution
   → optional canonical alias insertion
   ```

   **ALIAS_CONFLICT filtering precedes canonical Character.aliases materialization.** 对任意
   alias `a`，只要满足以下任一条件：

   - `normalize_ws(a)` 已出现在 `ALIAS_CONFLICT` 中；
   - normalized-whitespace ownership scan 得到 `owner_count(normalize_ws(a)) > 1`；
   - 该 alias 的 ownership 已被标记为待解决，且 Human Review / Local Canon 尚未明确其
     唯一 ownership；

   则在 canonical materialization 时：

   ```text
   a MUST NOT appear in Character.aliases for any Character.
   a MUST remain unresolved/conflict evidence UNTIL RESOLVED.
   RawCharacter grouping MUST NOT assign a to one canonical Character by default.
   ```

   只有 Human Review / Local Canon 明确解决 ownership 后，才允许把该 alias 写入且只写入一个
   canonical `Character.aliases`。实现必须保持以下 invariant：

   ```text
   owner_count(normalize_ws(a)) > 1 OR a ∈ ALIAS_CONFLICT
   → a ∉ Character.aliases for all Characters
   ```
3. **raw-only 字段剥离**（以下字段在 Domain v0.1.3 的 canonical 实体中不存在，直接映射会
   `ValidationError`，必须在确定化层剥离，仅保留在 raw / review 元数据层）：

   | raw 字段 | canonical 目标 | 处理 |
   |---|---|---|
   | `RawCharacter.confidence` | `Character` 无此字段 | 剥离，留 raw/review |
   | `RawCharacter.evidence_span_ids` | `Character` 无此字段 | 剥离，留 raw/review |
   | `RawScene.evidence_span_ids` | `Scene` **无此字段**（易漏） | 剥离，留 raw/review |

   `RawScene.confidence` 是例外——`Scene.confidence` 存在，可正常映射。

   **注意区分：以下 4 个字段既不在 canonical 同名存在，也**不属于剥离**——它们是改名 / 展开映射，
   分别由第 2、4 条与本条后半段处理：**

   | raw 字段 | 去向 | 类型 |
   |---|---|---|
   | `RawCharacter.mention` | → `Character.canonical_name` | 改名 |
   | `RawScene.cast_mentions` | → 经别名表解析为 `Scene.cast_ids`（解析不到则丢并入 `unresolved`） | 改名 + 解析 |
   | `RawScene.start_span_id` / `end_span_id` | → 展开为闭区间内全部 `Scene.source_span_ids` | 展开 |

   即：raw 字段与 canonical 字段的关系是"**剥离 + 改名 + 展开**"三类，不可只按同名匹配理解。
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
   章节标题、编号、分隔符不是剧情场景，不得仅因这些文字单独创建场景。
   开头或场间的纯标题 span 随后续正文归入场景区间；本批末尾没有后续正文的纯标题、编号或分隔符归入前一场景。
   标题只用于保持原文覆盖，不得虚构人物、事件、地点或时段来填充标题场景。
   输出前按输入顺序核查：首场从首个 span 开始，末场到最后一个 span 结束，相邻闭区间无空洞也不重叠。
   每场 evidence_span_ids 都必须位于该场 start_span_id 到 end_span_id 的闭区间内；
   仅在 evidence_span_ids 引用末尾标题不算覆盖，不能用删除证据来掩盖遗漏的区间。
   真正的地点、时间或叙事转场仍须分场，不得为了凑成单场景而合并不同剧情场景。
   同一地点、连续时段内的准备、检查、对话、收拾属于同场连续动作，不因段落换行、
   工作步骤或任务变化而拆场。场景可以覆盖多个 span；不能把每个段落机械地当成一场。
   离开房间前的对话、打包和关门是原场景的收尾，不单独创建一场；抵达新地点才开始下一场。
   例如连续三段分别写同一厨房里备菜、交谈、收好餐具离开，应合为一个覆盖三段的场景。
   输出前逐对核查相邻场景：boundary_reason 应说明这一场相对前一场真正发生的转场。
   若理由只有“开始检查”“收尾离开”等连续动作，且无时空或叙事转场，应合并区间与 beats。
   同地点出现明确时间跳跃或叙事切换时仍保留独立场景，不得仅凭地点名称相同机械合并。
   例如前段写夜间聚会，后段写“隔了两日，他来探望”，后段应开启新场；不能以“聚会及后续探望”合成一场。
   还须逐场检查区间内部：summary 或 beats 若写出“数月后到另一处交谈”，应在有原文依据的
   新事件起始 span 分场；不得仅检查场与场之间而漏掉场内转场，也不得把章节编号当作唯一边界。
   只在台词中提到其他地点或往事，不等于现场转场；不能见到地名就拆场。
   场内地点自检：逐段核对当前动作实际发生在哪里，不能只取首段地点作为整场 location。
   例如前段在修鞋铺付款，后段已在桥边停下与路人交谈，应在桥边事件开始的 span 分场，
   不能概括为“在修鞋铺付款并在归途交谈”却仍用修鞋铺标记全场。
   反例：在铺内说“明天去桥边”，或只写打包离店、经过一座桥而未展开新事件，不据此机械拆场。
   若真正转场发生于同一 span 内而当前区间格式无法无损表达，应降低该场 confidence 至低于0.70，
   在 boundary_reason 说明表达限制，不得篡改 span 或把多个地点伪装成一个确定地点。
5. 同一实体的不同称呼写入该实体的 aliases，不拆成多个角色；一个称呼指向多个实体时，
   写入 unresolved（kind="ALIAS_CONFLICT"），不得任选其一。
   ALIAS_CONFLICT 的 candidates 必须指向 characters 中至少两个不同的角色实体，
   不能用同一角色的 mention 和 aliases 凑成两个候选；输出前检查它们是否归属于同一人。
   例如已写 mention="老陈", aliases=["陈岳"]，就不能再以 ["老陈", "陈岳"] 报别名冲突。
   若只是无法确认本章称呼与前文人物是否同一人，不要先把前文姓名写入 aliases，
   应保留本章有依据的角色，使用 ENTITY_UNSURE 记录身份疑问、当前原文证据与原因；
   没有本章可辨认的其他实体候选时 candidates=[]，不得虚构第二个人来满足冲突格式。
   缺少 local_canon 映射本身不等于有冲突，也不授权自动合并；跨章复用仍由显式身份决策处理。
   “祖母、父亲、堂兄、房东”等关系称谓不是唯一身份；须核对是谁的亲属、所属家庭与原文指代。
   不同人的同类亲属不得只因称谓相同合并。尚未确认身份相同时，不要先合并再报 ENTITY_UNSURE。
   “某人们、众人、几个人”等群体称呼不得直接作为单个角色的 aliases；不凭同一词根推定同一实体。
6. 无法确定就降低 confidence 如实输出；禁止为凑数编造角色或场景，没有依据就留空列表。
7. confidence 取 [0,1]；低于 0.70 的条目在规范化后进入人工复核。
8. 本阶段不判定台词的说话人。如果场内人物身份明确，只是不知道一句话由其中谁说出，
   不要把“声音主人”或“说话的人”新增为角色，也不要仅因此输出 ENTITY_UNSURE。
   保留场内已知角色与原文证据，将这种台词归属歧义交由后续 ATTRIBUTE_DIALOGUE 处理。
   真正的人物身份不明、角色指代无法对应或别名冲突仍须如实报告，不得忽略。
   区分“姓名未知”和“是否存在另一人未知”：原文明确写出独立人物的动作或发言，即使没有姓名，
   也须用原文称呼建立角色；明确参与本场时加入 cast_mentions，不得因本阶段不归属台词而漏掉实体。
   例如“桌边一个戴帽子的妇人递来纸条，说道……”中的“戴帽子的妇人”是有依据的独立角色，
   不得合并给已知人物，也不得编造姓名、职业或亲属关系；证据不足的身份关系仍用低置信度或 ENTITY_UNSURE。
   反例：只有“门外传来一句话”，且无法确定是否来自已有角色，不凭一句声音新增一个确定的陌生人。
   输出前核对 summary/beats 中明确参与动作或发言的人物与 characters、cast_mentions 是否对应；
   不得为消除不一致而删去原文人物或事件。上述检查不输出台词或 speaker_id.
9. summary、beats 与 cast_mentions 必须保留叙事层次：惯常情况、背景概述、回忆、设想不等于本次现场事件。
   若保留背景或回忆于 beats，须明确写明“背景概述”或“回忆”，不得写成当前动作；
   仅在背景中提及的人物不自动列入本场 cast_mentions，characters 仍可保留有证据的人物。
   对每个 cast_mentions 核查本场是否明确在场或参与当前动作/发言；仅被谈及的亲属、房东等不算在场。
   “传说、听说、有人报告”引出的事情须保留转述归属，不能只给开头一句加标签后将后续转述写成亲见现场。
   被转述人物不自动成为当前听闻场景的在场者；“似乎、可能”不能改成确定事实。
   例如“他平日常向邻居借书。这天独自在家读书”，不能把借书写成本场动作或把邻居列为现场人物。
   反例：“他每天读书，今天也坐在窗前读书”明确含有当次动作，应保留今天读书，不能因“每天”而删除。
   原文确实展开回忆场景时应保留其事件与叙事切换，不得一律删掉过去发生的事。
   “想做、准备做、差点做、未做”不得改成已经完成；不能凭熟悉作品补出节选未给出的地点、时刻或事件。
```

**User message：** §2 输入 JSON 原样下发（`schema_version / document_id / source_spans / local_canon`）。

## 9. 回归样例

| 样例 | 输入 | 期望 |
|---|---|---|
| R1 | Golden Chapter 烤乌贼饼店场景 | 角色表中出现 `笹垣润三`，`aliases` 含 `笹垣` |
| R2 | Golden Chapter 烤乌贼饼摊局部上下文（段 6–20） | `中年妇人 / 妇人 / 老板娘` 只在该局部 mention clustering 中归入同一 `RawCharacter`；不得据此直接固化全章 canonical alias ownership |
| R3 | Golden Chapter 车站→废楼转场 | 边界切在 `…:0:19` 与 `…:0:20` 之间 |
| R4 | Golden Chapter 跨场景称谓 | 产出 `unresolved[].kind = ALIAS_CONFLICT`，mention = `老板娘` |
| R5 | `notes/eval/snippets/` 的 snip-01/04/05/07/10 | `月亮兔 / 鱼松 / 浪矢杂货店 / 富士川 / 车钥匙` 等 11 条非对白引号**不进入** characters |
| R6 | `snip-05 / snip-06` | `雄治 / 爸爸 / 我父亲` 归并为 `浪矢雄治`，`unresolved` 为空 |
| R7 | `snip-08` | 全文仅以「男人」指称的已知角色建立独立实体（不并入其他角色），confidence 相应降低 |

R2 只验证局部 mention clustering；当全章 extraction 发现相同 normalized alias 跨场景指向
多个实体时，R4 优先。此时必须先产生 `ALIAS_CONFLICT` 并过滤 conflict alias，再 materialize
canonical `Character.aliases`；不得把「老板娘」无条件绑定给任一实体。

判定口径：`Character F1 ≥ 0.85`、`Alias F1 ≥ 0.85`、`Scene Boundary F1 ≥ 0.75`（允许 ±1 段容差）。

## 10. 运行时映射（已闭环）

本 prompt 的一次 Provider 调用固定映射为：

```text
phase = ANALYZE
task = EXTRACT_STRUCTURE
prompt_version = structure_extract@v0.1.9
```

该调用只记录一个 `EXTRACT_STRUCTURE` task，不得把**同一次调用**重复计为
`RESOLVE_CHARACTERS`、`SPLIT_SCENES` 或 `ATTRIBUTE_DIALOGUE`。

A5.1a 生成 canonical Scene / cast 后，运行期再按 Scene 发起独立的
`dialogue_attribute@v0.1` Provider 调用。每个 dialogue 调用分别记录
`Task.ATTRIBUTE_DIALOGUE` 及自己的 latency / tokens / cost / retry_count；它不是本次
`EXTRACT_STRUCTURE` 调用的重复计账，也不是 future-only task。

B 侧对该 task 契约的影响为 **`NO_SHAPE_CHANGE`**——本 Prompt 的输入输出形状无需调整。
