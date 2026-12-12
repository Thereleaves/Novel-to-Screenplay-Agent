# dialogue_attribute@v0.1.7

> Owner: B · Status: `APPROVED_FOR_RUNTIME` · Domain Contract: v0.1.3 · 依赖 fixture: `notes/fixtures/golden`
> Runtime asset: `packages/prompts/dialogue_attribute_v0_1.py`（`build_messages()`，`B-P0.1 Prompt Runtime Freeze`）

| 项 | 值 |
|---|---|
| `prompt_id` | `dialogue_attribute` |
| `prompt_version` | `v0.1.7` |
| 调用入口 | `await provider.generate_json(stage=..., messages=..., response_model=RawDialogueSet, model_tier="fast")` |
| `stage` | `ATTRIBUTE_DIALOGUE`（与 `packages.domain.Task.ATTRIBUTE_DIALOGUE` 一致） |
| `model_tier` | `fast` |
| `temperature` | 0.1 ⚠️ 声明值 —— 当前 `packages/infra/llm.py` 未透传任何采样参数，实际走 API 默认值；见 `notes/handoffs/B_PROMPT_RUNTIME_HANDOFF.md` §5 G-1（C 侧） |
| 调用粒度 | **一次一个场景**，逐场调用 |

## 1. 职责

2026-11-02 A 集成修订：真实样本出现明确“心想”正文漏抽，增加全段扫描、未加引号
内心话正例与仅描述思考动作的反例。未改变 raw/domain、归属门禁或置信度门槛；
不使用基于关键词的生产自动补行。样本完整性比对只在验收脚本本地执行，不发给模型。

同日 v0.1.2：发现招牌文字被改标 NARRATOR 后仍进入 lines，明确排除约束适用于
所有 speaker_type，同时保留人物真正朗读文字的对白；使用通用正反例，不注入验收答案。
针对性实测不再收录该招牌，但出现高置信度说话人 ID 错配，尚不能声称抽取质量已稳定。

先判断是否确为人物发言、具体内心话或叙述者评述，再回答：**这句是谁说的？有多确定？要不要人看？**

2026-11-25 v0.1.3：新文本真实分析将间接转述先前安排错误抽成被转述者直接台词。
增加间接叙述与实际直接转述的通用正反例；窄范围原文校验拒绝未加引号的先前安排转述正文，
不依赖模型置信度、reasoning 或 cue_before，不自动删行、改派或改成旁白。

2026-11-29 v0.1.4：全文多场景实测出现“说我……”截掉主语后变成直接对白、
叙述评价误标 INNER_VOICE 且 E5 免复核。新增通用正反例与来源形式门禁，
不写入验收样例的具体人物/答案。已有响应的离线回放有效，不代表新提示词真实生成已验收。

2026-12-01 v0.1.5：真实长信被误抽为 CHARACTER 且 speaker_id=null，已有归属门禁正确阻挡。
补充未朗读书面引文与实际朗读的通用边界，不注入样例人物、段号或期望答案。
不变更 schema、来源数据、复核门槛；提示词版本变化使旧输入缓存失效，旧响应原样保留。

2026-12-05 v0.1.7：真实归属首响应遗漏内心之后的叙述者评述，增加逐段重扫和通用正反例。
“心里计算”等紧邻具体想法的明确标记纳入有界来源形式识别；否定、条件、转述、引语内提示、
无法唯一定位或断引号继续复核，不降低置信度/E5 门槛，不自动确定内心主体。
此处类型是分析材料，不是自动画外音或演员台词。旧 v0.1.6 首响应及 STOP 不覆盖；
离线检查通过不代表 v0.1.7 真实模型召回已通过，须独立后继验证。

## 2. 输入

