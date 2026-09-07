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
| 版本          | v1.1 · 四人分工与进度基线                            |
| 日期          | 2026-09-02                                           |
| 课程          | 人工智能应用实践（2026 秋）                          |
| 项目组        | 四人课程项目组（正式组名待填）                       |
| 负责人 / 成员 | 成员 A（项目负责人）/ 成员 B、C、D（姓名待填）       |
| 文档用途      | 组内开发基线、开题材料底稿、中期 Demo 与结题验收依据 |

## 版本边界

| **层级**    | **交付范围**                                                                        | **定位**            |
|-------------|-------------------------------------------------------------------------------------|---------------------|
| P0 课程 MVP | 单章 txt/docx；结构解析；完整剧本；主要角色本；证据链；人工修正；Markdown/Word 导出 | 第 9–10 周稳定 Demo |
| P1 质量增强 | 多章节；项目级记忆；角色知识边界；局部重写；更完整的一致性检查                      | 结题质量与创新展示  |
| P2 产品路线 | PDF/EPUB；分集器；分镜；短视频；协作；制作清单；排练模式                            | 课程后续扩展        |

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

- P0 需求进入当前迭代；P1 需求在 P0 闭环稳定后进入；P2 需求保留接口与数据兼容性。

- 每次模型调用记录 model、prompt_version、input_hash、token_usage、latency 和 stage。

- 所有结构化输出通过 Pydantic 校验后进入数据库；失败项进入一次格式修复与人工确认。

- 完整剧本是唯一规范化剧本源；角色本按 line_id 和 scene_id 从完整剧本派生。

# 1. 项目定义与成功标准

## 1.1 项目定位

小说转剧本 Agent 是面向小说作者、编剧与短剧团队、配音团队的 AI 剧本生产工作台。系统接收格式较松散的小说文本，生成结构化故事数据、可编辑的完整剧本以及按角色组织的角色本，并保留原文到剧本的可追溯映射。

## 1.2 核心问题

| **问题**               | **工程回答**                                               | **验收信号**                |
|------------------------|------------------------------------------------------------|-----------------------------|
| 长文本结构松散         | 建立章节、段落、SourceSpan、场景、角色、台词的统一内部表示 | 结构 JSON 通过 schema 校验  |
| 别名与台词归属易错     | 角色实体归并 + 上下文说话人推断 + 低置信度人工确认         | 角色/台词指标达到目标       |
| 生成结果缺少控制       | 结构确认门、局部重写、项目规则和依赖感知重算               | 修正结果传播到后续产物      |
| 角色本与完整剧本易漂移 | 角色本从规范化完整剧本按 ID 派生                           | 台词覆盖率与文本一致率 100% |
| 创作者难以信任改编     | 每个剧本块记录 source_span_ids 和 transformation_type      | 证据覆盖率达到 95%          |

## 1.3 课程成功标准

- 可行性：3–4 人在 12 周核心开发周期内完成 P0，并在普通笔记本或云主机上运行。

- 创新性：突出角色本派生、改编证据链、人工修正传播和项目级记忆。

- 价值：输出可直接阅读、排练、配音或继续编辑的剧本资产。

- 可展示性：5 分钟内完整演示导入、解析、修正、生成、对照和导出。

- 可评估性：使用人工标注样本、单轮 Prompt 基线、模块消融与端到端质量评分。

# 2. 范围、优先级与演示闭环

## 2.1 P0 输入与输出

| **类型** | **P0 契约**                                                | **约束**                                  |
|----------|------------------------------------------------------------|-------------------------------------------|
| 输入     | 直接粘贴、.txt、.docx；单章 3,000–10,000 汉字              | UTF-8；文档统一转纯文本并保留段落边界     |
| 结构输出 | 角色、别名、场景、事件节拍、台词、说话人置信度、SourceSpan | JSON schema_version 固定                  |
| 内容输出 | 短剧格式完整剧本；1–3 个主要角色角色本                     | 角色本引用完整剧本 line_id                |
| 编辑输出 | 角色名、别名、台词归属、场景边界的人工修正                 | 每条修正记录 scope 与 affected_ids        |
| 导出     | Markdown 与 Word                                           | 导出文件包含版本、生成时间和角色/场景索引 |

## 2.2 功能优先级

| **ID** | **功能**           | **优先级** | **完成定义**                                |
|--------|--------------------|------------|---------------------------------------------|
| FR-01  | 创建项目与导入文本 | P0         | 文本清洗并生成稳定段落 ID                   |
| FR-02  | 章节/场景拆分      | P0         | 用户可查看、合并和拆分场景                  |
| FR-03  | 角色与别名识别     | P0         | 别名映射到 canonical_character_id           |
| FR-04  | 台词与说话人识别   | P0         | 每条台词含 speaker_id、confidence、evidence |
| FR-05  | 结构确认工作台     | P0         | 低置信度项集中展示并可保存修正              |
| FR-06  | 完整剧本生成       | P0         | 每个场景包含场次、时空、角色、动作、对白    |
| FR-07  | 主要角色角色本     | P0         | 含剧情摘要、目标、本人台词、接话提示、情绪  |
| FR-08  | 原文—剧本证据链    | P0         | 点击剧本块定位到原文 SourceSpan             |
| FR-09  | 修正传播           | P0         | 重算受影响的结构、剧本与角色本              |
| FR-10  | 一致性检查         | P0         | 输出机器规则结果与 LLM 语义问题列表         |
| FR-11  | 项目级记忆         | P1         | 别名、人物事实、风格和保留规则跨章节复用    |
| FR-12  | 局部重写与版本     | P1         | 保留旧版本并生成差异摘要                    |

## 2.3 标准演示路径

1.  粘贴一章固定演示小说，创建项目。

2.  点击“解析故事”，展示运行阶段与进度。

3.  查看角色、别名、场景和台词归属。

4.  修正一处别名映射与一处说话人错误。

5.  保存修正规则，展示 affected stages。

6.  生成规范化完整剧本。

7.  选择主要角色，展示角色本与接话提示。

8.  打开对照视图，点击台词定位原文证据。

9.  导出完整剧本和角色本 Word 文件。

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

- 渐进呈现：前端持续显示 Stage、进度、耗时、重试和待确认数量。

- 结果可交付：完整剧本与角色本使用稳定模板并携带版本号。

# 4. 总体系统架构

系统采用前后端分离的单体应用，AI 流程由状态图编排，数据以 SQLite 元数据和版本化 JSON 产物共同保存。P0 使用外部大模型 API 完成推理，开发与演示机器承担文件解析、状态管理、校验、缓存和导出。

```mermaid
flowchart TD
    U["用户：作者 / 编剧 / 配音团队"] --> W["Web 工作台"]
    W --> API["FastAPI 服务"]
    API --> A["Agent Orchestrator"]
    A --> T["类型化工具：解析 / 生成 / 校验 / 导出"]
    T --> D["SQLite + 版本化 JSON"]
    A <--> M["DeepSeek ProviderAdapter"]
```

