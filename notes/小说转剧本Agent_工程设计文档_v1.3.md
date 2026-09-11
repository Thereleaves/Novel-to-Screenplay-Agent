# 小说转剧本 Agent

## 工程设计文档

**AI PRACTICE PROJECT · ENGINEERING BASELINE**

面向小说 IP 改编的结构化、可追溯、可修正剧本生产工作台

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><p><strong>工程结论</strong></p>
<p>课程版本采用单 Orchestrator + 类型化工具的状态图 Agent。核心闭环覆盖小说解析、角色与别名识别、场景拆分、台词归属、完整剧本、角色本、原文证据链、人工修正和下游重算。第一阶段以单章小说为稳定演示单元。</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

| **文档项**    | **内容**                                             |
|---------------|------------------------------------------------------|
| 版本          | v1.3 · P0 Contract Closure Baseline                  |
| 日期          | 2026-09-05                                           |
| 最近澄清      | 2026-09-06 · B blocking invariant fix                |
| 课程          | 人工智能应用实践（2026 秋）                          |
| 项目组        | 四人课程项目组（正式组名待填）                       |
| 负责人 / 成员 | 成员 A（项目负责人）/ 成员 B、C、D（姓名待填）       |
| 文档用途      | 组内开发基线、开题材料底稿、中期 Demo 与结题验收依据 |

## 版本边界

本版本重点冻结跨成员共享契约：ID、schema version、correction payload、speaker
invariant，并将 AgentState/RunStatus 纳入 A2 下一阶段接口冻结。

| **层级**    | **交付范围**                                                                        | **定位**            |
|-------------|-------------------------------------------------------------------------------------|---------------------|
| P0 课程 MVP | 单章 txt/docx；结构解析；别名/说话人确认；完整剧本；主要角色本；证据链；自动目标修复；Markdown/Word 导出 | 第 9–10 周稳定 Demo |
| P1 质量增强 | 多章节；项目级记忆；角色知识边界；用户触发局部重写；场景 merge/split；更完整的一致性与版本能力 | 结题质量与创新展示  |
| P2 产品路线 | PDF/EPUB；分集器；分镜；短视频；协作；制作清单；排练模式                            | 课程后续扩展        |

## v1.3 变更摘要

- 冻结非 SourceSpan canonical entity ID 的命名、zero-padding 与 deterministic application ownership。
- 将 P0 CorrectionRule 收敛为 `AliasRemapPayload` / `ReassignSpeakerPayload` 判别联合。
- 统一顶层 artifact 的 `schema_version = "0.1"`，并与 artifact revision `version` 分离。
- 增加 `speaker_type == CHARACTER → speaker_id required` 不变量。
- 增加 `ScreenplayBlock block_type == DIALOGUE → speaker_id required` 不变量；不新增字段。
- 冻结 AgentState 为内部持久状态、RunStatus/RunEnvelope 为 API 投影；具体代码留到 A2。
- 增加 AI Semantic Contract Review Gate；未经 B 明确确认不扩展 AI semantic fields。

## P0 Shared Contract Closure Status

| Contract / Question | Current Decision | Owner | Status | Blocks | Next Step |
|---|---|---|---|---|---|
| Domain Schema v0.1.2 | A1.2 B blocking review fix | A | `IMPLEMENTED_TESTED / B_RE_REVIEW_PENDING` | PR merge | B re-review；C final review |
| Canonical Entity IDs | Final IDs deterministic；LLM 无 final ID authority | A | `IMPLEMENTED` | 无 | C/B 基于最新提交复审 |
| CorrectionRule Payload | `type` 判别的 typed union | A | `IMPLEMENTED` | fixture/OpenAPI 对齐 | 行为实现留到 A4 |
| `schema_version` | 四类 top-level artifact 使用 `"0.1"` | A | `IMPLEMENTED` | artifact contract 对齐 | C 确认 persistence 适用性 |
| DialogueLine Speaker Invariant | `CHARACTER → speaker_id required` | A | `IMPLEMENTED` | 无 | B/C final review |
| ScreenplayBlock Speaker Invariant | `DIALOGUE → speaker_id required` | A | `IMPLEMENTED_TESTED` | B review closure | B re-review |
| NormalizedDocument | `packages/infra/parsing.py` 中的 C 私有 parser 类型 | C | `C_PRIVATE_P0_TYPE` | 无 | C 继续 parser 实现 |
| Chapter | P0 为 C 私有 parser 类型 | C | `C_PRIVATE_P0_TYPE / SHARED_MODEL_DEFERRED_TO_P1` | 无 | P1 多章节时重新评估 |
| Package Discovery `apps*` | `packages*` 与 `apps*` 均可发现 | A | `IMPLEMENTED_VERIFIED` | 无 | C 保留 `apps/api` 布局 |
| AgentState | Agent 内部 persistent state | A | `NOT_IMPLEMENTED_BY_DESIGN / A2` | C 最终冻结 run-state | A2 first priority |
| RunStatus / RunEnvelope | 外部 API run projection | A | `DEFERRED_TO_A2 / KNOWN_NEXT_DEPENDENCY` | C 最终冻结 run response | A2 定义 exact schema |
| AI Semantic Contract Matrix | 逐 AI task 决定语义字段 | B | `COMPLETE / BLOCKING_CHANGE_REQUIRED` | v0.1.2 re-review | B 复审唯一 blocker 修复 |

C feedback 审计结论仍为 `NO_NEW_DOMAIN_CONTENT`、`NO_RUNTIME_CONTRACT_CHANGE`。B 随后
提出的唯一 blocker 是既有 `ScreenplayBlock.speaker_id` 的条件不变量；v0.1.2 已修复，
没有新增字段，等待 B re-review。AgentState/RunStatus 仍是 A2 的 known next dependency。

本表描述契约决策与状态语义，不保存易过期的 branch、commit SHA、PR number、review
结果或 merge 状态；这些动态事实统一读取 `notes/project_state.md`。

Domain definition 与 runtime capability 是两个维度：模型已在 A1/A1.1 定义并测试，不代表
parser、AI、API、storage、UI 已形成可运行端到端能力。P0 runtime checkbox 只应在能力已
集成并验证后完成。

B/C review 状态由 `project_state.md` 分字段记录：

| Review field | Allowed state semantics |
|---|---|
| `b_semantic_matrix` | `PENDING` / `COMPLETE` |
| `b_final_review` | `PENDING` / `APPROVE` / `BLOCKING_CHANGE_REQUIRED` |
| `c_feedback_audit` | `PENDING` / `COMPLETE` |
| `c_final_review` | `PENDING` / `APPROVE` / `BLOCKING_CHANGE_REQUIRED` |

### Backend / Runtime Dependency Matrix

| C 当前工作 | 是否可以继续 | Shared Contract | 等待 A |
|---|---|---|---|
| `packages/infra/parsing.py` | YES | C private | 不等待 |
| NormalizedDocument | YES | C private P0 parser type | 不等待 |
| Chapter | YES in P0 parser | C private；shared model deferred to P1 | 不等待 |
| SourceSpan generation | YES | Domain v0.1.2 | 不等待 |
| ProviderAdapter skeleton | YES | provider abstraction | 不等待 |
| SQLite/artifact infrastructure | YES | basic storage/artifact contract | exact run-state columns 在 A2 后最终冻结 |
| `apps/api` package skeleton | YES | `apps*` packaging 已支持 | 不等待；无需迁移到 `packages/` |
| `POST /runs/analyze` final response | NOT FINALIZE YET | waits RunStatus/RunEnvelope | A2 |
| `GET /runs/{id}` final response | NOT FINALIZE YET | waits RunStatus | A2 |
| `agent_runs` exact runtime state fields | NOT FINALIZE YET | waits AgentState | A2 |

C 不需要等待 A2 才开始全部后端工作；只需等待 A2 才最终冻结 run-state API 和对应精确
runtime state fields。

C 已报告其个人分支存在 `packages/storage/models.py` 与 `packages/infra/parsing.py`，包括
agent_runs skeleton、NormalizedDocument 和 Chapter。own-branch reported 不等于已集成到
A 当前分支，也不等于已在 main 验证；正式 integration 前不得把这些能力标为完成。

### AI / Evaluation Dependency Matrix

| B 当前工作 | 是否可以继续 | 等待什么 |
|---|---|---|
| Golden Chapter | YES | 无 |
| Initial annotations | YES | 无 |
| AI Semantic Contract Matrix | COMPLETE | 无 |
| Prompt draft | YES | Domain v0.1.2 |
| expected StoryStructure fixture | YES | Domain v0.1.2 |
| Final Prompt output contract | WAIT | semantic matrix 的 `P0_REQUIRED` closure |
| Large-scale Prompt tuning | DEFER | shared contract stable |

### B Review Closure Checklist

B 必须针对矩阵中的八个 AI tasks，逐项填写 current schema sufficient、`P0_REQUIRED`、
`P0_OPTIONAL`、`P1` 和 conclusion，不能只给出“Schema 太简单”或“字段不够丰富”的笼统
结论。任何新增字段必须写明：

```text
field:
AI task:
why P0_REQUIRED:
what behavior is blocked without it:
```

只有 `P0_REQUIRED` + 明确 task justification + A/B/C 确认，才能加入 shared Domain
Schema。最终结论只允许 `APPROVE` 或 `BLOCKING_CHANGE_REQUIRED`。

### C Review Closure Checklist

C 需要确认：

1. Canonical ID contract 是否足够支撑 SQLite/API/reference？
2. typed Correction payload 是否可进入 OpenAPI？
3. `schema_version` 是否满足 artifact persistence？
4. `CHARACTER → speaker_id required` 是否足够？
5. `apps*` packaging 是否已经满足？
6. NormalizedDocument private ownership 是否清楚？
7. Chapter P0 private ownership是否清楚？
8. 除 A2 AgentState/RunStatus 外，是否仍有 Domain/OpenAPI blocker？

最终只给 `APPROVE` 或 `BLOCKING_CHANGE_REQUIRED`。若 blocking，必须列出：

```text
field / contract:
reason:
minimal fix:
```

### A1.1 Merge Gate 与阶段依赖

A1.1/A1.2 merge gate：Domain v0.1.2 implemented、tests pass、B matrix 足以确认
`P0_REQUIRED` blockers、C 确认无剩余 Domain/OpenAPI blocker、PR approved。该门禁不要求
AgentState 已实现。

```mermaid
flowchart TD
    A11["A1.2 Domain v0.1.2"] --> R["B Re-review / C Final Review"]
    R --> M["PR Merge"]
    M --> G["Main Regression"]
    G --> A2["A2 Agent Contract"]
    A2 --> AS["AgentState"]
    A2 --> RS["RunStatus / RunEnvelope"]
    A2 --> PT["Phase / Task integration"]
    A2 --> TH["Transition Helpers"]
    A2 --> RB["REVIEW Bypass"]
    AS --> CAPI["C freezes POST /runs/analyze and GET /runs/{id}"]
    RS --> CAPI
```

```mermaid
flowchart TD
    A11B["A1.1"] --> BM["B completed AI Semantic Contract Matrix"]
    BM --> PF["Single P0_REQUIRED invariant fixed in v0.1.2"]
    PF --> PG["Prompt / Golden Fixture contract"]
    PG --> AI["AI implementation / evaluation"]
```