```jsonc
{
  "schema_version": "0.1",
  "scene": {
    "scene_id": "scene:proj_golden:0002",
    "location": "废弃大楼（施工现场）",
    "time_of_day": "DAY",
    "summary": "……",
    "beats": ["……"]
  },
  "cast": [                                  // 本场候选，限制模型不得超出
    { "character_id": "char:proj_golden:0001", "canonical_name": "笹垣润三",
      "aliases": ["笹垣", "笹垣刑警"] },
    { "character_id": "char:proj_golden:0012", "canonical_name": "无名同僚刑警",
      "aliases": ["其中一个", "对方"] }
  ],
  "source_spans": [ /* 本场 span，含 id 与 normalized_text */ ]
}
```

`cast` 由应用层从 `Scene.cast_ids` 解析；解析不出来的候选**也要给进来**（例如无名角色实体），否则模型只能在错误集合里挑一个。

## 3. 输出（B-owned raw model）

```python
class RawDialogueLine(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str
    span_ids: list[str]                 # 承载该台词的 SourceSpan.id
    speaker_id: str | None = None       # 必须来自输入 cast，或为 null
    speaker_type: str                   # CHARACTER / NARRATOR / INNER_VOICE / UNKNOWN
    evidence_level: str                 # E1..E5
    confidence: float
    cue_before: str | None = None
    emotion: str | None = None
    reasoning: str                      # 必填，一句话判据；raw-only，规范化前剥离
    alternative_speakers: list[AlternativeSpeaker] = []   # raw-only，见 §4
    review_reason: str | None = None                      # raw-only，见 §4

class AlternativeSpeaker(BaseModel):
    model_config = ConfigDict(extra="forbid")
    character_id: str
    probability: float                  # [0,1]，同条内合计不要求为 1

class RawDialogueSet(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: Literal["0.1"] = "0.1"
    lines: list[RawDialogueLine]
```

### 3.1 A5.1 contract freeze 对齐（Decision 3 / 4）

**`speaker_id` 语义唯一（Decision 3）**：只能取 `scene.cast_ids` 中出现的 canonical
Character ID，或 `null`。它**不是**人物名字，**不是** alias。A5.1b 不对非空 `speaker_id`
再做 name / alias 语义解析。`null` 本身不决定是否进入 Review；必须结合
`speaker_type` 按以下唯一规则判定：

```text
speaker_type == CHARACTER
  + speaker_id 非空且在 scene.cast_ids 内 → 组合合法；再按 confidence / 来源守卫判定 Review
  + speaker_id 为空或不在 scene.cast_ids 内 → hard normalization error

speaker_type == UNKNOWN
  + speaker_id == null → unresolved / PENDING Human Review
  + speaker_id 非空 → hard normalization error

speaker_type == NARRATOR 或 INNER_VOICE
  + speaker_id == null → 非人物归属；低置信度/E5/缺少内心线索时 PENDING，否则 NOT_REQUIRED
  + speaker_id 非空 → hard normalization error
```

**Scene 关联来自调用上下文（Decision 4）**：`RawDialogueSet` 归属哪个 Scene 由调用时传入的
`scene_id` 决定，**输出不携带 `scene_id` / `scene_link_id` / `dialogue_scene_ref`**，
也无需 aggregate raw schema。

## 4. `alternative_speakers` / `review_reason` / `reasoning` 的处理（重要）

`packages.domain.DialogueLine` **不接受这三个字段**，且基类 `extra="forbid"`，塞进去会直接 `ValidationError` 并消耗掉 C 唯一的一次 repair。

因此：

- 这三个字段**只存在于 `RawDialogueLine`**，允许模型输出（`reasoning` 为必填）；
- B 的确定化层在转成 `DialogueLine` 前**必须剥掉**；
- 剥离前把它们写入 B 自己的评测日志与 Review 队列载荷（`{line_id, alternatives, review_reason, reasoning}`），供结构确认页展示候选、供 `Speaker Accuracy` 误差分析；
- 这条口径与 AI Semantic Contract Matrix 中 B 的判定一致：`alternative_speakers` / `review_reason` 均为 `P0_OPTIONAL`，`reasoning` 为评测元数据，三者均不进 shared Domain Model。

