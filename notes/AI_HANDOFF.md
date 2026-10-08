# AI handoff — A 单场景候选编排

更新：2026-10-08。此文件描述 A 文档分支，不代表 main 已同步。

## 当前结论

A 的内存执行链已实现并通过 fake-first 验证：
`execute_single_scene → ADAPT → DERIVE → VERIFY → READY_TO_PUBLISH`。
**生产 resume 尚未调用这个入口，原子发布及 HTTP 校验报告绑定尚未实现。**

- 代码交付分支：`codex/a-single-scene-orchestration-20261001@5d1d32a`。
- 本轮文档分支：`codex/a-cd-next-steps-20261008`，相对代码基线只有 notes 变更。
- 基线：A 后端联合验收分支 `fc2821a`；包含 C PR #34 基线及 A 改派/decision_id 修复。
- 功能代码：`6004aa929a59f74bac018d9c6e9440e10513445e`；最新调用计数修复：
  `ac3f035762d8c4a1f3034aa049cadbd9fbce1a6a`。
- 不混入待 D 验收的前端代码；没有修改 C 的 storage/API、Domain、Prompt 或 CI。
- 45 新测试；全量 526 passed / 16 skipped，Ruff、compileall、pip check 通过。
- 没有真实模型调用、PR 创建、远端 CI 通过或 main 合并的完成声明。

## 最小阅读顺序

1. [动态状态](project_state.md)。
2. [A → C 接入契约](contracts/single_scene_execution_candidate_v0.1.md)。
3. [本轮交接与验收步骤](handoffs/A_SINGLE_SCENE_ORCHESTRATION_2026-10-01.md)。
4. `packages/agent/single_scene_execution.py` 和
   `tests/agent/test_single_scene_execution.py`。

## A 已完成

复核状态和 canonical PENDING 双门禁；精确结构版本标签绑定；仅接受一个完整
canonical 场景；调用前 snapshot；至多一次逻辑 Provider 调用；严格 normalizer；
全部说话角色的确定性角色本；引用/证据/角色本汇总报告；失败没有候选包；
安全错误不记录 exception 原文；取消传播给 C；成功仍为 VERIFY/RUNNING，
不虚构产物指针、不写 SQL/文件、不自动 REPAIR。

## 当前 C 和 D 验收

C PR #34 `4bba4aa` 已接收 A 后端第一批修复，并通过本地 Python 481、前端 27、
浏览器 3、lint/build/OpenAPI 与 audit 0 验证。D PR #38 `b0bd271` 已接收 A 前端
修复，通过 Python 482、前端 186、浏览器 4 及其他本地工程检查，但 npm audit
仍为 9 个 high 关联项，安全门禁阻挡合并。两组 Python 均有 16 skipped。
远端 CI 和审批查询仍返回 404；main 仍为 `8f84bb4`，不能把本地通过当作已经合并。

## 唯一 Next Action

执行 [C 和 D 下一步工作指导](handoffs/C_D_NEXT_STEPS_2026-10-08.md)。C 收尾
PR #34 的远端门禁并准备独立生产接入；D 现在就可修依赖，不等待 C 调度完成。
PR #34 正式进入 main 后，D 同步基线并处理 lock/project_state 冲突再交 A 审计。
C 发布接口就绪后，D 用真实 FastAPI 做浏览器联合验收。

C 的 claim、完整发布、validation/run 绑定和发布后状态四项方案需先与 A 定稿；
不擅自新增共享字段。A 维护候选契约并负责接入方案决策和最终审计。
本轮新指导不是新的生产实现或共享契约定稿。B PR #36 保持独立等待。

## 后续可交给 A 的精简任务

> 读取 AI_HANDOFF/project_state/单场景候选契约及 C_D_NEXT_STEPS_2026-10-08 指导。
> 检查 C/D 新交付或确认信息，先复核 D 安全门禁及 C PR #34 最新 CI/审批，
> 核对 C 是否调用 execute_single_scene、重复 resume 是否单次 claim、过期版本或
> 新复核是否阻止发布、失败是否没有半套结果、成功 results 是否准确绑定剧本/
> 全部角色本/校验报告。无 C 新交付时不修改其 storage/API 或新增共享字段。
> 用 fixture/fake 验证，不发付费模型请求；保留原工作区用户改动；同步交接文档。
