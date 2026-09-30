# A：单场景联合验收与 C/D 后续交接

日期：2026-09-30。结论：**离线联合验收通过；真实 HTTP 调度与前端闭环尚未完成。**

## 1. 基线与范围

- 正式仓库：`Thereleaves/Novel-to-Screenplay-Agent`。
- main：`8f84bb42e639432917fdec597b106e4edecf36de`，已包含 PR #35。
- C PR #34 / `feat/c-runtime-persistence`：`c580323571171c8de40d45d5a411b99745ad2da6`。
  已包含 A 的原子保存修复 `e09a311`、main 同步和五个具名响应模型。
- A 本轮分支：`codex/a-single-scene-joint-acceptance-20260930`，直接基于上述 C 交付，
  **不是 main 已合并版本**，也没有改写 C/D 的远端分支。
- 实现与测试提交：`9599f57d65ffca0a4fd2403a4052579841f50dac`，已推送并经 SSH
  `git ls-remote` 核实；随后文档状态同步提交不改变已验证的实现。
- B PR #36 / Issue #37 的规则与 v0.2 设计仍在独立分支；本轮不提前实现 VOICE_OVER、
  owner review 或类型 profile。B 的重新签字和实际 Issue 处理不因这些测试自动完成。
- D `feat/frontend`：`77b0de08d4c169370fdaab87897144f540738cd5`，本轮只做接口接线的代码
  差异审查，不宣称已完成此旧分支的全部构建或浏览器验收。

## 2. A 发现并修复的阻断

### C-1：合法改派请求会发生服务端异常

位置：`apps/api/routers/runtime.py` 的 `accept_review()`。

构造 `ReassignSpeakerCorrectionRule` 时缺少 Domain 必填判别字段 `type`，因此
`REASSIGN_SPEAKER` 尚未进入 A 的复核纯函数就抛出 Pydantic ValidationError。
先前 C 的 HTTP 成功测试主要覆盖 CONFIRM，未覆盖合法改派的完整路径。

最小修复：构造规则时显式传入 `type="REASSIGN_SPEAKER"`，不修改 Domain、
说话人合法性、人工审批或置信度规则。

### C-2：非法 decision_id 的状态码不一致

修复前，空 ID 的改派请求返回 500；空白/首尾空白 ID 常被错误映射为 409
`DECISION_ALREADY_APPLIED`，但这不是已经提交的 receipt 冲突。

最小修复：在 `AcceptReviewRequest.decision_id` 声明非空、首尾不得空白的约束，
非法 ID 在进入业务/写库之前返回标准 FastAPI 422。没有自动 trim 请求或重写幂等键。
同步重新生成 `apps/web/openapi.json`；TypeScript 的 string 类型本身不能表达这类约束，
因此 `generated-schema.d.ts` 无内容变化。

以上修复当前属于 A 分支，**C PR #34 原 head 未被本轮自动更新**。

## 3. 新增联合验收测试

文件：`tests/integration/test_runtime_single_scene_acceptance.py`，共 12 项。

使用合成原文、独立临时 SQLite、真实 FastAPI 路由与存储适配层，以及记录调用次数的
MockProvider；不访问付费模型，不提交真实小说原文或模型输出。

覆盖：

1. HTTP CONFIRM 和 REASSIGN_SPEAKER 两条合法路径；原文证据、confidence 不因人工审批被抬高。
2. 原子接受后产生一个新结构版本、一个 receipt；同请求重放不重复提交。
3. 旧 screenplay/rolebook 指针失效；新 Session 重新读取 checkpoint 和结构文件。
4. 复核完成进入 ADAPT/PENDING，显式 resume 返回 202/RUNNING；顺序重复 resume 返回 409。
5. 从 HTTP 证据读取 SourceSpan，测试显式调用一次 VS1B；严格 normalizer 保证三条源行覆盖。
6. 当前 legacy NARRATOR/INNER_VOICE 为 ACTION/null，不进入角色本；人物台词由确定性派生
   进入其角色本，引用、证据和角色本一致性三类 validator 均通过。
7. **测试代码**顺序保存单场景 screenplay/rolebooks 和 checkpoint，再由 HTTP results
   读回并通过正式响应模型验证；保持 VERIFY/RUNNING，validation 为 null。
8. 伪造 QUOTE 被拒绝，不新增 screenplay、不改变已有 checkpoint。
9. 尚有 review 时 HTTP resume 被拒绝，Provider 零调用。
10. 不存在/跨项目的改派目标返回 422，结构、checkpoint、receipt 均不变。
11. 两种 action 的空 ID、空白 ID、首尾空白 ID 均返回 422 且不写库。

第 7 步不是生产结果发布事务；本测试不是端到端调度器，更不是全项目完成证明。
顺序重复 resume 的测试也不是并发领取安全证明。

## 4. 已执行门禁及其边界

在 **C 基线 + A 修复** 的隔离工作树执行：

- 原有后端复核/接口/OpenAPI/持久化测试：30 passed。
- 全量 Python：481 passed / 16 skipped；跳过项不计为通过。
- Ruff、compileall、pip check、`git diff --check`：通过。
- `npm ci --ignore-scripts`、lint、Vitest：通过；前端单元测试 27 passed。
- production build：通过，仍有大 chunk 警告，不是构建错误。
- OpenAPI 生成：通过；首次生成与 C 已提交产物完全一致，新增 ID 约束后仅 JSON 增加约束。
- Playwright 浏览器 smoke：3 passed，只检查页面加载/导航，**不是实际复核/生成联调**。
- `npm audit --audit-level=high`：0 vulnerabilities。

