# gptcontext.md

> 用途：给 GPT 提供稳定、长期的项目上下文。
> GPT 负责帮助成员 A 做架构决策、任务拆分、Codex 提示词、代码审查、风险判断和阶段规划。
> 动态进度读取 `project_state.md`；具体执行约束读取 `agent.md`。

# 1. 项目概述

项目名称：**小说转剧本 Agent**

定位：

> 面向小说作者、编剧、短剧团队与配音团队的 AI 剧本生产工作台。系统接收格式松散的小说文本，抽取角色、别名、场景、事件和台词等结构，再生成规范化完整剧本和角色本，并维护原文到剧本的可追溯映射。

课程目标强调：

- 系统完成度；
- 方法创新性；
- 可行性；
- 可展示/评估性；
- 报告中的分析、思考和迭代。

项目选择“具体场景下的 Agent”，重点体现：

- 状态化工作流；
- 类型化工具调用；
- Human-in-the-loop；
- 可追溯证据；
- 自动验证与局部修复；
- 后续 P1 的项目级记忆。

# 2. 当前产品故事

用户输入一章小说后：

1. 系统规范化文本并建立 `SourceSpan`；
2. AI 抽取角色、别名、场景、事件节拍和台词；
3. 对低置信度别名 / speaker 进入 Human Review；
4. 用户修正关键结构错误；
5. Agent 依据确认后的结构逐场改编；
6. 形成唯一规范源 `CanonicalScreenplay`；
7. 角色本从完整剧本确定性派生；
8. 每个剧本块保留原文证据；
9. Validator 检查引用、角色本一致性和证据完整性；
10. 可修复问题进入自动 `REPAIR`；
11. 导出 Markdown / Word。

# 3. P0 / P1 / P2

## P0 — 当前唯一开发目标

单章 3,000–10,000 汉字：

```text
txt/docx
→ SourceSpan
→ Character / Alias / Scene / Dialogue
→ Human Review
→ Canonical Screenplay
→ Rolebook
→ Evidence Mapping
→ Basic Validator / Automatic Target Repair
→ Markdown / Word
```

P0 采用 Local Canon / Correction Rules。

P0 重点创新：

1. **结构先确认再生成**；
2. **角色本确定性派生**；
3. **改编证据链**；
4. **人工修正传播**；
5. **Validator / Repair Loop**；
6. 可观察 Agent State / Tool execution。

## P1 — P0 稳定后

- 多章节；
- Project Memory；
- Character Knowledge Boundary；
- 跨章节 alias / relationship / fact / style；
- 用户主动局部重写；
- 更完整语义一致性；
- 多章节检索。

## P2 — 课程后续产品路线

- PDF / EPUB；
- 分集；
- 分镜；
- 短视频；
- 多人协作；
- 制作清单；
- 排练模式；
- 专业影视生产能力。

# 4. 当前 Agent 架构

采用：

> **单 Orchestrator + 类型化 Tool + 状态图 + Human Review + Validator/Repair**

工作流由代码控制，LLM 只负责语义判断和内容生成。

P0 Phase：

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

典型 Task：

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
VALIDATE_ROLEBOOK
VALIDATE_EVIDENCE
REPAIR_SCENE
EXPORT_MARKDOWN
EXPORT_DOCX
```

重要转移：

```text
ANALYZE
  ├── pending_review > 0 → REVIEW → ADAPT
  └── pending_review = 0 → ADAPT
