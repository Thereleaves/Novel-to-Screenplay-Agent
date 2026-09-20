# agent.md

> 用途：这是成员 A（Tech Lead / Agent 与集成负责人）在使用 Codex / GPT 开发本项目时的**执行约束文件**。
> 每次开始新开发会话，先阅读本文件，再阅读 `gptcontext.md` 与 `project_state.md`。
> 本文件偏“怎么做”；`gptcontext.md` 偏“为什么这样做”；`project_state.md` 记录“现在做到哪里”。

# 1. 项目身份

项目：**小说转剧本 Agent**
课程：人工智能应用实践（2026 秋）
当前阶段：**P0 课程 MVP**
成员 A 角色：**Tech Lead / Agent 与集成负责人**

产品目标：

> 将单章小说转换为结构化故事数据、规范化完整剧本和主要角色角色本，并保留原文证据链；用户可修正关键结构错误，修正结果可传播到受影响的下游产物。

当前 P0 主路径：

```text
txt/docx
  ↓
SourceSpan
  ↓
Character / Alias / Scene / Dialogue
  ↓
Human Review
  ↓
Canonical Screenplay
  ↓
Rolebook
  ↓
Evidence Mapping
  ↓
Basic Validator / Automatic Target Repair
  ↓
Markdown / Word
```

第一阶段垂直切片：

```text
Golden Chapter
  ↓
SourceSpan
  ↓
StoryStructure
  ↓
Human Review
  ↓
One Canonical Screenplay Scene
```

# 2. 成员 A 的代码所有权

A 负责以下领域，并拥有最终接口决策权：

```text
packages/domain/
packages/agent/state.py
packages/agent/graph.py
packages/agent/corrections/      # 若仓库尚未建立，可按现有结构放置
packages/agent/validation/       # 确定性一致性检查
docs/adr/
CI / integration entrypoints
```

A 的核心职责：

1. Domain Schema。
2. `AgentState`。
3. Agent Phase / Task 状态模型。
4. LangGraph 主状态图与转移条件。
5. Human Review 后的 Correction Rule 应用。
6. 固定映射式 correction propagation。
7. 确定性系统 invariant。
8. 主分支集成与 contract review。
9. ADR、P0 scope、里程碑和风险控制。
10. 开题 / 中期 / 结题技术口径。

A 重点实现或维护：

```python
apply_correction(...)
get_affected_artifacts(...)
derive_rolebook(...)
validate_references(...)
validate_rolebook_consistency(...)
validate_evidence_integrity(...)
```

A 原则上不承担：

- React 页面日常开发；
- 普通 CRUD；
- DeepSeek API 重试/计费/连接细节；
- Prompt 日常调参；
- Golden Dataset 标注主责。

# 3. 四人责任边界

| 成员 | Owner 领域 | 典型目录 |
|---|---|---|
| A | Schema、AgentState、Graph、Correction、Deterministic Validation、集成、CI | `packages/domain/`, `packages/agent/` |
| B | Prompt、AI 语义节点、数据标注、评测、错误分析 | `packages/prompts/`, `packages/ai/`, `data/annotations/`, `scripts/eval.py` |
| C | FastAPI、文件解析、ProviderAdapter、SQLite、Runtime、日志、缓存、Docker | `apps/api/`, `packages/infra/`, `packages/storage/` |
| D | React、结构确认、剧本/角色本、Evidence UI、导出体验、E2E、Demo | `apps/web/`, `packages/exporters/`, `tests/e2e/` |

跨成员修改规则：

- 修改他人 Owner 目录前，先说明原因和影响范围。
- 共享契约变更优先修改契约，再修改实现。
- 大范围重构需要 ADR 或明确任务授权。
- Codex 不主动“顺手优化”他人模块。

# 4. 四个正式共享契约

## 4.1 Domain Schema — Owner: A

Schema 是全组最高优先级共享契约。

P0 核心对象：

```text
SourceSpan
Character
Scene
DialogueLine
StoryStructure
ScreenplayBlock
ScreenplayScene
CanonicalScreenplay
Rolebook
CorrectionRule
ValidationIssue
ValidationReport
```

