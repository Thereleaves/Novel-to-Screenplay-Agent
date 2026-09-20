# Parallel Workstream Plan

> 状态：`PARALLEL_BATCH_FROZEN / FOUR_BRANCHES_PUBLISHED / HANDOFF_READY`
>
> 基线：`origin/main@8001ad4ab1eb6b8093da355afe8feeeec496be8f`
>
> 冻结实验快照：`origin/codex/structure-extract-v02-experiment@294431855f7cbf016adc6e87dc058d49ad19d8f6`
>
> 适用阶段：structure Prompt v0.2 冻结后的 P0 并行推进
>
> 集成负责人：A

本文件是当前并行开发阶段的团队执行入口。它不修改工程设计或共享契约；若与
`project_state.md` 的已验证事实冲突，以 `project_state.md` 为准。各成员开始工作前仍须先阅读
`agent.md`、`gptcontext.md` 和 `project_state.md`。

# 1. 并行目标

当前工作的重点不是让四个人同时修改同一条链路，而是把四类风险隔离：

```text
最新 origin/main
├── A：A3 deterministic core ─────────────┐
├── B：Prompt-only feasibility review ────┤
├── C：Provider/runtime stability ─────────┤→ A contract audit → controlled merge → full regression
└── D：Frontend engineering recovery ──────┘
```

- B 对 Prompt-only 路线作出继续/停止结论，不阻塞 A3、Provider runtime 或前端恢复。
- A、C、D 基于最新 `origin/main` 使用独立分支和 worktree 开发。
- 当前 Prompt 实验先冻结并形成可复现快照；B 从 main 开始，只把该快照作为证据来源。
- 并行的是开发，合并仍由 A 按共享契约和回归风险控制。

# 2. Stage 0：冻结 Prompt 实验

当前 `codex/structure-extract-v02-experiment` 已冻结。只允许：

- 对齐已有记录；
- 运行离线测试和安全检查；
- 提交并推送可复现快照。

禁止：

- 再修改 v0.2 Prompt 或创建 v0.3；
- 再发起 Provider 调用或扩大实验；
- 接入 production runtime；
- 把单次实验结论表述为质量批准。

该分支是 B 的证据快照，不默认作为生产合并候选。快照发布前，B 不应依赖未发布的本地状态作出
最终决策。

# 3. 四条工作流

## A — Deterministic Core 与最终集成

建议分支：`codex/a3-deterministic-core`，基于最新 `origin/main`。

目标：实现 A3 的确定性 Rolebook 派生与引用、Evidence、跨对象一致性验证。

主要范围：

- `packages/agent/validation/`；
- 必要的 `packages/agent/` 文件；
- 对应 tests；
- ADR 或共享契约审查材料（确有需要时）。

约束：

- Rolebook 从 canonical structure/screenplay 确定性派生，不由 LLM 重新生成权威台词；
- ID、canonical name、alias ownership 和 evidence 使用精确匹配，不引入 fuzzy fallback；
- 不借 A3 大规模重构 Domain；
- 只有现有契约确实无法表达需求时，才提出共享契约变更。

完成条件：

- `derive_rolebook()` 与引用、Evidence、一致性验证具有定向测试；
- invalid ID、跨对象不一致、Rolebook line coverage/text consistency 等 invariant 可重复验证；
- 全量回归通过；
- A 完成其他工作流的 contract audit、合并排序和最终状态同步。

## B — Prompt-only 可行性评审

建议分支：从最新 `origin/main` 建立独立分支；读取冻结实验快照，不在实验分支继续调参。

目标：回答 Prompt-only 路线是否仍值得继续，而不是设计下一个 Prompt。

输入证据：

- v0.1/v0.2 质量和稳定性结果；
- normalization failure classifier 与 length diagnostics；
- alias-conflict 的 zero-match/multi-match 诊断；
- schema、Prompt 与 deterministic normalizer 的责任边界。

交付：`notes/handoffs/b-prompt-feasibility.md`，至少明确：

- 哪些失败可能由 Prompt 解决；
- 哪些失败应交给 deterministic resolution、schema/runtime 或 Human Review；
- 当前结果的方差、回归和边际收益；
- `CONTINUE_PROMPT_ONLY` 或 `STOP_PROMPT_ONLY` 的单一决策；
- 每类遗留问题的建议 owner。

禁止创建 v0.3、追加 Provider 调用、修改 A 的实现或把本轮评审称为质量复测。

## C — Provider / Runtime 稳定性

建议分支：`codex/c-provider-runtime`，基于最新 `origin/main`。

目标：使 Provider 调用具备明确输出边界、能力传递和安全可观测性。

主要范围：`packages/infra/`、配置、相关 unit/integration tests；如确需触及 API/storage，必须保持
C 的既有 owner 边界并说明影响。

至少核验：

- output token cap 与 `finish_reason=length` 处理；
- thinking/reasoning 参数是否可控并正确传递；
- `response_format`/structured output 能力，不改变 Raw schema；
- streaming 与 non-streaming 的一致行为；
- provider/model/request ID、latency、tokens、错误类型的安全记录。

日志不得包含 API key、Authorization、完整原文、完整 Prompt、schema 或 raw model response。
测试默认使用 mock/fake；真实 API 只作为人工授权的 smoke，不是自动测试。

交付：`notes/handoffs/c-provider-runtime.md`。若发现契约限制，交给 A 审查，不直接修改 Prompt、
Domain 或 shared schema。

## D — Frontend 工程链恢复

建议分支：从最新 `origin/main` 创建 `codex/d-frontend-recovery`；若复用 `feat/frontend`，应先明确
同步策略并保留历史改动。

