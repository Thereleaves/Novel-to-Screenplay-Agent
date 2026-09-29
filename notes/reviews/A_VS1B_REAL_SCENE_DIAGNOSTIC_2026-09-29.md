# A：VS1B Golden 场景 1 真实诊断记录

日期：2026-09-29。代码基线：`main@d05a07207d25dcff5f4c7a8f7bb6bf4a59bfa262`（PR #31 已合并）。
范围：`scene:proj_golden:0001` 的单场景 `ADAPT_SCENE`；不是整章运行或语义质量验收。

## 输入与调用

- 输入：20 个 SourceSpan、12 条 review-clear 台词（11 条 CHARACTER，1 条 B 标注的候选 INNER_VOICE）。
- Prompt：`screenplay_generate@v0.1`；质量模型：`deepseek-chat`。
- 离线预检：READY；请求边界为最多两次物理请求、最多一次结构化修复。
- 实际执行：1 次物理请求，0 次修复；输入 4294 tokens，输出 2834 tokens，记录延迟 10936 ms。
- 运行返回：`PASS`。通过校验的 Canonical ScreenplayScene 保存在仓库外、目录权限 0700 / 文件权限 0600 的本地私有文件；未提交原文或模型输出。
- 文件 SHA-256：`6d24af88c2058a8ef2c3aa337ed2a428bb964c0024ab95eaa9b6dc1a1221852c`，供受控交接时核对。

## A 确定性复核

- 产物包含 19 个块：1 个 SCENE_HEADING、11 个 DIALOGUE、7 个 ACTION。
- 12 条输入台词全部各引用一次；候选 INNER_VOICE 由 ACTION 块引用。没有无证据块。
- 从私有文件重新载入 Domain `ScreenplayScene`，再次执行 `validate_references` 与 `validate_evidence_integrity`，均通过。
- 文件仍是单个 `ScreenplayScene`，没有持久化为项目的整章 CanonicalScreenplay，也没有经过 HTTP/数据库调度链路。

## 后续验收

B 需取得受控访问的私有产物，按 `notes/eval/vs1b_scene_acceptance_v0.1.md` 检查保义、旁白与内心活动、关键动作/情节遗漏及无依据新增，并明确候选 INNER_VOICE 是否接受。A 的确定性 PASS 不代表 B 的语义 PASS；单次样本不能给出稳定的质量指标。A 不在仓库或公开 Issue 中上传该产物。