```

`REPAIR` 属于 P0 自动目标修复。
用户主动要求“加强冲突、改写这段”等属于 P1 Local Rewrite。

# 5. 核心领域对象

## SourceSpan

表示可稳定追踪的小说源片段。

P0 重点字段：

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

同一对象只保留一个主键 `id`。

## Character

```text
id
canonical_name
aliases
role_type
traits
```

P0 只需要支撑单章角色规范化。

## Scene

```text
id
source_span_ids
location
time_of_day
cast_ids
summary
beats
boundary_reason
confidence
```

## DialogueLine

```text
id
scene_id
speaker_id
speaker_type
text
emotion
cue_before
source_span_ids
evidence_level
confidence
review_status
```

## CanonicalScreenplay

完整剧本是唯一规范化剧本源。

所有角色本必须引用它的：

```text
scene_id
line_id
text
```

## Rolebook

分为：

### Deterministic Core

- 场景顺序；
- scene_id；
- line_id；
- 本人台词；
- cue anchor。

### LLM Enrichment

- 本场摘要；
- 本场目标；
- 情绪；
- 对手提示。

软件门禁：

```text
line coverage = 100%
same line_id text consistency = 100%
```

## CorrectionRule

P0 优先：

```text
ALIAS_REMAP
REASSIGN_SPEAKER
```

Scene merge/split 属于 stretch。

# 6. Evidence 设计

剧本块必须：

```text
source_span_ids != []
```

或：

```text
transformation_type = ADDITION
rationale != empty
```

变换类型：

```text
QUOTE
PARAPHRASE
VISUALIZE
COMPRESS
ADDITION
```

Evidence 的作用：

1. 用户信任；
2. 错误定位；
3. 忠实性检查；
4. 原文—剧本 UI；
5. 实验评估。

# 7. 四人团队

## A — Tech Lead / Agent 与集成

负责人当前用户。

职责：

- Domain Schema；
- AgentState；
- Phase / Task；
- LangGraph graph；
- Correction propagation；
- deterministic validation；
- CI；
- 主分支集成；
- ADR；
- scope / milestone / risk；
- 课程技术材料。

## B — AI 与评测

- Prompt；
- character / alias / scene / dialogue AI；
- screenplay generation；
- semantic validation；
- Golden Dataset；
- annotation；
- evaluation；
- error analysis。

B 只调用 C 暴露的 Provider abstraction，不负责 API plumbing。

## C — Backend / Runtime

- txt/docx parser；
- DeepSeek ProviderAdapter；
- Pydantic JSON repair；
- FastAPI；
- SQLite；
- artifacts；
- llm call logging；
- token/cost；
- run management；
- Docker。

## D — Frontend / Demo / QA

- React；
- Import；
- Structure Review；
- Screenplay / Rolebook；
- Evidence compare；
- export UX；
- Playwright；
- demo script。

# 8. 四个共享契约

1. Domain Schema — A owner。
2. Golden Fixtures — B owner。
3. OpenAPI — C owner。
4. Prompt Contract — B owner。

GPT 在给出方案时必须检查：

> 这个建议会不会改变共享契约？

如会改变，需要明确列出 B/C/D 的同步动作。

# 9. 技术栈

```text
React + TypeScript + Vite + Ant Design
Python + FastAPI + Pydantic
LangGraph StateGraph
SQLite + versioned JSON
DeepSeek OpenAI-compatible API
python-docx
pytest + Vitest + Playwright
Docker Compose
```

P0 外部 API 推理，本地无需 GPU。

# 10. 工程原则

## Contract-first

先定义：

```text
schema
input
output
error
fixture
```

再写实现。

## Mock-first

D 可在 C 实现 API 前使用 fixture 开发 UI。

## Small-diff

Codex 每次只完成一个小任务。

## Deterministic where possible

以下尽量用代码：

```text
ID
reference validation
Rolebook derivation
correction propagation
Evidence integrity
schema validation
```

以下交给 LLM：

```text
隐式角色识别
复杂 alias resolution
scene semantic segmentation
ambiguous speaker attribution
script adaptation
semantic consistency
targeted repair
```

## Observable

每次 LLM 调用至少记录：

```text
model
prompt_version
input_hash
input_tokens
output_tokens
latency
phase
task
```

# 11. P0 工程收缩决策

以下能力不应阻塞 P0：

- SSE：可先轮询 `/runs/{id}`；
- 通用 dependency DAG：P0 使用固定映射；
- Schema migration：P1；
- Scene merge/split：stretch；
- expected_version + 409：stretch/P1；
- Idempotency-Key：stretch；
- TipTap：P1；
- 用户系统 / ownership：课程 Demo 不要求；
- 完整进程重启恢复：P0 先做到 stage artifact 可重跑；
- 历史 Schema migration fixture：P1。

GPT 在规划任务时优先保护这个范围。

# 12. P0 评测设计

## Baselines

### B0 — Direct Prompt

```text
Novel → Screenplay
```

### B1 — Structured Pipeline

```text
Novel → StoryStructure → Scene-by-scene Screenplay
```

### B2 — Agent

```text
B1
+ Human Review
+ Validator
+ Automatic Repair
```

P1 Project Memory 不进入 P0 baseline。

## AI Quality Metrics

- Character F1；
- Alias F1；
- Scene Boundary F1；
- Speaker Accuracy；
- Key Event Preservation；
- Evidence Coverage；
- 人工忠实性 / 可拍摄性 / 角色声音 / 节奏 / 角色本实用性。

## System Correctness Invariants

- Rolebook line coverage = 100%；
- Rolebook same-line text consistency = 100%；
- Correction propagation test pass = 100%；
- invalid IDs = 0；
- evidence reference validity = 100%。

AI 指标允许统计误差；确定性系统 invariant 必须通过测试。

# 13. GPT 与 Codex 的协作方式

GPT 负责：

1. 根据 `project_state.md` 判断下一步；
2. 把目标拆成一个 Codex 可执行任务；
3. 明确允许修改的目录；
4. 明确输入 / 输出 contract；
5. 明确 acceptance tests；
6. 审查 Codex diff / 日志；
7. 判断是否需要 ADR；
8. 更新下一阶段技术路线。

给 Codex 的任务应尽量使用：

```text
Context
Goal
Allowed files
Shared contracts
Implementation requirements
Tests
Do not touch
Completion report
```

避免：

> “把整个系统实现出来”。

# 14. GPT 做代码审查时关注

优先检查：

1. 有没有破坏 Domain Schema；
2. Phase / Task 是否混淆；
3. 是否误把 P1 功能塞进 P0；
4. 是否把 deterministic 问题交给 LLM；
5. 是否引入第二套数据模型；
6. 是否创建无必要框架；
7. 是否缺测试；
8. 是否没有 SourceSpan provenance；
9. Rolebook 是否独立重新生成台词；
10. Correction 是否真正传播；
11. 是否修改了其他 Owner 模块；
12. 是否与 `project_state.md` 状态一致。

# 15. 当前最重要的工程目标

短期唯一目标：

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

该垂直切片同时验证：

- Schema；
- parser；
- Provider；
- Prompt；
- Agent State；
- Human Review；
- correction；
- API；
- UI contract；
- 最小生成链路。

在它跑通以前，不扩展多章节 Memory、复杂 UI 或生产级基础设施。

# 16. 已验证的实现基线（2026-09-04）

正式仓库已接入，A1/A1.1/A1.2 Domain Contract revision v0.1.2 已合并 main 并持续通过回归；
additive v0.1.3 增加 canonical `Task.EXTRACT_STRUCTURE`，不改变 artifact JSON shape。
动态进度、branch、commit、PR 和 blocker 仍以 `project_state.md` 为唯一来源；本节只记录
后续 GPT/Codex 必须遵守的稳定实现事实。

## 16.1 当前仓库结构

```text
packages/domain/       # Domain Contract revision v0.1.3
packages/agent/        # A2 Agent Runtime Contract v0.1
packages/infra/        # C-owned parser and ProviderAdapter runtime foundation
packages/storage/      # C-owned SQLite and versioned artifact storage foundation
apps/api/              # C-owned FastAPI skeleton
tests/domain/          # Domain contract tests
tests/agent/           # A2 runtime contract and transition tests
tests/test_*.py        # C runtime/API/storage regression tests
docs/adr/              # ADR 入口
.github/               # PR checklist
pyproject.toml         # Python、pytest、ruff 配置
README.md              # 开发与 main workflow 说明
notes/                 # 项目上下文与设计文档
```

`notes/` 的文档优先级与用途由 `notes/README.md` 统一索引。当前工程设计基线为
`小说转剧本Agent_工程设计文档_v1.4.md`；v1.3 是上一版基线，v1.1/v1.2 只用于历史追溯。

尚未在 `main` 集成或验证：

```text
apps/web/
CI
```

C-owned parser、ProviderAdapter、SQLite/artifact storage、agent_runs skeleton 与 FastAPI skeleton
已进入 `main` 并通过 runtime/API/storage tests。A2 `AgentState` / `RunStatus` 共享边界和 C 的
persistence/FastAPI alignment 均已合并 main。A 因 C 暂时不可投入而临时修复 SQLite
compatibility blocker；main regression 完成后，长期 storage/API ownership 已返回 C。

正式 source of truth：

```text
GitHub: https://github.com/Thereleaves/Novel-to-Screenplay-Agent
Local: /labmount/users/202400390026/projects/Novel-to-Screenplay-Agent
Default branch: main
```

临时目录 `/labmount/users/202400390026/projects/novel_to_srceenplay` 只保留迁移前成果，
不再作为正式开发仓库，也不得在其中执行 `git init`。

## 16.2 Domain Schema v0.1.3

共享 Python contract 从以下入口导入：

```python
from packages.domain import SourceSpan, StoryStructure, CanonicalScreenplay
```

实现采用 Pydantic v2，未知字段默认拒绝。当前项目依赖范围：

```text
pydantic >=2.10,<3
```

v0.1.3 保留 v0.1.2 的全部 artifact contract，并增加一个 additive runtime Task：

- `Task.EXTRACT_STRUCTURE = "EXTRACT_STRUCTURE"` 表示 P0 单次 monolithic structure extraction；
- 该枚举扩展不增加 Phase，不改变任何 Pydantic artifact 字段。

从 v0.1 延续且在 v0.1.3 保持的决策：

- `SourceSpan` 只有 `id` 一个主键，并校验
  `src:{document_id}:{chapter_index}:{paragraph_index}`；
- `ScreenplayBlock` 统一使用 `id`，不并存 `block_id`；
- confidence 字段校验 `[0, 1]`；
- 无 `source_span_ids` 的 block 必须是 `ADDITION` 且提供非空 rationale；
- `CanonicalScreenplay` 使用 `schema_version = "0.1"`，仍是唯一剧本 source of truth；
- Rolebook 显式拆分 deterministic core 与 LLM enrichment；
- Rolebook core 的 `line_ids` 必须与本人台词引用顺序一致；同一 Rolebook 内相同
  `line_id` 的文本必须一致；
- 跨 `CanonicalScreenplay` 的 Rolebook 100% line coverage 属于后续 A3 deterministic
  validator，不由独立 schema 假装保证；
- `CorrectionRule` 的 P0 类型仅开放 `ALIAS_REMAP` 与 `REASSIGN_SPEAKER`，v0.1.1 已将
  对应 payload 收敛为 typed discriminated union；
- `ScreenplayBlock.block_type == DIALOGUE` 时 `speaker_id` 必须非空；v0.1.2 不新增字段，
  只收紧已有字段的不变量；
- `Phase` 与 `Task` 是两个独立 enum，并由 A2 runtime state 和确定性 transition helper 直接复用。

版本语义必须区分：

```text
Domain Contract revision = v0.1.3
Artifact JSON schema_version = "0.1"
Artifact revision = version
```

Domain Contract revision 表示当前开发与 review 的共享契约修订。artifact
`schema_version = "0.1"` 表示 P0 第一代对外/持久化 JSON shape family；artifact `version`
表示同一产物的修订序号。A1.1/A1.2 发生在首个正式 contract merge 前，因此此次
refinement 不自动改变 artifact schema_version。未来 contract revision 是否同时升级
artifact schema_version，取决于是否需要兼容已发布或持久化的旧产物。
P0 不建立 migration framework。

## 16.3 当前验证入口

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
.venv/bin/python -m pytest
.venv/bin/python -m ruff check .
```