# 文档导读

本文件把已确认的产品想法转换为可以拆任务、写代码、联调和验收的工程基线。每个模块均给出输入、输出、状态、失败处理和测试口径；后续需求变更通过版本号与架构决策记录进入文档。

| **模块**     | **主要章节** | **直接产物**                                     |
|--------------|--------------|--------------------------------------------------|
| 产品与范围   | 1–3          | 目标、成功标准、P0/P1/P2、用户故事、功能需求     |
| 系统与 Agent | 4–7          | 总体架构、状态图、工具注册表、记忆与证据链       |
| 工程契约     | 8–12         | 数据模型、API、前端交互、模型接口、代码仓库      |
| 质量与交付   | 13–19        | 非功能指标、评估、测试、里程碑、资源、风险、验收 |
| 附录         | A–D          | JSON 样例、Prompt 模板、架构决策、参考资料       |

## 使用规则

- P0 需求进入当前迭代；P1 需求在 P0 闭环稳定后进入；P2 仅保留接口兼容方向，不提前实现。

- P0 只维护单章 `Local Canon / Correction Rules`；跨章节 Project Memory、角色知识边界和长期历史进入 P1。

- 每次模型调用记录 model、prompt_version、input_hash、token_usage、latency、phase 和 task。

- 所有结构化输出通过 Pydantic 校验后进入持久化层；格式失败最多进行一次 repair，仍失败则进入人工确认。

- 完整剧本是唯一规范化剧本源；角色本核心内容按 line_id 和 scene_id 从完整剧本确定性派生。

- P0 的共享契约只有四类：Domain Schema、Golden Fixtures、OpenAPI、Prompt Contract；breaking change 必须当天同步全员。

# 1. 项目定义与成功标准

## 1.1 项目定位

小说转剧本 Agent 是面向小说作者、编剧与短剧团队、配音团队的 AI 剧本生产工作台。系统接收格式较松散的小说文本，生成结构化故事数据、可编辑的完整剧本以及按角色组织的角色本，并保留原文到剧本的可追溯映射。

## 1.2 核心问题

| **问题**               | **工程回答**                                               | **验收信号**                |
|------------------------|------------------------------------------------------------|-----------------------------|
| 长文本结构松散         | 建立章节、段落、SourceSpan、场景、角色、台词的统一内部表示 | 结构 JSON 通过 schema 校验  |
| 别名与台词归属易错     | 角色实体归并 + 上下文说话人推断 + 低置信度人工确认         | 角色/台词指标达到目标       |
| 生成结果缺少控制       | 结构确认门、人工修正规则和受影响阶段重算               | 修正结果传播到后续产物      |
| 角色本与完整剧本易漂移 | 角色本从规范化完整剧本按 ID 派生                           | 台词覆盖率与文本一致率 100% |
| 创作者难以信任改编     | 每个剧本块记录 source_span_ids 和 transformation_type      | 证据覆盖率达到 95%          |

## 1.3 课程成功标准

- 可行性：3–4 人在 12 周核心开发周期内完成 P0，并在普通笔记本或云主机上运行。

- 创新性：P0 突出角色本确定性派生、改编证据链、人工修正传播和验证修复；P1 再引入跨章节项目级记忆与角色知识边界。

- 价值：输出可直接阅读、排练、配音或继续编辑的剧本资产。

- 可展示性：5 分钟内完整演示导入、解析、修正、生成、对照和导出。

- 可评估性：使用人工标注样本、单轮 Prompt 基线、模块消融与端到端质量评分。

# 2. 范围、优先级与演示闭环

## 2.1 P0 输入与输出

| **类型** | **P0 契约** | **约束** |
|---|---|---|
| 输入 | 直接粘贴、`.txt`、`.docx`；单章 3,000–10,000 汉字 | UTF-8；统一成段落级 SourceSpan |
| 结构输出 | 角色、别名、场景、事件节拍、台词、说话人置信度、SourceSpan | `schema_version` 在 P0 冻结后保持稳定 |
| 内容输出 | 短剧格式完整剧本；1–3 个主要角色角色本 | 角色本核心台词引用完整剧本 `line_id` |
| 编辑输出 | 角色规范名/别名、台词说话人的人工修正 | P0 必做；场景 merge/split 为 Stretch |
| 证据输出 | 剧本 block → SourceSpan；AI 补充标记 ADDITION | 可双向定位或按 span_id 高亮 |
| 导出 | Markdown 与 Word | 文件包含版本、生成时间、角色/场景索引 |

## 2.2 功能优先级

| **ID** | **功能** | **优先级** | **完成定义** |
|---|---|---|---|
| FR-01 | 创建项目与导入文本 | P0 | 文本清洗并生成稳定 SourceSpan |
| FR-02 | 场景拆分与查看 | P0 | 自动生成场景边界、场景树和 source_span_ids |
| FR-03 | 角色与别名识别 | P0 | 别名映射到 canonical_character_id，可人工修正 |
| FR-04 | 台词与说话人识别 | P0 | 每条台词含 speaker_id、confidence、evidence |
| FR-05 | 结构确认工作台 | P0 | 低置信度项集中展示；支持 Alias/Speaker 修正 |
| FR-06 | 完整剧本生成 | P0 | 每个场景包含场次、时空、角色、动作、对白 |
| FR-07 | 主要角色角色本 | P0 | Deterministic Core 与完整剧本逐行一致；LLM 仅做 enrichment |
| FR-08 | 原文—剧本证据链 | P0 | 点击/选择剧本块可定位 SourceSpan |
| FR-09 | 修正传播 | P0 | 通过固定影响映射重算受影响结构、剧本与角色本 |
| FR-10 | 一致性检查与自动目标修复 | P0 | 规则 + LLM 输出 issue；明确问题只重算目标场景 |
| FR-S1 | 场景 merge/split | P0 Stretch | 主路径稳定后再实现 |
| FR-S2 | SSE 实时事件 | P0 Stretch | 默认先用 `/runs/{id}` 轮询 |
| FR-11 | 项目级记忆与角色知识边界 | P1 | 跨章节复用人物事实、关系、知识和历史 |
| FR-12 | 用户触发局部重写与版本差异 | P1 | 用户主动重写 scene/block 并保留版本差异 |
| FR-13 | Schema migration / 通用依赖 DAG / 高级并发控制 | P1 | 进入多版本或多人协作后实现 |

## 2.3 标准演示路径

1. 粘贴或上传一章固定演示小说，创建项目。
2. 点击“解析故事”，展示当前 Phase/Task 和轮询进度。
3. 查看角色、别名、场景和台词归属。
4. 修正一处别名映射与一处说话人错误。
5. 保存修正规则，展示 affected phases / artifacts。
6. 生成规范化完整剧本。
7. 选择主要角色，展示角色本与接话提示。
8. 打开对照视图，点击台词定位原文证据。
9. 运行基础 Validator；必要时展示一次目标修复。
10. 导出完整剧本和角色本 Word/Markdown 文件。

# 3. 用户故事与交互原则

## 3.1 核心用户故事

| **用户**         | **目标**                                 | **完成条件**                               |
|------------------|------------------------------------------|--------------------------------------------|
| 编剧 / 短剧团队  | 把一章小说快速转成可继续修改的短剧剧本   | 场景完整、台词归属清晰、改编可追溯         |
| 配音 / 演员      | 只查看本人相关场次、台词、情绪和接话提示 | 角色本与完整剧本逐行一致                   |
| 小说作者 / IP 方 | 确认人物设定和关键剧情得到保留           | 关键内容可回到原文核查                     |
| 课程评审者       | 理解系统 Agent 性、创新点和工程完整度    | 可观察状态流、工具调用、修正传播和量化结果 |

## 3.2 交互原则

- 结构先确认：角色、别名、场景、台词归属先于剧本生成。

- 低成本修正：错误项支持行内改动，保存后显示影响范围。

- 证据可见：剧本块、动作和对白均可定位到原文或标注为 AI 补充。

- 渐进呈现：前端持续显示 Phase、Task、进度、耗时、重试和待确认数量。

- 结果可交付：完整剧本与角色本使用稳定模板并携带版本号。

# 4. 总体系统架构

系统采用前后端分离的单体应用。AI 流程由状态图编排，P0 数据以 SQLite 元数据和版本化 JSON 产物保存；外部大模型 API 完成语义判断与剧本生成，开发机承担文件解析、状态控制、校验、缓存和导出。

```mermaid
flowchart TD
    U["用户：作者 / 编剧 / 配音团队"] --> W["Web 工作台"]
    W --> API["FastAPI 服务"]
    API --> A["Agent Orchestrator"]
    A --> T["类型化工具：解析 / AI / 校验 / 导出"]
    T --> D["SQLite + 版本化 JSON"]
    A <--> M["DeepSeek ProviderAdapter"]
    LC["P0 Local Canon / Correction Rules"] -.-> A
```

*图 1 系统总体架构*

| **层** | **组件** | **P0 职责** |
|---|---|---|
| Web | React + TypeScript + Ant Design | 上传、结构确认、剧本/角色本、证据对照、导出 |
| API | FastAPI + OpenAPI + 轮询 | 项目接口、运行触发、状态查询、文件下载；SSE 为 Stretch |
| Agent | LangGraph StateGraph | Phase/Task 路由、条件分支、人工确认、目标修复 |
| Tool | Python typed tools | 解析、实体归并、场景/对白抽取、生成、校验、导出 |
| Data | SQLite + project files | 元数据、结构产物、Local Canon、调用日志、缓存 |
| Model | DeepSeek ProviderAdapter | 结构化抽取、剧本改编、语义一致性检查 |

## 4.1 架构原则

- 工作流确定性：业务 Phase 与主要转移由代码定义，模型负责语义判断与创作节点。
- 契约优先：节点输入输出均为 Pydantic 模型；共享字段由 Domain Schema 单点定义。
- P0 影响面显式：修正传播使用固定 `CorrectionType → AffectedPhase/Artifact` 映射，通用依赖 DAG 进入 P1。
- 可替换模型：ProviderAdapter 屏蔽模型名、端点和参数差异。
- 可观察运行：每个 Phase/Task 可单独记录输入哈希、产物、耗时、token 和错误。
- Mock-first / Contract-first：前端不等待真实 API，后端先冻结 OpenAPI 与 Fixture 再实现。
- Canonical IDs are application-generated, not free-form LLM-generated：LLM semantic result
  必须经过 deterministic normalization / ID assignment，才能进入 canonical Domain Model。

# 5. Agent 设计

## 5.1 Agent 定义

本项目将 Agent 定义为具有持久运行状态、类型化工具调用、条件分支、质量校验、目标修复和人工反馈入口的任务执行系统。单 Orchestrator 控制业务 Phase；Phase 内使用 Task 表示具体工作。P0 使用 Local Canon / Correction Rules，跨章节 Project Memory 进入 P1。

```mermaid
flowchart TD
    I[INGEST] --> A[ANALYZE]
    A -->|pending_review > 0| R[REVIEW]
    A -->|pending_review = 0| P[ADAPT]
    R --> P
    P --> D[DERIVE]
    D --> V[VERIFY]
    V -->|通过| E[EXPORT]
    V -->|可自动修复| X[REPAIR]
    V -->|需人工确认| R
    X --> V
    LC[LOCAL CANON / CORRECTIONS] -.-> A
    LC -.-> P
    LC -.-> X
```