任何 breaking change 必须：

1. 明确变更原因；
2. 列出受影响 B/C/D 接口；
3. 更新 fixture；
4. 更新 API contract；
5. 更新前端生成类型；
6. 通过 contract tests 后再 merge。

禁止同一概念同时存在两套字段名。

## 4.2 Golden Fixtures — Owner: B

预期目录：

```text
data/fixtures/golden/
├── chapter.txt
├── spans.json
├── structure.json
├── screenplay.json
└── rolebook.json
```

A/C/D 可在 B 的真实 AI 节点完成前使用这些 fixture 联调。

## 4.3 OpenAPI — Owner: C

C 先定义 API request / response / error contract。
D 通过 OpenAPI 生成 TypeScript 类型。

前端不维护第二套独立的 `Scene` / `Character` / `DialogueLine` 类型。

## 4.4 Prompt Contract — Owner: B

每个 Prompt 至少记录：

```text
prompt_id
prompt_version
input schema
output schema
model tier/config
```

Prompt 文案可以频繁变化，输出 Schema 必须保持契约稳定。

# 5. P0 / P1 强制边界

## P0 必做

- 单章 `.txt` / `.docx`；
- `SourceSpan`；
- Character / Alias / Scene / Dialogue；
- Human Review；
- Canonical Screenplay；
- 1–3 个主要角色 Rolebook；
- Evidence Mapping；
- Basic Validator；
- Automatic Target Repair；
- Markdown / Word；
- Docker 可启动；
- B0/B1/B2 实验最小闭环。

## P0 Local Canon

P0 只维护**单章 Local Canon / Correction Rules**，例如：

```text
Alias mapping
Speaker correction
Character canonical name
必要的本章 style constraint
```

## P1 才进入

- 跨章节 Project Memory；
- Character Knowledge Boundary；
- 多章节检索；
- 用户主动局部重写；
- 通用 artifact dependency DAG；
- 复杂 Schema migration；
- 富文本编辑；
- 高级并发控制；
- 完整的版本冲突治理。

除非 `project_state.md` 明确批准进入 P1，否则 Codex 不实现 P1。

# 6. Agent 状态模型

必须区分 **Phase** 与 **Task**。

## Phase

```text
INGEST
ANALYZE
REVIEW
ADAPT
DERIVE
VERIFY
REPAIR
EXPORT
```

## Task

示例：

```text
PARSE_SOURCE
INDEX_SOURCE_SPANS
EXTRACT_STRUCTURE
RESOLVE_CHARACTERS
SPLIT_SCENES
ATTRIBUTE_DIALOGUE
ADAPT_SCENE
DERIVE_ROLEBOOK
VALIDATE_REFERENCES
VALIDATE_EVIDENCE
VALIDATE_ROLEBOOK
REPAIR_SCENE
EXPORT_MARKDOWN
EXPORT_DOCX
```

P0 的 `structure_extract@v0.1` 使用一个 monolithic `EXTRACT_STRUCTURE` task，同时产生角色、
场景和对白归属语义候选。`RESOLVE_CHARACTERS`、`SPLIT_SCENES`、`ATTRIBUTE_DIALOGUE` 保留为
fine-grained/future/alternative tasks；同一次 monolithic 调用不得重复记录这些 task。

运行日志使用：

```json
{
  "phase": "ANALYZE",
  "task": "ATTRIBUTE_DIALOGUE"
}
```

禁止用一个 `stage` 字段同时表示大阶段和具体任务。

# 7. Agent Graph P0 规则

目标状态图：

```text
INGEST
  ↓
ANALYZE
  ├── pending_review > 0 → REVIEW
  └── pending_review = 0 → ADAPT
REVIEW
  ↓
ADAPT
  ↓
DERIVE
  ↓
VERIFY
  ├── pass → EXPORT
  └── repairable issue → REPAIR → VERIFY
```

P0 的 `REPAIR` 是：

