# AI handoff — A 单场景候选编排

更新：2026-10-01。此文件描述本 A 分支，不代表 main 已同步。

## 当前结论

A 的内存执行链已实现并通过 fake-first 验证：
`execute_single_scene → ADAPT → DERIVE → VERIFY → READY_TO_PUBLISH`。
**生产 resume 尚未调用这个入口，原子发布及 HTTP 校验报告绑定尚未实现。**

- 分支：`codex/a-single-scene-orchestration-20261001`。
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

## 唯一 Next Action

C 先验收已发给组员的后端修复，再确认并接入本契约：claim → 精确加载 → 调用
A 入口 → 版本/复核 CAS → 一次可见发布 → GET results 返回三类同 run 产物。
校验报告绑定方式、首版单场景范围与发布事务需 C 明确反馈。
A 负责契约确认、后续代码审计及联合失败/成功验收；不抢改 C 的调度与存储。
D 先验收独立前端修复分支，生产 results 就绪后做真后端联调。

团队接收确认尚未独立取得。C/D 的远端源分支本轮开始检查时无新提交。
前端修复与完整分工文档仍位于 `codex/a-d-frontend-audit-20261001@b0bd271`，
不要用本后端分支覆盖 D 的 UI。B PR #36 的签字/语义评审保持独立等待。

## 后续可交给 A 的精简任务

> 读取 AI_HANDOFF/project_state/单场景候选契约。只读检查 C/D 新交付或确认信息，
> 核对 C 是否调用 execute_single_scene、重复 resume 是否单次 claim、过期版本或
> 新复核是否阻止发布、失败是否没有半套结果、成功 results 是否准确绑定剧本/
> 全部角色本/校验报告。无 C 新交付时不修改其 storage/API 或新增共享字段。
> 用 fixture/fake 验证，不发付费模型请求；保留原工作区用户改动；同步交接文档。
