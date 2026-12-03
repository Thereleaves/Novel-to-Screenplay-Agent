# 来源绑定的角色补录与范围修订 v0.1

本契约补充相邻区间重划，不改 Domain、默认 Prompt 或原始模型响应。不把来源引文有效等同于身份或在场语义正确。

## 输入与兼容

实验命令仍为 `review_scene_partition`，新增严格模型 `SceneRepartitionWithEntitiesDecision`。
必须显式提供 `added_characters`（1–20项），并提供旧范围决策的 `scene_index`、`end_scene_index`、`parts`、`reviewer`、`reason`。
旧两类决策、旧HTTP规范化内容及版本1/2回执保持不变；新决策生成版本3回执，容器仍使用检查点9/10。
版本3额外保存decision_fingerprint，绑定不进入Domain的群体/个体解释及理由；校验和不是签名，不能认证重算整份回执者的身份。

每个补录项包含原文中的 `name`、`entity_kind`（INDIVIDUAL/GROUP）、精确 `citations` 和解释身份的 `reason`。
entity_kind 是复核记录，不挪用 Domain.role_type 字段，不将群体任意具体化为某个个体。
本版不支持新增别名、性格、背景设定、合并或重命名角色。

## 必须遵守的边界

- 新名字必须已作规范空白处理，并在所选场景范围的原文引文中逐字出现；禁止伪造、借用选区外证据、重复引文。
- 不得与已有canonical名称、别名冲突，或绕过已存在的原始cast/unresolved身份问题；这些情况需已有身份复核流程。
- 补录只能追加角色，不重排或改变已有角色/ID。新增角色必须在本次新parts中有明确参与引用，否则拒绝无用途补录。
- 新角色的confidence固定为0.0，这是“未有模型置信度、必须复核”的占位，不是模型给出的概率。别名/traits为空，role_type为空。
- 角色补录与区间重划在纯函数中一起计算；完整before/decision/after_fingerprint写入版本3回执，失败不改输入。
- 普通来源、区间覆盖、引号边界、局部参与证据与更早指代证据检查不放宽。被提及、转述参与和现场在场仍须审阅者区分。
- 缺少明确character_confirmations时新增角色保持pending；场景低置信度也不自动确认。未解决问题保留。
- 会话仍只在归属前操作，且存在pending/unresolved时整次拒绝；确认后也必须另行显式归属和接受，不自动调用模型。

## 本轮叙述分层

复用 `NarrativeLayerReview` 的原文Unicode码点范围，按完整段落逐字覆盖。
BACKGROUND、REPORTED_EVENT、INTENTION、CURRENT_EVENT区分背景、转述、预期与现场；同段可以分成多个片段，不修改SourceSpan，也不假装已经实现段内拆场。
每份标注绑定补录、重划之后的完整Scene及原文指纹，人物/边界变化后必须重新标注绑定。
没有真实台词归属前，只验证标注数据，不建立生成请求或伪造DialogueLine。预期台词审计表不得混进模型请求。

## 验收

覆盖新增/冲突/选区外/无效引文/漏参与/低置信待审、旧回执字节兼容、新回执重放与篡改、HTTP无Provider、保存重开和显式归属前阻挡。
真实样例在独立草案中追加族长、村人，区分群体原话和引语中的他人话语；逐段标注背景、临终消息、事前商议、传说中的到家、大殓、窥探者报告和隔日探访。
原STOP/账本/响应/上一版草案不可改；本轮模型调用和新增费用均为0。工程通过不等于万字全文完成或人工签收。
