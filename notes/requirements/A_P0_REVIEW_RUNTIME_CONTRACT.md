# A：P0 复核接受与运行接线契约

日期：2026-09-25。代码基线：`main@148cde4`。Owner：A；HTTP/持久化实现 Owner：C；消费方：D；语义验收：B。

本文件规定 A 侧确定性语义，HTTP 路径为交付给 C 的接口建议，待 C 的 OpenAPI PR 经 A/D 评审后发布。
现有 Domain artifact schema `0.1`、AgentState 和 RunStatus 字段保持不变；新增 Agent 公共操作及其结果类型。

## 1. 已交付的 A 操作

`accept_dialogue_review(state, structure, *, review_id, decision_id, expected_speaker_id, correction=None)`
返回 `DialogueReviewAcceptance(structure, state, stale_artifact_ids)`，不写存储、不调用 Provider。

- 只接受 REVIEW 中 RUNNING/WAITING_REVIEW 的运行，以及同时登记在运行待办和 canonical 台词中的 PENDING 项。
- 确认：保留原 speaker；UNKNOWN 不可直接确认。NARRATOR/INNER_VOICE 保持空 speaker。
- 改派：传入既有 `ReassignSpeakerCorrectionRule`；其 id/project/line/from-speaker 必须与本次决定一致。
- CHARACTER 必须唯一存在且已属于当前 Scene.cast_ids；新增角色、改 cast 与 alias review 不在此操作范围内。
- 接受后设置该台词 `APPROVED`；文本、证据和模型置信度不因人工确认而被改写。
- 移除已接受待办，保留其他类型待办，并补回结构中仍为 PENDING 的台词 ID。
- 仍有待办：`REVIEW / WAITING_REVIEW / task=None`；全部清空：`ADAPT / PENDING / task=None`，等待显式继续运行。
- 返回现有 screenplay/rolebook 的去重失效列表并清空其当前指针。确认也生成新的结构版本，旧下游产物不再表示当前输入的结果。
- `structure_artifact_id=None` 表示尚未落盘的新结构。C 必须写入新结构并绑定新 artifact ID 后再提交 checkpoint。
- 重复 decision_id 或已处理台词在核心函数中拒绝；HTTP 的成功重放由 C 的持久化 receipt 完成。

现有 `apply_correction()` / `record_correction_resolution()` 仍是低层纯函数；组合调用它们不能替代复核接受入口。

## 2. C 需要发布的最小 HTTP 接口

| 能力 | 建议接口 | 主要内容 |
|---|---|---|
| 结构快照 | `GET /api/runs/{run_id}/structure` | artifact_id、version、canonical StoryStructure、当前 RunStatus |
| 原文证据 | `GET /api/projects/{project_id}/sources/{source_id}/spans` | canonical SourceSpan 集合；校验 project/source 所属关系 |
| 接受台词复核 | `POST /api/runs/{run_id}/reviews/{review_id}/accept` | 下述请求及 receipt 语义 |
| 继续执行 | `POST /api/runs/{run_id}/resume` | 成功调度后返回 202 + canonical RunStatus |
| 已提交结果 | `GET /api/runs/{run_id}/results` | 当前有效的 screenplay、rolebooks、validation 的 artifact 引用及规范内容；未就绪不返回 mock |

HTTP 包装层可含 artifact 元数据；内容类型直接复用 Domain 和 RunStatus，不复制第二套模型。

接受请求至少包含：

```json
{
  "decision_id": "decision:demo:0001",
  "expected_structure_artifact_id": "structure:demo:v1",
  "expected_speaker_id": null,
  "action": "REASSIGN_SPEAKER",
  "to_character_id": "char:demo:0001"
}
```

`CONFIRM` 不允许 `to_character_id`；改派时该字段必填。review_id 来自 URL，不允许请求体覆盖。
C 从可信运行数据确定 project，记录实际 reviewer/actor；组装 CorrectionRule 后调用 A 操作。
响应包含 decision_id、新 structure_artifact_id、RunStatus、stale_artifact_ids 和 replayed 标记。

错误：未知 run/review/artifact 返回 404；过期输入版本、非待复核状态、decision_id 内容冲突返回 409；
非法 action、UNKNOWN 确认、越界角色等返回 422。以机器可读 code 配合 FastAPI detail 输出，避免原文进入异常日志。

## 3. 原子保存与重复提交（C 必做）

按以下顺序处理一次接受请求：

1. 在同一 run 范围查 `(run_id, decision_id)` receipt。相同规范化请求重放已提交响应；不同请求体使用同一 ID 返回 409。
2. 校验 expected_structure_artifact_id 与当前 checkpoint 一致，再读取相应 canonical 结构；不能用“最新结构”替换请求的版本依据。
3. 调用 A 的纯函数，准备新结构文件与 artifact 索引。
4. 在一个提交边界内保存新结构引用、checkpoint、decision/receipt 与旧产物失效标记。任何失败均不得向客户端报告接受成功。
5. 接受请求不触发 Provider。后续 resume 显式调度；ADAPT/PENDING 才可被首次领取，有未处理 review 时拒绝。

当前 `save_artifact()` 和 `persist_run()` 都自行 commit，直接依次调用不具备上述原子性。
C 需要提供受控事务适配层；文件写入与数据库索引也要考虑失败清理，不能出现 checkpoint 引用缺失文件。
测试应注入保存失败，证明旧结构和 checkpoint 仍一致；重复请求不新增版本、不重复执行 Provider。
版本比较与提交必须防止并发覆盖（事务锁或 compare-and-swap），receipt 使用数据库唯一约束；
同时接受同一旧版本的两个请求，最多一个提交，另一个返回 409 或重放同一已提交决定。

## 4. 运行状态与下游接线

- 分析 API 必须实际调度 A 的 VS1A 入口，再更新状态和结构产物。缺凭据/调度失败应有明确结果，不能永久 RUNNING。
- resume 的排队、启动和失败由 C Runtime 负责；A orchestration 决定 REVIEW、ADAPT、DERIVE、VERIFY 的业务顺序。
- 本批仅关闭台词复核；alias/structure review 待办必须保留，未支持的复核操作不得被 UI 清除。
- 完整章节 ADAPT、Rolebook、验证/修复和导出仍为后续集成项。新的全章主流程在单场景验收后提交独立 PR。

## 5. 验收证据和边界

A 的测试验证确认/改派、UNKNOWN 拒绝、过期 speaker、跨项目、重复决定、输入不可变、失效产物、
未登记 PENDING 的保留，以及 JSON checkpoint round-trip。
Golden 集成测试将所有待复核台词接受后，通过现有 SQLite/JSON 适配器保存、关闭会话、重新读取，
使原有 3 个 review 所在的场景 2 进入 READY，并用假 Provider 完成 52 条台词的规范化。
该测试证明持久化兼容性和离线链路；事务失败/并发重放/真实模型质量由对应后续门禁验证。

PR #31 的真实诊断依旧受 credential gate 约束；其单场景结果不能替代整章复核验收。