> Validator 发现明确错误后，自动重生成或修复受影响场景。

P1 的“用户主动局部重写”与 P0 `REPAIR` 是两个概念。

# 8. P0 数据与系统不变量

## 8.1 SourceSpan

P0 推荐字段：

```text
id
document_id
chapter_index
paragraph_index
original_text
normalized_text
```

ID pattern：

```text
src:{document_id}:{chapter_index}:{paragraph_index}
```

只使用一个主键字段：`id`。

若使用 offset，必须显式区分：

```text
raw_char_start / raw_char_end
normalized_char_start / normalized_char_end
```

避免标准化后位置漂移。

## 8.2 Rolebook

Rolebook 分两层：

### Deterministic Core

```text
scene_id
scene order
line_id
角色本人台词原文
cue anchor
```

### LLM Enrichment

```text
scene summary
本场目标
情绪
对手提示
```

以下属于软件 invariant：

```text
Rolebook line coverage = 100%
Same line_id text consistency = 100%
```

## 8.3 Evidence

每个剧本 block：

- 要么引用 `source_span_ids`；
- 要么 `transformation_type = ADDITION` 并有 rationale。

Evidence integrity 是系统门禁，不依赖“看起来合理”。

# 9. Correction Propagation — P0

P0 不实现通用 dependency DAG。
使用固定 correction → affected stage/artifact 映射。

至少支持：

```text
ALIAS_REMAP
REASSIGN_SPEAKER
```

Scene merge/split 作为 stretch，除非 `project_state.md` 已升级为 active。

示例：

```text
REASSIGN_SPEAKER
  ↓
DialogueLine
  ↓
affected ScreenplayScene
  ↓
old/new speaker Rolebook
  ↓
ValidationReport
```

所有传播逻辑必须有 deterministic tests。

# 10. 技术栈约束

当前基线：

```text
Frontend: React + TypeScript + Vite + Ant Design
Backend: Python + FastAPI + Pydantic
Agent: LangGraph StateGraph
Storage: SQLite + versioned JSON artifacts
LLM: DeepSeek via OpenAI-compatible ProviderAdapter
Parser: python-docx + charset-normalizer
Tests: pytest + Vitest + Playwright
Deployment: Docker Compose
```

P0 不需要 GPU。

# 11. Codex 每次执行任务的标准流程

收到任务后：

1. 阅读 `agent.md`。
2. 阅读 `gptcontext.md`。
3. 阅读 `project_state.md`。
4. 检查当前 Git branch / working tree。
5. 检查真实仓库结构和已有代码。
6. 识别本任务 Owner 领域与共享契约影响。
7. 给出简短实现计划。
8. 只修改完成任务必需的文件。
9. 运行最小相关测试。
10. 再运行可承受范围内的回归测试。
11. 检查 `git diff`。
12. 更新 `project_state.md` 中与本任务直接相关的状态。
13. 返回：
   - 修改文件；
   - 设计决策；
   - 测试结果；
   - 未解决问题；
   - 是否发生 shared contract change。

持续推进规则：完成当前任务后，如果 `project_state.md` 已给出唯一 Next Action，且该动作属于当前
授权范围、可安全回退、不产生新的外部费用或共享契约变更，则 Codex 直接继续执行，不为每个常规
步骤重复询问。遇到新的 Provider/API 调用、凭据边界、破坏性操作、生产 Prompt/共享契约升级，或
会实质改变项目方向的选择时，才停止并请求明确授权。

禁止在未检查仓库的情况下假设文件已经存在。

# 12. Git / PR 规则

- `main` 受保护。
- 所有开发通过 feature branch + PR。
- Codex 只在当前 feature branch 工作。
- 一个 PR 尽量解决一个功能。
- 每个任务一个唯一 Owner，至少一个 Reviewer。
- shared contract breaking change 当天同步全员。
- API key 只通过当前进程环境注入，不写入项目文件或提交。
- `main` 必须保持可启动。

A 的分支示例：

```text
feat/a-schema
feat/a-agent-state
feat/a-agent-graph
feat/a-corrections
feat/a-validation
```