*图 1 系统总体架构*

| **层** | **组件**                    | **职责**                                         |
|--------|-----------------------------|--------------------------------------------------|
| Web    | React + TypeScript + TipTap | 上传、结构确认、剧本编辑、对照视图、角色本、导出 |
| API    | FastAPI + OpenAPI + SSE     | 项目接口、运行触发、流式进度、文件下载           |
| Agent  | LangGraph StateGraph        | 规划、阶段路由、状态持久化、条件重试、人工确认   |
| Tool   | Python typed tools          | 解析、实体归并、场景/对白抽取、生成、校验、导出  |
| Data   | SQLite + project files      | 元数据、结构产物、版本、修正规则、调用日志、缓存 |
| Model  | DeepSeek API adapter        | 结构化抽取、剧本改编、语义一致性检查             |

## 4.1 架构原则

- 工作流确定性：业务阶段由代码定义，模型负责需要语义判断的节点。

- 契约优先：节点输入输出均为 Pydantic 模型，跨层共享 schema_version。

- 影响面最小：修正触发依赖感知重算，稳定产物继续复用。

- 可替换模型：ProviderAdapter 屏蔽模型名、端点和参数差异。

- 可观察运行：每个 stage 可单独重放、比对、计时和统计 token。

# 5. Agent 设计

## 5.1 Agent 定义

本项目将 Agent 定义为具有持久状态、工具调用、条件分支、质量校验、局部修复和人工反馈入口的任务执行系统。单 Orchestrator 维护项目状态并选择下一阶段，类型化工具完成具体操作，Validator 决定继续、修复或请求用户确认。

```mermaid
flowchart TD
    I[INGEST] --> A[ANALYZE]
    A --> R[REVIEW]
    R --> P[ADAPT]
    P --> D[DERIVE]
    D --> V[VERIFY]
    V -->|通过| E[EXPORT]
    V -->|发现问题| X[REPAIR]
    X --> V
    PM[PROJECT MEMORY] -.-> A
    PM -.-> P
    PM -.-> X
```

*图 2 Agent 状态图与修复回路*

## 5.2 AgentState

```python
class AgentState(TypedDict):
    project_id: str
    run_id: str
    source_artifact_id: str
    target_format: Literal["short_drama"]
    stage: Stage
    structure_artifact_id: str | None
    screenplay_artifact_id: str | None
    rolebook_artifact_ids: list[str]
    correction_rule_ids: list[str]
    pending_review_ids: list[str]
    validation_issues: list[ValidationIssue]
    retry_count: dict[str, int]
    prompt_versions: dict[str, str]
```

## 5.3 状态与转移

| **状态** | **主要输入**               | **产物**                        | **转移条件**                 |
|----------|----------------------------|---------------------------------|------------------------------|
| INGEST   | 文件/文本                  | NormalizedDocument + SourceSpan | 解析成功 → ANALYZE           |
| ANALYZE  | SourceSpan + project rules | StoryStructure                  | 低置信度项 → REVIEW          |
| REVIEW   | 待确认项                   | CorrectionRule                  | 用户确认 → ADAPT             |
| ADAPT    | 结构 + 改编配置            | CanonicalScreenplay             | schema 通过 → DERIVE         |
| DERIVE   | CanonicalScreenplay        | Rolebook\[\]                    | 覆盖校验 → VERIFY            |
| VERIFY   | 全部产物                   | ValidationReport                | 通过 → EXPORT；问题 → REPAIR |
| REPAIR   | issue + affected IDs       | 新版本局部产物                  | 回到 VERIFY                  |
| EXPORT   | 通过验收的版本             | DOCX/MD/JSON                    | run = SUCCEEDED              |

## 5.4 工具注册表

| **Tool**                | **输入**                  | **输出**             | **执行方式** |
|-------------------------|---------------------------|----------------------|--------------|
| parse_source            | file/text                 | NormalizedDocument   | 确定性代码   |
| index_source_spans      | paragraphs                | SourceSpan\[\]       | 确定性代码   |
| extract_story_structure | spans + rules             | StoryStructure       | LLM JSON     |
| resolve_characters      | mentions + context        | Character\[\]        | 规则 + LLM   |
| split_scenes            | chapter + events          | Scene\[\]            | LLM JSON     |
| attribute_dialogue      | scene spans + cast        | DialogueLine\[\]     | 规则 + LLM   |
| adapt_scene             | scene + canon + style     | ScreenplayScene      | LLM JSON     |
| derive_rolebook         | screenplay + character_id | Rolebook             | 确定性代码   |
| validate_artifacts      | all artifacts             | ValidationReport     | 规则 + LLM   |
| apply_corrections       | CorrectionRule\[\]        | AffectedArtifact\[\] | 依赖图       |
| export_project          | version + format          | ExportArtifact       | 模板化代码   |

# 6. 核心 AI 流水线

## 6.1 文本规范化与 SourceSpan

导入模块统一换行、编码、空白、引号与章节标题，同时保留原始字符偏移。每个自然段切成稳定 SourceSpan，后续角色、场景、台词和剧本块均引用这些 ID。SourceSpan 在同一 source_version 内保持不变。

```json
{
  "source_span_id": "src:{document_id}:{chapter_index}:{paragraph_index}",
  "id": "src:doc_01:001:0042",
  "text": "...",
  "char_start": 1382,
  "char_end": 1468,
  "source_version": 1
}
```

## 6.2 全局结构分析

Agent 先生成本章的角色候选、别名、主要事件、时空线索和初步场景，再按场景补齐台词与说话人。结构合并节点依据 canonical name、共现上下文和人工规则完成实体归并，并将歧义项加入 review queue。

## 6.3 角色与别名归并

- 候选发现：规则捕捉显式人名、称呼、引号前后的说话标签；LLM 补充隐式人物。

- 实体归并：姓名、别名、身份称呼和上下文共现形成候选组。

- 规范化：每个角色分配 canonical_character_id，全部 mention 指向该 ID。

- 置信度：high 自动通过；medium/low 进入结构确认页。

## 6.4 场景拆分

场景边界综合地点、时间、人物组合、事件目标和叙事节奏。Scene 同时保存 source_span_ids、location、time_of_day、cast_ids、summary、beats 和 boundary_reason，用户可执行 merge/split。

## 6.5 台词与说话人归属

| **证据等级** | **示例**                       | **处理**                          |
|--------------|--------------------------------|-----------------------------------|
| E1 显式      | “……”林澈说。                   | 规则直接归属并记录显式证据        |
| E2 近邻      | 上一句点名角色，下一句省略主语 | 规则候选 + LLM 判别               |
| E3 轮换      | 双人连续对话                   | 轮换假设 + 语义验证               |
| E4 歧义      | 多人同场、无提示对白           | LLM 候选概率 + 人工确认           |
| E5 内心/旁白 | 心理活动或叙述声音             | speaker_type=inner_voice/narrator |

## 6.6 剧本改编

- 逐场生成：一次模型调用只处理一个场景及必要的前后摘要。

