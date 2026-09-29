# B/C 下一步交付与验收指导（2026-09-29）

> 供项目负责人转发给 B、C。基线：`main@8f84bb4`（PR #31、#33、#35 已合并）。
> B 的单场景语义验收与 C 的 PR #34 修复可并行开展；两者的结论在后续单场景联合验收时汇合。

## 已有事实与责任边界

- A 已用 `deepseek-chat` 和 `screenplay_generate@v0.1` 对 Golden 场景 1 执行一次真实诊断：20 个 SourceSpan、12 条 review-clear 台词、1 次物理请求、0 次 repair；得到 19 个剧本块。12/12 条台词各引用一次，A 的 Domain、引用和证据校验通过。详情见 [A 真实诊断记录](../reviews/A_VS1B_REAL_SCENE_DIAGNOSTIC_2026-09-29.md)。这不是语义质量通过或整章运行通过。
- 完整剧本产物只保存在 A 的本地私有文件中（目录 0700、文件 0600），**没有进入 Git 仓库、PR 或 Issue**。文件 SHA-256 为 `6d24af88c2058a8ef2c3aa337ed2a428bb964c0024ab95eaa9b6dc1a1221852c`。
- C 的 [PR #34](https://github.com/Thereleaves/Novel-to-Screenplay-Agent/pull/34) 截至本记录仍在 `57d30dc`，GitHub 报告不可合并。A 的修复提交 `e09a311955a5bcd237482d781a7ea8e4dac69f59` 已发布到独立分支 [`codex/c-pr34-atomic-version-fix`](https://github.com/Thereleaves/Novel-to-Screenplay-Agent/tree/codex/c-pr34-atomic-version-fix)，没有改写 C 的 PR 分支。它直接以 `57d30dc` 为父提交。
- A 修复分支附带 [C/D OpenAPI 响应模型 Issue 草稿](https://github.com/Thereleaves/Novel-to-Screenplay-Agent/blob/codex/c-pr34-atomic-version-fix/notes/issues/C_D_RUNTIME_OPENAPI_RESPONSE_MODELS.md)。项目负责人已在工作群转交 C/D；该文件是实施说明，不能代替已发布的接口 schema。

## 发给 B：真实场景语义验收

### 需要取得的材料

1. 从 A/项目负责人处经私有渠道取得上述 `ScreenplayScene` JSON，并按 SHA-256 核对。A 本地文件的绝对路径不能让其他账号自动获得访问权限；不要把包含 Golden 原文的产物贴进公开 Issue、PR 或群消息。
2. 从当前 main 读取 [单场景验收标准](../eval/vs1b_scene_acceptance_v0.1.md)、[非人物台词候选标注口径](../eval/non_character_line_annotation_v0.1.md)、Golden 的 `golden_chapter.txt`、`spans.json`、`expected_structure.json` 与 `expected_non_character_lines.json`。所需文件均位于 `notes/fixtures/golden/`，仓库中已有。
3. 使用 [A 真实诊断记录](../reviews/A_VS1B_REAL_SCENE_DIAGNOSTIC_2026-09-29.md) 锁定代码基线、模型、Prompt、输入范围和运行次数；本次初审无需重新付费调用模型。

### 审阅步骤与判定

1. 逐个剧本块对照其 `source_span_ids` 和原文；记录块 ID、关联台词 ID、证据 span ID，以及具体可复现的差异。判断 `PARAPHRASE` 是否保义，ACTION 是否确实把内心内容转为可观察的动作，关键动作/情节是否遗漏，`ADDITION` 是否引入无依据的事实。
2. 单独判断候选 `line:scene:proj_golden:0001:0012` 的 `INNER_VOICE` 标注及其 ACTION 表达能否接受；候选标注此前未被 A 宣布为正式语义门槛。若不同意，写明原文证据和替代归类，不直接修改已冻结的 Golden 期望。
3. 对每个判据给出 `PASS`、`FAIL` 或 `NOT_COVERED`，并区分确定性错误与语义错误。场景 1 没有 NARRATOR 或人工改派后的真实输出，所以这两项在本次真实样本中应记 `NOT_COVERED`；可引用 `tests/fixtures/vs1b_semantic/` 的 9 个离线样例说明已有规则覆盖，但不能把离线样例算作真实生成通过。
4. 如果发现失败，先给最小问题样本、影响的块/证据 ID、失败类别和一个可验证的修复假设；保持已确认的 `STOP_PROMPT_ONLY` 决定，不直接扩写 Prompt 规则或下调质量阈值。单次运行不计算或宣称稳定 F1。

### B 的交付

- 一份不含大段原文或完整模型输出的审阅记录：运行基线、文件哈希、逐项判定、失败证据、候选 INNER_VOICE 结论、未覆盖项和是否允许进入下一轮联合验收。
- 若要新增正式门槛或改变候选标注，提出独立变更建议及其对 A 确定性校验和 Golden fixture 的影响，交 A 复核后再实施。

## 发给 C：收尾 PR #34 与发布响应契约

### 取得 A 的修复

先检查自己的 PR 分支有无新提交。若 `feat/c-runtime-persistence` 仍停在 `57d30dc`，可在该分支上快进到 A 已推送的修复：

```bash
git fetch origin
git switch feat/c-runtime-persistence
git merge --ff-only origin/codex/c-pr34-atomic-version-fix
```

如果 C 的分支已有后续提交，**不要强推或覆盖它**；先审阅 `e09a311` 与自己新代码的差异，再按需 `git cherry-pick e09a311955a5bcd237482d781a7ea8e4dac69f59` 并解决冲突。A 的修复改动了 `apps/api/routers/runtime.py`、`packages/storage/review_acceptance.py` 和对应测试；它要求 `expected_structure_artifact_id` 非空，先以 checkpoint 条件更新取得写锁再分配版本，发布结构文件时拒绝覆盖已有同版本文件，并防止失败请求删除已提交产物。A 修复分支在 PR #34 原基线上通过 23 项相关测试和变更文件 Ruff；这**不等于**最新 main 上的 PR CI 已通过。

### C 接下来的实现与验收

1. 将 PR #34 与最新 main 对齐并解决 GitHub 的不可合并状态。合并/变基后重新检查 `A_P0_REVIEW_RUNTIME_CONTRACT.md` 的版本比较、receipt 重放、原子保存和状态语义；不沿用旧提交的 CI 结果。
2. 用测试证明：相同 `(run_id, decision_id)` 且相同请求只重放已提交响应；同 ID 不同内容返回 409；缺失预期结构版本被拒绝，过期版本返回 409；两个竞争请求最多一个提交，失败方不能覆盖或删除赢家的结构文件；失败注入后 checkpoint、artifact 索引和文件保持一致。
3. 按已转交的 C/D Issue，为五个 Runtime 接口声明可由 OpenAPI 生成的成功响应模型：结构快照、SourceSpan 列表、复核接受、`resume`、有效结果。复用已有 `StoryStructure`、`SourceSpan`、`RunStatus`，对实际返回内容做模型校验；每个 200/202 成功响应的 schema 应有明确字段，不能是 `{}`。
4. `POST /resume` 当前只领取继续执行的资格并返回 202；真实 Provider 调度留给后续集成 PR。接口描述、状态与测试都不能把 202 表述为剧本已生成。分析调度、完整章节 ADAPT → DERIVE → VERIFY 也不能因 PR #34 的 HTTP 路径存在就宣称完成。
5. 在最终 PR 头上运行相关并发/失败测试、全量 Python 测试、Ruff，以及 Web OpenAPI 生成、类型检查/构建和 CI。把最终提交 SHA、通过的门禁、已知剩余边界写进 PR #34，交 A/D 评审；D 应等响应 schema 合并后再生成类型和接前端。

### C 的交付

- 更新后的 PR #34（包含或等效实现 A 的修复）、五个接口的响应模型及测试证据。
- 明确声明 `resume` 的实际调度是否仍未实现，以及后续独立 PR 的边界；不能用可调用 HTTP 接口代替真实运行验收。

## 汇合门槛

B 的语义结论与 C 的保存/API 结论独立产生。A 收到两份交付后分别复核：B 的实际内容能否进入单场景验收，C 的最终提交能否安全合并并供 D 生成前端类型。只有两项都通过，才继续单场景端到端与完整章节主流程；任何一方失败应按其证据定位责任和最小修复范围。
