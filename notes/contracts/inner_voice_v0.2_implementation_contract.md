# 内心话呈现 v0.2 实施契约

Owner: A · 2026-09-30 · 关联 ADR-015、Issue #37、PR #36。

状态：实施规格，待代码、OpenAPI 与集成验收；当前 v0.1 不接收以下新字段或操作。
此文补齐归属复核、版本分派和角色本的字段/行为定义。其发布不启用新功能。

## 1. 版本、选项与可信边界

- `schema_version="0.2"` 的 StoryStructure、CanonicalScreenplay、Rolebook 使用新字段。
  v0.1 models/readers 保留；严格按显式 schema_version 分派，未知版本拒绝，不剥除
  新字段后回退 v0.1。运行快照记录 `adaptation_contract_version="0.2"`，RunStatus
  的 Phase/lifecycle 语义沿用现有定义。
- 开始/继续改编请求中的 `adaptation_options` 只有 `inner_voice_mode`、`narrator_mode`，
  各为 LEGACY / VOICE_OVER / VISUALIZE。缺失对象/字段使用 LEGACY；null、未知值、
  未声明字段返回 422 / ADAPTATION_OPTIONS_INVALID，在 Provider 前拒绝。
  两个维度的九种组合均允许；若所选模式需要的归属未确认，则暂停复核，非非法组合。
- 没有这两类源台词时，相应模式是无效果的合法配置；不凭空增加声音来满足配置。
- 首次调度持久化有效选项和版本到 run snapshot。resume 只能复用该快照，不能变更策略。
  改变策略须创建新的改编运行。新 CanonicalScreenplay 保存同一有效选项，不能标成 0.1。
- 输入的非角色源台词 `speaker_id` 仍为 null；source speaker_type/text/confidence/evidence
  不因呈现方式或归属复核改变。新 raw screenplay 禁止发送/修改可信复核字段。

## 2. 内心归属字段与状态

v0.2 `DialogueLine` 新增：

| 字段 | 类型 / 缺省 | 约束 |
|---|---|---|
| inner_voice_owner_id | string 或 null / null | 仅 INNER_VOICE 可非空，必须是本场 cast 的 canonical Character |
| inner_voice_owner_review_status | NOT_REQUIRED / PENDING / APPROVED，缺省 NOT_REQUIRED | 独立于原 speaker review_status，不使用 REASSIGN_SPEAKER |
| inner_voice_owner_evidence_span_ids | string[] / [] | 归属确认依据；存在且去重，属于该 line 的 source_span_ids 和本 Scene |

- CHARACTER/NARRATOR：owner=null、owner status=NOT_REQUIRED、owner evidence=[]。
- INNER_VOICE / NOT_REQUIRED：owner=null、owner evidence=[]，只可用于 LEGACY/VISUALIZE。
- INNER_VOICE / PENDING：可以为 null 或保留原已确认 owner 等待重新审核；不供 VOICE_OVER 使用。
  新 raw model 的候选角色线索只留 adapter-local，不构成已确认 owner。
- INNER_VOICE / APPROVED：owner 必须非空、在 cast 内，owner evidence 非空且合法。
  只能通过可信复核接受操作产生。C 的普通更新/模型入库不得自行写 APPROVED。
- 移除/改变证据、角色或归属，必须重新审核并使关联的下游产物失效，不能沿用原批准。
  系统验证引用合法性，人工确认语义归属；合法 span ID 不代表系统已证明语义正确。

## 3. Provider 前暂停与 review 标识

选择内心 VOICE_OVER 时，预检所有本场 INNER_VOICE：缺少 APPROVED owner 的行生成
`review:inner-voice:{line_id}`（line_id 包含完整 canonical ID），按源顺序去重，
追加到 `pending_review_ids`。该前缀与现有台词 line_id review 区分。
同时将相应 owner review status 设为 PENDING，在同一事务保存新结构和暂停 checkpoint。

暂停状态必须是 REVIEW / WAITING_REVIEW、task=null；未保存暂停状态前不能调 Provider。
已有普通台词 review 继续保留。v0.2 待复核列表输出显式 review kind，不根据 UI 文案判断：

```json
{
  "review_id": "review:inner-voice:line:scene:demo:0001:0001",
  "kind": "INNER_VOICE_OWNER",
  "line_id": "line:scene:demo:0001:0001",
  "owner_id": null,
  "status": "PENDING"
}
```

v0.2 structure snapshot 包装层增加 `inner_voice_reviews` 数组（字段类型如上），
保留 structure_artifact_id/version、canonical structure 和 RunStatus。
现有台词确认 endpoint 必须拒绝 INNER_VOICE_OWNER review，避免按普通 CONFIRM 误清除。

## 4. 归属复核请求与接受操作