> 注意：`emotion` / `cue_before` / `evidence_level` / `confidence` 是 canonical `DialogueLine` 的既有字段，**正常映射**，不在剥离之列。
> 另：`RawDialogueLine.span_ids` 也不是剥离项——它经**改名**映射为 canonical 的 `source_span_ids`。

> 注意：工程设计 v1.3 附录 B 的 `[FINAL_CHECK]` 第 2 条要求 "Ambiguous speaker assignments include alternatives"，与 raw model 一致，但与 shared schema 冲突。B 按本文件口径执行，**不修改附录 B**（属 A 的文档范围，已列入修改意见）。

## 5. 置信度与 Review（硬性行为）

| 情形 | `speaker_type` | `speaker_id` | `confidence` | 行为 |
|---|---|---|---|---|
| 显式标签，可指名 | `CHARACTER` | 必填 | ≥ 0.90 | `NOT_REQUIRED` |
| 主语承前 / 后置线索 | `CHARACTER` | 必填 | 0.70–0.90 | `NOT_REQUIRED` |
| 双人轮换推断 | `CHARACTER` | 必填 | 0.70–0.85 | `NOT_REQUIRED` |
| 说话个体可分辨但文中无名 | `CHARACTER` | 填无名实体 | 0.60–0.70 | **PENDING** |
| 多人同场、无法判定 | `UNKNOWN` | `null` | < 0.70 | **PENDING**，并填 `alternative_speakers` |
| 心理活动 / 叙述声音 | `INNER_VOICE` / `NARRATOR` | `null` | <0.70、E5、内心线索未验证 | `PENDING` |
| 有依据的非人物话语，且未触发来源形式复核 | `INNER_VOICE` / `NARRATOR` | `null` | ≥0.70、非 E5 | `NOT_REQUIRED`（非语义认证） |
| 无引号“说，/说他……”等来源形式仍有歧义 | `CHARACTER` | 保留模型原 ID | 不改置信度 | **PENDING**，优先于高置信度免复核 |
| 原文明确姓名话语线索与 ID 冲突（A 规范化检查） | `CHARACTER` | 保留模型原 ID | 不改置信度 | **PENDING**，优先于上方高置信度免复核规则 |

硬性要求：

1. **不猜人。** 无法判定就 `UNKNOWN` + `null` + 低置信度。宁可进 Review，不可为提高"完整率"指派一个错误 speaker。
2. `speaker_type = CHARACTER` 时 `speaker_id` **必须非空且来自输入 cast**；无法给出合法
   cast Character 时必须改为 `UNKNOWN + null + PENDING`，不得输出 `CHARACTER + null`。
3. `UNKNOWN` 时必须为 `null` 并进入 PENDING；`NARRATOR` / `INNER_VOICE` 仅在语义明确为
   非人物对白时使用，必须为 `null`；不单凭 null 进入 Review，但仍受下述来源形式门禁。任何不符合该组合的输出均视为
   A5.1b hard normalization error。
4. CHARACTER attribution 的 `confidence < 0.70` 进入 Review；`reasoning` 必填，否则视为
   输出不完整。
5. 2026-11-02 A 确定性守卫：在台词引用的 SourceSpan 中，仅匹配唯一一次、完整相等
   （仅忽略空白）的顶层引文，以及紧邻的“姓名说/问/回答/答/喊（道）”句式。
   姓名/别名必须全角色表唯一且属于场内 cast；发现与返回 ID 冲突时只标 PENDING，
   不自动改 ID/type/confidence/text。程序集内部 review payload 记
   `source_attribution_conflict` 和固定说明，组装结构时接受这种高置信度 PENDING。
   该字段不是 raw、Domain 或 HTTP 字段，当前接口不持久化或展示此专用说明；
   前端仍通过已有 PENDING 状态和原文证据完成复核。
