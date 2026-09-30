# A：PR #36 审计与 Issue #37 裁定修复记录

日期：2026-09-30。审计基线：`main@8f84bb4`；PR #36 head：`a3f5becf07022d43133b2fc0ca7213a548d150c3`。

最新状态：用户已提供 Issue #37 完整正文并接受分阶段处理方向。ADR-015、验收说明、
SEM-001-3、B 评审论证与当前状态已对齐；追加修复 O1 下游影响描述并补齐未来实施规格。
原发现保留供追溯。内容提交 338810a 已发布 A 分支并快进同步 PR #36，SSH ref 独立核实。
后续发布状态文档的最新 SHA 以 project_state/remote head 为准。
Issue #37 尚未直接发布评论或关闭；新呈现模式尚未实现。

## 已核实的材料

PR 仅增加 B 的真实场景评审并更新状态文档，无运行代码、Prompt、Domain 或 Golden 变更。私有产物 SHA-256 与 A/B 两份记录一致：`6d24af88c2058a8ef2c3aa337ed2a428bb964c0024ab95eaa9b6dc1a1221852c`。

A 独立复核结果：19 个块，12/12 台词引用各一次，11/11 人物台词正文、speaker 与 confidence 和输入一致；使用 19/20 个场景 span，未使用的为 `src:golden_chapter_txt_c95c85b9:0:9`；无 line_id 的 QUOTE 块为 5 个。B 将未实际覆盖的判据记为 NOT_COVERED、没有推定整章或 F1 通过，这些边界正确。

## 发现与修复要求