加入 A2 后的 main 基线已通过全量回归；A2 专属 tests 为 38 passed，Domain Contract tests
包含在全量回归中。C runtime-alignment compatibility fix 也已通过 fresh/legacy SQLite、完整
pytest、Ruff、compileall 和 dependency checks；具体分支与最新计数以 `project_state.md` 为准。

## 16.4 后续共享契约使用要求

- B 的 Prompt output 与 golden fixture 必须通过 `packages.domain` validation；
- C 的 FastAPI request/response 应直接复用这些 Pydantic models，不复制第二套定义；
- D 应通过 C 的 OpenAPI 生成 TypeScript 类型，不手写第二套 Domain models；
- v0.1.3 后续 breaking change 必须同步列出 B/C/D 影响，并更新 fixture、API contract 与前端类型；
- 在 A3 前，不得把 Rolebook 跨产物 coverage 声明为已实现。

## 16.5 Notes 文档治理

- `agent.md`、`gptcontext.md`、`project_state.md` 依次作为执行约束、稳定上下文和动态状态；
- 工程设计文档 v1.4 是当前 P0 Agent Runtime Contract 基线，v1.3 是上一版基线，
  v1.1/v1.2 是历史版本；
- `分工及重要事项.md` 是团队分工补充，不得覆盖正式共享契约；
- 文档若与仓库实现不一致，以 `project_state.md` 中经过验证的事实为准，并安排后续修正；
- 更新历史设计文件时保留版本，不直接覆盖或伪装为已实现状态。