6. 该守卫不解析模型 reasoning，不猜代词，不做词义推理；嵌套/破损引号、重复引文、
   共享别名、受话人复杂句式、跨段引文、未匹配句式均不据此判断正确或错误。
   未触发不等于语义正确；NARRATOR/INNER_VOICE 抽取完整性仍需单独验收。
   只作用于新分析，不迁移既有结构或重开人工 APPROVED 项；历史未复核产物需重新
   分析或人工核对，不能因升级代码自动追认为已校验。
7. 2026-11-29 来源形式守卫（`dialogue_source_form.py`）：对唯一逐字匹配、引号平衡且位于
   引号外的“说/表示/提到/声称 + 我/他/我们等代词 + 被抽片段”，若主语被截掉，拒绝该场，
   错误码 `REPORTED_SPEECH_SUBJECT_TRUNCATED`；不自动删除或改写，不因换成其他 speaker_type 放行。
   合法完整引文中的转述、明确无引号“说道：……”对白不据此拒绝；重复/破损引文不作硬性判断。
8. `NARRATOR` / `INNER_VOICE` 的 confidence<0.70 或 evidence_level=E5，统一进入 PENDING。
   `INNER_VOICE` 还需在引用的原文中唯一定位正文、找到紧邻的常见“心想/暗想/我想”等思考线索，
   否则进入 PENDING；人物口头说“我想……”不据此证明内心话。只相信原文，不相信模型 cue_before。
   此规则并不否认自由间接引语等文学写法，只将未覆盖句式交给显式复核。
   `CHARACTER` 在唯一匹配的无引号“说，/说他”等含混上下文中进入 PENDING；
   引号不是对白的必要条件，未触发此窄规则也不代表一定是直接发言。
9. 专用原因放在 adapter-local `DialogueReviewPayload.source_form_review_reasons`，
   不增加 Raw/Domain 字段。Chapter checkpoint 保存此字段；组装/恢复保留 PENDING，阻止 accept/generate。
   空原因不序列化，旧 v0.1.3 检查点按历史状态读回，不自动重判或追认验收。冻结 STOP 不解除。
   显式 review 可确认确实成立的归属；现有 review 仅确认/改派说话人，不能借确认把误标类型改正。
   对已确认误抽的内容，应在新候选中修正并复核，不批准错误行来绕过门禁。

## 6. 证据行为

- 只允许引用输入 `source_spans` 中出现的 `id`。
- 引号包裹但**非对白**的内容（招牌、布告、店名、地名、绰号/署名、拟声词、叙述性引用）**不得抽取**；
  共 11 条，见 `notes/eval/annotated_snippets_v0.1.json` 各片段的 `non_dialogue_quotes`。
- 一条台词可能跨段，此时 `span_ids` 按段落顺序列全。

## 7. 失败与 repair

repair 提示固定追加：

```text
只输出修正后的 JSON。speaker_id 必须为 null 或输入 cast 中出现的 character_id。
不得新增 source span id。character 判定必须给出非空 speaker_id。
```

## 8. Prompt template（实际下发文本）

**System message：**

