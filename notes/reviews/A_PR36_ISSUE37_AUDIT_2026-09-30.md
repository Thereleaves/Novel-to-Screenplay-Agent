# A：PR #36 审计与 Issue #37 待核对项

日期：2026-09-30。审计基线：`main@8f84bb4`；PR #36 head：`a3f5becf07022d43133b2fc0ca7213a548d150c3`。

## 已核实的材料

PR 仅增加 B 的真实场景评审并更新状态文档，无运行代码、Prompt、Domain 或 Golden 变更。私有产物 SHA-256 与 A/B 两份记录一致：`6d24af88c2058a8ef2c3aa337ed2a428bb964c0024ab95eaa9b6dc1a1221852c`。

A 独立复核结果：19 个块，12/12 台词引用各一次，11/11 人物台词正文、speaker 与 confidence 和输入一致；使用 19/20 个场景 span，未使用的为 `src:golden_chapter_txt_c95c85b9:0:9`；无 line_id 的 QUOTE 块为 5 个。B 将未实际覆盖的判据记为 NOT_COVERED、没有推定整章或 F1 通过，这些边界正确。

## 发现与修复要求

1. **[P1] intent 的现行判据与 PASS 依据未对齐。** [B 评审 §4](B_VS1B_SCENE1_SEMANTIC_REVIEW_2026-09-30.md#4-候选-inner_voice-结论line-0012--块-0009) 认可仅含心理问句的 ACTION/QUOTE 块，并引用待实施的默认 V.O. 决定。现行 [验收标准 §2.2/§3](../eval/vs1b_scene_acceptance_v0.1.md) 要求内心转可观察动作、视觉化而非心理直述；同时 v0.1 Prompt 明文允许 ACTION 承载旁白/画外音。这里存在标准与 Prompt 的真实歧义。B 的 PASS 可作为 B 的审阅结论记录，但在 A 明确当前版本的判据之前，不能据此宣称统一语义门槛已关闭。新 V.O. 通道若实施，应有新版本验收，不倒推旧产物已经具备新通道。
2. **[P2] exactly-once 被误读为强制复制台词正文。** B 评审 §4 将心理原句说成 exactly-once 与 QUOTE 的必然载体。exactly-once 实际约束 line_id 出现一次；只有块选择 QUOTE 时，正文才必须与该 line 文本一致。normalizer 允许使用 VISUALIZE/PARAPHRASE 等非 QUOTE 标签表达同一行，因此不能用引用规则证明心理直述必然满足视觉化要求。需要修正文档论证，保留两种校验的区别。
3. **[P2] 状态文档内部不一致。** PR 顶部 status 和 B2 checklist 改为 B PASS，但 `vs1b.real_canonical_scene`、`vs1b.diagnostic_entrypoint` 及 Next Action 仍保留 B_SEMANTIC_PENDING / 等待 B。应分别记录 B_REPORTED_PASS 与 A 的最终接纳状态，再同步相关现行条目。历史日志可保留当时事实。

O1 无 line_id 块的 QUOTE 缺少强制校验是现有已知边界，本次不自行扩展已接受的保真规则。候选 INNER_VOICE 是否成为正式标注与输出是否满足某种呈现方式，是两个分别需要裁定的结论。

## Issue #37 实施前需核对的内容

PR §7 只摘要了「默认 V.O. / 可选视觉化」「纯角色内心旁白 / 纯第三者旁白 / 混合」「目标剧本类型 profile」。Issue 正文尚未读到，不能依据摘要宣称已完成设计或实现。取得正文后至少核对以下共享契约影响：

- 目标剧本类型、声部构成和内心呈现方式应分别表达，定义默认值和组合合法性。
- DIALOGUE 的非空 cast 内 speaker 约束应保留；不能用空 speaker 的 DIALOGUE 伪装新画外音通道。
- 当前 INNER_VOICE 的 canonical speaker_id 为 null，没有确定性的「内心所属角色」字段。若新模式要求角色署名，须说明可信归属来源及未确认归属的处理，不能自动猜测角色。
- 单一声部模式如何处理另一类已确认台词，需要与 exactly-once 对齐；不能为满足模式直接删除 line_id 或改写原始 speaker_type。
- Prompt、normalizer、Domain、OpenAPI、前端渲染、Rolebook/导出和 fixture 的兼容性与版本门槛需明确；旧 v0.1 产物不能被静默当成新呈现通道。

## 验证与访问状态

`git diff --check origin/main...HEAD` 通过；VS1B 语义 fixture 与 runner 相关测试通过（环境条件跳过项仍为跳过）。私有产物的机械计数及人物台词逐字/归属/置信度复核通过。

当前 GitHub 连接器身份为 authurlord；其可访问仓库列表没有 Novel-to-Screenplay-Agent，对 PR #36 / Issue #37 返回 404。代码通过既有 SSH 访问取得。需提供 Issue #37 正文或恢复该仓库的连接器访问后继续具体修复；本记录不表示 Issue 已解决，也不作合并动作。