- 规范输入：场景结构、角色卡、项目规则、原文 SourceSpan 和改编参数。

- 规范输出：heading、cast、action、dialogue、voice_over、source_span_ids。

- 改编标记：QUOTE、PARAPHRASE、VISUALIZE、COMPRESS、ADDITION。

## 6.7 角色本派生

角色本采用确定性派生：按 character_id 扫描规范化完整剧本，提取相关场景和 line_id，再由轻量模型补充本场目标、情绪与对手提示。本人台词文本直接复用规范化剧本，保持逐行一致。

## 6.8 一致性检查

| **检查层** | **规则**                                                          |
|------------|-------------------------------------------------------------------|
| Schema     | 必填字段、枚举、ID 引用、列表类型、版本字段                       |
| 结构       | 场次连续、角色存在、SourceSpan 存在、同 ID 唯一                   |
| 角色本     | 本人台词覆盖率 100%；line_id 和文本与完整剧本一致                 |
| 证据       | 每个动作/对白块含 source_span_ids 或 transformation_type=ADDITION |
| 剧情       | 关键事件、角色知识边界、关系和时间线满足项目 canon                |
| 语言       | 角色称呼与台词风格保持稳定；问题以 issue_code 输出                |

# 7. 项目记忆、证据链与人工修正

## 7.1 三层记忆

| **记忆层**     | **内容**                                          | **存储与检索**                    |
|----------------|---------------------------------------------------|-----------------------------------|
| Working State  | 当前 run、stage、输入输出 ID、待确认项、重试次数  | LangGraph checkpoint + agent_runs |
| Project Canon  | 角色、别名、关系、已确认事实、风格、保留/压缩规则 | versioned project_memory.json     |
| Evidence Index | SourceSpan、场景、台词、剧本块之间的引用          | artifact JSON + SQLite 索引       |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><p><strong>P0 实施选择</strong></p>
<p>项目记忆采用结构化 JSON 与 SQLite 查询。向量数据库进入多章节检索阶段；单章 MVP 通过 character_id、scene_id、source_span_id 和关键词即可完成可靠检索。</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## 7.2 改编证据链

每个 ScreenplayBlock 保存来源、变换类型和置信度。对照视图依据 source_span_ids 高亮原文；AI 补充内容使用 ADDITION 并填写 rationale。证据链同时服务用户信任、错误定位和实验评估。

```json
{
  "block_id": "blk_003_007",
  "scene_id": "scene_003",
  "block_type": "dialogue",
  "line_id": "line_018",
  "speaker_id": "char_suwan",
  "text": "...",
  "source_span_ids": ["src:doc_01:001:0042"],
  "transformation_type": "PARAPHRASE",
  "confidence": 0.91
}
```

## 7.3 修正规则与影响传播

| **修正类型** | **规则示例**             | **自动失效与重算**                                  |
|--------------|--------------------------|-----------------------------------------------------|
| 角色归并     | “少爷” → char_luchen     | 角色清单、场景 cast、台词 speaker、剧本称呼、角色本 |
| 台词改派     | line_018 → char_suwan    | 对应场景剧本、相关角色本、一致性报告                |
| 场景合并     | scene_003 + scene_004    | 场次编号、剧本场景、角色本、导出                    |
| 场景拆分     | 在 source_span_42 后拆分 | 两个场景及其全部下游产物                            |
| 保留形式     | 某心理描写保留为旁白     | 对应场景改编与证据链                                |
| 风格规则     | 角色口吻简短克制         | 后续生成场景；既有场景按用户触发局部重写            |

## 7.4 版本与失效机制

- artifact 采用 immutable version；新结果写入 version+1 并保留 parent_artifact_id。

- 依赖边由 artifact_dependencies 保存；修正命中上游 ID 后执行 downstream invalidation。

- 缓存键由 source_hash + rules_hash + prompt_version + model_config_hash 组成。

- 前端展示当前版本、上次修改者、生成时间和差异摘要。

# 8. 数据模型与存储设计

## 8.1 存储策略

P0 采用 SQLite + 版本化 JSON 文件。关系表承载项目、运行、规则、产物索引与调用日志；复杂故事结构以 JSON 保存并由 Pydantic 统一读写。该方案兼顾开发速度、可观察性和后续迁移。

| **表**                | **关键字段**                                                | **用途**                  |
|-----------------------|-------------------------------------------------------------|---------------------------|
| projects              | id, name, target_format, status, current_version            | 项目元数据                |
| source_documents      | id, project_id, filename, sha256, text_path, version        | 源文档与内容哈希          |
| artifacts             | id, project_id, type, version, path, schema_version, status | 结构/剧本/角色本/报告索引 |
| artifact_dependencies | upstream_id, downstream_id, relation                        | 影响传播与局部重算        |
| correction_rules      | id, project_id, type, scope, payload, affected_ids          | 人工修正与项目规则        |
| agent_runs            | id, project_id, stage, status, checkpoint, error            | 运行状态与恢复            |
| llm_calls             | run_id, stage, model, prompt_version, tokens, latency, cost | 质量、性能与成本统计      |
| exports               | id, artifact_version, format, path, created_at              | 下载与版本追踪            |

## 8.2 核心领域对象

| **对象**        | **关键字段**                                         | **不变量**                         |
|-----------------|------------------------------------------------------|------------------------------------|
| Character       | id, name, aliases, role_type, traits, knowledge      | alias 在项目版本内唯一指向一个角色 |
| Scene           | id, source_span_ids, location, time, cast_ids, beats | span 顺序递增；cast 引用有效       |
| DialogueLine    | id, scene_id, speaker_id, text, confidence, evidence | speaker 或 narrator 类型明确       |
| ScreenplayScene | id, source_scene_id, blocks, cast_ids                | 全部 block ID 唯一                 |
| Rolebook        | character_id, scene_entries, line_ids, cues          | 本人台词与完整剧本逐行一致         |
| CorrectionRule  | type, scope, payload, affected_ids, version          | 规则可审计并可撤销                 |

## 8.3 目录布局

```text
data/projects/{project_id}/
├── source/
│   ├── v001_original.docx
│   ├── v001_normalized.txt
│   └── v001_spans.json
├── artifacts/
│   ├── structure/v001.json
│   ├── screenplay/v003.json
│   ├── rolebooks/char_suwan/v003.json
│   └── validation/v003.json
├── exports/
│   ├── screenplay_v003.docx
│   └── rolebook_char_suwan_v003.docx
└── project_memory/
    └── canon_v004.json
```

## 8.4 Schema 版本管理

- 所有 JSON 顶层包含 schema_version、artifact_id、project_id、version、created_at。

- 读取旧版本时先执行 migration；写入始终使用当前 schema。

- 测试夹具覆盖至少一个旧版本迁移样例。

# 9. 后端 API 契约

## 9.1 REST 接口