*图 2 P0 Agent 状态图与 REVIEW bypass / 修复回路*

## 5.2 Phase 与 Task

```python
class Phase(str, Enum):
    INGEST = "INGEST"
    ANALYZE = "ANALYZE"
    REVIEW = "REVIEW"
    ADAPT = "ADAPT"
    DERIVE = "DERIVE"
    VERIFY = "VERIFY"
    REPAIR = "REPAIR"
    EXPORT = "EXPORT"

class Task(str, Enum):
    PARSE_SOURCE = "PARSE_SOURCE"
    INDEX_SOURCE_SPANS = "INDEX_SOURCE_SPANS"
    RESOLVE_CHARACTERS = "RESOLVE_CHARACTERS"
    SPLIT_SCENES = "SPLIT_SCENES"
    ATTRIBUTE_DIALOGUE = "ATTRIBUTE_DIALOGUE"
    ADAPT_SCENE = "ADAPT_SCENE"
    DERIVE_ROLEBOOK = "DERIVE_ROLEBOOK"
    VALIDATE_ARTIFACTS = "VALIDATE_ARTIFACTS"
    TARGET_REPAIR = "TARGET_REPAIR"
    EXPORT_PROJECT = "EXPORT_PROJECT"
```

`Phase` 是跨模块共享的业务大阶段；`Task` 是 Phase 内的具体任务。API、日志、前端进度和评测都使用这一套术语。

## 5.3 AgentState 与 RunStatus/RunEnvelope（A2 设计冻结）

`AgentState` 是内部持久运行状态，不直接作为 API response 暴露。A2 计划实现：

```python
class AgentState(TypedDict):
    project_id: str
    run_id: str
    source_artifact_id: str
    target_format: Literal["short_drama"]
    phase: Phase
    task: Task | None
    structure_artifact_id: str | None
    screenplay_artifact_id: str | None
    rolebook_artifact_ids: list[str]
    correction_rule_ids: list[str]
    pending_review_ids: list[str]
    validation_issues: list[ValidationIssue]
    retry_count: dict[str, int]
    prompt_versions: dict[str, str]
```

对外 API 使用更小的 `RunStatus` / `RunEnvelope` 投影，建议字段为：

```text
run_id
phase
task
status
progress
review_required
result_artifact_id
error
```

本节只冻结接口方向。`AgentState`、`RunStatus`、`RunEnvelope`、转移 helper 与 REVIEW
bypass 均由 A2 编码实现，本轮没有对应运行时代码。

依赖顺序必须保持：

```text
A1.1 reviewed + merged + main regression
→ A2 first priority
→ AgentState + RunStatus/RunEnvelope
→ C freezes /runs/analyze and /runs/{id}
```

因此 `DEFERRED_TO_A2 / KNOWN_NEXT_DEPENDENCY` 不应被误判为 A1.1 Domain 缺陷。

## 5.4 状态与转移

| **Phase** | **主要输入** | **主要产物** | **转移条件** |
|---|---|---|---|
| INGEST | 文件/文本 | NormalizedDocument + SourceSpan[] | 成功 → ANALYZE |
| ANALYZE | SourceSpan + Local Canon | StoryStructure | 有待确认项 → REVIEW；无待确认项 → ADAPT |
| REVIEW | pending_review_ids | CorrectionRule[] | 用户确认 → ADAPT |
| ADAPT | 结构 + 改编配置 + Local Canon | CanonicalScreenplay | schema 通过 → DERIVE |
| DERIVE | CanonicalScreenplay | Rolebook[] | deterministic invariant 通过 → VERIFY |
| VERIFY | 全部产物 | ValidationReport | 通过 → EXPORT；可修复 → REPAIR；需人工 → REVIEW |
| REPAIR | issue + affected IDs | 新的目标场景/局部产物 | 返回 VERIFY |
| EXPORT | 通过验收的当前产物 | DOCX/MD/JSON | run = SUCCEEDED |

## 5.5 工具注册表与 Owner

| **Tool** | **输入** | **输出** | **执行方式** | **Owner** |
|---|---|---|---|---|
| parse_source | file/text | NormalizedDocument | 确定性代码 | C |
| index_source_spans | paragraphs | SourceSpan[] | 确定性代码 | C |
| extract_story_structure | spans + local_canon | StoryStructure | LLM JSON | B |
| resolve_characters | mentions + context | Character[] | 规则 + LLM | B |
| split_scenes | chapter + events | Scene[] | LLM JSON | B |
| attribute_dialogue | scene spans + cast | DialogueLine[] | 规则 + LLM | B |
| adapt_scene | scene + canon + style | ScreenplayScene | LLM JSON | B |
| derive_rolebook | screenplay + character_id | Rolebook Core | 确定性代码 | A |
| enrich_rolebook | rolebook core + scene context | Rolebook Enrichment | LLM JSON | B |
| validate_references | all artifacts | deterministic issues | 确定性代码 | A |
| semantic_validate | target artifacts + evidence | semantic issues | LLM JSON | B |
| apply_corrections | CorrectionRule[] | affected phases/artifacts | 固定影响映射 | A |
| target_repair | issue + target scene | ScreenplayScene | LLM JSON | B/A |
| export_project | current artifacts + format | ExportArtifact | 模板化代码 | D |

# 6. 核心 AI 流水线

## 6.1 文本规范化与 SourceSpan

导入模块统一编码、换行、空白和引号，同时保留段落级原文映射。`SourceSpan.id` 是唯一规范字段；P0 的证据定位以 span_id 与段落文本为主，字符 offset 仅作为辅助信息。若记录 offset，必须区分 raw 与 normalized 两套坐标，避免标准化后错位。

P0 中 `NormalizedDocument` 与 `Chapter` 均由 C 在 `packages/infra/parsing.py` 维护，是
parser/infra 私有类型，不属于 `packages.domain`。共享边界为：

```text
txt/docx
↓
C private NormalizedDocument / Chapter
↓
normalization
↓
SourceSpan[]
↓
shared Domain
```

P0 为单章模式，不建立 shared `Chapter` model；进入 P1 多章节后，再重新评估 Chapter
是否升级为 shared Domain。A 不维护这两个 P0 parser 类型。

ID pattern：`src:{document_id}:{chapter_index}:{paragraph_index}`。

```json
{
  "id": "src:doc_01:001:0042",
  "document_id": "doc_01",
  "chapter_index": 1,
  "paragraph_index": 42,
  "original_text": "……原始段落……",
  "normalized_text": "……规范化段落……",
  "raw_char_start": 1382,
  "raw_char_end": 1468,
  "normalized_char_start": 1360,
  "normalized_char_end": 1446,
  "source_version": 1
}
```

P0 不再同时保留 `source_span_id` 与 `id` 两个同义字段。SourceSpan 在同一 source_version 内保持稳定；Evidence 视图通过 `source_span_ids` 关联原文。

除 SourceSpan 外，canonical entity ID 使用以下规则，ordinal 从 1 开始并至少四位补零：

```text
Character:        char:{project_id}:{ordinal}
Scene:            scene:{project_id}:{ordinal}
DialogueLine:     line:{scene_id}:{ordinal}
ScreenplayBlock:  block:{screenplay_scene_id}:{ordinal}
Rolebook:         rolebook:{project_id}:{character_id}
CorrectionRule:   rule:{project_id}:{ordinal}
```

例如：`char:proj_demo:0001`、`scene:proj_demo:0001`、
`line:scene:proj_demo:0001:0001`。SourceSpan 由 C parser 确定性生成；其他 semantic entity
ID 由 application deterministic layer 在 canonical model validation 前分配。LLM 可以输出
语义候选，但没有 final ID authority。输入顺序与内容不变时，ID 必须跨 rerun 保持稳定。

## 6.2 全局结构分析

Agent 先生成本章的角色候选、别名、主要事件、时空线索和初步场景，再按场景补齐台词与说话人。结构合并节点依据 canonical name、共现上下文和人工规则完成实体归并，并将歧义项加入 review queue。

## 6.3 角色与别名归并

- 候选发现：规则捕捉显式人名、称呼、引号前后的说话标签；LLM 补充隐式人物。

- 实体归并：姓名、别名、身份称呼和上下文共现形成候选组。

- 规范化：每个角色分配 canonical_character_id，全部 mention 指向该 ID。

- 置信度：high 自动通过；medium/low 进入结构确认页。

## 6.4 场景拆分

场景边界综合地点、时间、人物组合、事件目标和叙事节奏。Scene 同时保存 source_span_ids、location、time_of_day、cast_ids、summary、beats 和 boundary_reason。P0 默认支持查看与人工确认；merge/split 为 Stretch。

## 6.5 台词与说话人归属

| **证据等级** | **示例**                       | **处理**                          |
|--------------|--------------------------------|-----------------------------------|
| E1 显式      | “……”林澈说。                   | 规则直接归属并记录显式证据        |
| E2 近邻      | 上一句点名角色，下一句省略主语 | 规则候选 + LLM 判别               |
| E3 轮换      | 双人连续对话                   | 轮换假设 + 语义验证               |
| E4 歧义      | 多人同场、无提示对白           | LLM 候选概率 + 人工确认           |
| E5 内心/旁白 | 心理活动或叙述声音             | speaker_type=inner_voice/narrator |

最小共享不变量：`speaker_type == CHARACTER` 时 `DialogueLine.speaker_id` 必须非空；
`block_type == DIALOGUE` 时 `ScreenplayBlock.speaker_id` 必须非空。当前不限制
`INNER_VOICE` 是否可以携带人物引用，也不限制非 DIALOGUE block 的 `speaker_id`。

## 6.6 剧本改编

- 逐场生成：一次模型调用只处理一个场景及必要的前后摘要。

- 规范输入：场景结构、角色卡、项目规则、原文 SourceSpan 和改编参数。

- 规范输出：heading、cast、action、dialogue、voice_over、source_span_ids。

- 改编标记：QUOTE、PARAPHRASE、VISUALIZE、COMPRESS、ADDITION。

## 6.7 角色本派生

角色本拆成两层，避免“确定性派生”与“LLM 补充”概念混用。

**Deterministic Core（A 负责）：**

- scene_id / scene order；
- line_id；
- 角色本人台词原文；
- cue anchor / 对手台词引用 ID；
- 与完整剧本一致的角色和场景引用。

**LLM Enrichment（B 负责）：**

- 本场目标；
- 情绪与表演提示；
- 对手提示摘要；
- scene summary。

本人台词只从 CanonicalScreenplay 复制，不由第二次 LLM 重新生成，因此台词覆盖率与文本一致率属于软件 invariant，目标固定为 100%。

## 6.8 一致性检查

| **检查层** | **P0 规则** |
|---|---|
| Schema | 必填字段、枚举、ID 引用、列表类型、schema_version |
| 结构 | 场次顺序、角色存在、SourceSpan 存在、同 ID 唯一 |
| 角色本 Core | 本人台词覆盖率 100%；line_id 和文本与完整剧本一致 |
| 证据 | 每个动作/对白 block 含 source_span_ids，或 transformation_type=ADDITION |
| 剧情 | 关键事件与人物关系在当前单章内保持一致 |
| 语言 | 角色称呼与台词风格基本稳定；问题以 issue_code 输出 |