## 16.6 A1.1/A1.2 P0 Contract Closure 与 v0.1.3 Additive Task

Domain Schema v0.1.2 收敛以下稳定共享决策，v0.1.3 只追加
`Task.EXTRACT_STRUCTURE` 并保持这些决策不变：

- `SourceSpan.id` 仍由 C parser 按 `src:{document_id}:{chapter_index}:{paragraph_index}`
  确定性生成；
- Character、Scene、DialogueLine、ScreenplayBlock、Rolebook 与 CorrectionRule 的最终 ID
  由 application deterministic layer 通过 `packages.domain` helper 分配，ordinal 至少四位补零；
- raw LLM result 只承担语义候选，不拥有 final canonical ID authority；进入 shared Domain
  Model 前必须经过 deterministic normalization / ID assignment；
- CorrectionRule 是以 `type` 为 discriminator 的 typed union，分别使用
  `AliasRemapPayload` 与 `ReassignSpeakerPayload`；
- `StoryStructure`、`CanonicalScreenplay`、`Rolebook`、`ValidationReport` 顶层携带
  `schema_version = "0.1"`；schema version 与 artifact revision `version` 含义不同；
- `speaker_type == CHARACTER` 时 `speaker_id` 必须非空；不额外禁止 INNER_VOICE 引用人物；
- `ScreenplayBlock.block_type == DIALOGUE` 时 `speaker_id` 必须非空；ACTION、TRANSITION、
  HEADING 不受该条件限制；
- `NormalizedDocument` 在 P0 是 C parser/infra 私有类型，对共享层输出 `list[SourceSpan]`；
  P0 不建立 shared Chapter model，P1 多章节时再评估；
- `AgentState` 是内部 persistent runtime state；`AgentError` 表示 runtime/tool/workflow failure；
  外部直接使用更小的 `RunStatus` 投影，不创建空壳 `RunEnvelope`；
- B 已完成 `notes/contracts/ai_semantic_contract_matrix.md`；除既有
  `ScreenplayBlock.speaker_id` 条件不变量外，没有要求新增 P0 字段。未来新增字段仍必须由 B
  标为 `P0_REQUIRED` 并经 A/B/C 确认。

CorrectionRule refinement 与 ScreenplayBlock invariant refinement 已随 Domain Contract v0.1.2 合并到
`main`。B fixture、C OpenAPI 和 D generated types 仍必须遵守该共享契约。A2 runtime contract
与 C 的 run persistence/API alignment 均已合并 main；A4-min 也已在不改变 Domain contract 的
前提下合并。

## 16.7 C Feedback Audit 与并行依赖边界（2026-09-06）

C runtime 已按真实仓库审计：

- AgentState 与 RunStatus 的 internal/external 边界已经实现；exact schema、Phase/Task
  integration、transition helpers 和 REVIEW bypass 均由 `packages.agent` 提供；
- `pyproject.toml` 已包含 `packages*` 与 `apps*`，editable install 已验证，状态为
  `IMPLEMENTED_VERIFIED`；C 可保留 `apps/api`；
- `NormalizedDocument` 是 C 在 `packages/infra/parsing.py` 维护的 P0 私有 parser 类型；
- `Chapter` 在 P0 同样由 C 私有维护，shared model 延后到 P1 多章节阶段重新评估；
- A1.1 不需要新增 Domain 内容，也没有 runtime contract change。

C-owned parser、SourceSpan generation、ProviderAdapter、基础 storage 与 `apps/api` skeleton 已集成
到 `main`。`POST /api/projects/{project_id}/runs/analyze` 和 `GET /api/runs/{run_id}` 已合并并
直接返回 `RunStatus`。P0 persistence 保留物理 `stage` 兼容已有 SQLite，完整 Phase/Task state
存在 checkpoint；B 的 Golden Chapter、标注、Prompt contracts 与 StoryStructure fixture 已通过
PR #9 进入 main。

A1.1/A1.2 已合并且 main regression 已通过。A2 当时保持独立范围，没有夹带 A3 validator、
A4 correction propagation、LangGraph 或 C/D owner code；A4-min 后续通过独立 PR #12 合并。

# 17. 下一阶段决策检查点

当前 branch、commit、PR、review、merge 与 blocker 状态统一读取 `project_state.md`；本文件
不保存易过期的 SHA 或 PR 状态。

在与 GPT 商讨下一步时，必须先确认：

1. A4-min correction 已通过 PR #12 合并；后续工作是否继续复用该 deterministic contract；
2. runtime persistence 是否继续遵守 ADR-014 的 P0 physical-schema compatibility；
3. B Batch 1 已通过 PR #9 合并并被 VS-0 消费；VS-1 pause response 与 candidate normalization
   是否已排期；
4. D 的独立 frontend 修复是否通过重新审计，并改用 C 生成的 OpenAPI 类型。

