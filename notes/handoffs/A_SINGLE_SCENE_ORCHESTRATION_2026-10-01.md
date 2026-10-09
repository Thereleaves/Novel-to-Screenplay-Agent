# A 单场景编排交接 — 2026-10-01

## 1. 本轮完成与证据

状态：`A_CANDIDATE_IMPLEMENTED_TESTED_PUSHED / C_INTEGRATION_CONFIRMATION_REQUIRED`。

- A 独立分支：`codex/a-single-scene-orchestration-20261001`。
- 基线：`fc2821a34b70d2926cf42ea9c4cb4b19f82cad3b`。
- 代码提交：`6004aa929a59f74bac018d9c6e9440e10513445e`。
- 调用计数/单次调用保护补丁：`ac3f035762d8c4a1f3034aa049cadbd9fbce1a6a`。
- 工作树：`/labmount/users/202400390026/projects/Novel-to-Screenplay-Agent-a-scene-orchestration`。
- 原 `Novel-to-Screenplay-Agent` 工作树的用户未提交 notes 未修改或暂存。

本轮没有生产 HTTP/storage/Provider 实现变更、数据库迁移或前端改动。
`apps/`、`packages/domain/`、`packages/storage/`、`packages/infra/`、
`packages/prompts/` 和 `.github/` 相对 backend 基线无差异。

## 2. A 提供的可调用入口

```python
from packages.agent import execute_single_scene

result = await execute_single_scene(
    provider, exact_structure, source_spans,
    state=claimed_checkpoint,
    structure_artifact_id=exact_loaded_artifact_id,
    scene_id=selected_scene_id,
    target_format=target_format,
)
```

完整规则见 [内部候选契约 v0.1](../contracts/single_scene_execution_candidate_v0.1.md)。
它是 A-owned 接入提案和已实现行为，不是未确认的新共享 API/DB 契约。

### C 的输入义务

- checkpoint 必须已 claim 为 ADAPT/RUNNING、task=null，旧结果已失效。
- 用 checkpoint 的 structure artifact ID 精确加载，不读 project latest。
- 确认 source、structure 和 run 的 project 归属；校验源文件/SourceSpan 版本一致。
- 输入结构整个只包含一个 scene；多场景拒绝，不静默截取。
- 注入真实 Provider 的选择/config 在 C；A 不创建 Provider 或读取密钥。

### C 的结果分流

- BLOCKED_REVIEW：零 Provider 调用，无候选包；保存匹配 claim 的复核状态。
- FAILED：无候选包；仅保存安全错误/诊断，不保存新剧本/角色本为可读结果。
- READY_TO_PUBLISH：候选包包含 screenplay、全部 DIALOGUE 角色的 rolebooks、
  汇总 validation。state 仍是 VERIFY/RUNNING，必须经过 C 的发布阶段。

候选包绑定 run/source/structure/scene/target format。生成时使用输入 snapshot，
不会因外部在 await 中修改对象而混入其他版本；这**不替代**发布前的 CAS。
若后台等待过程中发生纠错或复核，旧候选包必须拒绝发布。

## 3. C 当前下一步（接入，不重写 A）

1. 完成上一轮后端修复接收及 PR #34 的确认流程，确认接入基线。
2. 接收本 A 增量代码及 tests/fixture；不要重写 normalizer/derive/validators。
   新分支基于之前 A 后端验收分支；可 merge 或 cherry-pick `6004aa9` 和 `ac3f035`，
   按 C 自己的分支历史处理，禁止重复覆写已有修复。
3. 确认本契约，补 resume claim/后台调度；重复调用同一 run 不能重复调 Provider。
4. 在独立 Session 加载精确输入，调用 A entry。
5. 成功后重新核对 claim、结构版本、pending，事务绑定三类产物与 run 状态；
   不逐个 commit 到前端可见的结果集合。
6. 确定 validation 的 run 绑定方案并与 A/D 对齐。当前 AgentState 无该字段，
   GET results.validation 仍恒 null；不能靠全项目最新报告填充。
7. 补 C-owned 集成测试，输出 API/SQLite 的真实证据后交 A 审计、D 联调。

A 不指定未确认的数据库字段、job framework 或新 HTTP 响应格式。
v0.1 的复核 gate、保真规则及 legacy 非人物台词口径不变；v0.2 仍后续执行。

## 4. C 必须交付的验收场景

| 场景 | 期待证据 |
|---|---|
| checkpoint pending / canonical PENDING | Provider 零调用，保持等待复核 |
| 结构版本不匹配 / project 归属错 | 不调用 Provider 或不发布，不读 latest fallback |
| 重复 resume / 重复 job | claim 防重，同一执行不额外调用 Provider |
| Provider/raw/normalizer/derive/verify 失败 | 失败 checkpoint，无新可读半套产物 |
| 生成中纠错或新增复核 | CAS 拒绝旧候选包；不覆盖新的输入版本 |
| 发布中写文件或数据库出错 | 结果整体不可见，无部分结果指针 |
| 成功 | GET results 的三类产物属于同一 run/结构版本，角色本台词精确一致 |
| 任务取消或进程退出 | C 清理/回收 claimed job，不永久假 RUNNING |

全套生产端到端必须在 C 接入后才可标记完成；本 A 测试没有覆盖以上数据库并发/
原子事务，也没有真实模型输出证据。

## 5. 本轮离线验证

原创 fixture：`tests/fixtures/single_scene_execution/context.json`。
两人物、四行 canonical 台词：两句人物台词、一句旁白、一句内心话。
test-only raw 是假 Provider 输出，不是运行时 fallback。

- 新增 45 测试；全量 Python：526 passed / 16 skipped。
- Ruff：通过；compileall：通过；pip check：通过；git diff --check：通过。
- 覆盖版本/阶段/claim/旧指针、完整角色本集合、canonical pending、错误分类、
  标点/说话人/confidence/evidence/遗漏行、旁白/内心话、校验失败、WARNING 保留、
  无台词角色和纯旁白场景、await snapshot、取消传播、假完成及跨 run 绑定拒绝。
- 调用数按实际 logical dispatch 记录，不在 prompt 构造失败时误报调用；A-local
  调用保护拒绝第二次 logical dispatch，不干预 C Provider 内部的有界网络重试。
- 未重新跑前端门禁：本轮没有前端变更，不能替代 D 专属分支的验收结果。
- 16 skipped 依照原测试开关保留，不算已验证；没有付费模型请求。
- 一个上游 Starlette/AnyIO deprecation warning，不影响测试通过。

## 6. D 与 A 的后续责任

D 继续验收 `codex/a-d-frontend-audit-20261001@b0bd271`，不要把本后端分支当成
D 的最新 UI。C results 接通后，D 验证复核阻挡、失败提示、不展示旧/假结果、
剧本/角色本/校验报告读取与 run 切换隔离。不先虚构 validation passed 或结果数据。

A 维护内部候选契约，收到 C 反馈后对齐 publication binding，再审计 C 的实现；
随后组织三类产物的真实 API 联合验收。当前不抢改 C/D 源分支，不合并 main。

## 7. 分支与发布状态

代码已通过配置好的 SSH remote 推送至本 A 独立分支。
本轮检查 `main@8f84bb4`、`feat/c-runtime-persistence@c580323` 和
`codex/frontend-integration@29a935c` 无新提交；没有取得 C/D 接收确认。
文档提交会更新本 A 分支 HEAD，以远端 branch head 为准。
本轮未创建 PR，也未验证远端 CI；仓库 workflow 不对普通 feature branch push
触发 CI，PR 创建后才进入 PR 门禁。不得把本地 526 tests 标记为远端 CI。