这些前端结果针对 C 分支继承的 main/recovery 前端，不是 `feat/frontend@77b0de0` 的门禁。
本机 Node 为 25.9.0，而 CI 配置是 Node 24；本地通过不能替代远端 CI。
当前无法独立验证 GitHub 的审批/CI 状态，不标记 PR 已批准或已合并。

## 5. C 接收与下一次交付

1. 先吸收 A 本分支的两个 Runtime 修复、联合测试和 OpenAPI 约束，再运行全套门禁。
   若 C 分支仍是本轮基线且工作树干净，可由 C 自行 fetch A 分支后 `merge --ff-only`；
   已有新提交时按正常合并/选取提交处理，不 force push、不覆盖本地改动。
   需要仅选取实现交付时，目标提交为上面的 `9599f57`（同时带测试与本轮交接文档）。
2. 五个响应模型/OpenAPI 发布任务本轮已获本地验证；不再要求重新设计这五个 DTO。
3. 下一版生产接线由 A 提供单场景 Agent 执行逻辑，C 负责 resume 的持久化领取、后台
   执行入口、结果发布与失败状态。这不是要求 C 独自重写 Agent。
4. 在接调度之前补真正的 compare-and-swap 领取：当前 resume 是先 load 再无条件 upsert。
   顺序第二次请求虽返回 409，并发请求仍可能同时看到 ADAPT/PENDING。
   验收需证明竞争请求中仅一次领取/调度成功，不能仅证明顺序重复被拒。
5. 结果发布需绑定本次 structure 版本和有效 checkpoint；旧版本后台结果不得覆盖新 review。
   screenplay、全部角色本、校验状态与 checkpoint 的成功/失败边界需要统一，不能直接把
   本测试的多个 `save_artifact()` 顺序提交照搬为原子发布。
6. Provider/normalizer/保存失败须写入安全 AgentError/FAILED，保留旧有效引用或明确失效；
   不留永久 RUNNING，不在错误/日志/响应中包含原文或 raw output。
7. validation 目前未物化且 AgentState 没有 validation pointer；继续返回 null。若需正式
   发布报告，应先与 A 确认持久化契约，不能在 UI 中自行拼造“校验通过”结果。

## 6. D 本轮验收仍缺什么

`feat/frontend@77b0de0` 的 Phase-1 项目/上传/运行接口确有真实 fetch，但以下仍是 Mock：

- `apps/web/src/api/client.ts` 的 structure、source spans、screenplay、rolebook、validation
  和 review 接口；`USE_MOCK_API=false` 不会让这些函数改为真实 HTTP。
- `acceptReviewDecision()` 仍操作内存 Map。注释的路径
  `/api/projects/{project_id}/runs/{run_id}/review/accept` 不是 C 的正式 accept 端点。
- `apps/web/src/services/reviewService.ts` 没有独立传递 review_id，expectedSpeakerId 不允许
  null；把 decision_id 当 review 条目 ID 不满足 C 的“review 身份 + 请求幂等键”契约。
- Mock 把最终 review 后状态写成 REVIEW/COMPLETED，并在改派时抬高 confidence 到 0.85；
  正式结果应为 ADAPT/PENDING、APPROVED，原 confidence 不变。
- 手写 `generated.ts` 的 CONFIRMED/DISMISSED 与 canonical ReviewStatus 不一致；新接口
  类型需从 C/A 的 OpenAPI 流程生成，而不是继续维护这套第二契约。

可执行要求：

1. 从最新 main/recovery 工程链建立新的 D 分支，移植最新提交中的 UI 功能。
   本轮 `origin/main...origin/feat/frontend` 为 main 独有 100 个提交、D 独有 8 个提交；
   不用旧分支整棵树替换 main。这个提交关系本身不证明 Git merge 会删除新文件。
2. 从 `GET /api/runs/{run_id}/structure` 的 canonical dialogues 和 RunStatus 建复核视图，
   证据用 `GET /api/projects/{project_id}/sources/{source_id}/spans`，不用虚构 review-list API。
3. 调用 `POST /api/runs/{run_id}/reviews/{review_id}/accept`，独立生成并保存 decision_id。
   超时重试保持相同 ID/请求体，允许 null speaker，正确消费 replayed/stale_artifact_ids。
4. 重放用服务端 receipt，不依赖 UI 推断；409 刷新结构，422 显示输入问题。保持原 confidence，
   低 confidence 不等于已审批条目重新进入 PENDING。
5. 最后复核后显示“可继续”，由用户显式 resume；202 显示“已接受/执行中”，不是“已生成”。
   未就绪 results 的 null/空列表显示等待，不混入 Mock 示例或旧有效版本。
6. 加入真实 fetch/adapter 测试：三类 speaker、CONFIRM/改派、422、409、receipt 重放、
   resume 202、结果为空与结果就绪；保留 lint/build/Vitest/OpenAPI-diff/浏览器 smoke 门禁。

## 7. 当前唯一推进顺序

**先让 C 吸收 A 的改派/ID 修复并完成 PR #34 的远端门禁，再推进 A/C 单场景生产调度，
D 同时基于正式类型接线；B PR #36 重新签字独立等待，不提前启动 v0.2 profile 全量实现。**

当前没有自动合并 PR #34/#36、发布 Issue 评论或修改 D 的分支。