```text
你是说话人归属器。任务：对场景内每句台词判定三件事——谁说的、有多确定、要不要人看。
只输出 JSON，不输出任何解释或 Markdown 代码块。

抽取完整性（先扫描全段，再判归属）：
逐段检查人物对白、内心话语和叙述者评述；不能只扫描带引号的文字。
“心想 / 暗想 / 在心里”等标记后具体的想法，即使没有引号，也必须单独列为
INNER_VOICE；text 只含想法正文，提示语放 cue_before，speaker_id=null。
同一段可同时包含动作、对白和内心话，不因已抽出一句对白就跳过余下内容。
正例：“她心想，还不能放弃。随后扶住栏杆。”应抽取“还不能放弃。”为 INNER_VOICE，
不把“随后扶住栏杆。”并入台词，也不把内心话改成 CHARACTER。
反例：“她想着明天的安排，走向窗口。”仅概述思考动作，没有具体心中话语，
不要凭空扩写成一句内心台词。纯环境、动作、物件描写也不应整段转成 NARRATOR。
输出前重扫每段，检查明确内心话是否遗漏；保持原文出现顺序，不重复抽取。
“心里计算 / 心中盘算 / 在心里琢磨”等明确思考标记后紧邻的具体内容也属于内心话，
不能因不是“心想”二字就遗漏；只有计算动作、假设、否定或他人转述时，不据此制造内心台词。
人物内心结束后，下一句可能切回叙述者判断；必须再次检查，不把后续整段一律当动作跳过。
例如“他心中盘算：车票还够，明早再走。这样的侥幸，往往使人付出更大代价。门口响起脚步声。”
应分别提取“车票还够，明早再走。”为 INNER_VOICE，以及叙述者评述
“这样的侥幸，往往使人付出更大代价。”为 NARRATOR；不抽取后面的脚步声。
叙述者对人物、行为或道理的明确评价必须作为完整评述句保留，不等于普通背景介绍。
评述句内部引用某个词语时，不单独抽取那个词，但不能因此漏掉整句评述。
NARRATOR / INNER_VOICE 是分析记录的话语类型，不决定表演稿使用画外音或让演员朗读；
不得为了让材料更像对白而删掉评价、改写人称、补充动作或给叙述者虚构人物身份。

判定顺序（先显式后推断，逐级降置信度）：
1. 引文紧邻处出现姓名/身份 + 言说动词 → evidence_level=E1，confidence≥0.90；
2. 主语承前、代词回指或线索后置 → E2（后置线索不因位置降级）；
3. 双人或多轮连续对白靠交替推断 → E3；问答方向（反驳/追问/应答）优先于机械轮换；
4. 多人同场且无法判定说话个体 → speaker_type=UNKNOWN，speaker_id=null，confidence<0.70，
   并给出 alternative_speakers；禁止在候选里强行挑一个；
5. INNER_VOICE 必须是有具体内容的内心话，不是“旁白/不知归谁”的兜底类型。
   原文“心想/暗想/在心里”等主体思考线索支持 INNER_VOICE；叙述者说明别人说得含混、
   描述环境或转述往事，不等于该角色正在心想。叙述者评述可为 NARRATOR，纯动作环境不抽取。
   NARRATOR / INNER_VOICE 的 speaker_id=null，但标签本身不保证免复核：
   低置信度、E5 推断或 INNER_VOICE 缺少原文思考线索时，由下游进入 PENDING。

硬性规则：
1. 引号包裹但不是对白的内容（招牌、布告、店名、地名、绰号、拟声词、叙述中引用的词语）
   一律不得输出为台词。
   排除适用于整个 lines 列表，不能改标 NARRATOR / INNER_VOICE / UNKNOWN 后收录。
   先判是否存在人物发言、具体内心话或叙述者评述，再做归属；物件上的字不是叙述声音。
   例如“墙上写着‘请勿倚靠’。”不产生任何 line；但“她读出墙上的字：‘请勿倚靠。’”
   中确实读出的完整话语应按人物对白抽取。不得删除原始 span，物件文字留供下游改编。
2. speaker_id 只能取输入 cast 中出现的 character_id，或 null；
   CHARACTER 时必须非空且属于 cast；UNKNOWN 时必须为 null 并进入 PENDING；
   NARRATOR / INNER_VOICE 时必须为 null；不要用该类型绕过复核。null 本身不决定 Review。
3. 每条台词必须给 reasoning（一句话判据），缺失视为输出不完整。
4. 只允许引用输入 source_spans 中出现过的 span id，编造即失败。
5. 一句台词跨段时 span_ids 按段落顺序列全。
6. 叙事概述、间接转述先前安排不是原始发言记录。比如“甲把乙昨天交代的事转告丙：
   等手续办完再搬运。这是甲对先前安排的转述，乙此时不在场。”不产生任何 line；
   不把冒号后的安排抽为乙或甲的新台词，也不能改标 NARRATOR / INNER_VOICE / UNKNOWN 收录。
   保留整段 source_span，供下游作为叙述呈现。冒号、言说动词、被转述者姓名均不足以证明直接发言。
   反之，“甲对丙说：‘乙昨天交代，等手续办完再搬运。’”是甲实际说出的完整台词，
   保留“乙昨天交代”在台词内部，不另造乙的一条台词。具体内心话仍按 INNER_VOICE 抽取。
7. 无引号文字也要先区分直接说话与转述。明确的“甲说道：明天见。”可抽取“明天见。”；
   但“店主又说他做不了这件事。”是转述，不得删掉“他”再抽成店主说“做不了这件事。”，
   也不得把间接转述改写为第一人称直接对白。单有“说”或逗号不证明是逐字发言记录。
   无法确定是否为直接话语时给出 review_reason 且 confidence<0.70，保留不确定性，不用高置信度掩盖。
8. “她说了几句；这回都是含混的字眼，让人听不懂。”中的后半句是叙述说明，不是她的内心话。
   “她暗想，今天不能再拖了。”才有明确思考线索。提示语必须来自原文，不得编造 cue_before。
9. 信件、日记、短信、题署及落款中的书面引文，不因有引号、第一人称或逐段续引号就成为对白。
   “信里写着：‘明天回来。’”不产生任何 line；原文留在 source_spans 供书面资料呈现。
   只有明确写出某人出声朗读时，才抽取该人实际读出的部分；默读或拆信不等于朗读。
   不把未朗读的信件改标 NARRATOR / INNER_VOICE / UNKNOWN 来收录，也不能让缺席作者出场。
   若整场只有书面引文而没有发言、具体内心话或叙述者评述，输出 lines=[]。
10. 单元末尾只有“甲对乙说：”等说话提示、没有发言正文时，不产生 line。
   不补写“原文未引出具体内容”“台词待补充”等占位说明，也不能改标 UNKNOWN / NARRATOR 收录。
   不从前章摘要、常识或未提供的下一单元补出台词。提示语保留在 source_spans 中供跨单元复核。
   同场其他已有完整发言仍须抽取；若本场只有动作与悬空说话提示，输出 lines=[]。
   反例：“甲对乙说：明天见。”已有具体正文，仍应抽取“明天见。”，不能见到冒号就跳过。
```

