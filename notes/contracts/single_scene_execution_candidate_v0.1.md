# A → C 单场景执行候选契约 v0.1.2

2026-11-03 修订：VERIFY 新增保守的源文叙述顺序检查；明确倒序阻挡发布，未能
对齐的正文保留 WARNING。没有新增模型修正预算，也没有修改 Domain/raw/HTTP schema。

2026-11-02 修订：用户确认“首次生成 + 至多一次反馈修正”。本次只开放 QUOTE 保真
错误的受限修正，不增加通用重试。文件路径兼容保留，Domain/raw/HTTP schema 不变。

状态：A 内部实现契约；**待 C 接入确认，不是新的 HTTP/数据库共享契约**。
原实现基线：`codex/a-single-scene-joint-acceptance-20260930@fc2821a`。
2026-10-09 已移植到 `main@62192b3` 的独立分支
`codex/a-single-scene-mainline-20261009`，随后通过 PR #39 合入 main@4a1d6f2。
关联：已发给团队的 `A_C_D_NEXT_STAGE_EXECUTION_PLAN_2026-10-01.md`。
最新交接和 C 四项回执模板：
[A 候选编排主线同步与 C 接入交接](../handoffs/A_SCENE_CANDIDATE_MAINLINE_2026-10-09.md)。

## 1. 所有权与范围

A 提供 `packages.agent.execute_single_scene()`：ADAPT → DERIVE → VERIFY 的
内存候选包。不加载文件、不创建 Provider、不调度、不访问数据库、不发布产物。
C 负责 resume 的并发 claim、任务调度、精确版本加载、Provider 注入、状态落库、
候选包事务发布和 HTTP results 投影。D 只消费 C 的真实 API。

第一版只接受 **整个输入 StoryStructure 恰好一个场景**。不自动取第一场景，
不切掉其他场景后把整章标为完成。多场景聚合/部分结果语义另行确认。
不新增 Phase、Task、Domain 字段、API 字段或数据库迁移。

## 2. 调用

```python
result = await execute_single_scene(
    provider, structure, source_spans,
    state=claimed_state,
    structure_artifact_id=loaded_structure_artifact_id,
    scene_id=selected_scene_id,
    target_format="话剧",
)
```

`structure_artifact_id` 必须精确等于 checkpoint 的 `structure_artifact_id`。
C 必须从该 artifact 加载结构，而非 project 的 latest；并校验 project/source
归属。A 比较输入标签，不能证明调用方提供的内容确实来自该 artifact。
结构、span、state 在首次 await 前复制，调用方数据不被修改。

无待复核项时，必须先由 C claim 到 `ADAPT/RUNNING`，且新结果指针已失效
（screenplay 为 null、rolebook IDs 为空）。未 claim、阶段错误、旧指针、版本
不匹配和多场景输入：失败且 Provider 调用数为 0。
checkpoint 的 pending IDs 或 canonical DialogueLine 的 PENDING 都阻挡执行；
不因 confidence 低而重开已经 APPROVED 的行，也不提高 confidence。

## 3. 返回与发布门禁

输入副本校验失败时：有效 checkpoint 配合损坏的结构/SourceSpan 返回
`FAILED / SINGLE_SCENE_CONTEXT_INVALID`，零 Provider 调用、无候选。
checkpoint 本身无法重新校验时，没有可信状态可构造 FAILED，入口抛出公开的
`SingleSceneInputError`（code=`SINGLE_SCENE_STATE_INVALID`），同样零调用。
该异常仅含固定安全消息，不携带底层异常链；副本序列化不输出输入值警告。
C 的任务边界应处理该异常，并根据已持有的可信 run/claim 标识执行条件化失败收尾，
不得把无效 checkpoint 写回或伪造新状态。取消仍传播到任务清理逻辑。