A2 Agent Runtime Contract、C runtime alignment、A4-min correction、B Batch 1 和 fixture-driven
VS-0 均已合并 main。VS-0 已证明真实 parser、Golden StoryStructure、Human Review
confirmation/correction 与 REVIEW → ADAPT 的确定性集成；test-only ScreenplayScene 只用于
验证 Domain/evidence 边界，不等于真实剧本生成。B 的即时交付清单见
`notes/requirements/B_P0_AI_DELIVERABLES.md`。rights-safe 替换属于公开/课程发布前风险，
schema-valid screenplay pause response 保留为 VS-1 follow-up。PR #13 已合并 main；
`MAX_SOURCE_HANZI` 现在是 source Hanzi 上限的唯一环境配置键，并已通过主线回归。D 已有
partial frontend foundation，但增量复审
确认 clean install、production build、Vitest、Playwright、Domain mock 和 Agent runtime mock
仍未达到 merge gate；D 继续独立修复且尚未合并，不阻塞 A2。动态 SHA 与逐项证据见
`project_state.md` 和 `notes/reviews/D_FRONTEND_PR5_DELTA_REAUDIT.md`。

不得因为 A2、A4-min 或 fixture-driven VS-0 已完成，就自动声称 A3 validator、full A5、真实
ADAPT、React 或 P1 工作已完成。

# 18. A2 Agent Runtime Contract v0.1

A2 的稳定事实：

- `AgentState` 是严格 Pydantic v2 内部状态，只保存 JSON-serializable runtime business data；
- `AgentError` 与 Domain `ValidationIssue` 分离；
- canonical lifecycle 是 `PENDING / RUNNING / WAITING_REVIEW / COMPLETED / FAILED`；
- `RunStatus` 是 external API projection，包含 progress hint，不增加 `RunEnvelope`；
- `Phase`、`Task`、`ValidationIssue` 直接复用 `packages.domain`；
- P0 `structure_extract@v0.1` 映射为 `Phase.ANALYZE / Task.EXTRACT_STRUCTURE`，一次模型调用只
  计一个 task；细粒度 structure tasks 保留但不得对同一次调用重复计账；
- review 唯一由 `bool(pending_review_ids)` 决定，REVIEW 可在清空后 bypass 到 ADAPT；
- VERIFY 使用显式 `has_repairable_issues` signal 选择 REPAIR 或 EXPORT；
- EXPORT phase 不自动等于 COMPLETED；completion/failure 是显式 lifecycle；
- `to_run_status()` 确定性投影 lifecycle、review、result artifact 和 latest error；
- `POST /api/projects/{project_id}/runs/analyze` 与 `GET /api/runs/{run_id}` 在 C runtime
  alignment 中直接返回 `RunStatus`，StoryStructure 由独立 structure/artifact endpoint 获取；
- C 负责 persistence/FastAPI adapter；D 后续消费 C 的 OpenAPI generated types；
- B Golden Chapter、expected structure、10 个标注和三份 v0.1 Prompt Contract 修订版
  已通过 PR #9 合并；Golden/StoryStructure 已作为 VS-0 输入重新通过 parser、Domain 与引用验证。
  rights-safe 替换和暂停响应契约分别作为发布前风险与 VS-1 follow-up。

# 19. P0 Runtime Persistence Compatibility

- A2 已合并 main；本次 compatibility fix 不改变 `AgentState`、`RunStatus`、
  `RunLifecycleStatus` 或 Phase/Task canonical contract。
- P0 物理 `agent_runs` 表保留 legacy `stage`，其值只映射 `AgentState.phase.value`。
- 完整状态以 `AgentState` JSON 存在 `checkpoint`，Task 在 P0 只存在 checkpoint 中。
- P0 不引入 migration framework；未来物理 `phase/task` normalization 属于 C 的独立提案。
- A 因 C 暂时不可投入且主线被阻断而执行一次 cross-owner emergency fix；PR #7 合并并通过
  main regression 后，storage/API ownership 已返回 C。
- 跨 owner 原因、技术债和后续责任见
  `notes/handoffs/C_RUNTIME_ALIGNMENT_FOLLOWUP.md`；持久决策见 ADR-014。

# 20. A4-min Correction Runtime

- A4-min 已通过 PR #12 合并到 main，并在后续主线基线中完成回归验证。
- P0 correction 直接复用 Domain `CorrectionRule` typed union，只支持 `ALIAS_REMAP` 与
  `REASSIGN_SPEAKER`。
- `apply_correction()` 以 deep-copy 方式返回新的 `StoryStructure`；不调用 LLM、数据库、API、
  filesystem、时间或随机数。
- alias remap 只移动/补充指定 alias，不改变 Character ID、canonical name、Scene、Dialogue 或
  SourceSpan provenance。
- speaker reassignment 只修改目标 DialogueLine 的 `speaker_id`/`speaker_type`，保留 line ID、
  text、evidence、confidence 和其他 dialogue。
- `record_correction_resolution()` 只移除指定 pending review 并去重记录 correction rule ID，
  不自行修改 phase 或 lifecycle。
- REVIEW 只有在所有 `pending_review_ids` 清空后才由既有 `next_phase()` 前进到 ADAPT。
- `get_affected_artifacts()` 使用固定 P0 mapping，只返回已物化的 screenplay 和 rolebooks，顺序
  稳定且去重；它不删除或重写 storage。
- 通用 artifact dependency DAG、实际 invalidation/re-run 和 A5 integration 继续 deferred。

# 21. VS-0 Fixture-driven Vertical Slice

VS-0 是确定性的 fixture integration milestone，不是生产级或真实模型 vertical slice：