| **方法** | **路径**                            | **职责**                             |
|----------|-------------------------------------|--------------------------------------|
| POST     | /api/projects                       | 创建项目                             |
| POST     | /api/projects/{id}/sources          | 上传/粘贴小说                        |
| POST     | /api/projects/{id}/runs/analyze     | 启动结构分析                         |
| GET      | /api/runs/{run_id}                  | 查询状态、阶段、进度和错误           |
| GET      | /api/runs/{run_id}/events           | SSE 推送 stage/progress/review/error |
| GET      | /api/projects/{id}/structure        | 读取当前结构版本                     |
| PATCH    | /api/projects/{id}/characters/{cid} | 修改角色与别名                       |
| PATCH    | /api/projects/{id}/dialogues/{lid}  | 修改台词归属                         |
| POST     | /api/projects/{id}/scenes/merge     | 合并场景                             |
| POST     | /api/projects/{id}/runs/generate    | 生成完整剧本                         |
| GET      | /api/projects/{id}/screenplay       | 读取当前剧本版本                     |
| GET      | /api/projects/{id}/rolebooks/{cid}  | 读取指定角色本                       |
| POST     | /api/projects/{id}/rewrite          | 局部重写指定 scene/block             |
| POST     | /api/projects/{id}/exports          | 导出 Word/Markdown/JSON              |
| GET      | /api/exports/{export_id}            | 下载导出文件                         |

## 9.2 运行事件

```text
event: stage.progress
data: {
  "run_id": "run_20260902_001",
  "stage": "ATTRIBUTE_DIALOGUE",
  "progress": 0.62,
  "message": "scene 5/8",
  "pending_review_count": 3
}
```

## 9.3 接口通用规则

- 创建与运行接口接受 Idempotency-Key，重复请求返回同一任务。

- 错误响应固定 error_code、message、stage、retryable、details。

- 所有修改携带 expected_version，版本冲突返回 409。

- OpenAPI schema 生成前端类型，减少字段漂移。

- 文件下载采用 export_id，服务端校验 project ownership。

# 10. 前端信息架构与关键交互

| **页面**   | **核心区域**                            | **P0 交互**                           |
|------------|-----------------------------------------|---------------------------------------|
| 项目首页   | 项目列表、创建入口、最近运行            | 创建、打开、删除项目                  |
| 导入页     | 上传/粘贴、目标格式、改编参数           | 文本预览、字符统计、开始解析          |
| 结构确认页 | 章节/场景树、角色表、台词表、待确认队列 | 改名、归并、改派、合并/拆分、保存规则 |
| 剧本页     | 场次目录、剧本编辑区、右侧角色/证据     | 查看、局部重写、保存版本              |
| 角色本页   | 角色选择、场景摘要、本人台词、接话提示  | 切换角色、筛选、导出                  |
| 对照页     | 左侧原文、右侧剧本、映射连线/高亮       | 双向定位、查看变换类型                |
| 运行抽屉   | stage、进度、耗时、token、问题          | 查看状态、重试失败阶段                |

## 10.1 低置信度确认

确认页按 confidence、影响范围和出现次数排序。用户可一次处理高影响歧义，例如别名归并；保存后前端展示“将更新 4 个场景、12 条台词、2 个角色本”，再提交重算。

## 10.2 对照视图

- 点击剧本块，高亮全部 source_span_ids。

- 点击原文段落，列出关联的动作、台词与压缩内容。

- 颜色编码：保留、改写、视觉化、压缩、AI 补充。

- 证据缺失与低置信度项在右侧问题栏集中呈现。

## 10.3 进度与失败体验

- 用户在 2 秒内看到任务已创建和当前 stage。

- 每个 stage 展示已完成单位/总单位，逐场生成时展示 scene i/n。

- 可重试错误保留已完成产物，重启从最近 checkpoint 继续。

# 11. 模型接入、Prompt 与结构化输出

## 11.1 ProviderAdapter

后端使用 OpenAI-compatible 客户端接入 DeepSeek，模型名、端点、温度、超时和重试通过环境变量配置。业务层只依赖 generate_json() 与 generate_text() 接口，便于切换模型和开展基线实验。

```python
class LLMProvider(Protocol):
    async def generate_json(
        self,
        *,
        stage: str,
        messages: list[Message],
        response_model: type[BaseModel],
        model_tier: Literal["fast", "quality"],
        trace: TraceContext,
    ) -> BaseModel: ...
```

## 11.2 模型路由

| **任务**              | **默认通道** | **参数策略**                                          |
|-----------------------|--------------|-------------------------------------------------------|
| 结构抽取 / 场景拆分   | fast         | temperature 0–0.2；JSON；schema 校验                  |
| 台词归属              | fast         | 候选角色受场景 cast 约束；输出 confidence 与 evidence |
| 逐场剧本生成          | quality      | temperature 0.4–0.7；严格角色卡与改编规则             |
| 角色本摘要 / 接话提示 | fast         | 台词文本由代码复用；模型只补充摘要                    |
| 语义一致性            | fast         | 规则结果 + 原文证据；输出 issue_code                  |
| 目标修复              | quality      | 只传问题场景与相关 canon，生成新局部版本              |

## 11.3 JSON 可靠性策略

1.  请求明确声明 JSON schema 与 schema_version。

2.  服务端执行 Pydantic model_validate_json。

3.  字段级约束检查 ID、枚举、长度和引用关系。

4.  格式问题触发一次 repair prompt，输入原输出与校验错误。

5.  第二次失败写入 partial artifact 并创建人工确认项。

## 11.4 Prompt 组成

| **块**        | **内容**                                                  |
|---------------|-----------------------------------------------------------|
| System        | 角色、任务边界、输出 schema、证据与忠实性规则             |
| Project Canon | 角色规范名、别名、关系、知识边界、风格与人工规则          |
| Task Input    | 目标场景、原文 SourceSpan、前后场景摘要、改编参数         |
| Few-shot      | 1 个短小正例，展示 source_span_ids 与 transformation_type |
| Validation    | 禁止引用未知 ID；AI 新增内容标记 ADDITION；输出完整 JSON  |

## 11.5 Prompt 与模型版本

- Prompt 文件进入 Git，使用 prompt_id + semantic version。

- llm_calls 保存实际 model id 与配置快照。

- 评估报告固定 dataset_version、prompt_version、model_config_hash。

- 生产配置通过 .env 注入，代码中使用逻辑通道 fast/quality。

# 12. 技术栈与代码仓库

## 12.1 推荐技术栈

| **领域** | **选择**                               | **原因**                                    |
|----------|----------------------------------------|---------------------------------------------|
| 前端     | React + TypeScript + Vite + Ant Design | 生态成熟，表格、抽屉、表单和上传组件完整    |
| 编辑器   | TipTap                                 | 支持结构化文档、扩展节点与行内标注          |
| 后端     | Python + FastAPI + Pydantic            | AI/NLP 生态统一，API schema 与校验清晰      |
| Agent    | LangGraph StateGraph                   | 状态、条件分支、checkpoint 和人工确认易展示 |
| 存储     | SQLite + SQLAlchemy + JSON files       | 单机部署简单，满足课程并保留迁移路径        |
| 模型     | DeepSeek OpenAI-compatible API         | 统一适配器、JSON Output 与 Tool Calls       |
| 解析     | python-docx + charset-normalizer       | P0 覆盖 docx/txt                            |
| 测试     | pytest + Vitest + Playwright           | 覆盖节点、接口和关键演示路径                |
| 部署     | Docker Compose                         | 一条命令启动 web/api 与持久化卷             |

