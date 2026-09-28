# [C/D] 为 Runtime 五个端点发布可生成的 OpenAPI 响应契约

> GitHub Issue 待发布稿。关联 PR：#34 `feat/c-runtime-persistence`。
> Owner：C（定义并验证后端响应模型）；消费者/验收：D（生成 TypeScript 类型并接入适配层）；共享契约最终评审：A。

## 问题

PR #34 新增五个 Runtime 端点，运行时虽然返回 JSON，但路由未声明 `response_model` 或返回类型。当前 `app.openapi()` 中，这五个端点的 200/202 成功响应 schema 都是 `{}`。D 无法从主线 `apps/web` 的 `openapi:generate` 流程生成可靠的返回类型，只能猜测字段或维护手写 DTO，造成接口漂移风险。

本 Issue **只解决响应契约与前端生成类型**。复核接受的并发安全、版本必填由 PR #34 的独立修复处理；`/resume` 的实际执行调度按 C 的分期决定留到后续任务，不在此 Issue 偷换语义。

## C 的工作

1. 为以下端点声明具名 Pydantic 响应模型，并通过 `response_model=` 或等效返回类型纳入 OpenAPI：

   - `GET /api/runs/{run_id}/structure`：`artifact_id`、`version`、`schema_version`、`structure: StoryStructure`、`run_status: RunStatus`。
   - `GET /api/projects/{project_id}/sources/{source_id}/spans`：`source_id`、`project_id`、`spans: list[SourceSpan]`。
   - `POST /api/runs/{run_id}/reviews/{review_id}/accept`：`decision_id`、`structure_artifact_id`、`run_status: RunStatus`、`stale_artifact_ids: list[str]`、`replayed: bool`。
   - `POST /api/runs/{run_id}/resume`：保留 HTTP 202；明确 `accepted` 与 `run_status: RunStatus`。调度尚未接通的事实必须在描述或状态语义中如实表达，不要把此 Issue 当成调度已完成的证明。
   - `GET /api/runs/{run_id}/results`：`run_status: RunStatus`，以及当前可用的 screenplay、rolebooks、validation 字段。明确每个字段在未就绪时的 `null`/空列表语义。

2. 包装层可以新增模型，但嵌套内容应复用 `StoryStructure`、`SourceSpan`、`RunStatus` 等已有契约类型；不要复制第二套同名字段。`results` 的 artifact 包装需声明 `artifact_id/type/version/schema_version/content` 的明确形状。若某类产物尚未物化，应保留真实的未就绪类型，而非用 `Any` 掩盖未来格式。
3. 对从文件读取的产物内容做相应模型校验，确保实际响应与声明一致；错误继续使用现有机器可读 `detail.code`，不把原文写入异常信息。
4. 增加测试：五个端点的成功响应 OpenAPI schema 均非空，包含关键字段并引用已有 Domain/RunStatus schema；真实响应可通过声明模型；202 状态码保持不变。

## D 的工作

1. 在 C 的响应契约合并并经 A 评审后，从最新主线运行 `apps/web` 的 `npm run openapi:generate`。
2. 确认生成的 TypeScript 类型包含以上五个端点的成功响应；页面只通过薄适配层消费这些类型，不继续维护手写 `generated.ts` 作为第二套契约。
3. 用类型检查和前端测试覆盖结构快照、证据列表、复核接受/重放、未就绪结果与 202 的显示。后端尚未调度时，不向用户宣称任务已完成。

## 验收标准

- `app.openapi()` 对五个成功响应均给出具体 schema，而不是 `{}`。
- `npm run openapi:generate` 成功；生成的前端类型可直接用于 D 的适配层，`npm run build` 通过。
- 后端响应模型测试、现有 API 回归测试通过；不改变 Domain/AgentState/RunStatus 字段或 `/resume` 后续调度边界。