```text
Golden Chapter
  → real C parse_text() / exact 219 SourceSpans
  → B expected StoryStructure (12 Characters / 4 Scenes / 173 Dialogues)
  → AgentState REVIEW / ATTRIBUTE_DIALOGUE
  → 3 actual PENDING reviews
  → 1 confirmation + 2 REASSIGN_SPEAKER corrections
  → pending reviews cleared
  → REVIEW → ADAPT
  → test-only ScreenplayScene Domain/evidence validation
```

稳定事实：

- parser 输出与 Golden `source_spans.json` 精确匹配，ID 唯一；
- StoryStructure 由现有 Domain model 校验，fixture 内引用合法；
- pending review 从 fixture 动态发现，不把 review IDs 写死为运行前提；
- confirmation 不伪造内容 mutation，两条 speaker correction 复用 A4-min
  `ReassignSpeakerCorrectionRule`、`apply_correction()` 与 `record_correction_resolution()`；
- 最后一个 review 清空后，既有 `next_phase()` 返回 `ADAPT`；
- test-only `ScreenplayScene` 含 11 个 block，仅验证 Domain shape、speaker invariant 与
  SourceSpan evidence；它明确标记 `real_model_output=false` 和
  `real_adapt_generation=PENDING`；
- VS-0 不调用 LLM、Provider API、业务 API 或数据库，也不修改 B Golden/Prompt/Eval fixture、
  Domain、C production 或 D frontend；
- `alternative_speakers` 只属于 raw/review metadata，不是 canonical `DialogueLine` 字段；
- VS-0 当时未实现 candidate normalization；A5.1a 与 A5.1b 后续已合并 main，并由 Golden
  mechanics 与 A4 bridge 验证。VS1A Provider orchestration 已实现并通过 recording-fake 回归，
  但真实 Provider 因凭据缺失尚未验证；真实 `adapt_scene`、VS1B 与 A3 仍未实现。

# 22. PR #13 Runtime Fixes

PR #13 已合并 main 并完成 post-merge regression。稳定事实：

- prompt template 的 `prompt_version` 必须沿 provider/request boundary 传递并持久化；
- provider 返回的 `extra_forbidden` 只在 adapter 局部剥离，不修改 Domain contract；
- source 长度配置只使用 `MAX_SOURCE_HANZI`，映射 `Settings.max_source_hanzi`，限制逻辑按
  `count_hanzi()` 计数；不得恢复旧环境键 fallback；
- 纯数字标题的 parser 行为是已记录、已测试的当前限制，不在 PR #13 或 VS-0 中扩展；
- VS-0 已在包含这些修复的 main 上通过 final gate，并已合并 main。

# 23. Issue #10 Shared Task Contract

P0 structure extraction 的稳定 runtime 语义：

```text
SourceSpan[]
  → structure_extract@v0.1
  → phase = ANALYZE
  → task = EXTRACT_STRUCTURE
  → raw semantic structure candidate
  → deterministic structure-core normalization（A5.1a，已合并 main）
  → deterministic dialogue normalization / assembly（A5.1b，已合并 main）
  → StoryStructure
  → REVIEW or ADAPT
```

- 一次 Provider 调用只记录一个 `EXTRACT_STRUCTURE` task，并使用
  `prompt_version = structure_extract@v0.1`；本轮不实现 Provider 调用；
- `RESOLVE_CHARACTERS`、`SPLIT_SCENES`、`ATTRIBUTE_DIALOGUE` 继续作为 fine-grained、future 或
  alternative pipeline tasks，不删除，也不与同一次 monolithic 调用重复记录 latency、token、
  cost 或 retry；
- `Task` 继续由 `packages.domain` 单点定义；AgentState、RunStatus、checkpoint JSON 与 OpenAPI
  直接复用该 enum，不维护第二套 API 枚举，不增加数据库列；
- `alternative_speakers` 是 raw/review-only metadata，规范化前可供 review/eval 使用，进入
  canonical `DialogueLine` 前必须剥离；canonical ambiguity 由 review status 与 pending review
  workflow 表达；
- Domain Contract revision 为 v0.1.3；`StoryStructure`、`CanonicalScreenplay`、`Rolebook` 和
  `ValidationReport` 的 artifact `schema_version` 继续是 `"0.1"`，无需 migration；
- PR #16 已合并 Issue #10；PR #17 已合并 B structure/dialogue/cast/alias contract closure，
  状态为 `PR17_MERGED_MAIN_VERIFIED / B_CONTRACT_COMPLETE`。
- A5.1a 与 A5.1b 已合并 main 并完成回归；B 的 `structure_extract@v0.1` 与
  `dialogue_attribute@v0.1` runtime assets 已合并 main 且为 `APPROVED_FOR_RUNTIME`，
  `PROMPT_RUNTIME_ASSET_MISSING` 已解除。
- VS1A 已实现最小 Provider orchestration、S0/S1/FULL recording-fake 验证、失败传播、完整
  Scene spans/cast hard gate、call trace 和 REVIEW/ADAPT 路由；真实 Provider 因凭据缺失尚未验证。

# 24. A5.1a Deterministic Structure-Core Normalization

A5.1a 的稳定边界：

```text
strict RawStoryStructure + exact SourceSpan[] + project/chapter context
  → validate raw shape and SourceSpan references
  → normalized-whitespace alias ownership scan
  → ALIAS_CONFLICT detection and filtering
  → deterministic Character / Scene IDs
  → exact cast lookup
  → StoryStructure(characters, scenes, dialogues=[])
  + unresolved / pending_review_ids
```

- raw models 属于 `packages.agent` adapter boundary，不增加或修改 shared Domain schema；所有
  canonical ID 复用 `packages.domain.ids`，相同输入与 context 产生相同顺序和 ID。