1. **[P1] intent 的现行判据与 PASS 依据未对齐。** [B 评审 §4](B_VS1B_SCENE1_SEMANTIC_REVIEW_2026-09-30.md#4-候选-inner_voice-结论line-0012--块-0009) 认可仅含心理问句的 ACTION/QUOTE 块，并引用待实施的默认 V.O. 决定。现行 [验收标准 §2.2/§3](../eval/vs1b_scene_acceptance_v0.1.md) 要求内心转可观察动作、视觉化而非心理直述；同时 v0.1 Prompt 明文允许 ACTION 承载旁白/画外音。这里存在标准与 Prompt 的真实歧义。B 的 PASS 可作为 B 的审阅结论记录，但在 A 明确当前版本的判据之前，不能据此宣称统一语义门槛已关闭。新 V.O. 通道若实施，应有新版本验收，不倒推旧产物已经具备新通道。
2. **[P2] exactly-once 被误读为强制复制台词正文。** B 评审 §4 将心理原句说成 exactly-once 与 QUOTE 的必然载体。exactly-once 实际约束 line_id 出现一次；只有块选择 QUOTE 时，正文才必须与该 line 文本一致。normalizer 允许使用 VISUALIZE/PARAPHRASE 等非 QUOTE 标签表达同一行，因此不能用引用规则证明心理直述必然满足视觉化要求。需要修正文档论证，保留两种校验的区别。
3. **[P2] 状态文档内部不一致。** PR 顶部 status 和 B2 checklist 改为 B PASS，但 `vs1b.real_canonical_scene`、`vs1b.diagnostic_entrypoint` 及 Next Action 仍保留 B_SEMANTIC_PENDING / 等待 B。应分别记录 B_REPORTED_PASS 与 A 的最终接纳状态，再同步相关现行条目。历史日志可保留当时事实。

O1 无 line_id 块的 QUOTE 缺少强制校验是现有已知边界，本次不自行扩展已接受的保真规则。候选 INNER_VOICE 是否成为正式标注与输出是否满足某种呈现方式，是两个分别需要裁定的结论。

## Issue #37 裁定与修复

完整正文已读取。决策见 [ADR-015](../../docs/adr/ADR-015-inner-voice-presentation.md)，
可发送给 B 的完整回复见 [handoff](../handoffs/A_TO_B_ISSUE37_REPLY_2026-09-30.md)。

- 原 P1 已解决为明确的 A 兼容政策：允许来源支持的心理文本通过 v0.1 intent，
  但视觉化记 NOT_COVERED；不以未来默认值或相邻动作宣称旧视觉化判据通过。
- 原 P2 引用论证已修正：exactly-once 和 QUOTE 逐字校验分别成立。
- 原 P2 当前状态已同步为 A_ACCEPTED_LEGACY_POLICY；B 对本次 A 修订的复核签署仍待交付。
- 下一版设计采用 VOICE_OVER 块、独立的 inner_voice_mode/narrator_mode、LEGACY 默认，
  来源复核的 inner_voice_owner_id。DIALOGUE invariant 保留；未确认内心归属零调用暂停；
  不引入混合旁白默认或按目标类型自动切换；选项需冻结到 run/产物。
- 新 shape 使用 0.2，旧路径保留 0.1；Domain、raw、Prompt、OpenAPI、存储、角色本、
  前端和导出必须协调验证后才启用。这是契约设计，并非代码已具备这些能力。
- profile 四轴与分层组合进入小范围调研；分支、多视角、分镜不扩入当前 P0。

## 复审补充与本轮修复

1. O1 的「无下游消费者」与现有 TransformationBadge/exporter 不符，已修正为展示风险。
   既有消费者将 QUOTE 用于 UI/导出，当前 mock-first 不证明实际产物已经接入，也不能
   据此否认消费代码存在。IV-Q-01 跟踪风险，未扩展本轮保真守卫或改 D 代码。
2. 「契约设计已确定」原表述缺少 owner 复核接口/状态和角色本字段，本轮新增
   [实施契约](../contracts/inner_voice_v0.2_implementation_contract.md)：明确独立 owner
   status/evidence、暂停 ID、SET_INNER_VOICE_OWNER/reopen、HTTP codes、receipt/事务、
   失效集合、显式 resume、RolebookLineReference.block_id/presentation 和启用验收。
   新规格与既有 RunStatus 字段对齐；工程实现/OpenAPI/新版测试仍待对应任务。
3. 后续任务使用仓库内 ID 追踪，并在回复中区分产品裁定、实施规格、代码完成三种状态。
   不伪称已经创建外部 issue，不将旧版 123 项通过作为新版验收证据。

## 验证与访问状态

使用既有虚拟环境运行：

```bash
python -m pytest -o addopts='' -q tests/agent/test_screenplay_normalization.py tests/agent/test_vs1b_semantic_fixtures.py tests/test_vs1b_runner.py tests/domain tests/agent/test_public_contract.py
```

结果：123 passed、16 skipped。跳过来自参数化测试仅适用部分 fixture 的条件，
不是新模式已经通过的证明。新增检查覆盖旧版内心 QUOTE / VISUALIZE 引用、QUOTE
不允许改写、源结构不被修改，以及 v0.1 raw 拒绝未来 VOICE_OVER 类型。
Ruff 对修改的 Python 测试通过；`git diff --check` 通过。
既有私有产物的机械复核结论不变，无新真实 Provider 调用。
本轮补充仅改文档：五个 JSON 示例解析、示例 RunStatus 实际 model validation 和文档
相对链接检查通过。未以文档检查替代新版实现测试。

本轮发布前 SSH 确认 main 为 8f84bb4、PR #36/source branch 为 a3f5bec。
连接器 get_pr_info 重试仍返回 404，SSH 可读写；已通过 atomic 非 force 的快进 push 发布，
没有覆盖/丢弃 B 提交。发布后独立 ls-remote 确认 A/source branch/PR head 为 338810a，
main 保持 8f84bb4；随后仅同步发布状态文档。不能通过 SSH ref 推定 CI 或合并状态。
Issue 内容阻塞已由用户粘贴正文解除；B 签署、新模式代码及 C/D 联合验收分别待后续。