## 12.2 仓库结构

```text
novel-screenplay-agent/
├── apps/
│   ├── web/                 # React UI
│   └── api/                 # FastAPI entry
├── packages/
│   ├── domain/              # Pydantic schemas and enums
│   ├── agent/
│   │   ├── graph.py
│   │   ├── state.py
│   │   ├── nodes/
│   │   └── tools/
│   ├── prompts/             # versioned prompts
│   └── exporters/           # docx/markdown
├── data/
│   ├── fixtures/            # public-domain or team-authored samples
│   └── annotations/
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── e2e/
│   └── regression/
├── scripts/
│   ├── dev_seed.py
│   └── eval.py
├── docker-compose.yml
├── .env.example
└── README.md
```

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
LLM_MAX_STAGE_RETRIES=1
APP_LOG_LEVEL=INFO
```

## 12.4 本地启动

```bash
cp .env.example .env
docker compose up --build

# API docs: http://localhost:8000/docs
# Web:      http://localhost:5173
```

# 13. 非功能需求、安全与可观察性

## 13.1 非功能指标

| **ID** | **指标**       | **P0 目标**                                   |
|--------|----------------|-----------------------------------------------|
| NFR-01 | 进度反馈       | 任务创建后 2 秒内显示 stage                   |
| NFR-02 | 单章端到端耗时 | 5,000 汉字固定样本 P50 ≤ 180 秒               |
| NFR-03 | 恢复性         | 进程重启后可从最近完成 stage 恢复             |
| NFR-04 | 结构化输出     | schema 首次或一次修复后成功率 ≥ 98%           |
| NFR-05 | 可追溯         | 剧本 block 证据覆盖率 ≥ 95%                   |
| NFR-06 | 版本一致性     | 角色本台词文本一致率 = 100%                   |
| NFR-07 | 可部署         | Docker Compose 在 2–4 CPU / 8 GB RAM 主机运行 |
| NFR-08 | 日志           | 每次 stage、模型调用、错误与修正具备 trace_id |

## 13.2 数据与密钥

- API key 仅在后端环境变量读取，前端与日志使用脱敏值。

- 原文、剧本和导出文件按 project_id 隔离，下载接口校验项目权限。

- 日志记录哈希、ID、长度和指标；正文内容按调试开关控制并默认关闭。

- 项目支持完整删除，删除任务覆盖数据库记录与项目文件目录。

- 演示与评估使用团队自写或权利状态清晰的文本，并记录来源与授权说明。

## 13.3 稳定性策略

| **风险点**    | **机制**                                          |
|---------------|---------------------------------------------------|
| API 超时/限流 | 指数退避 1 次；记录 retry_after；保留 checkpoint  |
| JSON 截断     | 按场景控制上下文与 max_tokens；一次 repair        |
| 重复点击      | Idempotency-Key + run 状态检查                    |
| 并发修改      | expected_version + 409 冲突                       |
| 局部失败      | 成功场景保持 immutable artifact；失败场景单独重跑 |
| 模型变化      | 配置快照 + 回归样本 + prompt/model 版本锁定       |

## 13.4 观察指标

- 质量：schema_pass_rate、speaker_accuracy、evidence_coverage、rolebook_consistency。

- 性能：stage_latency、end_to_end_latency、queue_time、retry_rate。

- 成本：input_tokens、output_tokens、cache_hit_tokens、estimated_cost。

- 体验：pending_review_count、correction_count、rerun_scope_size、export_success_rate。

# 14. 评估方案与创新验证

## 14.1 评估数据

建立一个可复用的小型金标准集：选择悬疑、情感、古风/现实三类文本，每类 10 个片段，每片段 1,000–2,000 汉字。团队标注角色、别名、场景边界、台词说话人和关键事件；20% 样本由两名成员独立标注并解决分歧。

## 14.2 对比设置

| **系统**          | **描述**                                | **目的**                   |
|-------------------|-----------------------------------------|----------------------------|
| B0 单轮改写       | 一次 Prompt 直接生成完整剧本            | 提供通用聊天式生成基线     |
| B1 结构化流水线   | 先抽取结构，再逐场生成                  | 验证结构化分解价值         |
| B2 完整 Agent     | B1 + 人工修正传播 + 证据链 + 一致性检查 | 验证核心创新组合           |
| A1 关闭项目规则   | 完整 Agent 使用空 project canon         | 测量项目记忆贡献           |
| A2 关闭目标修复   | 校验后保留首次生成版本                  | 测量 repair loop 贡献      |
| A3 独立生成角色本 | 角色本由单独 Prompt 生成                | 验证确定性派生的一致性优势 |

## 14.3 自动指标

| **指标**         | **定义**                                    | **P0 目标** |
|------------------|---------------------------------------------|-------------|
| 角色识别 F1      | canonical 角色集合与金标准比较              | ≥ 0.85      |
| 别名归并 F1      | alias → character 映射比较                  | ≥ 0.85      |
| 场景边界 F1      | 允许 ±1 自然段容差                          | ≥ 0.75      |
| 说话人准确率     | 正确 speaker 的台词数 / 全部台词            | ≥ 0.85      |
| 关键事件保留率   | 剧本覆盖的金标准事件 / 全部事件             | ≥ 0.90      |
| 证据覆盖率       | 含来源或 ADDITION 标记的 block / 全部 block | ≥ 0.95      |
| 角色本台词覆盖率 | 角色本 line_id / 完整剧本中该角色 line_id   | = 1.00      |
| 角色本文本一致率 | 相同 line_id 的文本完全一致比例             | = 1.00      |
| 修正传播成功率   | 受影响断言更新正确的测试数 / 全部测试       | = 1.00      |

## 14.4 人工评分

| **维度**     | **1–5 分问题**                             |
|--------------|--------------------------------------------|
| 忠实性       | 关键事件、人物动机和关系是否准确保留       |
| 可拍摄性     | 动作、场景和对白是否具备明确表演/制作表达  |
| 角色声音     | 不同角色的语言与性格是否稳定且可区分       |
| 戏剧节奏     | 冲突、停顿、转折和场尾是否自然             |
| 角色本实用性 | 演员是否能凭角色本理解本场目标、接话和情绪 |
| 可追溯性     | 评审者能否快速定位每个关键改编的原文依据   |

## 14.5 课程创新点的证据

- 角色本：用覆盖率与文本一致率证明“可交付角色资产”。

- 证据链：用覆盖率、人工定位用时和忠实性评分证明“可追溯改编”。

- 修正传播：用预定义错误注入与传播测试证明“越改越准的项目闭环”。

- Agent：用状态日志、工具调用、条件修复次数与消融结果证明系统行为。

# 15. 测试与质量门禁

## 15.1 测试层次

| **层**      | **范围**                                            | **工具与门禁**                  |
|-------------|-----------------------------------------------------|---------------------------------|
| Unit        | 解析、ID、schema、依赖图、角色本派生、导出          | pytest；核心模块覆盖率 ≥ 80%    |
| Contract    | LLM fixture → Pydantic；API schema → frontend types | 固定 JSON fixtures；schema 兼容 |
| Integration | SQLite、文件、Agent node、Provider mock             | 每个 stage 可独立重放           |
| E2E         | 导入→分析→修正→生成→角色本→导出                     | Playwright；固定样本主路径      |
| Regression  | 30 个标注片段与 3 个端到端样本                      | 指标下降超过阈值即阻断          |
| Demo        | 离线固定产物 + 在线运行                             | 演示前完整彩排并保存版本        |

## 15.2 关键测试用例

| **ID** | **输入/操作**          | **预期**                           |
|--------|------------------------|------------------------------------|
| T01    | UTF-8 txt 与 docx 导入 | 段落数、字符数和 hash 稳定         |
| T02    | 同角色含全名/昵称/称呼 | 归并到同一 character_id            |
| T03    | 双人连续对白           | 说话人轮换正确并带 evidence        |
| T04    | 多人同场无主语对白     | 低置信度项进入 review queue        |
| T05    | 用户改派一条台词       | 两个角色本和该场验证报告更新       |
| T06    | 合并两个场景           | 场次重新编号且 SourceSpan 保持完整 |
| T07    | 模型返回缺字段 JSON    | repair 成功或形成待确认项          |
| T08    | 生成过程中 API 超时    | 从 checkpoint 恢复并复用成功场景   |
| T09    | 角色本导出             | line_id 覆盖与完整剧本一致         |
| T10    | 点击剧本对白           | 对照页定位到对应原文段落           |
| T11    | 相同输入重复运行       | 命中缓存并复用稳定 stage           |
| T12    | 删除项目               | 数据库与项目文件均完成删除         |

## 15.3 合并门禁

- 合并门禁覆盖 lint、类型、单元、契约、集成、迁移与回归；Prompt 版本同步更新，主分支可启动并能导入样本、打开产物。

# 16. 课程里程碑与小组分工

成员 A 为项目负责人，负责统筹工作并参与核心工程开发；成员 B、C、D 分别承担 AI 与数据、后端与 Agent、前端与质量交付。成员姓名确定后直接替换代号，职责和验收关系保持不变。

## 16.1 16 周交付节奏

| **时间**    | **工程目标**                               | **主责** | **课程产物**        | **退出条件**               |
|-------------|--------------------------------------------|----------|---------------------|----------------------------|
| 第 1–2 周   | 需求冻结、金标准样本、技术 spike、仓库骨架 | A / B / C | 选题材料            | txt→结构 JSON 跑通         |
| 第 3 周     | 垂直切片：导入→结构→人工修正→单场剧本     | A / C / D | 可运行原型          | 固定样本形成可展示结果     |
| 第 4 周     | P0 架构、创新点、先导实验                  | A        | 开题 PPT + 书面报告 | 范围、指标、接口与分工冻结 |
| 第 5–6 周   | 角色/别名、场景、台词、结构确认页          | B / C / D | 结构化 Alpha        | 结构指标与人工修正可运行   |
| 第 7–8 周   | 完整剧本、角色本、证据链、导出             | B / C / D | P0 Demo 候选        | P0 主路径端到端通过        |
| 第 9–10 周  | 稳定 Demo、修正传播、初版评估              | A        | 中期 PPT + 书面报告 | 固定演示 3 次连续成功      |
| 第 11–12 周 | 一致性修复、项目记忆、多章节入口           | B / C    | P1 阶段结果         | B0/B1/B2 对比完成          |
| 第 13–14 周 | 界面打磨、回归、性能与成本优化             | C / D    | 实验表与演示视频    | 指标达到 P0 目标           |
| 第 15 周    | 冻结版本、彩排、文档与答辩材料             | A / D    | 结题包              | 安装与演示脚本通过         |
| 第 16 周    | 正式交付                                   | 全员     | 结题答辩 + 书面报告 | 系统、代码、数据与报告齐全 |

## 16.2 四人明确分工

| **成员与角色** | **主责** | **本人开发范围** | **必须交付** | **交叉验收** |
|---|---|---|---|---|
| **成员 A：项目负责人、架构与集成（组长）** | 需求与范围管理、排期、风险、接口决策、每周验收、开题/中期/结题统筹 | 领域 Schema、`AgentState`、LangGraph 主状态图骨架、项目集成入口、关键接口评审 | 项目看板、ADR、Schema 基线、可运行集成分支、汇报材料与最终交付清单 | 验收 B/C/D 的阶段产物；B 复核 AI 语义设计，C 复核工程实现 |
| **成员 B：AI 与数据负责人** | Prompt、角色/别名归并、场景拆分、台词归属、改编策略、金标准与评估 | AI 节点逻辑、Prompt 模板、标注与评测脚本、错误分析 | 30 个标注片段、3 个端到端样本、Prompt 版本库、指标/基线/消融结果 | A 审核范围与指标；C 审核节点输入输出契约 |
| **成员 C：后端与 Agent 负责人** | FastAPI、SQLite、运行任务、SSE、缓存、修正传播、模型适配器、部署服务 | Agent 节点实现、API、持久化、任务恢复、调用日志与成本统计 | OpenAPI 契约、数据库迁移、可恢复运行链路、Docker 后端、集成测试 | A 审核架构与主分支；D 验收 API 可用性 |
| **成员 D：前端与质量交付负责人** | React 工作台、结构确认、剧本/角色本、证据对照、导出、E2E、演示视频 | 前端页面、OpenAPI 类型接入、Markdown/Word 导出、Playwright 回归 | P0 六个核心页面、导出模板、E2E 脚本、演示视频与操作手册 | A 验收演示闭环；C 复核接口与部署 |

成员 A 的建议精力结构为：统筹与评审 50%，核心开发 35%，课程材料 15%。每个模块设置一名唯一 owner，合并前由另一成员完成交叉验收。

## 16.3 关键节点责任矩阵

| **节点** | **成员 A** | **成员 B** | **成员 C** | **成员 D** | **统一验收条件** |
|---|---|---|---|---|---|
| M0 · 第 2 周 | 冻结 P0、Schema v0.1、建立看板 | 完成样本选择与首批标注 | 建立 API/数据库骨架 | 完成交互线框与组件清单 | txt 可导入并形成稳定 SourceSpan |
| M1 · 第 3 周 | 完成状态图骨架并主持首次联调 | 提供结构抽取 Prompt 与 fixture | 打通 analyze API 与持久化 | 接入导入页和结构页 mock | “固定一章→结构 JSON→人工修正→单场剧本”跑通 |
| M2 · 第 4 周开题 | 主笔报告、PPT、答辩分工与演示脚本 | 提供先导实验与失败案例 | 提供架构、接口和运行截图 | 提供原型界面与录屏 | 开题材料口径统一，现场演示可重复 |
| M3 · 第 6 周 | 冻结 Schema v1 与接口变更 | 角色/场景/台词指标可计算 | 修正 API 与 review queue 可用 | 结构确认页完成 | 30 个标注片段完成第一轮回归 |
| M4 · 第 8 周 | 组织 P0 Alpha 验收 | 完成剧本 Prompt 与一致性规则 | 完成生成、派生、验证和导出任务 | 完成剧本、角色本、对照与导出页面 | P0 主路径端到端通过 |
| M5 · 第 9–10 周中期 | 主持三次彩排并完成汇报材料 | 提供初版定量评估 | 保证服务、缓存与恢复稳定 | 固化演示界面、视频和备份产物 | 固定样本连续 3 次成功，中期材料齐全 |
| M6 · 第 14 周 | 控制 P1 范围并完成最终验收表 | 完成基线、消融和误差分析 | 完成性能、成本与稳定性优化 | 完成回归、界面打磨和用户文档 | P0 指标达标，P1 展示项稳定 |
| M7 · 第 15–16 周结题 | 统筹冻结、答辩和最终提交 | 负责 AI/评估问答 | 负责架构/工程问答 | 负责产品演示与视频 | 代码、系统、数据、报告、PPT、视频齐全 |

## 16.4 每周协作节奏

- 周初：确认本周可演示的一个端到端增量与 owner。

- 周中：进行一次接口联调，更新 schema 与 mock fixtures。

- 周末：固定样本回归、演示录屏、风险与指标更新。

- 需求变更：先写 ADR，再修改 schema、接口和验收用例。

- 成员 A 每周维护一次风险表、里程碑状态和接口决策；成员 B/C/D 在周末回归前提交各自可验收产物。

# 17. 资源、性能与 API 成本控制

## 17.1 运行资源

| **资源**      | **P0 建议**                        | **说明**                      |
|---------------|------------------------------------|-------------------------------|
| 开发机        | 4 核 CPU、8 GB RAM、10 GB 磁盘     | 外部 API 推理，开发机无需 GPU |
| 演示机/服务器 | 2–4 核 CPU、8 GB RAM、稳定网络     | Docker Compose 单机部署       |
| 浏览器        | Chrome/Edge 当前稳定版             | SSE、文件上传和富文本编辑     |
| 账号与密钥    | 1 个组内服务端 API key             | 设置预算上限并定期轮换        |
| 测试数据      | 30 个结构标注片段 + 3 个端到端章节 | 团队自写或权利清晰文本        |

## 17.2 单章调用预算

以 3,000–10,000 汉字单章为工程预算单元：1 次全局结构调用、按场景 3–8 次改编调用、1 次语义验证、0–1 次目标修复，总计约 5–11 次模型调用。角色本主体通过代码派生，减少按角色重复生成。

| **控制点** | **措施**                                                  |
|------------|-----------------------------------------------------------|
| 上下文     | 只传当前场景、相邻摘要、必要角色卡和命中的项目规则        |
| 缓存       | source/rules/prompt/model 配置哈希一致时复用 stage 产物   |
| 重算       | 按 affected IDs 重跑局部场景与角色本                      |
| 模型路由   | 结构任务使用 fast；创作与目标修复使用 quality             |
| 输出       | 结构节点限制字段长度；剧本节点按场景设置 max_tokens       |
| 预算       | 每次调用记录 token 与 estimated_cost；项目设置 hard_limit |

```text
estimated_cost =
    input_tokens  / 1_000_000 * input_price
  + output_tokens / 1_000_000 * output_price