角色知识边界、跨章节事实历史和长期关系变化属于 P1 Project Memory 验证范围。P0 Validator 发现明确、局部且可定位的问题时进入 REPAIR，只重生成目标场景；需要人判断的问题进入 REVIEW。

# 7. Local Canon、证据链与人工修正

## 7.1 P0 状态与 P1 Project Memory 边界

| **层** | **内容** | **P0/P1** | **存储与检索** |
|---|---|---|---|
| Working State | run、phase/task、输入输出 ID、待确认项、重试次数 | P0 | AgentState + agent_runs |
| Local Canon | 本章已确认角色名、别名映射、说话人修正、改编规则 | P0 | `local_canon.json` + correction_rules |
| Evidence Index | SourceSpan、场景、台词、剧本 block 的引用 | P0 | artifact JSON + SQLite 索引 |
| Project Memory | 跨章节人物事实、关系、知识边界、历史与风格记忆 | P1 | versioned project memory；需要时加入语义检索 |

P0 的目标是验证单章闭环，因此不把 Local Canon 宣称为长期 Memory。P1 开始处理多章节后，再引入 Project Memory 和角色知识边界。

## 7.2 改编证据链

每个 ScreenplayBlock 保存来源、变换类型和置信度。对照视图依据 source_span_ids 高亮原文；AI 补充内容使用 ADDITION 并填写 rationale。证据链同时服务用户信任、错误定位和实验评估。

```json
{
  "id": "block:screenplay_scene:proj_demo:0001:0007",
  "scene_id": "screenplay_scene:proj_demo:0001",
  "block_type": "dialogue",
  "line_id": "line:scene:proj_demo:0001:0018",
  "speaker_id": "char:proj_demo:0002",
  "text": "...",
  "source_span_ids": ["src:doc_01:1:42"],
  "transformation_type": "PARAPHRASE",
  "confidence": 0.91
}
```

## 7.3 修正规则与 P0 影响传播

P0 使用固定影响映射，避免提前实现通用 `artifact_dependencies` DAG。

| **修正类型** | **P0 状态** | **规则示例** | **受影响内容** |
|---|---|---|---|
| 角色规范名/别名 | 必做 | “少爷” → char_luchen | 角色清单、cast、speaker 展示、后续生成上下文、角色本 |
| 台词改派 | 必做 | line_018 → char_suwan | 对应场景剧本、相关角色本、ValidationReport |
| 场景 merge/split | Stretch | scene_003 + scene_004 | 场景、场次编号、剧本、角色本、导出 |
| 保留形式 / 风格规则 | P1 | 某心理描写保留为旁白 | 后续多章节/局部重写 |
| 用户触发任意局部重写 | P1 | “加强冲突” | 指定 scene/block 与版本差异 |

建议在 A 的业务代码中维护：

```python
IMPACT_MAP = {
    "MERGE_ALIAS": {"ANALYZE", "ADAPT", "DERIVE", "VERIFY", "EXPORT"},
    "REASSIGN_SPEAKER": {"ADAPT", "DERIVE", "VERIFY", "EXPORT"},
}
```

P0 `CorrectionRule` 的 payload 是按 `type` 判别的 typed contract：

```text
ALIAS_REMAP → AliasRemapPayload
  alias
  from_character_id (optional)
  to_character_id

REASSIGN_SPEAKER → ReassignSpeakerPayload
  dialogue_line_id
  from_character_id (optional)
  to_character_id
```

类型与 payload shape 不匹配时 schema validation 必须失败。该 refinement 使 C 可生成明确
OpenAPI、D 可生成可靠 TypeScript 类型。`apply_correction()` 与传播逻辑仍属于 A4，不在
A1.1 实现。

## 7.4 版本与重算机制

- P0 每次主要运行保存独立 artifact 文件和 run_id，当前项目记录 current artifact 指针。
- CorrectionRule 保存 `type / scope / payload / affected_ids`，A 根据固定 IMPACT_MAP 计算重算范围。
- 已完成且输入哈希未变化的 Phase 可复用，失败的 Phase 可从上一稳定产物重新执行。
- 缓存键由 `source_hash + local_canon_hash + prompt_version + model_config_hash` 组成。
- 通用依赖 DAG、Schema migration、并发 optimistic locking 与复杂历史差异进入 P1。

# 8. 数据模型与存储设计

## 8.1 存储策略

P0 采用 SQLite + 版本化 JSON 文件。关系表承载项目、运行、修正规则、产物索引与调用日志；复杂故事结构以 JSON 保存并由 Pydantic 统一读写。P0 不建立通用 artifact dependency graph。

| **表** | **关键字段** | **用途** |
|---|---|---|
| projects | id, name, target_format, status, current_artifact_ids | 项目元数据 |
| source_documents | id, project_id, filename, sha256, text_path, version | 源文档与内容哈希 |
| artifacts | id, project_id, type, version, path, schema_version, status, parent_id? | 结构/剧本/角色本/报告索引 |
| correction_rules | id, project_id, type, scope, payload, affected_ids | 人工修正与 Local Canon |
| agent_runs | id, project_id, phase, task, status, error, started_at, finished_at | 运行状态与 Phase 级重放 |
| llm_calls | run_id, phase, task, model, prompt_version, tokens, latency, cost | 质量、性能与成本统计 |
| exports | id, artifact_version, format, path, created_at | 下载与版本追踪 |

## 8.2 核心领域对象

| **对象** | **关键字段** | **P0 不变量** |
|---|---|---|
| SourceSpan | id, paragraph_index, original_text, normalized_text | 同 source_version 内 ID 稳定 |
| Character | id, name, aliases, role_type, traits | alias 在当前项目版本内唯一指向一个角色 |
| Scene | id, source_span_ids, location, time, cast_ids, beats | span 顺序递增；cast 引用有效 |
| DialogueLine | id, scene_id, speaker_id, text, confidence, evidence | CHARACTER 时 speaker_id 非空 |
| ScreenplayBlock | id, scene_id, block_type, speaker_id, text, evidence | DIALOGUE 时 speaker_id 非空 |
| ScreenplayScene | id, source_scene_id, blocks, cast_ids | 全部 block ID 唯一 |
| RolebookCore | character_id, scene_entries, line_ids, cue_ids | 本人台词与完整剧本逐行一致 |
| CorrectionRule | type, scope, payload, affected_ids | 规则可审计；P0 支持 Alias/Speaker 核心修正 |

## 8.3 目录布局

```text
data/projects/{project_id}/
├── source/
│   ├── v001_original.docx
│   ├── v001_normalized.txt
│   └── v001_spans.json
├── artifacts/
│   ├── structure/v001.json
│   ├── screenplay/v001.json
│   ├── rolebooks/char_suwan/v001.json
│   └── validation/v001.json
├── exports/
│   ├── screenplay_v001.docx
│   └── rolebook_char_suwan_v001.docx
└── local_canon/
    └── canon_v001.json
```

## 8.4 Schema 与 Artifact 版本策略

- Domain Contract revision（当前为 v0.1.2）表示开发与 review 的共享契约修订；artifact
  `schema_version`（当前为 `"0.1"`）表示第一代 JSON shape family。A1.1/A1.2 在首个正式
  contract merge 前完成，因此不会自动改变 artifact `schema_version`。
- `schema_version` 表示 JSON 数据结构版本；artifact `version` 表示同一项目产物的修订序号，
  两者不得混用。
- P0 shared schema version 为 `"0.1"`。`StoryStructure`、`CanonicalScreenplay`、`Rolebook`
  与 `ValidationReport` 是独立持久化或跨 API 传输的顶层 artifacts，必须携带
  `schema_version`。
- 持久层 envelope 可另外保存 `artifact_id`、`project_id`、`version`、`created_at`。
- 合法组合示例：`{"schema_version": "0.1", "version": 3}`。
- 完整示例语义：Domain Contract revision 为 v0.1.2，而 artifact JSON 可以是
  `{"schema_version": "0.1", "version": 3}`。未来 contract revision 即使升级到
  v0.1.3 或更高，也只有在需要兼容既有持久化 artifact family 时才评估升级
  schema_version。
- P0 在 M3 前允许修改 Schema；M3 冻结 Schema v1，之后 breaking change 必须更新 ADR、Fixture、OpenAPI 与回归测试。
- P0 代码始终读写当前 Schema；旧版本 migration 属于 P1。
- Golden Fixtures 是 Schema 兼容的第一验证对象。

# 9. 后端 API 契约

## 9.1 P0 REST 接口

| **方法** | **路径** | **职责** | **P0** |
|---|---|---|---|
| POST | /api/projects | 创建项目 | 必做 |
| POST | /api/projects/{id}/sources | 上传/粘贴小说 | 必做 |
| POST | /api/projects/{id}/runs/analyze | 启动结构分析，返回 RunStatus/RunEnvelope | 必做；exact schema 在 A2 冻结 |
| GET | /api/runs/{run_id} | 返回当前 RunStatus | 必做；前端轮询；exact schema 在 A2 冻结 |
| GET | /api/projects/{id}/structure | 读取当前结构 | 必做 |
| PATCH | /api/projects/{id}/characters/{cid} | 修改规范名/别名 | 必做 |
| PATCH | /api/projects/{id}/dialogues/{lid} | 修改台词归属 | 必做 |
| POST | /api/projects/{id}/runs/generate | 生成完整剧本、派生角色本、验证 | 必做 |
| GET | /api/projects/{id}/screenplay | 读取当前剧本 | 必做 |
| GET | /api/projects/{id}/rolebooks/{cid} | 读取指定角色本 | 必做 |
| POST | /api/projects/{id}/exports | 导出 Word/Markdown/JSON | 必做 |
| GET | /api/exports/{export_id} | 下载导出文件 | 必做 |
| GET | /api/runs/{run_id}/events | SSE 实时事件 | Stretch |
| POST | /api/projects/{id}/scenes/merge | 场景合并 | Stretch |
| POST | /api/projects/{id}/rewrite | 用户触发局部重写 | P1 |

## 9.2 运行状态响应

P0 默认每 1–2 秒轮询 `GET /api/runs/{run_id}`：

```json
{
  "run_id": "run_20260904_001",
  "status": "RUNNING",
  "phase": "ANALYZE",
  "task": "ATTRIBUTE_DIALOGUE",
  "progress": 0.62,
  "message": "scene 5/8",
  "pending_review_count": 3,
  "retryable": true,
  "error": null
}
```

SSE 只在 P0 主路径稳定后作为体验增强加入。

`POST /runs/analyze` 不直接返回完整 `StoryStructure`；它返回 run projection。结构产物由
`GET /projects/{id}/structure` 或后续 result artifact endpoint 获取。RunStatus 的 exact
Pydantic schema 在 A2 实现和冻结，本版本只确定 API 语义边界。

## 9.3 接口通用规则

- OpenAPI 是 C→D 的正式契约；D 通过 OpenAPI 生成 TypeScript types。
- 错误响应固定 `error_code / message / phase / task / retryable / details`。
- P0 默认单用户、单项目串行编辑；不实现 optimistic locking 和多人冲突处理。
- 防重复运行使用简单 active-run 检查和前端禁用按钮；Idempotency-Key 为 Stretch。
- 下载使用 export_id + project_id/path 校验；完整用户权限系统不进入 P0。
- API breaking change 必须同时更新 OpenAPI、Mock Fixture、前端生成类型和 Contract Test。