- whitespace normalization 仅为 `" ".join(value.split())`；不做大小写、拼音、编辑距离、
  embedding、Unicode fuzzy 或 LLM merge。
- alias ownership scan 和 conflict filter 必须发生在 canonical `Character.aliases`
  materialization 前。multi-owner 或显式 `ALIAS_CONFLICT` alias 不进入任何 canonical aliases，
  冲突事实保留用于 review。
- RawCharacter confidence/evidence 与 RawScene evidence 被剥离；Scene confidence 保留。场景边界
  必须连续、互不重叠并覆盖全部输入 span；unknown/stale span hard fail。
- cast 只按 canonical name 或过滤后的 unique alias 做 normalized exact lookup；unknown mention
  被丢弃并形成 `ENTITY_UNSURE`，conflict mention 不任意绑定，相关 Scene 进入 pending review。
- normalizer 不修改 raw input、不推进 AgentState lifecycle、不访问 storage/API/network、不调用
  Provider/LLM，也不创建 DialogueLine。
- 现有 B Golden 的 structure core 验证为 12 Characters、4 Scenes、canonical IDs/cast_ids 精确
  一致、`老板娘` canonical alias owners = 0、invalid refs = 0；Golden 文件未修改。
- A5.1a 已合并 main；其输出的 Character、Scene 与 cast 是 A5.1b 唯一 canonical authority。

# 25. A5.1b Deterministic Dialogue Normalization

A5.1b 的稳定边界：

```text
per-scene RawDialogueSet + canonical Scene/Characters + exact SourceSpan[]
  → strict raw validation
  → current-Scene SourceSpan boundary validation
  → speaker/cast policy validation
  → earliest SourceSpan rank + raw-order tie-break
  → deterministic DialogueLine IDs
  → canonical DialogueLine[] + final-ID pending_review_ids
  → assemble onto unchanged A5.1a Character/Scene core
  → StoryStructure
```

- Scene 关联只来自调用上下文；raw 不携带 canonical line ID、scene ID 或第二套 Scene authority。
- `CHARACTER` 必须使用当前 `Scene.cast_ids` 中的 canonical Character ID；`UNKNOWN` 必须为
  `speaker_id=null` 并进入 PENDING；`NARRATOR`/`INNER_VOICE` 必须为 null 且 NOT_REQUIRED。
- 所有 dialogue evidence 必须存在、按 source 顺序排列，且属于当前 Scene；unknown、stale 或
  cross-scene SourceSpan 都 hard fail，不静默修复或扩大 evidence。
- Dialogue ID 复用 `packages.domain.ids.make_dialogue_line_id()`；pending review identity 始终是
  最终 canonical line ID，可直接交给 A4 `REASSIGN_SPEAKER`。
- `reasoning`、`alternative_speakers`、`review_reason` 只保留在 adapter-local review payload，
  不进入 shared Domain `DialogueLine`；emotion、cue、evidence level、confidence 按同义字段映射。
- assembly 只附加 DialogueLine，不重建 Character/Scene、不改 cast、不解析 alias；A5.1b → A4
  speaker correction → pending 清空 → ADAPT 的纯确定性 bridge 已验证。
- 全流程无 LLM、Provider、HTTP、DB、filesystem mutation、时间或随机数；相同输入产生相同 JSON。
- A5.1b 当前为 `MERGED_MAIN_VERIFIED`，A5.1 deterministic normalization 已完成。其后最小
  VS1A orchestration 复用 `LLMProvider`、B runtime builders、A5.1a/A5.1b 和既有 transition
  helpers；不引入第二套 Prompt、Domain 或 workflow framework。

# 26. VS1A Real Structure Pipeline

VS1A 的稳定边界：

```text
SourceSpan[]
  → structure_extract runtime → Provider.generate_json(EXTRACT_STRUCTURE)
  → RawStoryStructure → A5.1a
  → for each canonical Scene:
      full Scene cast + full Scene SourceSpans
      → dialogue_attribute runtime → Provider.generate_json(ATTRIBUTE_DIALOGUE)
      → RawDialogueSet → A5.1b
  → assemble_story_structure
  → stable pending_review_ids
  → needs_review / next_phase → REVIEW or ADAPT
```

- 核心入口接受 `LLMProvider` dependency injection，不硬编码 DeepSeek；测试使用只存在于 test
  module 的 recording fake，runtime runner 使用 C 的现有 `DeepSeekProvider` 与 `Settings`。
- 模式冻结为 structure、one-scene、full；one-scene 稳定选择第一个 `cast_ids >= 2` 的 Scene，
  否则第一个 Scene；full 的调用数为一次 structure 加实际 Scene 数量次 dialogue，不写死 4。
- A orchestration 按 `Scene.source_span_ids` 精确恢复完整 spans，并要求 cast 与
  `Scene.cast_ids` 一一对应；缺失、重复或未知引用 hard fail，不做 fuzzy/fallback/silent repair。
- Provider/raw/A5.1a/A5.1b 任一失败均 fail-fast；坏 Scene 后续调用不会继续，也不会跳过坏 Scene
  拼装 StoryStructure。
- call trace 只消费 Provider 实际日志；未暴露的 model/latency/token/repaired/retry 数据记为
  `None`，不估算。raw model response、完整原文和 API key 不写日志或提交。
- structure pending 先于按 Scene 顺序产生的 dialogue pending，稳定去重后写入 AgentState；最终
  路由只复用 `needs_review()` 与 `next_phase()`。VS1A 到 ADAPT gate 即停止，不调用 ADAPT_SCENE。
