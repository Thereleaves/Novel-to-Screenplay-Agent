# B：对 A 修订的复核签署（PR #36 / ADR-015）

> Owner: B · 日期: 2026-10-21 · 对象: A 于 2026-09-30 对
> [场景 1 语义验收记录](B_VS1B_SCENE1_SEMANTIC_REVIEW_2026-09-30.md)、
> [审计](A_PR36_ISSUE37_AUDIT_2026-09-30.md) 与 [ADR-015](../../docs/adr/ADR-015-inner-voice-presentation.md) 的修订
> 结论：**签署。逐条认可 A 的修订，不追认原视觉化判据通过。**

## 1 复核范围

读过：A 的审计记录、给 B 的回复、ADR-015、内心话 v0.2 实施契约，以及修订后的验收记录全文；
对照了自己 9-30 的原稿与 `vs1b_scene_acceptance_v0.1.md` 的现行文本。
未新增真实 Provider 调用，未重跑场景 1，产物的机械复核结论沿用 9-30，不因本次签署改变。

## 2 逐条确认

| 条目 | A 的修订 | B 的结论 |
| --- | --- | --- |
| P1 验收政策冲突 | 采用旧版兼容口径：有来源支持的内心文本可作为 ACTION + 空 speaker 保留，也可用来源支持的可观察细节呈现；视觉化能力记 NOT_COVERED | **认可。** 这是 v0.1 Prompt 实际允许的行为，原稿要求视觉化属于判据写错，不是产物不达标 |
| P2 exactly-once 论证 | exactly-once 只约束 line_id 引用一次；只有选择 QUOTE 时正文才须逐字一致，VISUALIZE / PARAPHRASE 可保留同一 line_id 而改写正文 | **认可。** 我原 §4 用引用规则推出「必须复制原句」，论证不成立，接受修正 |
| P2 状态条目不一致 | 区分 `B_REPORTED_PASS` 与 A 的最终接纳状态，同步 `vs1b.real_canonical_scene` 等条目 | **认可。** 原稿让状态文件里同时存在 PASS 与 PENDING 两种说法，是我的疏漏 |
| O1 下游影响 | 现有 `TransformationBadge` 与 Markdown/Word 导出器已消费 QUOTE 并解释为「保留原句」，不能声称无消费者；未校验标签的展示风险登记 IV-Q-01 | **认可并撤回原表述。** 我原稿写「无下游消费者」不符合代码事实；本轮只接受场景内容，不声称该标签已逐字验证 |
| 下一版呈现方式 | 独立 VOICE_OVER 块，`inner_voice_mode` / `narrator_mode` 显式选项，缺省 LEGACY；不设全局 V.O. 或混合旁白默认 | **知悉，无异议。** 我 9-30 提的「默认 V.O.」只是提案，A 未采纳为全局默认，签署不改变这一点 |

## 3 保留意见（不阻塞签署）

- 无 `line_id` 的 ACTION / SCENE_HEADING 块上，`transformation_type` 的合法取值域仍无定义无校验。
  本场景 5 个块（0002/0004/0007/0008/0012）删句后仍标 QUOTE，属既有边界；原 §7 第 1 条建议
  继续挂着，待 A 评估 normalizer 与现有测试的影响后再定。
- 候选 INNER_VOICE（场景 1 line 0012）作为标注是否正式化，仍需 A 复核后才可作为门禁依据。
  本次签署只确认「标注候选成立、真实输出按旧版兼容口径可接受」，不把它升格为正式标注。
- 块 0004 的删句我仍不补标内心活动（属感知叙述，无发声性质）；如需改口径另提独立变更。

## 4 签署边界

- 只覆盖文档修订、验收口径与本场景的裁决，不构成视觉化能力、正式 V.O. 通道、配音归属、
  前端或导出支持的通过结论。
- 不构成整章运行、上游结构提取质量、端到端流程或语义质量分布的结论；仍未计算任何 F1。
- 新模式代码与 Schema / Prompt / API / 角色本接入均未实现，`STOP_PROMPT_ONLY` 维持不变。

## 5 对应状态更新

- `review.b_vs1b_scene1_semantic`：追加 `B_RESIGNED_2026-10-21`
- `issue37.legacy_acceptance`：`B_RESIGNATURE_PENDING` → `B_RESIGNED_2026-10-21`