# 10. 前端信息架构与关键交互

P0 收敛为 4 个主页面，优先保证端到端闭环和可理解性。富文本编辑、复杂版本比较和用户触发局部重写进入 P1。

| **页面** | **核心区域** | **P0 交互** |
|---|---|---|
| 导入 / 项目页 | 上传/粘贴、项目名、目标格式、运行状态 | 创建、上传、开始分析 |
| 结构确认页 | 场景树、角色/别名表、台词表、Review Queue | Alias 修正、Speaker 修正、保存 Local Canon |
| 剧本 / 角色本页 | 场次目录、完整剧本、角色选择、角色本 | 查看结果、切换角色、查看 Validator 问题 |
| Evidence 对照 / 导出页 | 左侧原文、右侧剧本、变换类型、导出 | 双向定位、Word/Markdown 导出 |

## 10.1 低置信度确认

确认页按 confidence、影响范围和出现次数排序。P0 必须支持：

- 角色规范名/别名修正；
- 台词 speaker 修正；
- 保存后显示预计 affected phases/artifacts。

场景 merge/split 作为 Stretch，避免首次团队开发把交互和重算逻辑同时做复杂。

## 10.2 对照视图

- 点击剧本 block，高亮全部 source_span_ids。
- 点击原文段落，列出关联的动作、台词与压缩内容。
- 颜色/标签区分 QUOTE、PARAPHRASE、VISUALIZE、COMPRESS、ADDITION。
- 证据缺失和低置信度项在问题栏集中呈现。

## 10.3 进度与失败体验

- 用户启动任务后立即获得 run_id；前端轮询状态。
- 同时展示 Phase、Task、进度、耗时、待确认数量和最近错误。
- 可重试错误保留上一稳定 artifact；用户可重新执行失败 Phase。
- P0 前端优先使用 Ant Design Table/Form/Drawer 等稳定组件，不引入 TipTap 富文本复杂性。

# 11. 模型接入、Prompt 与结构化输出

## 11.1 ProviderAdapter

后端使用 OpenAI-compatible 客户端接入 DeepSeek。业务层只依赖 `generate_json()` 与 `generate_text()`；C 负责 API、超时、retry、JSON repair、token/cost logging，B 负责 Prompt 与语义正确性。

```python
class LLMProvider(Protocol):
    async def generate_json(
        self,
        *,
        phase: Phase,
        task: Task,
        messages: list[Message],
        response_model: type[BaseModel],
        model_tier: Literal["fast", "quality"],
        trace: TraceContext,
    ) -> BaseModel: ...
```

## 11.2 模型路由

| **任务** | **默认通道** | **参数策略** |
|---|---|---|
| 结构抽取 / 场景拆分 | fast | temperature 0–0.2；JSON；schema 校验 |
| 台词归属 | fast | 候选角色受 scene cast 约束；输出 confidence/evidence |
| 逐场剧本生成 | quality | temperature 0.4–0.7；严格角色卡和改编规则 |
| 角色本 enrichment | fast | 台词文本由 Deterministic Core 复用；模型只补充摘要/情绪 |
| 语义一致性 | fast | 规则结果 + 原文证据；输出 issue_code |
| 目标修复 | quality | 只传问题 scene、相关 Local Canon 与 issue |

## 11.3 JSON 可靠性策略

1. 请求明确声明 JSON schema 与 schema_version。
2. 服务端执行 Pydantic `model_validate_json`。
3. 字段级约束检查 ID、枚举、长度和引用关系。
4. 格式问题触发一次 repair prompt，输入原输出与校验错误。
5. 第二次失败保存 partial result / error trace，并创建人工确认项。

## 11.4 Prompt Contract

每个 Prompt 都是 B 维护的正式共享契约：

| **块** | **内容** |
|---|---|
| System | 角色、任务边界、输出 schema、证据与忠实性规则 |
| Local Canon | P0 已确认角色名、别名、speaker 修正和必要改编规则 |
| Task Input | 目标 scene、SourceSpan、必要前后摘要、改编参数 |
| Few-shot | 1 个短小正例，展示 source_span_ids 与 transformation_type |
| Validation | 禁止引用未知 ID；AI 新增内容标记 ADDITION；输出完整 JSON |

Prompt Contract 至少包含：`prompt_id / version / input schema / output schema / model config`。Prompt 文案可频繁迭代，输出 Schema 由 A 管理并保持稳定。

## 11.5 Prompt 与模型版本

- Prompt 文件进入 Git，使用 `prompt_id + semantic version`。
- llm_calls 保存实际 model id 与配置快照。
- 评估报告固定 dataset_version、prompt_version、model_config_hash。
- 生产配置通过 `.env` 注入，代码只引用逻辑通道 fast/quality。
- Prompt 输出结构变化属于 shared-contract breaking change，必须当天通知 A/C/D。

# 12. 技术栈与代码仓库

## 12.1 推荐技术栈

| **领域** | **P0 选择** | **说明** |
|---|---|---|
| 前端 | React + TypeScript + Vite + Ant Design | 表格、表单、抽屉、上传组件满足 P0；TipTap 进入 P1 |
| 后端 | Python + FastAPI + Pydantic | AI/NLP 生态统一，OpenAPI 契约清晰 |
| Agent | LangGraph StateGraph | 展示状态图与条件分支；P0 不依赖复杂 checkpoint 恢复 |
| 存储 | SQLite + SQLAlchemy + JSON files | 单机部署简单，满足课程演示 |
| 模型 | DeepSeek OpenAI-compatible API | 统一 ProviderAdapter；业务层可替换模型 |
| 解析 | python-docx + charset-normalizer | P0 覆盖 docx/txt |
| 测试 | pytest + Vitest + Playwright | 单元、契约、集成、E2E |
| 部署 | Docker Compose | 一条命令启动 web/api 与数据卷 |

## 12.2 仓库结构与代码所有权

```text
novel-screenplay-agent/
├── apps/
│   ├── web/                     # D: React UI
│   └── api/                     # C: FastAPI entry/routes
├── packages/
│   ├── domain/                  # A: Pydantic schemas/enums/IDs
│   ├── agent/
│   │   ├── graph.py             # A
│   │   ├── state.py             # A
│   │   └── corrections/         # A: impact map / apply correction
│   ├── ai/                      # B: semantic task logic
│   ├── prompts/                 # B: versioned prompts
│   ├── infra/                   # C: provider/runtime/logging
│   ├── storage/                 # C: SQLite/artifact repository
│   └── exporters/               # D: docx/markdown templates
├── data/
│   ├── fixtures/golden/         # B owner; all members consume
│   └── annotations/             # B owner
├── tests/
│   ├── unit/                    # owner follows module
│   ├── contract/                # A/C/D shared
│   ├── integration/             # C owner
│   ├── e2e/                     # D owner
│   └── regression/              # B owner
├── demo/
│   └── demo_script.md           # D owner, A review
├── scripts/
│   ├── dev_seed.py
│   └── eval.py                  # B
├── docs/adr/                    # A
├── .github/workflows/ci.yml     # A
├── docker-compose.yml           # C
├── .env.example                 # C
└── README.md                    # A owner; all members update via PR
```

代码所有权原则：每个模块唯一 owner；其他成员需要跨目录大改时先在 Issue/PR 中请求 owner review。Codex 只在个人 feature branch 和责任目录内操作。

Python package discovery 同时包含 `packages*` 与 `apps*`。当前没有 `apps/` 时不影响安装；
C 后续增加 `apps/api` 后，`pip install -e .` 应能发现对应 Python package。

Packaging readiness：`IMPLEMENTED_VERIFIED`。A1.1 已完成 editable install 验证；C 可直接
保留 `apps/api`，无需为了安装发现机制迁移到 `packages/`。

## 12.3 环境变量

```dotenv
DEEPSEEK_API_KEY=
DEEPSEEK_BASE_URL=https://api.deepseek.com
LLM_FAST_MODEL=<configured-fast-model>
LLM_QUALITY_MODEL=<configured-quality-model>
DATABASE_URL=sqlite:///./data/app.db
PROJECT_DATA_DIR=./data/projects
MAX_SOURCE_CHARS=12000
LLM_TIMEOUT_SECONDS=120
LLM_MAX_TASK_RETRIES=1
APP_LOG_LEVEL=INFO
```

## 12.4 本地启动

```bash
cp .env.example .env
docker compose up --build

# API docs: http://localhost:8000/docs
# Web:      http://localhost:5173
```

P0 本地验收要求：从一个干净 clone 按 README 操作，可以创建项目、导入 Golden Chapter、跑完主路径并打开导出文件。

# 13. 非功能需求、安全与可观察性

## 13.1 非功能指标

| **ID** | **指标** | **P0 目标** |
|---|---|---|
| NFR-01 | 进度反馈 | 创建 run 后 2 秒内显示 Phase/Task；轮询间隔 1–2 秒 |
| NFR-02 | 单章端到端耗时 | 5,000 汉字固定样本 P50 ≤ 180 秒（以实际 API 条件记录） |
| NFR-03 | 恢复性 | 失败 Phase 可从上一稳定 artifact 重新执行，不重跑已稳定上游 |
| NFR-04 | 结构化输出 | schema 首次或一次 repair 后成功率 ≥ 98% |
| NFR-05 | 可追溯 | 剧本 block 证据覆盖率 ≥ 95% |
| NFR-06 | 角色本一致性 | Deterministic Core 台词覆盖/文本一致率 = 100% |
| NFR-07 | 可部署 | Docker Compose 在 2–4 CPU / 8 GB RAM 主机运行 |
| NFR-08 | 日志 | 每次 Phase/Task、模型调用、错误与修正具备 trace_id |

## 13.2 数据与密钥

- API key 仅在后端 `.env` 读取，禁止提交到 Git；`.env.example` 只保留空值。
- 原文、剧本和导出文件按 project_id 目录隔离。
- 日志默认记录哈希、ID、长度和指标；正文内容仅在本地调试开关下记录。
- P0 Demo 使用团队自写或权利状态清晰的文本，并记录来源/授权说明。
- P0 无账号系统；删除项目时清理数据库项目记录和项目目录即可。

## 13.3 稳定性策略

| **风险点** | **P0 机制** |
|---|---|
| API 超时/限流 | 指数退避 1 次；保存错误和已完成 artifact |
| JSON 截断/格式错误 | 控制上下文/max_tokens；Pydantic + 一次 repair |
| 重复点击 | active-run 检查 + 前端按钮禁用；Idempotency-Key Stretch |
| 并发修改 | P0 单用户串行编辑；expected_version/409 进入 P1 |
| 局部失败 | 失败 Task/Phase 单独重跑；已稳定上游复用 |
| 模型变化 | model_config 快照 + Golden Fixture 回归 + Prompt 版本锁定 |

## 13.4 观察指标

- 质量：schema_pass_rate、speaker_accuracy、evidence_coverage、rolebook_consistency。
- 性能：phase_latency、task_latency、end_to_end_latency、retry_rate。
- 成本：input_tokens、output_tokens、cache_hit_tokens（若 API 返回）、estimated_cost。
- 体验：pending_review_count、correction_count、rerun_scope_size、export_success_rate。