- VS1A 已通过独立只读审计：最小 orchestration、test-only Recording Fake、canonical Scene
  驱动的动态 `1 + N` 调用、完整 Scene spans/cast、fail-fast、canonical transition routing 与
  no-screenplay boundary 均验证通过；focused、Agent、integration、full regression 及 synthetic
  merge 均通过。
- VS1A 已通过 PR #21 合并到 `main@8001ad4`。SDU 直连、凭据和正式模型
  `SDU-AI/DeepSeek-V4-Flash` 的最小请求均已验证，但完整 STRUCTURE 在 300 秒内超时；因此 real
  gate 为 `PRECHECK_PASS / STRUCTURE_FAIL / ONE_SCENE_NOT_RUN / FULL_NOT_RUN`，尚未进入 Human
  Review/A4。
- DeepSeek Official 对相同真实 STRUCTURE 输入可完成 Raw validation 与 normalization，但 v0.1
  单样本的 Character/Alias/Scene 三项冻结质量 gate 全部失败。`structure_extract@v0.2` 仅是本地
  Prompt 实验，改善 Alias/Scene、Character 退化，三项 gate 仍未通过，未接入 VS1A。
- 安全、可重复、固定参数的 Prompt A/B 评估器已完成离线实现与验证；Official 同参数 v0.1/v0.2
  各三次 A/B 已执行。v0.1 quality runs=0/3；v0.2 quality runs=2/3，Character/Alias gate 失败、
  Scene gate 通过，且 normalization 不稳定。evaluator 已增加固定 allowlist failure code 与截断聚合
  统计；历史 raw response 已丢弃，不能追溯历史 ValueError。后续单次 v0.1 受控诊断已得到
  `ALIAS_CONFLICT_CANDIDATE_INVALID`，安全子分类为 unique=1、zero-match=1、multi-match=0。
  离线契约审计确认：Raw schema/v0.1 Prompt 未完整表达 candidate 必须唯一对应已输出
  RawCharacter，而 normalizer 把它作为 hard gate。隔离的 v0.2 Prompt 已补充 exact
  `characters[].mention` grounding 与输出前唯一 owner/不同实体自检。其单次 Official diagnostic
  Raw VALID、normalization PASS，但 alias conflicts=0，故 candidate 路径未覆盖、结论不确定。
  evaluator 随后改为对所有 Raw VALID 结果输出纯计数，并增加 `diagnostic-only` allowlist stdout。
  conflict-recall guard 的下一次单次诊断输出 1 个 conflict、2 个 candidates，但以 unique=1、
  multi-match=1 触发 `ALIAS_CONFLICT_CANDIDATE_INVALID`。因此 v0.2 已离线加入与 normalizer 等价的
  mention+aliases owner-table 预检，要求每个 candidate 的 `owner_count == 1`。该版本的单次 Official
  diagnostic 使用 SHA-256 `bd68892a48d5c2f75429b9c4125fe3e1c82142d930112cb93bc8629a21d97469`：
  Raw VALID、normalization PASS，但 conflicts=0，按预设规则判定 `CONFLICT_RECALL_FAIL` 和 gate
  FAIL。v0.2 已冻结，不再追加 Prompt 规则、Provider 调用或三次质量复测；唯一下一步是离线评估
  Prompt-only 路线是否仍可行。v0.1、schema/normalizer 未变，也没有创建 v0.3；质量 gate 稳定通过
  前不得推进 ONE_SCENE/FULL 或 VS1B；A3 deterministic core 与该 Prompt gate 解耦，可在独立
  worktree 从最新 main 并行推进。

# 27. 当前并行推进策略（2026-09-20）

structure Prompt v0.2 已冻结，但其 Prompt-only 可行性结论不再阻塞其他工程路径。当前工作拆为四条
相互隔离的工作流：

- A：从最新 main 实现 A3 deterministic core，并担任 shared contract 与最终集成 owner；
- B：离线评估 Prompt-only 路线，输出明确继续/停止决策，不创建 v0.3；
- C：稳定 Provider/runtime 的输出上限、thinking/response format、streaming 和安全观测；
- D：恢复前端 lockfile、install、build、Vitest、Playwright 和 OpenAPI 类型链。

长期治理规则：开发使用独立 branch/worktree；只有 A 修改 `project_state.md` 与 `gptcontext.md`，
B/C/D 通过各自 `notes/handoffs/` 文件交付结果。Domain、OpenAPI、Prompt input/output schema、核心
对象外部表示和 Provider public interface 的任何变更都先进入 A contract review。完整执行细则见
`notes/PARALLEL_WORKSTREAM_PLAN.md`。

# 28. 并行批次冻结结论（2026-09-20）

首轮 A/B/C/D 并行批次已发布为四个独立远端分支，但尚未合并 main：

- A3 deterministic core 已实现 Rolebook 确定性派生与 reference/evidence/consistency validators；
- B 基于冻结证据作出 `STOP_PROMPT_ONLY` 决策，v0.2 不再继续规则累积或 Provider 调用；
- C 已在不改变 `LLMProvider` 协议签名的前提下增加 output cap、length fail-closed、structured output、
  thinking/reasoning、streaming 与安全观测；新增构造选项和异常导出仍需 A public-interface audit；
- D 已恢复独立 `apps/web` 的 lockfile/install/build/Vitest/Playwright/OpenAPI type generation；UI 仍是
  mock-backed，真实集成等待 structure/screenplay/rolebook/export API contract。

对应 SHA、测试和 blocker 以 `project_state.md` 与各 `notes/handoffs/` 为准。main 仍为
`8001ad4`；冻结状态不表示已通过 PR review 或主线集成。