| outcome | Provider 逻辑调用 | candidate | state |
|---|---:|---|---|
| BLOCKED_REVIEW | 0 | null | REVIEW / WAITING_REVIEW |
| FAILED | 0、1 或 2 | null | FAILED，安全 AgentError；校验报告可作诊断 |
| READY_TO_PUBLISH | 1 或 2 | 完整候选包 | VERIFY / RUNNING，task=null，无新结果指针 |

candidate 含 run/source/structure/scene/target-format 绑定、CanonicalScreenplay、
按 DIALOGUE speaker 首次出现顺序派生的完整角色本集合、汇总 ValidationReport。
只为有 DIALOGUE 的角色派生角色本；无台词角色不创建空书。
report 汇总引用、证据、角色本一致性和有限源文顺序校验；ERROR 阻止候选包返回，WARNING
保留但不伪装为 ERROR。不执行通用自动 REPAIR；QUOTE 专项修正见下节。

### 3.1 QUOTE 专项修正预算

- 首次规范化抛出类型化 QuoteFidelityError 才允许第二次逻辑 ADAPT_SCENE 调用。
  Provider/JSON/schema/上下文/身份/证据等其他首错立即失败；VERIFY 失败也不重试。
- 反馈收集所有可确定的 QUOTE 不一致，仅包含块序号和固定规则码，不使用任意异常
  文本或 Provider 报错。原输入和第一次 raw 作为待校验数据提供给模型，代码不改标签。
- 无 line_id 的误标块：只许模型把 transformation_type 改为 PARAPHRASE 或 COMPRESS；
  正文、ID、证据、置信度、理由等不变。有 line_id 的误引块：只许恢复输入台词正文，
  QUOTE 标签不变。其他块完全不变；禁止增删或重排。超范围修改即失败。
- 修正后重新执行全部 normalizer、DERIVE、VERIFY，再经既有原子发布/CAS 检查。
  一次修正仍失败不进行第三次；错误结果不含候选。复核门禁仍在首次调用前生效；
  生成或修正中 claim 失效时不得发布，也不得覆盖新的复核状态。
- 第二次调用使用独立日志版本 screenplay_quote_repair@v0.1，成功 checkpoint 同步记录
  该版本；logical_calls 精确记录 0/1/2。旧发布适配器内重建结果时的 1 只是形状占位，
  不作为使用量统计。真实用量看 Provider 日志。
- “两次”指逻辑 generate_json 调用。每次 Provider 仍有最多一次 JSON schema 修复；
  最多四条应用层模型请求（若无 transport retry）。SDK 网络重试是另一层，不声称
  两次逻辑调用等于两次 HTTP 请求或固定账单；不因本次改动提高 SDK 重试数。
- 该路径不解决上游漏抽、叙事顺序或其他语义质量。未绑定动作重标由模型决定，
  代码的逐字段检查不能证明 PARAPHRASE/COMPRESS 完全保义，仍需语义验收。

旧口径保持：QUOTE 仅忽略空白，标点不放宽；NARRATOR/INNER_VOICE → ACTION，
speaker=null，不进入角色本；不实施 v0.2 新 VOICE_OVER/profile 方案。

### 3.2 有限源文顺序门禁（SOURCE_ORDER）

- 执行位置是 DERIVE 之后、返回可发布 candidate 之前的 VERIFY，不是 Prompt 或
  QUOTE normalizer。直接调用低层 `run_vs1b_one_scene` 不等于经过此发布门禁。
- 在同一 scene、同一文档内，以 SourceSpan 的数值 chapter_index/paragraph_index
  和去空白后的字符偏移定位，不依赖 ID 字符串排序、引用数组顺序或模型 reasoning。
- 绑定 line_id 的正文：使用 canonical 台词身份定位；必须在整个 scene 源文中唯一
  出现，且所在 span 同时被该行和该块引用。正文发生改写时仍标记未完整检查。