# 14. 评估方案与创新验证

## 14.1 评估数据

建立一个可复用的小型金标准集：选择悬疑、情感、古风/现实三类文本，每类 10 个片段，每片段 1,000–2,000 汉字。团队标注角色、别名、场景边界、台词说话人和关键事件；20% 样本由两名成员独立标注并解决分歧。

开发早期先使用：1 个 Golden Chapter + 10 个小片段；M3 前扩展到 30 个标注片段和 3 个端到端章节。

## 14.2 P0 对比设置

| **系统** | **描述** | **目的** |
|---|---|---|
| B0 Direct Prompt | 小说文本一次 Prompt 直接生成完整剧本 | 通用聊天式生成基线 |
| B1 Structured Pipeline | 先抽取角色/场景/对白，再逐场生成 | 验证结构化分解价值 |
| B2 P0 Agent | B1 + Human Review + Local Canon + Validator/Repair + Evidence | 验证完整 Agent 闭环 |

P0 额外做两个针对性系统实验：

1. **Rolebook：** Independent LLM Rolebook vs Deterministic Core + LLM Enrichment。
2. **Evidence：** 无证据追踪 vs Evidence Mapping，比较覆盖率与人工定位用时。

Project Memory、角色知识边界和跨章节一致性实验进入 P1。

## 14.3 AI Quality Metrics

这些指标反映概率性 AI 模块质量，通过数据集和实验统计：

| **指标** | **定义** | **P0 目标** |
|---|---|---|
| 角色识别 F1 | canonical 角色集合与金标准比较 | ≥ 0.85 |
| 别名归并 F1 | alias → character 映射比较 | ≥ 0.85 |
| 场景边界 F1 | 允许 ±1 自然段容差 | ≥ 0.75 |
| 说话人准确率 | 正确 speaker 台词数 / 全部台词 | ≥ 0.85 |
| 关键事件保留率 | 剧本覆盖的金标准事件 / 全部事件 | ≥ 0.90 |
| 证据覆盖率 | 含来源或 ADDITION 标记的 block / 全部 block | ≥ 0.95 |

目标值是课程 P0 工程目标；首次先导实验若未达到，报告真实结果并通过误差分析继续迭代。

## 14.4 System Correctness Invariants

这些指标属于确定性工程正确性，作为测试门禁：

| **Invariant** | **定义** | **门禁** |
|---|---|---|
| 角色本台词覆盖率 | Rolebook Core line_id / 完整剧本该角色 line_id | = 1.00 |
| 角色本文本一致率 | 相同 line_id 文本完全一致比例 | = 1.00 |
| ID 引用完整性 | Character/Scene/Span/Line 引用均存在 | = 1.00 |
| 修正传播测试通过率 | 预定义 Alias/Speaker 修正后受影响断言正确更新 | = 1.00 |
| ADDITION 标记完整性 | 无 SourceSpan 的生成 block 均明确标为 ADDITION | = 1.00 |

## 14.5 人工评分

| **维度** | **1–5 分问题** |
|---|---|
| 忠实性 | 关键事件、人物动机和关系是否准确保留 |
| 可拍摄性 | 动作、场景和对白是否具备明确表演/制作表达 |
| 角色声音 | 不同角色的语言与性格是否稳定且可区分 |
| 戏剧节奏 | 冲突、停顿、转折和场尾是否自然 |
| 角色本实用性 | 演员是否能凭角色本理解本场目标、接话和情绪 |
| 可追溯性 | 评审者能否快速定位关键改编的原文依据 |

## 14.6 课程创新点的证据

- 结构化 Agent：用 B0/B1/B2 比较证明结构分解、人机确认和验证修复的增量价值。
- 角色本：用 100% invariant + 与 Independent LLM Rolebook 的人工质量/一致性对比证明“可交付角色资产”。
- 证据链：用 evidence coverage、source localization time 和忠实性评分证明可追溯改编价值。
- 修正传播：用预定义 Alias/Speaker 错误注入与传播测试证明“人工修正进入后续生成”的闭环。
- P1 Project Memory：只有进入多章节后再单独设计跨章节一致性实验，避免与 P0 混写。

## 14.7 AI Semantic Contract Review Gate

B 在正式开发 Prompt 前，必须完成
`notes/contracts/ai_semantic_contract_matrix.md`，逐任务检查：

```text
extract_story_structure
resolve_characters
split_scenes
attribute_dialogue
adapt_scene
enrich_rolebook
semantic_validate
target_repair
```

字段需求分为 `P0_REQUIRED`、`P0_OPTIONAL` 与 `P1`。只有经 B 明确列为
`P0_REQUIRED`，并经 A/B/C 共同确认、具备验证方式的字段，才进入 shared Domain Schema。
未确认问题保持 `PENDING_B_REVIEW`；A 不根据 review question 自行扩展大量 AI semantic
fields。

# 15. 测试与质量门禁

## 15.1 测试层次

| **层** | **范围** | **工具与 P0 门禁** |
|---|---|---|
| Unit | 解析、ID、schema、impact map、Rolebook Core、导出 | pytest；核心确定性模块优先 ≥ 80% |
| Contract | LLM fixture → Pydantic；OpenAPI → frontend types | Golden Fixtures；Schema/API 兼容 |
| Integration | SQLite、文件、Agent Phase、Provider mock | 每个 Phase 可独立执行/重放 |
| Frontend Unit | 结构页、修正表单、Evidence 映射组件 | Vitest |
| E2E | 导入→分析→修正→生成→角色本→证据→导出 | Playwright；Golden Chapter |
| Regression | 30 个标注片段 + 3 个端到端样本 | B 维护指标回归 |
| Demo | 在线运行 + 同 schema 的离线备份产物 | 演示前连续 3 次彩排成功 |

## 15.2 关键测试用例

| **ID** | **输入/操作** | **预期** |
|---|---|---|
| T01 | UTF-8 txt 与 docx 导入 | 段落数、SourceSpan ID、内容 hash 稳定 |
| T02 | 同角色含全名/昵称/称呼 | 归并到同一 character_id 或进入 Review |
| T03 | 双人连续对白 | speaker 推断正确并带 evidence/confidence |
| T04 | 多人同场无主语对白 | 低置信度项进入 Review Queue |
| T05 | 用户改派一条台词 | 对应场景、两个相关角色本和验证报告更新 |
| T06 | 用户修正 Alias | 后续生成上下文和角色显示统一使用 canonical character |
| T07 | 模型返回缺字段 JSON | 一次 repair 成功或形成待确认项 |
| T08 | 生成过程中 API 超时 | 记录错误；已完成上游 artifact 保留；失败 Phase 可重跑 |
| T09 | 角色本生成/导出 | Rolebook Core line_id 覆盖与文本一致 = 100% |
| T10 | 点击剧本对白 | 对照页定位到对应 SourceSpan |
| T11 | 相同输入重复运行 | 输入哈希一致时可复用已稳定 artifact/cache（实现后启用） |
| T12 | 导出 Word/Markdown | 文件可打开，包含版本、角色/场景索引 |
| TS1 | Scene merge/split | Stretch；实现后追加回归测试 |

## 15.3 合并门禁

P0 PR 合并至少满足：

- lint / format / type check（按语言配置）；
- 受影响模块 unit test；
- shared contract 变化时必须更新 fixture/contract test；
- API 变化必须重新生成/验证 frontend types；
- Prompt output contract 变化必须更新 prompt_version 和回归样例；
- main 能启动并打开 Golden Fixture 对应页面。

Schema migration、多人并发/版本冲突测试进入 P1。

# 16. 课程里程碑、小组分工与协作规范

成员 A 为 Tech Lead / Agent 与集成负责人；B 为 AI 与评测负责人；C 为 Backend / Runtime 负责人；D 为 Frontend / Demo / QA 负责人。核心原则：**A 管契约和系统控制，B 管 AI 语义，C 管后端基础设施，D 管用户界面和交付。**

## 16.1 16 周交付节奏

| **时间** | **工程目标** | **主责** | **课程产物** | **退出条件** |
|---|---|---|---|---|
| 第 1–2 周 | 协作演练、需求冻结、Golden 数据、技术 spike、仓库骨架 | 全员 / A | 选题材料 | txt→SourceSpan→结构 JSON 跑通 |
| 第 3 周 | 垂直切片：导入→结构→人工修正→单场剧本 | A/B/C/D | 可运行原型 | Golden Chapter 形成可展示结果 |
| 第 4 周 | P0 架构、创新点、先导实验 | A 主笔；全员供稿 | 开题 PPT + 书面报告 | P0、Schema、OpenAPI、Prompt Contract 冻结基线 |
| 第 5–6 周 | 角色/别名、场景、台词、结构确认页 | B/C/D | 结构化 Alpha | 30 个标注片段第一轮回归完成 |
| 第 7–8 周 | 完整剧本、Rolebook、Evidence、Validator/Repair、导出 | A/B/C/D | P0 Demo 候选 | P0 主路径端到端通过 |
| 第 9–10 周 | 稳定 Demo、修正传播、初版评估 | A 统筹 | 中期 PPT + 书面报告 | Golden Chapter 连续 3 次成功 |
| 第 11–12 周 | 根据 P0 质量决定是否进入 P1 Project Memory / 多章节 | A/B/C | P1 阶段结果 | B0/B1/B2 与 P0 系统实验完成 |
| 第 13–14 周 | 界面打磨、回归、性能与成本优化 | C/D + B | 实验表、演示视频 | P0 指标/Invariant 达到门禁 |
| 第 15 周 | 冻结版本、彩排、文档与答辩材料 | A/D | 结题包 | 干净环境安装与演示脚本通过 |
| 第 16 周 | 正式交付 | 全员 | 结题答辩 + 书面报告 | 系统、代码、数据、报告、PPT、视频齐全 |

## 16.2 四人明确分工与代码所有权

| **成员** | **最终角色** | **核心职责** | **主要代码目录** | **必须交付** | **主要对接** |
|---|---|---|---|---|---|
| **A** | Tech Lead / Agent 与集成负责人 | P0 scope、Domain Schema、AgentState、Phase/Task 状态图、修正传播、确定性验证、CI、主分支集成、课程材料 | `packages/domain/`、`packages/agent/graph.py`、`state.py`、`corrections/`、`docs/adr/` | Schema v0.1.2/v1、Agent 图、ID/版本规范、IMPACT_MAP、CI、集成分支、周验收 | 全员 |
| **B** | AI 与评测负责人 | Prompt、人物/场景/对白语义、剧本生成、语义验证、Golden 数据、评测与误差分析 | `packages/ai/`、`packages/prompts/`、`data/fixtures/`、`data/annotations/`、`scripts/eval.py` | Golden Chapter、30 个标注片段、Prompt 版本库、B0/B1/B2、指标与 error analysis | A、C |
| **C** | Backend / Runtime 负责人 | txt/docx 解析、DeepSeek Adapter、FastAPI、SQLite、artifact persistence、run 管理、日志/成本、Docker | `apps/api/`、`packages/infra/`、`packages/storage/`、`docker-compose.yml` | OpenAPI、ProviderAdapter、DB、可运行 API、日志与成本统计、Docker、Integration tests | A、B、D |
| **D** | Frontend / Demo / QA 负责人 | React、结构确认、剧本/角色本、Evidence 对照、导出模板、E2E、Demo/手册 | `apps/web/`、`packages/exporters/`、`tests/e2e/`、`demo/` | 4 个 P0 主页面、OpenAPI 类型接入、Word/Markdown 模板、Playwright、演示脚本/视频 | C、A |