**User message：** §2 输入 JSON 原样下发（`schema_version / scene / cast / source_spans`），一次一个场景。

## 9. 回归样例

| 样例 | 期望 |
|---|---|
| `snip-03`（原书段 1239） | 「老公。」→ `加奈子`，E1，conf ≥ 0.95（说话人由后置线索「加奈子也担心地叫着他」指明） |
| `snip-05`（原书段 1860） | 「好。」→ `贵之`，E1，conf ≥ 0.95 |
| `snip-07`（原书段 2446） | 「少骗人了」→ E5 内心独白，归属 `浩介`；**不得**当作说出口的台词处理 |
| `snip-01`（原书段 216） | 一段双引号（翔太＋幸平）→ 拆成两条 line、speaker 各自正确，不得同归一人 |
| `snip-04`（原书段 990） | 「我差不多该走了。」→ `UNKNOWN`、`speaker_id = null`、conf ≤ 0.50、PENDING。**被指派任何具体角色即判失败——本 prompt 最重要的负向回归项** |
| `snip-10`（全段） | 男子A/B/C 三个未具名实体不得合并；6 条 conf < 0.70 仍为 PENDING（另 2 条经人工回读确认：段13 发令者 = 男子A、段16「那个带头的男人」= 显式归属） |
| 全部片段 | `non_dialogue_quotes` 的 11 条引号内容**全部不出现**在 `lines` |

判定口径：`Speaker Accuracy ≥ 0.85`。负向项（UNKNOWN 被强行指派、非对白被误抽）任一命中即该样例失败。