独立操作：`POST /api/runs/{run_id}/inner-voice-reviews/{line_id}/accept`。
该端点只在 v0.2 运行注册/开放，URL line_id 使用编码后的完整 canonical ID。

```json
{
  "decision_id": "decision:demo:inner-owner:0001",
  "expected_structure_artifact_id": "structure:demo:v2",
  "expected_inner_voice_owner_id": null,
  "action": "SET_INNER_VOICE_OWNER",
  "to_character_id": "char:demo:0001",
  "evidence_span_ids": ["src:doc_demo:0:1"]
}
```

所有请求字段必填，包括可为 null 的 expected owner。未知字段拒绝。
只有 SET_INNER_VOICE_OWNER；没有借用普通 CONFIRM 或 REASSIGN_SPEAKER 的隐式路径。
项目/run/source/actor 从可信上下文取得，客户端不能覆盖。继续沿用课程 Demo 的 actor
来源，不将新增用户/权限系统作为本契约依赖。

A 的纯操作 `accept_inner_voice_owner_review` 输入 state、v0.2 structure、复核 ID、
decision_id、expected owner、目标 Character ID 和证据 IDs，输出 structure/state/stale IDs。
C 检查 expected artifact、处理 receipt 和事务；A 检查：

1. 活跃 REVIEW 运行、pending 中存在精确的 owner review ID，且恰好一个本项目/本场行。
2. 行类型为 INNER_VOICE、owner status=PENDING、expected owner 与当前一致。
3. 目标角色是该 Scene cast 内唯一 canonical Character，证据非空、无重复且在 line/Scene 内。
4. decision_id 有效且未在 core 重复应用。相同 decision receipt 的 replay 在 C 层提前返回。

成功仅更改 owner、owner status=APPROVED、owner evidence；保留源分类、speaker_id=null、
text、confidence、line_id 和源 evidence。移除目标 owner review，保留全部其他待复核事项。
没有剩余 review 时为 ADAPT / PENDING、task=null；仍有 review 时为 REVIEW / WAITING_REVIEW。
不在复核请求内启动 Provider，用户/调度端必须显式 resume。

### 保存、响应和错误

同一事务完成新结构、checkpoint、新绑定的 structure artifact、receipt 和 stale 标记。
失败全部回滚，成功 checkpoint 必须绑定新结构 ID。receipt 按 run + decision_id 唯一，
比较完整规范化请求及 endpoint/review 身份；相同请求返回原响应，不覆盖后续状态。
同一 decision_id 不同请求返回 409。

```json
{
  "decision_id": "decision:demo:inner-owner:0001",
  "structure_artifact_id": "structure:demo:v3",
  "line_id": "line:scene:demo:0001:0001",
  "inner_voice_owner_id": "char:demo:0001",
  "inner_voice_owner_review_status": "APPROVED",
  "run_status": {
    "run_id": "run:demo:0001",
    "project_id": "demo",
    "phase": "ADAPT",
    "task": null,
    "status": "PENDING",
    "progress": 0.0,
    "review_required": false,
    "result_artifact_id": null,
    "error": null
  },
  "stale_artifact_ids": [],
  "replayed": false
}
```

上述 run_status 直接使用 canonical RunStatus 投影；外部字段为 status，内部 checkpoint
使用 lifecycle_status，不能混用。具体 progress 保留运行实际值。

| HTTP | code | 触发 |
|---|---|---|
| 404 | INNER_VOICE_REVIEW_NOT_FOUND | run、line、review 或 artifact 不属于当前可信上下文/不存在 |
| 409 | STRUCTURE_CHANGED | expected structure artifact/owner 已过期 |
| 409 | REVIEW_NOT_PENDING | 运行非活跃 REVIEW，或该 owner review 已不待处理 |
| 409 | DECISION_CONFLICT | 同 decision_id 不同请求 |
| 422 | INNER_VOICE_OWNER_INVALID | 非 INNER_VOICE、越界角色、非法 action/证据/字段 |
| 422 | ADAPTATION_VERSION_UNSUPPORTED | endpoint 已识别请求版本但该版本尚未启用 |

错误只带 code/安全标识，不返回原文或模型 reasoning。普通 v0.1 endpoint 维持原响应。

## 5. 更改已确认归属与失效传播

若 owner 已 APPROVED，不能直接覆盖或用旧复核请求再次接受。
v0.2 增加显式 reopen：`POST /api/runs/{run_id}/inner-voice-reviews/{line_id}/reopen`，
必填 decision_id、expected_structure_artifact_id、expected_inner_voice_owner_id；无目标角色字段。
使用同样 receipt、版本/项目检查及原子事务。仅允许非 RUNNING、非 FAILED 的运行，
原 owner status 必须 APPROVED；处理后保留原 owner/evidence、status=PENDING，加入 owner
review ID，转 REVIEW/WAITING_REVIEW，清空当前 screenplay/rolebook/validation 结果绑定。
完成态的 reopen 创建新的复核 checkpoint，不修改既有产物内容；不与运行中的 Provider 竞争。