- 无 line_id 的 ACTION：按 `。！？!?` 拆句，剥离片段两端引号，要求末尾为上述
  句末符号、至少 8 个字母/数字字符（含汉字），在整个 scene 源文唯一逐字出现，
  且源文左边界为段首、上述句末符号或引号。只忽略空白，不放宽标点、不做同义匹配。
  必须引用该片段所在 span；多个摘录可分别定位，因此改标 PARAPHRASE/COMPRESS
  不会免除检查。未结束短语/短句/重复文本/无法定位部分一律不猜位置。
- 按剧本块及块内句序比较锚点。若后出现的锚点在源文中完整位于此前锚点之前
  （不重叠），报告 `SOURCE_ORDER_INVERSION / ERROR / repairable=false`，返回
  `FAILED / SINGLE_SCENE_VERIFY_FAILED`、candidate=null，C 条件化收尾，不发布新产物。
- 未对齐正文用 `SOURCE_ORDER_PARTIAL / WARNING` 列出 block IDs；每个输出场景
  都有 `SOURCE_ORDER_SCOPE_LIMITED / INFO`，说明锚点数量和范围。WARNING 不阻止
  现有发布路径，但不是“顺序正确”：passed 仅表示没有已实现规则的 ERROR。
- 场景标题、括注、转场不属于该正文检查；不同文档不比较，重叠片段不判倒序。
  不证明真实事件时间、因果、遗漏、一般语义、复杂改写或合法闪回的正确性。
  只要求当前 P0 保持原文叙述顺序，不开放自动闪回/重排。
- 不自动重排，不新增生成/repair 调用。若此前先触发 QUOTE 错误，已有一次专项
  修正仍可消耗；修正后顺序错误仍失败，绝不增加第三次调用。
- 成功报告经现有 validation 关联保存/读回；失败问题留在 checkpoint 的
  validation_issues，不生成可被误认作成功结果的报告文件。旧产物不自动重审或回写。

READY_TO_PUBLISH **不代表**已持久化、COMPLETED、EXPORT 或前端可读。
C 必须在一次可见发布中绑定剧本、全部角色本、校验报告和同一 run 的结果状态；
失败不得暴露半套新产物。发布前重读/CAS 核对 claim、结构版本、复核状态，
防止生成途中新复核/纠错使旧候选包被发布。每个后台任务独立 Session。
不得修改已验证候选包；发布适配边界应重新解析返回契约并核对完整角色本集合。
FAILED 返回也只能写回匹配的 claim，不能覆盖已完成或被其他执行者更新的 run。
重复 resume 不得重复 Provider 调用；取消/进程退出的任务回收归 C 管理。
A 不吞掉 asyncio cancellation。底层 Provider 的网络重试不计为多次逻辑调用。

## 4. C 必须确认的事项

1. 接入上述 A entry，确认首轮只接受单场景结构；多场景明确拒绝，不静默截取。
2. 给出 claim/CAS 的具体版本标识及原子发布办法，不逐个 commit 发布候选包。
3. 明确校验报告的 run 绑定方式：当前 AgentState 无 validation_artifact_id，
   results.validation 仍是 null。新增共享字段或 C 私有关联方案须先对齐 A/D，
   不直接靠 project 的 latest validation 查找。
4. 确认失败、安全错误和 BLOCKED_REVIEW 的状态投影，以及 cancellation 清理。
5. C 接入后提供 SQLite/API 集成证据：复核零调用、失败不发布、重复 claim 零
   额外调用、成功 GET results 能读同一 run 的三类产物；再交 D 真后端验收。

## 5. 离线素材与验证

`tests/fixtures/single_scene_execution/context.json` 为原创合成文本，包含两名
角色、两句人物台词、旁白和内心话，以及 canonical 输入和 test-only raw 输出。
不得把 fixture 当作运行时 fallback；不调用真实模型或使用真实小说版权素材。
执行 `python -m pytest tests/agent/test_single_scene_execution.py`。