提交前至少检查：

```bash
git status
git diff
```

测试命令以仓库现有配置为准；先发现已有命令，再执行。

# 13. Codex 修改边界

未经明确任务授权：

- 不更换核心技术栈；
- 不引入第二套 ORM / Agent framework；
- 不引入向量数据库；
- 不实现 P1；
- 不大规模重命名共享字段；
- 不重构 B/C/D 目录；
- 不删除 fixture；
- 不改变已有 API contract；
- 不修改 Prompt 输出 Schema；
- 不新增“聪明但难验收”的自由式 multi-agent 逻辑。

优先：

> small diff + explicit contract + deterministic test + vertical slice。

# 14. A 的近期开发优先级

按以下顺序推进：

## A0 — Repository / Governance

- 建立或确认 monorepo；
- 建立 branch / PR 规则；
- 建立 ADR 目录；
- Git/PR 冲突演练。

## A1 — Domain Contract

冻结 Schema v0.1：

```text
SourceSpan
Character
Scene
DialogueLine
StoryStructure
ScreenplayBlock
ScreenplayScene
CanonicalScreenplay
Rolebook
CorrectionRule
ValidationIssue
```

## A2 — Agent Contract

实现：

```text
Phase
Task
AgentState
transition rules
REVIEW bypass
```

## A3 — Deterministic Core

实现：

```text
derive_rolebook()
validate_references()
validate_rolebook_consistency()
validate_evidence_integrity()
```

## A4 — Correction

实现：

```text
apply_correction()
get_affected_artifacts()
```

优先 Alias 与 Speaker correction。

## A5 — Integration

与 B/C/D 合并垂直切片：

```text
Golden Chapter
→ SourceSpan
→ StoryStructure
→ Human Review
→ One Canonical Screenplay Scene
```

# 15. 完成定义

成员 A 的第一阶段工作只有在以下条件同时满足时才算完成：

- Schema v0.1 可被 B/C/D 共同使用；
- Phase / Task 明确分离；
- `ANALYZE` 支持 REVIEW bypass；
- Golden fixture 能通过 Domain validation；
- Rolebook deterministic core 有单元测试；
- Alias / Speaker correction 至少一类可以确定性传播；
- 主分支能够跑通第一条垂直切片；
- `project_state.md` 与仓库真实状态一致。

任何“代码写了但没有 contract/test/integration”的任务仍视为未完成。

# 16. 当前并行工作阶段

当前 A/B/C/D 并行执行规则以 `notes/PARALLEL_WORKSTREAM_PLAN.md` 为准。核心约束：

- 当前 `codex/structure-extract-v02-experiment` 已冻结，只允许整理、离线验证、提交和推送可复现
  快照；不得继续改 Prompt、创建 v0.3、追加 Provider 调用或接入 runtime。
- A、C、D 从最新 `origin/main` 使用独立 worktree/branch；B 也从 main 开始，只读取冻结实验作为
  证据，不在实验分支继续调参。
- A 负责 A3 deterministic core、共享契约审查、合并排序与最终集成；B 只做 Prompt-only 可行性
  决策；C 只做 Provider/runtime 稳定性；D 只恢复前端工程链。
- 并行阶段只有 A 修改 `notes/project_state.md` 与 `notes/gptcontext.md`。B/C/D 分别把结果写入
  `notes/handoffs/b-prompt-feasibility.md`、`notes/handoffs/c-provider-runtime.md`、
  `notes/handoffs/d-frontend-recovery.md`，由 A 审查后吸收稳定结论。
- Domain、OpenAPI、Prompt I/O schema、核心对象外部表示和 Provider public interface 均属于 shared
  contract；任何变更必须先由 A 审查影响、兼容性、迁移和测试。
- 开发可以并行，合并必须受控。各分支只解决自己的风险，不借机跨 owner 重构。
- API key 只从当前进程环境读取，禁止进入 Git、文档、fixture、日志或 shell history。Provider
  自动测试默认使用 mock/fake；真实调用必须单独授权。