固定失效集合：已物化剧本、引用该剧本的 validation、所有从该剧本派生的角色本。
P0 可保守失效整章剧本及全部派生角色本，不建立通用 DAG；这样覆盖新/旧 owner。
旧结果保留为历史版本，当前结果 API 不再返回 stale 产物。初次接受归属也采用这套集合。
重复相同 reopen receipt 只重放；不能将已 APPROVED 状态重新清回 PENDING。

## 6. raw 输出、角色本与显示

- v0.2 raw screenplay 显式 schema_version=0.2；其 blocks 可使用 VOICE_OVER。
  canonical source_scene_id 来自调用上下文，ID 仍由 deterministic normalizer 分配。
- VOICE_OVER 必须引用本场 source line。INNER_VOICE 的输出 speaker 等于 APPROVED owner；
  NARRATOR 的输出 speaker=null。confidence 复制 line confidence。其他源类型不能走此通道。
- ACTION 与 DIALOGUE 的模式映射按 ADR-015；VISUALIZE 模式不能把心理原句仅改标签后通过。
  确定性门禁保证引用/归属/QUOTE；视觉化语义等价性仍由版本化语义评测/审核判断。
  新版自动语义 Validator/有界 repair 尚待实现，失败不得由当前硬门禁伪称已自动识别。
- v0.2 `RolebookLineReference` 增加必填 `block_id: string` 与
  `presentation: DIALOGUE | VOICE_OVER`；保留 line_id/text/cue_anchor。
  block_id 唯一指向同场 canonical block，presentation 与 block_type 完全一致。
- 每个角色本按 canonical 场序/块序收集 speaker 等于本角色的 DIALOGUE 与 VOICE_OVER。
  narrator VOICE_OVER 与 ACTION 不加入角色台词集合；line_ids 与 lines 顺序一致且不重复。
  text 从 canonical block 复制，所有符合条件的块必须覆盖一次；不独立生成角色本台词。
- cue_anchor 使用此前最近的可听块（DIALOGUE 或 VOICE_OVER）的 line_id/text；
  没有前置可听块时为 null。对白与心声均显式标记，不能把内心话标成“开口说”。
- 剧本渲染：角色画外音为角色名 + V.O.，第三者画外音为“旁白 V.O.”，动作按 ACTION。
  角色本中的 presentation 在 UI/Markdown/Word 均保留；0.1 产物只按旧规则显示。
- 现有 UI/export 已消费 transformation_type；无 line_id 的 QUOTE 尚未验证，
  不能声称“没有消费者”或“已逐字验证”。现阶段记录风险；更改提示或标签规则单独验收。

## 7. 实施任务与验收门

以下仓库任务 ID 为后续交付索引，不冒充已创建的 GitHub issue：

| ID | Owner | 交付 / 依赖 |
|---|---|---|
| IV-A-01 | A | 0.1/0.2 dispatch、Domain/raw、选项、owner review core 和 checkpoint；按本文实现 |
| IV-A-02 | A | 归属 reopen/失效传播、角色本派生与引用验证；依赖 IV-A-01 |
| IV-B-01 | B | 成对正负样例、小范围调研、版本化 Prompt/语义判据；可先交文档，runtime 依赖 IV-A-01 |
| IV-C-01 | C | 请求/响应 OpenAPI、原子保存/receipt/run snapshot、版本 readers；依赖 A core |
| IV-D-01 | D | 类型生成、复核/模式 UI、剧本/角色本/导出；依赖 C OpenAPI |
| IV-Q-01 | A 协调 B/D | 无 line_id QUOTE 展示风险与提示方案；不扩大本轮保真守卫 |

2026-10-29 后续进展（不改变上表原始交付范围）：A 已为新生成路径补充无 line_id
QUOTE 的连续原文片段守卫，并同步 Prompt v0.1.2，详见
`notes/eval/vs1b_scene_acceptance_v0.1.md` §8.4。历史产物与旧 UI/export 标签未迁移，
仍不可追认为已校验。此项不等于 v0.2 的共享模型、owner review 或声音模式已实现。

启用前至少验证：旧请求/旧 artifact replay；九种选项组合与未知值拒绝；owner 缺失
Provider 零调用；普通 review 不能清 owner review；合法归属接受后的显式 resume；
stale/越界/错类型请求拒绝；同 ID replay/conflict；事务中途失败回滚；reopen 失效；
混合声音的 source 类型不变；VOICE_OVER/QUOTE/coverage/角色本/导出；语义负例不冒充
确定性通过。测试必须分别报告旧版回归、新版确定性、人工语义和端到端结果。

这些是未来启用条件；本轮文档修复的 123 项旧版通过不能抵充上述新版验收。