### A 的边界

A 负责 `apply_correction()`、`get_affected_artifacts()`、`derive_rolebook_core()`、`validate_references()` 等确定性核心。A 不承担日常 React 页面、普通 CRUD 和 Prompt 调参，避免 Tech Lead 被杂务拖成瓶颈。

### B/C 的边界

B 统一通过 C 提供的：

```python
result = await provider.generate_json(...)
```

B 负责“给模型什么、模型应该输出什么、语义是否正确”；C 负责“API 怎么调用、超时/retry、JSON repair、token/cost 怎么记录”。

### C/D 的边界

C 先发布 OpenAPI 契约；D 用生成 TypeScript types + Mock Fixture 开发，不等待后端实现。真实 API 可用后替换 Mock。

## 16.3 四个正式跨成员契约

| **契约** | **Owner** | **内容** | **变更规则** |
|---|---|---|---|
| Domain Schema | A | SourceSpan/Character/Scene/Dialogue/Screenplay/Rolebook/Correction | breaking change 先 ADR/Issue，再更新 fixture/API/tests |
| Golden Fixtures | B | chapter.txt、spans.json、structure.json、screenplay.json、rolebook.json | 变更当天通知全员；用于 Mock 和回归 |
| OpenAPI | C | request/response/error/run status | D 生成 TS types；API breaking change 同步更新 contract test |
| Prompt Contract | B | prompt_id/version/input/output/model config | Prompt 文案可迭代；输出 Schema 受 A 管理 |

## 16.4 关键节点责任矩阵

| **节点** | **A** | **B** | **C** | **D** | **统一验收条件** |
|---|---|---|---|---|---|
| M0 · 第 2 周 | P0/Schema v0.1.2/看板/CI | Golden Chapter + 首批标注 | API/DB/Provider 骨架 | React wireframe + Mock | txt→SourceSpan→structure JSON |
| M1 · 第 3 周 | 状态图 + impact map + 首次联调 | 结构/对白 Prompt + fixture | analyze API + persistence | 导入/结构页 mock→真实 API | 固定一章→结构→Alias/Speaker 修正→单场剧本 |
| M2 · 第 4 周 | 主笔开题与技术口径 | 先导实验/失败案例 | 架构/API/成本截图 | 原型界面/录屏 | 范围、指标、4 契约和分工冻结 |
| M3 · 第 6 周 | Schema v1 freeze | 结构指标可计算 | Correction API/Run API 稳定 | 结构确认页完整 | 30 片段第一轮回归 |
| M4 · 第 8 周 | P0 Alpha + deterministic validator | 剧本 Prompt/semantic validate | generate/storage/runtime | 剧本/角色本/Evidence/导出页面 | P0 主路径端到端 |
| M5 · 第 9–10 周 | 三次彩排/中期材料 | 初版定量评估 | 服务/成本/错误恢复 | 固化 Demo/视频/离线备份 | 连续 3 次成功 |
| M6 · 第 14 周 | 最终验收表/P1 控制 | 基线/误差分析 | 性能/成本优化 | E2E/用户文档/界面打磨 | P0 Quality + Invariant 门禁通过 |
| M7 · 第 15–16 周 | 冻结/答辩/提交 | AI/评估问答 | 架构/工程问答 | 产品演示 | 全部材料齐全 |

## 16.5 团队协作规范（第一次团队开发强制执行）

1. `main` 设置 protected branch，禁止直接 push；所有开发通过 feature branch + PR。
2. 每个任务只有一个 owner，至少一个 reviewer；跨责任目录的大改必须让目录 owner review。
3. Schema / OpenAPI / Prompt output / Golden Fixture 属于共享契约，breaking change 必须当天通知全员。
4. 前端采用 Mock-first；后端采用 Contract-first；任何人都不以“等另一个人写完”为默认工作方式。
5. 每个 PR 至少写明：功能说明、输入/输出、测试命令、截图或样例、已知问题。
6. Codex 仅在个人 feature branch 和责任目录内修改；提交前人工检查 `git status`、`git diff` 和相关测试。
7. API key 只存在 `.env`，禁止进入 Git、截图、Issue 或日志。
8. Golden Chapter 是全队唯一固定端到端回归样本；每周至少从 main 完整跑一次。
9. `main` 始终保持可启动；无法启动或主路径明显破坏的 PR 不合并。
10. 阻塞别人超过半天、共享契约变化、架构假设失效时立即同步；内部实现细节默认异步处理。

## 16.6 Git / PR 首次演练

正式业务开发前安排 60–90 分钟全员演练：

```text
A 创建 repo
→ 四人 clone
→ 每人创建 feature branch
→ 每人修改 README 一行
→ commit / push
→ 开 PR
→ reviewer review
→ merge
→ 其他三人 pull
```

随后故意让两人修改同一行 README，完成一次 conflict 解决。演练结束后再锁 `main` protection 和正式 CODEOWNERS/Review 规则。

建议分支命名：

```text
feat/a-schema
feat/b-dialogue
feat/c-provider
feat/d-structure-page
fix/c-json-repair
exp/b-prompt-v03
```

## 16.7 日常沟通节奏

前两周每人每天异步更新一次：

```text
Done:
Today:
Blocked:
Interface change: yes/no
```

每周只固定两次同步：

| **时间** | **内容** | **时长** |
|---|---|---|
| 周初 | 本周唯一端到端目标、Owner、共享契约变化 | 20–30 min |
| 周中/周末 | Golden Chapter 联调 + main 回归 + 风险更新 | 45–60 min |

以下情况当天同步：Schema 改动、API request/response 改动、Prompt 输出结构改动、Golden Fixture 改动、阻塞超过半天。

## 16.8 A1.1 Contract Closure Gate

A1 与 A2 之间增加 A1.1：

- deterministic entity ID contract；
- typed Correction payload；
- top-level artifact schema_version policy；
- CHARACTER speaker invariant；
- AI Semantic Contract Matrix。

退出条件是 B/C review 后不存在 blocking contract issue。A2 随后才实现 `AgentState`、
`RunStatus`、transition helpers 与 REVIEW bypass；A1.1 不包含这些运行时代码。

# 17. 资源、性能与 API 成本控制

## 17.1 运行资源

| **资源** | **P0 建议** | **说明** |
|---|---|---|
| 开发机 | 4 核 CPU、8 GB RAM、10 GB 磁盘 | 外部 API 推理，无需 GPU |
| 演示机/服务器 | 2–4 核 CPU、8 GB RAM、稳定网络 | Docker Compose 单机部署 |
| 浏览器 | Chrome/Edge 当前稳定版 | 文件上传、轮询、结构表格和对照视图 |
| 账号与密钥 | 1 个组内服务端 API key | 设置预算上限并定期轮换 |
| 测试数据 | 30 个结构标注片段 + 3 个端到端章节 | 团队自写或权利清晰文本 |

## 17.2 单章调用预算

以 3,000–10,000 汉字单章为工程预算单元：1 次全局结构调用、按场景 3–8 次改编调用、1 次语义验证、0–1 次目标修复，总计约 5–11 次模型调用。角色本 Core 通过代码派生，减少按角色重复生成。

| **控制点** | **措施** |
|---|---|
| 上下文 | 只传当前场景、必要相邻摘要、角色卡和 Local Canon |
| 缓存 | source/local_canon/prompt/model 配置哈希一致时复用稳定产物 |
| 重算 | 按 IMPACT_MAP 重跑受影响 Phase/Scene |
| 模型路由 | 结构任务使用 fast；创作与目标修复使用 quality |
| 输出 | 结构节点限制字段长度；剧本节点按场景设置 max_tokens |
| 预算 | 每次调用记录 token 与 estimated_cost；项目设置 hard_limit |

```text
estimated_cost =
    input_tokens  / 1_000_000 * input_price
  + output_tokens / 1_000_000 * output_price
```

模型价格表作为配置数据维护，每次正式评估运行前记录实际价格和 model id。

## 17.3 性能优化顺序

1. 记录 Phase/Task 级 latency 与 token，识别最高成本节点。
2. 收紧逐场上下文和 schema 字段。
3. 启用哈希缓存与受影响范围重算。
4. 主路径稳定后，再并发执行互相独立的 scene，最大并发 2–3。
5. 以回归指标约束模型路由和 Prompt 压缩；优化不能破坏 Golden Regression。

# 18. 风险登记与缓解

| **风险** | **概率/影响** | **触发信号** | **缓解与 owner** |
|---|---|---|---|
| 多人对话说话人错误 | 高 / 高 | speaker confidence 低；人工改派多 | 规则证据等级、cast 约束、Review Queue；B |
| 单章上下文/角色漂移 | 中 / 高 | 角色名/关系在不同场景冲突 | Local Canon、逐场输入、Validator；B/A |
| 剧本与角色本不一致 | 中 / 高 | 相同 line_id 文本不同 | CanonicalScreenplay + Deterministic Core + 100% invariant；A/D |
| 证据链覆盖不足 | 中 / 高 | 无 SourceSpan 且未标 ADDITION 的 block 增多 | Schema + validator + Evidence UI；A/B/D |
| 模型 JSON 波动 | 中 / 中 | schema failure 上升 | Pydantic、一次 repair、Golden Regression；B/C |
| API 延迟影响演示 | 中 / 高 | P50 超标或限流 | 场景缓存、固定演示样本、离线备份产物；C/D |
| 需求膨胀 | 高 / 高 | Memory/PDF/视频/协作提前进入 | P0/P1/P2 变更门；A |
| 前后端字段漂移 | 中 / 高 | 联调频繁 422 / TS 类型冲突 | A 管 Schema、C 管 OpenAPI、D 生成类型、Contract Test |
| C 成为全队瓶颈 | 中 / 高 | B/D 持续等待后端 | Contract-first、Mock-first；修正传播转由 A；A/C |
| Git/PR 误操作 | 中 / 高 | main 被直接 push、冲突频繁 | protected main、首次演练、单 owner + reviewer；A |
| 评估样本不足 | 中 / 高 | 创新点只有案例展示 | 第 2 周先 10 片段，M3 前 30 片段；B/A |
| 版权与隐私 | 中 / 高 | 使用来源不明文本/API key 泄露 | 权利清晰文本、`.env`、正文日志默认关闭；A/D/C |

## 18.1 Go / Hold 判断

**第 4 周 Go 条件：** Golden Chapter 可以完成 txt/docx 导入、角色/场景/对白结构化、至少一处 Alias/Speaker 人工修正和一场剧本生成；四个共享契约均有 owner；API 预算确定；至少 10 个标注片段已可用于先导实验。

**第 8 周 P0 收敛条件：** 优先冻结 Rolebook Core 100% 一致性、Evidence Mapping、Alias/Speaker 修正传播、Validator/Repair 和导出。Scene merge/split、SSE、跨章节 Memory、用户触发局部重写不影响 P0 验收。

# 19. 验收清单与近期执行

## 19.1 P0 Definition of Done

