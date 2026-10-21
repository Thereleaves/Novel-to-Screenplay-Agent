# 项目文档索引

本目录用于保存团队协作约束、动态进度和工程设计基线。发生冲突时按以下顺序判断：

1. `agent.md`：Codex/GPT 的执行约束与成员边界。
2. `gptcontext.md`：稳定、长期的产品和架构上下文。
3. `project_state.md`：仓库当前真实状态、blocker 与唯一 Next Action。
4. `小说转剧本Agent_工程设计文档_v1.4.md`：当前 P0 Agent Runtime Contract 工程设计基线。
5. `分工及重要事项.md`：团队分工的补充说明。
6. `小说转剧本Agent_工程设计文档_v1.3.md`：上一版 P0 Contract Closure 基线，仅用于变更追溯。
7. `小说转剧本Agent_工程设计文档_v1.2.md`：历史版本，仅用于变更追溯。
8. `小说转剧本Agent_工程设计文档_v1.1.md`：历史版本，仅用于变更追溯。

不得用 v1.1/v1.2/v1.3 的旧设计覆盖 v1.4、`gptcontext.md` 或 `project_state.md` 中已经确认的
P0 收缩决策。计划条目只有在实际实现并验证后，才能在 `project_state.md` 中标记完成。

## Supporting records

- `contracts/`：共享契约审查材料。
- `handoffs/`：跨 owner 临时修改、责任返还与后续事项。
- `requirements/`：发给各 owner 的交付要求。
- `reviews/`：只读审计与复审证据；最新状态仍以 `project_state.md` 为准。
- `eval/`：B 的评测素材与验收说明（标注片段、失败分类、语义验收）。
- `fixtures/`：共享 fixture（Golden 章节的结构与 span）。

当前 runtime handoff：

- [A 中期 Demo 集成 PR 提交说明 — 2026-10-21](handoffs/A_MIDTERM_DEMO_PR_BODY_2026-10-21.md)
- [中期 Demo 启动与演示手册 — 2026-10-21](handoffs/MIDTERM_DEMO_RUNBOOK_2026-10-21.md)
- [Windows 中期 Demo 操作指南 — 2026-10-21](handoffs/MIDTERM_DEMO_WINDOWS_2026-10-21.md)
- [A 中期 Demo 彩排验收记录 — 2026-10-21](reviews/A_MIDTERM_REHEARSAL_2026-10-21.md)
- [B 本地 Windows 实机验收记录 — 2026-10-21](reviews/B_WINDOWS_DEMO_LOCAL_2026-10-21.md)
- [C PR43 审计与 A 接手记录 — 2026-10-21](reviews/C_PR43_A_TAKEOVER_2026-10-21.md)
- [D PR42 修复与真实验收交接 — 2026-10-16](handoffs/D_PR42_FIX_RECEIPT_2026-10-16.md)
- [C PR40 修复说明与验收交接 — 2026-10-14](handoffs/C_PR40_FIX_RECEIPT_2026-10-14.md)

- [A 候选编排主线同步与 C 接入交接 — 2026-10-09](handoffs/A_SCENE_CANDIDATE_MAINLINE_2026-10-09.md)
- [C 单场景生产执行链接入方案 — 2026-10-09](handoffs/C_INTEGRATION_PROPOSAL_2026-10-09.md)
- [A 候选编排独立 PR 正文](handoffs/A_SCENE_CANDIDATE_PR_BODY_2026-10-09.md)
- [A 单场景候选契约 v0.1](contracts/single_scene_execution_candidate_v0.1.md)
- [A 单场景候选编排与 C 接入 — 2026-10-01](handoffs/A_SINGLE_SCENE_ORCHESTRATION_2026-10-01.md)
- [AI 交接入口：当前结论与下一步](AI_HANDOFF.md)
- [A/C/D 下一阶段分工、接收与联合验收安排 — 2026-10-01](handoffs/A_C_D_NEXT_STAGE_EXECUTION_PLAN_2026-10-01.md)
- [A 对 D 新前端的审计与修复 — 2026-10-01](reviews/A_D_FRONTEND_AUDIT_2026-10-01.md)
- [C Runtime Alignment Follow-up](handoffs/C_RUNTIME_ALIGNMENT_FOLLOWUP.md)
- [A Mainline Integration Handoff — 2026-09-23](handoffs/a-mainline-integration-2026-09-23.md)
- [A 单场景联合验收与 C/D 交接 — 2026-09-30](handoffs/A_SINGLE_SCENE_JOINT_ACCEPTANCE_2026-09-30.md)
- [A 回复 B：Issue #37 裁定与交付](handoffs/A_TO_B_ISSUE37_REPLY_2026-09-30.md)
- [ADR-015：内心话呈现与旧版验收](../docs/adr/ADR-015-inner-voice-presentation.md)
- [内心话 v0.2 实施契约](contracts/inner_voice_v0.2_implementation_contract.md)
- [B 对 A 修订的复核签署 — 2026-10-21](reviews/B_PR36_RESIGNATURE_2026-10-21.md)