目标：恢复可复现的前端安装、构建、测试和类型生成链路。

当前 `origin/main@8001ad4` 不含 `apps/web/`，前端实现仍在未合并的 `feat/frontend` 历史线上。
D 应先只读审计该分支相对最新 main 的有效提交，再选择受控迁移或同步方案；不得假设可直接在 main
修复，也不得未经审查整体搬入陈旧 contract。

主要范围：`apps/web/` 与前端测试/配置。不得修改 Agent、Domain、Prompt 或 Provider runtime。

完成条件：

- 唯一 lockfile 与 clean install 可复现；
- production build 通过；
- Vitest 实际执行并通过；
- Playwright smoke 可运行，或留下可复现的外部 blocker；
- TypeScript 类型来自当前 OpenAPI，不维护第二套共享 Domain 类型。

遇到类型不匹配时先区分 stale generated type、前端适配错误和真实 contract 缺陷；真实 contract
问题交给 A，不能为了 UI 方便直接改后端 Domain。

交付：`notes/handoffs/d-frontend-recovery.md`。

# 4. 文件与状态所有权

并行阶段实行单写者规则：

| 文件/记录 | 写入者 |
|---|---|
| `notes/project_state.md` | A |
| `notes/gptcontext.md` | A |
| B 工作流结果 | B 写 `notes/handoffs/b-prompt-feasibility.md` |
| C 工作流结果 | C 写 `notes/handoffs/c-provider-runtime.md` |
| D 工作流结果 | D 写 `notes/handoffs/d-frontend-recovery.md` |

B/C/D 不在自己的分支上并发改写两个全局状态文件。A 在审查或合并后统一吸收稳定事实，避免状态
文档成为高频冲突点。

# 5. Shared Contract Gate

以下均视为共享契约：

- `packages/domain/**`；
- OpenAPI schema；
- Prompt input/output schema；
- `StoryStructure`、`Scene`、`Character`、`DialogueLine`、Evidence、Rolebook 的外部表示；
- Provider public interface。

任何共享契约变更在编码前提交给 A 审查，并回答：

1. 为什么现有契约无法完成任务；
2. 哪些工作流和文件受影响；
3. 是否向后兼容；
4. fixture、migration、generated types 如何处理；
5. 哪些 contract/integration tests 覆盖该变化。

未获确认前，各分支不得用“顺手修复”跨越 owner 边界。

# 6. Git、凭据与 Provider 规则

- 每条工作流使用独立 branch + worktree；不共享脏工作目录。
- 分支创建前先 fetch，并记录准确的 `origin/main` SHA。
- 不 reset、clean、stash 或覆盖其他成员改动。
- 一个 PR 只解决一条工作流，描述输入/输出、测试、已知问题和 contract impact。
- API key 只通过当前进程环境注入，不进入 Git、notes、fixture、命令历史或测试输出。
- B 原则上不再调用 Provider；C 的自动测试使用 mock/fake，真实 smoke 必须单独授权。

# 7. 开发与合并顺序

开发可并行启动：

1. Stage 0 发布冻结实验快照；
2. A、C、D 从最新 main 独立开始；
3. B 从最新 main 开始离线评审，并引用冻结快照。

建议合并顺序：

1. A3 deterministic core；
2. C Provider/runtime；
3. D frontend recovery；
4. B feasibility decision。

A 与 C 可按实际依赖交换顺序。任何 PR 合并前，A 都要检查 owner scope、shared contract、测试证据
和与最新 main 的关系；合并后再运行全量回归并同步项目状态。

# 8. 当前立即动作

Stage 0 已完成：冻结实验通过离线门禁，并已发布为上述远端快照。接下来：

1. A 使用 `/labmount/users/202400390026/projects/Novel-to-Screenplay-Agent-a3`。
2. B 使用 `/labmount/users/202400390026/projects/Novel-to-Screenplay-Agent-prompt-feasibility`，并读取
   冻结实验快照。
3. C 使用 `/labmount/users/202400390026/projects/Novel-to-Screenplay-Agent-provider-runtime`。
4. D 使用 `/labmount/users/202400390026/projects/Novel-to-Screenplay-Agent-frontend-recovery`，先审计
   `feat/frontend` 再决定迁移范围。
5. 各 owner 只交付本工作流代码、测试和 handoff；A 负责最终审查、合并和状态文档更新。

四个 worktree 均已从 `origin/main@8001ad4` 创建并核验 clean；这只表示环境已准备，不表示任何工作流
已经实现或通过验收。

# 9. 冻结交付（2026-09-20）

本轮并行批次已完成并冻结，main 未修改、未创建 PR：

| 工作流 | 远端提交 | 冻结状态 |
|---|---|---|
| A deterministic core | `origin/codex/a3-deterministic-core@5769a25810d5b8c2adab7cd514bef701d4261b81` | 实现与测试完成，待 contract/integration review |
| B Prompt feasibility | `origin/codex/b-prompt-feasibility@488b233e73978650408da84cc0684acc184b4fb5` | `STOP_PROMPT_ONLY`，待团队确认 |
| C Provider runtime | `origin/codex/c-provider-runtime@c4462d2b86b068fc16025c0539bc4d89a040fb5a` | 实现与 mock 测试完成，待 public-interface audit |
| D frontend recovery | `origin/codex/d-frontend-recovery@a6c99ee92bf459e3c2104c36c4671c466c932fc3` | 工程链恢复，真实 API 集成仍受缺失端点阻塞 |

后续合作者应从对应远端提交继续审查或开发，不要在冻结 v0.2 实验分支追加 Prompt 修改或 Provider
调用。任何合并仍由 A 按 shared contract、分支最新 main 关系和合并后全量回归控制。