- Docker Compose 一条命令启动 web 与 api。
- 固定 txt/docx 样本可完成导入并生成稳定 SourceSpan。
- 结构页可查看角色、别名、场景、台词、confidence 与 Review Queue。
- 角色/别名和台词归属修正可保存，并按固定 IMPACT_MAP 更新正确下游产物。
- 完整剧本包含标准场次、动作、对白、旁白和 source_span_ids / ADDITION 标记。
- 1–3 个主要角色本的 Deterministic Core 与完整剧本台词覆盖/文本一致率均为 100%。
- 对照视图可从剧本 block 定位到原文 SourceSpan。
- Validator 可区分 error/warning/info；至少支持明确局部问题的 Automatic Target Repair。
- Markdown 与 Word 导出成功，文件含版本、角色/场景索引。
- B0/B1/B2、Rolebook system experiment、Evidence experiment、自动指标和人工评分可复现。
- README、架构图、OpenAPI、Prompt 版本、测试与 Demo Script 齐全。
- `main` 受保护且从干净 clone 可按 README 启动。

P0 Stretch/P1 不作为上述 DoD 前置条件：SSE、Scene merge/split、TipTap、通用依赖 DAG、Schema migration、optimistic locking、跨章节 Project Memory、用户触发任意局部重写。

## 19.2 固定演示材料

| **材料** | **要求** |
|---|---|
| Golden Chapter | 约 4,000–6,000 汉字，2–4 场，3–5 个角色，包含别名和至少一处歧义对白 |
| 预设修正 | 一处 Alias 归并、一处 Speaker 改派、一处 Evidence 定位 |
| 稳定版本 | 在线运行版本 + 同 Schema 离线备份产物 |
| 展示指标 | 角色/台词准确率、Evidence coverage、Rolebook invariant、耗时与 token/cost |
| 讲述顺序 | 痛点 → Agent Phase/Task → Human Review → Canonical assets → Evidence → 量化评估 |

## 19.3 开发启动的前 8 项任务

0. **全员，A 主持：**完成 60–90 分钟 Git/PR/conflict 演练；设置 protected main、分支命名和 reviewer 规则。
1. **A 负责，C/D 配合：**创建 monorepo、CI、Docker Compose、FastAPI/React 最小启动骨架。
2. **A 负责，B/C 评审：**定义 SourceSpan、Character、Scene、DialogueLine、ScreenplayScene、RolebookCore、CorrectionRule 的 Pydantic Schema v0.1.2 与 ID 规范。
3. **B 负责，全员参与：**准备 1 个 Golden Chapter + 10 个小片段，完成第一轮人工标注和 Golden Fixtures。
4. **C 负责：**实现 txt/docx → NormalizedDocument → SourceSpan，内容哈希与 SQLite/Artifact Repository 骨架。
5. **C 负责，B 提供 Prompt Contract：**实现 DeepSeek ProviderAdapter、调用日志、JSON 校验与一次 repair。
6. **A 负责图/状态/修正映射，B/C 接节点：**完成 INGEST → ANALYZE → (REVIEW bypass) → REVIEW 的状态切片。
7. **D 负责：**用 Golden Fixture 完成导入页和结构确认页 Mock；通过 OpenAPI 生成类型后接真实 API。
8. **全员第一次垂直联调：**只验收 `固定一章 → SourceSpan → StoryStructure → Alias/Speaker 修正 → 一场规范化剧本`。

**当前最优先交付：**

```text
Golden Chapter
→ SourceSpan
→ Character / Alias / Scene / Dialogue
→ Human Review
→ One Canonical Screenplay Scene
```

该切片同时验证文件解析、模型接入、Schema、Agent Phase/Task、Local Canon、人机确认和前后端契约，是开题先导实验与后续 P0 的共同基础。

# 附录 A：核心 JSON 样例

## A.0 SourceSpan

```json
{
  "id": "src:doc_01:1:42",
  "document_id": "doc_01",
  "chapter_index": 1,
  "paragraph_index": 42,
  "original_text": "原始段落文本",
  "normalized_text": "规范化后的段落文本",
  "source_version": 1
}
```

`id` 是唯一 SourceSpan 标识；不再定义同义的 `source_span_id` 字段。

## A.1 Scene

```json
{
  "id": "scene:proj_demo:0001",
  "chapter_id": "chapter:proj_demo:0001",
  "source_span_ids": [
    "src:doc_01:1:38",
    "src:doc_01:1:42"
  ],
  "location": "城中旧巷",
  "time_of_day": "NIGHT",
  "cast_ids": ["char:proj_demo:0001", "char:proj_demo:0002"],
  "summary": "两人躲避追踪，信任关系出现转折。",
  "beats": [
    {"id": "beat_01", "text": "两人进入旧巷"},
    {"id": "beat_02", "text": "苏晚质问林澈"}
  ],
  "boundary_reason": "location_and_event_goal",
  "confidence": 0.93
}
```

## A.2 DialogueLine

```json
{
  "id": "line:scene:proj_demo:0001:0018",
  "scene_id": "scene:proj_demo:0001",
  "speaker_id": "char:proj_demo:0002",
  "speaker_type": "CHARACTER",
  "text": "你到底惹了什么人？",
  "emotion": "紧张且愤怒",
  "cue_before": "林澈提醒她保持安静",
  "source_span_ids": ["src:doc_01:1:42"],
  "evidence_level": "E2",
  "confidence": 0.86,
  "review_status": "APPROVED"
}
```

## A.3 CorrectionRule

```json
{
  "id": "rule:proj_demo:0007",
  "project_id": "proj_demo",
  "type": "REASSIGN_SPEAKER",
  "scope": "SCENE",
  "payload": {
    "dialogue_line_id": "line:scene:proj_demo:0001:0018",
    "from_character_id": "char:proj_demo:0001",
    "to_character_id": "char:proj_demo:0002"
  },
  "affected_ids": [
    "scene:proj_demo:0001",
    "rolebook:proj_demo:char:proj_demo:0001",
    "rolebook:proj_demo:char:proj_demo:0002"
  ],
  "created_by": "user",
  "version": 1
}
```

# 附录 B：Prompt 模板骨架

```text
[SYSTEM]
You are the structure extraction node of a novel-to-screenplay agent.
Return one JSON object matching schema_version={schema_version}.
Use only character IDs and source span IDs provided by the application.
Mark uncertainty with confidence and review_reason.

[LOCAL_CANON]
{local_canon_json}

[TASK]
Extract characters, aliases, scenes, beats, and dialogue attribution.
Every extracted claim must reference source_span_ids.

[SOURCE_SPANS]
{source_spans_json}

[OUTPUT_SCHEMA]
{json_schema}

[FINAL_CHECK]
1. Every referenced ID exists.
2. Ambiguous speaker assignments include alternatives.
3. The response contains valid JSON only.
```

> **SUPERSEDED（Domain Contract v0.1.2+）：**上述第 2 条中的 `alternative_speakers`
> 仅指 raw/review-only semantic metadata，不是 canonical `DialogueLine` 字段。说话人歧义通过
> `review_status` 与 pending review workflow 进入人工确认；raw candidates 在 canonical
> normalization 前剥离。此注释保留 v1.3 的历史上下文，不新增 shared field。

## B.1 剧本改编约束

- 每次处理一个 scene，输入固定 source spans、cast、beats、canon 和前后摘要。

- 动作使用可观察表达；心理活动映射为动作、停顿或旁白。

- 对白保留角色口吻，关键原句使用 QUOTE，改写使用 PARAPHRASE。

- 新增桥接内容使用 ADDITION 并填写 rationale。

- 输出只引用应用提供的 character_id、scene_id 和 source_span_ids 中的有效 ID。

# 附录 C：架构决策记录（ADR）

| **ADR** | **决策**                 | **理由**                           | **复审触发**                         |
|---------|--------------------------|------------------------------------|--------------------------------------|
| ADR-001 | 单 Orchestrator 状态图   | 控制范围清晰，便于调试、展示和量化 | 出现高度独立的并行专家任务           |
| ADR-002 | 完整剧本作为规范源       | 保证角色本逐行一致                 | 出现多轨并行剧本产品需求             |
| ADR-003 | SQLite + JSON            | 课程期开发快，版本与结构可检查     | 多人协作或高并发部署                 |
| ADR-004 | 单章为 P0 单元           | 压缩风险，形成稳定闭环             | 单章指标与演示连续通过               |
| ADR-005 | P0 Local Canon；P1 Project Memory | 单章先验证修正闭环，跨章节再引入长期记忆 | 进入多章节处理 |
| ADR-006 | DeepSeek ProviderAdapter | 统一成本、模型切换与实验记录       | 更换服务商或引入本地模型             |
| ADR-007 | JSON + Pydantic 双层校验 | 保障节点契约与错误定位 | 采用原生严格 schema 仍保留服务端校验 |
| ADR-008 | P0 固定修正影响映射 | 降低第一次团队开发的依赖图复杂度 | 修正类型/产物依赖显著增加 |
| ADR-009 | P0 轮询优先，SSE Stretch | 先稳定端到端主路径与 OpenAPI | 轮询体验成为明显瓶颈 |
| ADR-010 | Mock-first + Contract-first | 降低 B/C/D 相互等待和字段漂移 | 进入高度动态原型阶段 |
| ADR-011 | P0 Contract Closure | deterministic IDs、typed corrections、artifact schema versioning、speaker invariant；RunStatus 延后到 A2 | B/C 提出新的 blocking contract issue |

# 附录 D：课程映射与参考资料

## D.1 课程考察点映射

| **课程考察点** | **项目证据**                                            |
|----------------|---------------------------------------------------------|
| 系统完成度     | 前后端、Agent、存储、导出、测试与部署构成完整可运行系统 |
| 方法创新性     | P0：结构化 Agent、角色本确定性 Core、证据链、修正传播与目标修复；P1：项目记忆 |
| 可行性         | 单章 P0、外部 API、单机部署、12 周里程碑与退出条件      |
| 价值导向       | 面向编剧、短剧、配音和演员的可交付资产                  |
| 可展示/评估    | 固定演示闭环、标注集、基线/消融、自动与人工指标         |
| 报告质量       | 工程文档、架构图、实验表、风险登记、版本记录和答辩材料  |

## D.2 项目内部依据

- 《小说转剧本工具_想法文档.md》，2026-09-02。

- 《人工智能应用实践-0901_final.pptx》，2026-09-01。

- 《分工及重要事项.md》，2026-09-04。

## D.3 官方技术资料

- [<u>DeepSeek API Quick Start</u>](https://api-docs.deepseek.com/)

- [<u>DeepSeek JSON Output</u>](https://api-docs.deepseek.com/guides/json_mode/)

- [<u>DeepSeek Tool Calls</u>](https://api-docs.deepseek.com/guides/tool_calls/)

- [<u>DeepSeek Models & Pricing</u>](https://api-docs.deepseek.com/quick_start/pricing/)

- [<u>LangGraph Overview</u>](https://docs.langchain.com/oss/python/langgraph/overview)

- [<u>FastAPI Documentation</u>](https://fastapi.tiangolo.com/)

- [<u>Pydantic Documentation</u>](https://docs.pydantic.dev/)

*模型名称、能力与价格按运行日配置。开题、中期、结题实验均记录官方页面日期、/models 返回值与 model_config_hash。*
