# A 候选编排主线同步与 C 接入交接

日期：2026-10-09。Owner：A；代码 Reviewer 建议由 C 承担。

PR #34、PR #38 已进入 `main@62192b3`。A 的单场景候选编排已同步到这个基线的
独立分支并通过回归，现可进入独立 PR 审查。C 不需要重写 A 的生成规范化、角色本
派生或 validators；生产执行与结果发布仍由 C 接入，D 随后做真后端浏览器验收。

## 交付代码与基线

- 分支：`codex/a-single-scene-mainline-20261009`。
- 基线：`62192b3ea6316948d362a86c7cfe44fe1b1133e6`。
- 原功能 `6004aa9` 移植为 `8290fcc`；原调用计数补丁 `ac3f035` 移植为 `242e597`。
- 新增接缝测试提交：`f419e4ca232d6d90688cdbcf8cd7a2713eaccceb`。
- 原交付分支保持不变，不要求 C 丢弃已开展的本地工作。

新增生产代码仅为 `packages/agent/single_scene_execution.py` 及公共导出。
`apps/api`、`apps/web`、storage、infra、domain、prompts 和 CI 相对基线无变更。
原工作树的用户未提交 notes/PDF 等文件没有被修改、暂存或清理。

## A 已交付的接口

```python
from packages.agent import execute_single_scene

result = await execute_single_scene(
    provider, exact_structure, source_spans,
    state=claimed_checkpoint,
    structure_artifact_id=loaded_structure_artifact_id,
    scene_id=selected_scene_id,
    target_format=project.target_format,
)
```

规则见 [单场景候选契约 v0.1](../contracts/single_scene_execution_candidate_v0.1.md)。
该契约固定 A 内部接口，不替 C 决定数据库实现或新增共享字段。

| outcome | A 返回内容 | C 应做的适配 |
|---|---|---|
| BLOCKED_REVIEW | 零调用，无候选包，等待复核状态 | 对仍属于本次领取的 run 写回复核状态，不发布 |
| FAILED | 无候选包，安全错误，可有诊断报告 | 条件写回失败，不发布新成功产物，不覆盖新版本 |
| READY_TO_PUBLISH | 完整候选包，VERIFY/RUNNING，无产物指针 | 发布前核对版本和复核状态，再原子绑定三类结果 |

A 只接受整个结构恰好一个 canonical scene；角色本集合完整覆盖实际 DIALOGUE
角色，纯旁白场景允许空集合。保真、confidence 和 legacy ACTION/null 规则不变。
候选成功不等于 COMPLETED、EXPORT、持久化成功或前端可读。

## 本轮验证

| 检查 | 结果 |
|---|---|
| 合并后主线 Python 基线 | 482 passed，16 skipped |
| A 候选单元测试 | 45 passed |
| 新增主线接缝测试 | 5 passed |
| 本分支完整 Python | 532 passed，16 skipped |
| 前端单元测试 | 186 passed |
| Chromium | 4 passed |
| lint、build、Ruff、compileall、pip check | 通过 |
| OpenAPI 再生成 | 无漂移 |
| npm audit | 0 vulnerabilities |

接缝测试使用合并后的真实 review/resume/structure/spans/results HTTP 路由与临时
SQLite；随后由测试显式调用 A 入口，验证 CONFIRM/改派、版本失败、QUOTE 失败和
pending 阻挡。A 运行后，C 的 checkpoint、artifact 索引和 HTTP 可见结果保持不变。

这些测试证明接口兼容和无发布副作用，不证明生产 resume 已自动执行 A，也不证明
并发 claim、原子发布或 validation/run 绑定已实现。浏览器测试仍为合成 route 响应。
没有真实模型调用。16 skipped 保留原测试开关，不写成已验证的模型能力。
上游 Starlette/AnyIO、Ant Design 使用提示及大 chunk 警告未阻挡门禁。
环境为 Python 3.13.5、Node 25.9.0；远端 CI 配置 Node 24，最终以 PR 门禁为准。

## 给 C 的四项回执

以下边界由 A 明确，适配实现由 C 提案。C 回复后 A 负责定稿，不把 owner 决策留给 D。
目前没有取得 C 的四项方案确认，不新增共享字段，也不伪造确认记录。

| 确认项 | A 确定的验收边界 | C 必须回复的实现内容 |
|---|---|---|
| 领取与版本 | 一个领取者，一个逻辑调用，过期结果不能覆盖新 run 状态 | 条件更新、领取版本标识、重复 job 防护和 Session 生命周期 |
| 完整发布 | 剧本、全部角色本、报告及结果状态一次可见，失败不发布半套产物 | 文件准备、DB 事务、发布前 CAS、回滚与本次文件清理办法 |
| 报告绑定 | 精确属于当前 run 的当前剧本，不能使用 project latest fallback | 固定私有关联或共享字段方案、唯一性和旧结果失效规则 |
| 最终状态 | 候选仍 VERIFY/RUNNING，生成完成不等于导出或项目完成 | 原子发布后 Phase/lifecycle、失败/取消写回及 D 的状态投影 |

报告绑定可评估复用现有 ArtifactDependency 的固定关联，但这不是已批准的实现；
若必须增加 AgentState 字段，C 先列影响，A 修改共享模型，D 再生成正式 API 类型。
完整重启恢复、通用 DAG/队列和新的任务框架不进入本次范围。

C 可按以下格式一次回复：

```text
基线和工作分支：
领取与版本标识：
重复任务与超时取消策略：
事务发布与文件清理：
validation 与 run 的绑定及唯一性：
成功后的 Phase 和 lifecycle：
共享字段/OpenAPI/数据库变更：无，或具体提案及理由
实际 HTTP resume 触发执行的测试计划：
需要 A 决策的剩余问题：
```

## C 和 D 后续操作

C 从包含 PR #38 的最新 main 开独立运行接入分支，不在已合并的 PR #34 继续追加。
A 本 PR 合并后直接消费 main；需要提前开发时可在 C 自己的分支接收本 A 分支，
不是直接 merge 到 main。若 C 已接收原功能提交，先核对文件内容，避免重复移植。

C 验收必须从真实 HTTP resume 自动触发生产执行，而不是照搬本 A 测试的手动调用。
需要覆盖重复请求、canonical PENDING、版本变化、失败无半套产物以及新 Session
可读同 run 三类结果。给 D 提供 test-only 单场景 REVIEW run 初始化，不把当前只
创建运行记录的 analyze API 宣称为已实现自动分析。

D 现有前端已通过 PR #38 合并，不重做接线或安全修复。先同步 main、准备真实后端
用例，C 接通后完成复核 → 显式 resume → results 路径。保持 null 和失败的真实语义。

## PR 创建与审核

现环境 gh 已安装但未登录，GitHub 连接器的仓库查询此前返回 404。本次不声明已创建
PR、已提交 GitHub approval 或已通过远端 CI；提交与分支发布以 SSH refs 核实。
PR 正文见同目录 `A_SCENE_CANDIDATE_PR_BODY_2026-10-09.md`。
完成 CLI 授权后可创建以 main 为 base 的独立 PR，指定实际 reviewer，再运行远端门禁。
未经明确授权不合并 main；此处的本地回归通过不是生产闭环完成。