```

模型价格表作为配置数据维护，每次评估运行前更新。

## 17.3 性能优化顺序

1.  记录 stage 级 latency 与 token，识别最高成本节点。

2.  收紧逐场上下文和 schema 字段。

3.  启用哈希缓存与受影响范围重算。

4.  并发执行相互独立的场景，设置最大并发 2–3。

5.  以回归指标约束模型路由和 Prompt 压缩。

# 18. 风险登记与缓解

| **风险**           | **概率/影响** | **触发信号**                      | **缓解与 owner**                                  |
|--------------------|---------------|-----------------------------------|---------------------------------------------------|
| 多人对话说话人错误 | 高 / 高       | speaker confidence 低；人工改派多 | 规则证据等级、cast 约束、review queue；B          |
| 长文本上下文漂移   | 中 / 高       | 角色名/事实跨场冲突               | 全局摘要、项目 canon、逐场输入；B/C               |
| 剧本与角色本不一致 | 中 / 高       | 同 line_id 文本不同               | 规范化剧本 + 代码派生 + 100% 门禁；C/D            |
| 证据链覆盖不足     | 中 / 高       | 无 source_span 的 block 增多      | schema 必填、ADDITION 标记、验证器；B/C           |
| 模型 JSON 波动     | 中 / 中       | schema failure 上升               | Pydantic、一次 repair、固定回归；B/C              |
| API 延迟影响演示   | 中 / 高       | P50 超标或限流                    | 场景缓存、并发上限、固定演示产物；C/D             |
| 需求膨胀           | 高 / 高       | PDF/视频/协作提前进入             | P0/P1/P2 变更门与周退出条件；A                    |
| 前后端字段漂移     | 中 / 中       | 联调频繁 422                      | OpenAPI 类型生成、contract tests；A/C/D           |
| 评估样本不足       | 中 / 高       | 创新点只有案例展示                | 第 2 周完成标注集与评分表；A/B                    |
| 版权与隐私         | 中 / 高       | 使用来源不明长篇文本              | 自写/权利清晰数据、项目删除、正文日志关闭；A/D    |

## 18.1 Go / Hold 判断

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><p><strong>第 4 周 Go 条件</strong></p>
<p>固定样本可以完成 txt 导入、角色与场景结构化、至少一场剧本生成；团队已经确定 30 个标注片段、P0 owner 和 API 预算。</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><p><strong>第 8 周收敛条件</strong></p>
<p>优先冻结角色本一致性、证据链和修正传播。多章节、知识边界可视化与局部重写按照主路径稳定度进入 P1。</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# 19. 验收清单与近期执行

## 19.1 P0 Definition of Done

- Docker Compose 一条命令启动 web 与 api。

- 固定 txt/docx 样本可完成导入并保留段落 SourceSpan。

- 结构页可查看角色、别名、场景、台词与低置信度项。

- 角色名、台词归属和场景边界修正可保存并触发正确下游重算。

- 完整剧本包含标准场次、动作、对白、旁白和原文引用。

- 1–3 个主要角色本与完整剧本台词覆盖/文本一致率均为 100%。

- 对照视图可从剧本块定位到原文证据。

- 一致性报告可区分 error、warning、info，并支持目标修复。

- Markdown 与 Word 导出成功，文件含版本信息。

- B0/B1/B2 对比、自动指标和人工评分表可复现。

- README、架构图、API 文档、测试与演示脚本齐全。

## 19.2 固定演示材料

| **材料** | **要求**                                                            |
|----------|---------------------------------------------------------------------|
| 演示小说 | 约 4,000–6,000 汉字，2–4 场，3–5 个角色，包含别名和至少一处歧义对白 |
| 预设修正 | 一处别名归并、一处台词改派、一处证据定位                            |
| 稳定版本 | 在线运行版本 + 已生成离线产物，二者 schema 与界面一致               |
| 展示指标 | 角色/台词准确率、证据覆盖、角色本一致率、耗时与 token               |
| 讲述顺序 | 痛点 → Agent 工作流 → 人工闭环 → 结果资产 → 量化评估                |

## 19.3 开发启动的前 7 项任务

1.  **成员 A 负责，成员 C/D 配合：**创建 mono-repo、Docker Compose、FastAPI/React 最小启动骨架。

2.  **成员 A 负责，成员 B/C 评审：**定义 SourceSpan、Character、Scene、DialogueLine、ScreenplayScene、Rolebook 的 Pydantic schema。

3.  **成员 B 负责，全员参与标注：**准备 1 个 golden chapter 和 10 个小片段，完成第一轮人工标注。

4.  **成员 C 负责：**实现 txt/docx 解析、标准化、span ID 与内容哈希。

5.  **成员 C 负责，成员 B 提供 Prompt：**实现 DeepSeek ProviderAdapter、调用日志、JSON 校验与 repair。

6.  **成员 A 负责图与状态，成员 C 负责节点实现：**完成 LangGraph 的 INGEST → ANALYZE → REVIEW 三节点垂直切片。

7.  **成员 D 负责，成员 C 提供接口：**前端完成导入页与结构确认页 mock，使用 OpenAPI 类型联调。

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><p><strong>当前最优先交付</strong></p>
<p>先完成“固定一章 → 结构 JSON → 用户修正 → 一场规范化剧本”的垂直切片。该切片同时验证文件解析、模型接入、schema、Agent 状态、人机确认和前后端接口，是开题先导实验与后续开发的共同基础。</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# 附录 A：核心 JSON 样例

## A.1 Scene

```json
{
  "schema_version": "1.0",
  "id": "scene_003",
  "chapter_id": "chapter_001",
  "source_span_ids": [
    "src:doc_01:001:0038",
    "src:doc_01:001:0042"
  ],
  "location": "城中旧巷",
  "time_of_day": "NIGHT",
  "cast_ids": ["char_linche", "char_suwan"],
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
  "id": "line_018",
  "scene_id": "scene_003",
  "speaker_id": "char_suwan",
  "speaker_type": "CHARACTER",
  "text": "你到底惹了什么人？",
  "emotion": "紧张且愤怒",
  "cue_before": "林澈提醒她保持安静",
  "source_span_ids": ["src:doc_01:001:0042"],
  "evidence_level": "E2",
  "confidence": 0.86,
  "review_status": "CONFIRMED"
}
```

## A.3 CorrectionRule

```json
{
  "id": "rule_20260902_007",
  "project_id": "proj_demo",
  "type": "REASSIGN_SPEAKER",
  "scope": "SCENE",
  "payload": {
    "dialogue_line_id": "line_018",
    "from_character_id": "char_linche",
    "to_character_id": "char_suwan"
  },
  "affected_ids": [
    "scene_003",
    "rolebook_char_linche",
    "rolebook_char_suwan"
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

[PROJECT_CANON]
{project_canon_json}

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

## B.1 剧本改编约束

- 每次处理一个 scene，输入固定 source spans、cast、beats、canon 和前后摘要。

- 动作使用可观察表达；心理活动映射为动作、停顿或旁白。

- 对白保留角色口吻，关键原句使用 QUOTE，改写使用 PARAPHRASE。

- 新增桥接内容使用 ADDITION 并填写 rationale。

- 输出只引用应用提供的 character_id、scene_id、source_span_id。

# 附录 C：架构决策记录（ADR）

| **ADR** | **决策**                 | **理由**                           | **复审触发**                         |
|---------|--------------------------|------------------------------------|--------------------------------------|
| ADR-001 | 单 Orchestrator 状态图   | 控制范围清晰，便于调试、展示和量化 | 出现高度独立的并行专家任务           |
| ADR-002 | 完整剧本作为规范源       | 保证角色本逐行一致                 | 出现多轨并行剧本产品需求             |
| ADR-003 | SQLite + JSON            | 课程期开发快，版本与结构可检查     | 多人协作或高并发部署                 |
| ADR-004 | 单章为 P0 单元           | 压缩风险，形成稳定闭环             | 单章指标与演示连续通过               |
| ADR-005 | 结构化项目记忆           | P0 检索需求可由 ID/规则满足        | 多章节语义检索成为瓶颈               |
| ADR-006 | DeepSeek ProviderAdapter | 统一成本、模型切换与实验记录       | 更换服务商或引入本地模型             |
| ADR-007 | JSON + Pydantic 双层校验 | 保障节点契约与错误定位             | 采用原生严格 schema 仍保留服务端校验 |

# 附录 D：课程映射与参考资料

## D.1 课程考察点映射

| **课程考察点** | **项目证据**                                            |
|----------------|---------------------------------------------------------|
| 系统完成度     | 前后端、Agent、存储、导出、测试与部署构成完整可运行系统 |
| 方法创新性     | 角色本确定性派生、证据链、修正传播、项目记忆与目标修复  |
| 可行性         | 单章 P0、外部 API、单机部署、12 周里程碑与退出条件      |
| 价值导向       | 面向编剧、短剧、配音和演员的可交付资产                  |
| 可展示/评估    | 固定演示闭环、标注集、基线/消融、自动与人工指标         |
| 报告质量       | 工程文档、架构图、实验表、风险登记、版本记录和答辩材料  |

## D.2 项目内部依据

- 《小说转剧本工具_想法文档.md》，2026-09-02。

- 《人工智能应用实践-0901_final.pptx》，2026-09-01。

## D.3 官方技术资料

- [<u>DeepSeek API Quick Start</u>](https://api-docs.deepseek.com/)

- [<u>DeepSeek JSON Output</u>](https://api-docs.deepseek.com/guides/json_mode/)

- [<u>DeepSeek Tool Calls</u>](https://api-docs.deepseek.com/guides/tool_calls/)

- [<u>DeepSeek Models & Pricing</u>](https://api-docs.deepseek.com/quick_start/pricing/)

- [<u>LangGraph Overview</u>](https://docs.langchain.com/oss/python/langgraph/overview)

- [<u>FastAPI Documentation</u>](https://fastapi.tiangolo.com/)

- [<u>Pydantic Documentation</u>](https://docs.pydantic.dev/)

*模型名称、能力与价格按运行日配置。开题、中期、结题实验均记录官方页面日期、/models 返回值与 model_config_hash。*
