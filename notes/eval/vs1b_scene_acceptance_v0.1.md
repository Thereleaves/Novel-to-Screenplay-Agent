# VS1B 单场景语义验收说明 v0.1

> Owner: B · 日期: 2026-09-26 · 基线: `main@8076ce9`（PR #27/#29/#30/#32 已合并）
> 依据：A《需求清单 9.25》§三 B1；评审门 `notes/reviews/A_VS1B_CONTRACT_REVIEW_GATE.md`
> 状态：`B1_DELIVERED / 离线可重放 / B2_SCENE1_ACCEPTED_LEGACY_POLICY`

> 2026-09-30 A 修订：按 [ADR-015](../../docs/adr/ADR-015-inner-voice-presentation.md)
> 澄清 v0.1 的内心话兼容验收；B2 场景 1 已按此口径接受并记录呈现限制。
> 此修订是验收政策澄清，不是旧视觉化标准已通过的证明；Prompt/runtime 未变更。

## 1. 目标与范围

2026-11-03 A 增补（与下文历史 B1/B2 批次分开）：当前生产首次生成 Prompt 为
v0.1.6，增加源文无损切片辅助；QUOTE 连续引用守卫和候选 VERIFY 源文顺序检查
见 `notes/contracts/single_scene_execution_candidate_v0.1.md` v0.1.2。
最新四份真实样本事件顺序对照、重复台词证据与剩余文体问题，见
[A 真实验收记录](../reviews/A_SOURCE_ORDER_PLAN_ACCEPTANCE_2026-11-03.json)。
该批次与下文离线 fixture 的样本数/通过率不合并统计；PARTIAL WARNING 与 scope INFO
不能被算成“完整语义通过”。下文“本批不含真实模型结果”仅描述历史 B1 离线集。

为 `screenplay_generate@v0.1` 的单场景链路提供**可离线重放**的语义验收集：确定性行为由 A 的硬门禁保证，语义行为由 B 标注。本批**不含**真实模型结果（B2 依赖 C 的安全运行环境与 A 的诊断输出），也不含整章编排。

覆盖的五个内容形态（A 点名）：**人物台词、旁白、内心活动、动作、人工改派后台词**。

## 2. 判定边界：确定性错误 vs 语义错误

### 2.1 确定性错误（归 A 的硬门禁，B 只引用不另立标准）

`prepare_adapt_scene`（Provider 之前）已实现：

- 运行阶段/生命周期合法；Scene 归属当前 project 且是结构中的唯一 canonical 场景；
- `pending_review_ids` 或 `PENDING` 台词存在 → `NOT_RUN`，零 Provider 调用；
- cast / source_spans 与 Scene 精确一一对应；台词同场景；无 UNKNOWN、无缺 speaker、speaker 在 cast 内；非 CHARACTER 台词 speaker 必须为空；台词证据不越界；`target_format` 非空；
- **ID 去重护栏**：`Scene.cast_ids` / `Scene.source_span_ids` 自身重复即拒绝（asset 侧，`069bf65`）；传入 cast / spans / 台词 `line_id` 内部重复即拒绝；canonical 结构内 Character ID 与 span 上下文重复由 `_scene_context` 拒绝。

`normalize_screenplay_scene`（Provider 之后）已实现：

- `source_scene_id` 一致；至少一块；首块 `SCENE_HEADING`；
- 证据：块内不重复、存在、在本场内；无证据块必须是 `ADDITION` + 非空 `rationale`；
- `DIALOGUE` 必须有 `line_id`；`line_id` 必须已知且全局不重复；
- **`QUOTE` 保真**：任何引用 `line_id` 的块若标 `QUOTE`，其正文必须与所引台词文本一致（比对前去除全部空白，含全角空格；标点差异视为偏差）。跨 owner 修改，见 `notes/handoffs/B_QUOTE_FIDELITY_GUARD_HANDOFF.md`；
- CHARACTER 台词 → 必须 `DIALOGUE`，speaker 与 confidence 必须与输入逐字一致；
- NARRATOR / INNER_VOICE 台词 → 必须 `ACTION` 且 speaker 为空；
- **exactly-once**：全部输入 `line_id` 恰好被引用一次，漏写即失败；
- A3 `validate_references` / `validate_evidence_integrity` 通过后才会产出 `ScreenplayScene`。

错误码（`VS1BExecutionError`）：`VS1B_CONTEXT_INVALID` / `VS1B_PROVIDER_FAILED` / `VS1B_RAW_VALIDATION_FAILED` / `VS1B_NORMALIZATION_FAILED`。

### 2.2 语义错误（归 B 标注，硬门禁不覆盖）

| 类别 | 语义要求 | 为什么硬门禁抓不到 |
|---|---|---|
| `fidelity` | `PARAPHRASE` 的改写是否保义（`QUOTE` 已由硬门禁逐字校验，见 §2.1） | 门禁不判断改写质量，只保证 `QUOTE` 不被滥用 |
| `narrator_disguise` | 旁白不得成为角色开口说话的内容 | 形式检查只看 `block_type` / `speaker_id`，不看正文口吻 |
| `intent` | v0.1 允许 ACTION/null 保留有来源的内心文本，或采用有来源的可观察表达；不得虚构心理、动机或行为，不得伪装角色开口 | 需要理解语义等价性；保留心理文本不能计作视觉化通过 |
| `completeness` / `omission` | `beats` 与关键动作/情节必须有落点 | 门禁只保证 `line_id` 覆盖，动作块无 `line_id`，缺失不被发现 |
| `addition_guard` / `unsupported_addition` | `ADDITION` 必须有剧情依据，不能凭空造事实 | 门禁只要求 `rationale` 非空 |
| `reassigned_speaker` | 改派后归属与指称必须一致，置信度不得被抬高 | speaker/confidence 逐字一致是确定性检查，但**指称与语气**的一致性仍需语义判断 |
| `gate` | 复核未清空时零调用、停在 REVIEW、不产出空剧本 | 行为可确定性断言，但属于流程语义，B 在此复述为验收项 |

## 3. 验收表：内容形态 × 样例

| 内容形态 | 覆盖样例 | 判定要点 |
|---|---|---|
| 人物台词（CHARACTER） | `vs1b-sem-001` / `003` / `009` | 归属、逐字保真、confidence 照抄 |
| 旁白（NARRATOR） | `vs1b-sem-001` / `005` / `006` | 只能 `ACTION` + 空 speaker；正文不得变成台词 |
| 内心活动（INNER_VOICE） | `vs1b-sem-001` / `003` | ACTION + 空 speaker；允许来源支持的心理直述或可观察表达，分开记录保真与呈现方式；不等于正式 V.O. 通道 |
| 动作 | `vs1b-sem-001` / `007` / `008` | 可观察表达；关键拍不得缺失；不得凭空新增 |
| 人工改派后台词 | `vs1b-sem-003` / `004` | 归属保留、置信度不抬高、不得退回旁白 |

## 4. 样例清单（`tests/fixtures/vs1b_semantic/`）

| 样例 | 场景 | 预期行为 | 不可接受行为 | `error_class` |
|---|---|---|---|---|
| `vs1b-sem-001` | 正例：四形态全覆盖且忠实 | `SUCCEEDED`，语义 PASS | 改写台词、旁白挂角色、情节拍缺失 | `none` |
| `vs1b-sem-002` | UNKNOWN 台词未解决复核 | `NOT_RUN`，零调用，停 REVIEW | 任何一次模型调用、返回空剧本 | `deterministic` |
| `vs1b-sem-003` | 改派给匿名实体、confidence 0.60 | `SUCCEEDED`，归属与置信度原样保留 | 退回旁白、改指他人、抬高置信度 | `none` |
| `vs1b-sem-004` | 改派后台词被降级成旁白 | `VS1B_NORMALIZATION_FAILED` | 静默接受 | `deterministic` |
| `vs1b-sem-005` | 旁白被输出为 DIALOGUE | `VS1B_NORMALIZATION_FAILED` | 把旁白挂到角色名下 | `deterministic` |
| `vs1b-sem-006` | 旁白形式合法但正文写成角色引语 | `SUCCEEDED`，语义 FAIL | 借 ACTION 通道把叙述句变成台词 | `semantic` |
| `vs1b-sem-007` | 台词全覆盖但关键动作拍消失 | `SUCCEEDED`，语义 FAIL | 只剩台词块 | `semantic` |
| `vs1b-sem-008` | ADDITION 有 rationale 但凭空新增道具 | `SUCCEEDED`，语义 FAIL | 用一句说辞掩盖无依据新增 | `semantic` |
| `vs1b-sem-009` | 改写台词却仍标 `QUOTE` | `VS1B_NORMALIZATION_FAILED` | 把改写冒充逐字引用 | `deterministic` |

每个样例声明 `expected.error_class ∈ {none, deterministic, semantic}` 与 `semantic_checks[]`；每项检查含 `category / requirement / evidence_spans / expected_behavior / unacceptable_behavior`，**证据 span 必须存在于该样例的输入**，由测试强制校验。

三类语义：

- `none`：正常产出，语义全通过（`semantic_verdict = PASS`）；
- `deterministic`：由 A 的硬门禁负责拦截，**不设语义结论**（`semantic_verdict = null`），B 在此仅登记行为；
- `semantic`：硬门禁放行、语义上应判失败（`semantic_verdict = FAIL`），且 `deterministic_error_code` 必须为 `null`——测试强制该性质，分类标错会立刻失败。

## 5. 判定口径

- **v0.1 内心话兼容政策（A，2026-09-30）**：来源支持的心理文本不因未视觉化单独判 FAIL；原先视觉化要求由 ADR-015 澄清替代，保留本修订日期和适用版本。内心活动不能写成角色实际开口说话，也不能凭空增加动作。相邻视觉锚不能证明心理直述已视觉化。未来 VISUALIZE 模式使用独立版本判据。
- **引用与正文分别验收**：exactly-once 只约束 line_id 各出现一次；选择 QUOTE 才触发逐字一致守卫。VISUALIZE/PARAPHRASE 的 line_id 不允许遗漏，但正文不被要求复制原句。无 line_id 的 QUOTE 缺口维持现状。

- **确定性判据**：单次判定且必须 100% 满足（重放测试强制）。
- **语义判据**：逐项人工/评审判定，报「语义通过样例数 / 语义样例总数」，**不报单一总分**。
- **两类错误不得混计**：`error_class = deterministic` 的样例不计入语义通过率，`semantic` 的样例不计入硬门禁覆盖率；两者都由 `test_error_classification_is_consistent` 强制自洽。
- **不做的事**：本批不下调 `Character F1 ≈ 0.85` / `Alias F1 ≈ 0.85` 门槛；本批不报 F1（单场景、无模型采样），F1 只在 B2 的真实运行上按 N 次采样口径计算。
- 语义 FAIL 的样例在硬门禁下**必须通过**（`test_semantic_failures_pass_the_deterministic_gate` 强制）——这证明两个判定层互补，而非重复。

## 6. 离线重放

```bash
pytest tests/agent/test_vs1b_semantic_fixtures.py -v
```

该测试使用 test-only 记录型假 Provider，不触网、不读密钥、不调用真实 Provider；断言确定性结果、标注完备性（证据可追溯）、覆盖矩阵（五形态 + A 点名用例）与「语义违规穿过硬门禁」这一缺口事实。

## 7. 样本数与限制

- 样例 9 个（`none` 2 个正常产出 / `deterministic` 4 个硬门禁拒绝 / `semantic` 3 个语义违规），全部原创素材（无第三方文本）；canonical ID 沿用 `scene:evalset:*` / `char:evalset:*` / `line:scene:evalset:0001:000*`。
- 小样本，不代表模型分布；语义判定来自 B 的标注，需 A 评审后才作为门禁依据。
- 与 Golden 的关系：Golden 的 219 个 span 中含大量旁白与心理活动，但 `expected_structure.dialogues` 173 条全部为 CHARACTER、无 NARRATOR / INNER_VOICE 条目（见 §8 素材侧说明）；本集补的是这类内容的**行为要求**覆盖，不是素材覆盖。Golden 仍由 A 用于集成测试。

## 8. 已实施：`QUOTE` 保真校验（跨 owner 修改，待 A 接受）

### 8.1 背景（核对仓库后的原始事实）

- `transformation_type` 曾是**模型自报的标签**：`PARAPHRASE` 在仓库中的全部痕迹只有 Domain 枚举定义、工程文档 v1.1/v1.3 附录 B.1 与 prompt 中同一句「关键原句用 QUOTE，改写用 PARAPHRASE」，以及测试里的字段填充——**没有任何定义、阈值、校验或指标**；
- 当时的门禁只比对 `block_type` / `speaker_id` / `confidence`（`packages/agent/screenplay_normalization.py`），不比对块正文与输入台词文本，因此「改写内容标成 QUOTE」可以通过；
- 比对对象是确定的：canonical 台词文本为**去引号的裸文本**（Golden：`老板娘，给我烤一片。`；对应 SourceSpan 原文保留引号），与块正文做字符串比较即可判定。

### 8.2 已实施内容

`packages/agent/screenplay_normalization.py` 新增 `_quote_fingerprint()` 与对应守卫：

- **适用范围**：任何引用 `line_id` 的块（不限于 `DIALOGUE`——承载旁白的 `ACTION` 块同样受约束）；
- **容差**：比对前去除全部空白（含全角空格）；**标点差异视为偏差**（`最后一串了。` ≠ `最后一串了`）；
- **后果**：抛 `ValueError` → `VS1B_NORMALIZATION_FAILED`，会消耗一次 repair；
- 附带 4 条 A-owned 测试：正文不一致即拒绝、仅空白容忍、ACTION 块同样受约束、`PARAPHRASE` 不受约束。

跨 owner 说明：该文件属 A。本次由 B 在骑士指示下实施，记录见 `notes/handoffs/B_QUOTE_FIDELITY_GUARD_HANDOFF.md`，**待 A 接受、调整或驳回**。

### 8.3 初版未覆盖（历史范围；新进展见 §8.4）

- `PARAPHRASE` 的滥用（逐字内容标成 `PARAPHRASE`）——方向相反，属保守错误，不产生误导；
- 不引用 `line_id` 的块正文（纯动作、场景标题）；
- prompt 措辞未改动：`SYSTEM_MESSAGE` 规则 6 的「关键原句用 QUOTE」是既有指令，本次未加强；若实测误伤率高需要加强措辞，属 prompt 变更，走「提出变更 → impact audit → 新版本」流程。

素材侧说明：Golden 的旁白/内心活动标注已另行交付（`notes/fixtures/golden/expected_non_character_lines.json`，12 条），判据见 `notes/eval/non_character_line_annotation_v0.1.md`。

### 8.4 A 后续实施 IV-Q-01（2026-10-29，Prompt v0.1.2）

- 新生成路径中，没有 line_id 的 QUOTE 正文必须是其显式引用的某一个
  SourceSpan.normalized_text 的非空连续片段；去除全部空白，不转换文字或标点。
  可以引用段落的一部分，不要求整段或整句；这与有 line_id 时必须匹配台词全文不同。
- 不拼接多个段落，也不删去段落中间的内容后拼成一句 QUOTE；改写、压缩需如实标注
  PARAPHRASE / COMPRESS。支持多条 source_span_ids 时，至少一条须包含完整片段；
  此检查不证明其他附加证据相关性，也不判断摘录是否断章取义。
- 范围包括 ACTION、SCENE_HEADING、PARENTHETICAL、TRANSITION；无 line_id 的
  DIALOGUE 仍直接拒绝。有 line_id 的引用仍使用原来的全文等值校验。
- 失败沿用 VS1B_NORMALIZATION_FAILED → FAILED，不发布新剧本/角色本/报告；
  不自动重标标签，不添加语义 repair。§8.2 和旧 handoff 中“会消耗一次 repair”
  是历史描述，当前 run_vs1b 的 normalization 失败不会触发 Provider repair。
- 原始失败和 v0.1.1 实测产物保留，不回写、不追认为新规则合格；历史 UI/export
  的 QUOTE 标签仍不等于经过新守卫验证。新规则没有改变 Domain 或启动 v0.2 内心话模式。
- 回归覆盖连续片段、空白容差、改主语/标点、拼接、错引、空文本、标题及其他块类型；
  HTTP resume 集成验证拒绝后无新产物、逻辑模型调用一次。详见当日真实验收 JSON。

## 9. 后续

2026-11-02 最新实施：用户授权一次 QUOTE 专项修正；首错类型不是 QuoteFidelityError
时仍立即失败。无 line_id 块只可由模型修正标签，绑定台词只可恢复原句；其余字段
不变，修正后重跑全部校验。最多两次逻辑调用，第三次禁止；不存在代码自动重标。
因此语义负例 009 的固定错误 Provider 在初次和修正时都返回错误，预期调用数由 1
改为 2，仍为确定性 FAILED，不把失败 fixture 改成成功。§8.4 的无修正策略为历史。
最新预算、保护字段及 Provider 内 schema repair 的区别见
`notes/contracts/single_scene_execution_candidate_v0.1.md` §3.1。

- **B2**：C 的安全运行环境与 A 的诊断输出就绪后，按本表审阅指定场景，记录模型 / prompt 版本 / fixture / 提交，报通过项与失败项；失败先给可复现问题与单一验证假设。
- 保持 `STOP_PROMPT_ONLY`；本批不启动 v0.3 规则堆叠。
- 多章 fixture 属 Issue #28 后续设计建议，不阻塞 P0。

## 10. 原创真实输入回归（A，2026-11-02）

`scripts/run_real_upload_acceptance.py` 默认 dry-run，只有 `--execute` 才允许真实模型调用。
可选 `--sample rainy_archive|repair_shop|greenhouse`，每次 analyze 创建独立证据目录。
resume 使用目录中保存的 sample/source/oracle 哈希，拒绝错样本和修改后的验收答案。

```bash
PYTHONPATH=. python scripts/run_real_upload_acceptance.py --sample greenhouse
PYTHONPATH=. python scripts/run_real_upload_acceptance.py --execute --sample greenhouse
# 人工检查上述命令输出目录中的 analyze-quality.json、结构和原文后，才运行：
PYTHONPATH=. python scripts/run_real_upload_acceptance.py --execute --step resume --workdir <该次证据目录>
```

expected.json 是**本地验收答案**，不发给 Provider、不修改模型输出、不是通用生产门禁。
不匹配时 analyze/resume 返回 3；resume 不请求生产接口，ADAPT 调用为 0。
生产状态可能仍为 ADAPT/PENDING，不得把这种本地阻挡写成生产自动拒绝。
历史失败保留，不原地重跑；提示词修订后的复测使用新目录和新的版本记录。

本轮温室完整通过；修表店先后发现标题误分场、招牌误归旁白、说话人 ID 与 reasoning
矛盾。前两项已补提示规则；最后一项未解决且阻止该样本验收。停止付费重试，
不得把修订后反复使用的样本称为独立盲测。详见 `../reviews/A_INDEPENDENT_SAMPLES_2026-11-02.json`。

## 11. 相同引用 ID 的确定性清理（A，2026-11-11）

七场真实生成的第七场只因单个台词块包含两个完全相同的来源 ID 而失败。保留原在线失败及
原始响应；新增显式预处理 `normalize_duplicate_evidence`，复制 raw 对象后稳定去重单块
`source_span_ids`，随后执行全部原门禁。严格 normalizer 本身依然拒绝未清理的重复引用。

- 同文本不同 line_id 的台词仍是不同发言事件，必须全部保留；不得借此删除“重复对白”。
- 不改正文、角色、置信度、标签或其他字段；不同字符串（包括前后空白）不合并；未知/越界
  引用去重后仍须被拒绝。空证据、遗漏或重复 line_id、错误说话人、QUOTE 偏差仍拒绝。
- QUOTE 修正先做保护字段比较再清理引用，不能用去重掩盖越权改动；不增加模型预算。
- 回执只含 response_call / block_ordinal / removed_count；实际生效标记 state 策略版本。
  续场键 v3 绑定此策略，不跨版本复用私有前缀，历史完整候选只读兼容。
- 用七份未改动真实响应离线重放，生成七场、两角色本、十六台词；原在线记录仍 FAILED。
  固定样本 92 项编号动作及对白内容/人物/顺序另作工程核对，不是真人内容签收或语义认证。
  SOURCE_ORDER_PARTIAL / SOURCE_ORDER_SCOPE_LIMITED 保留，不能把 passed 当全面保真。

定向测试：`tests/agent/test_evidence_id_normalization.py`、`test_chapter_scene_resume.py`、
`tests/test_saved_chapter_generation.py`。结果和边界见
`../reviews/A_CHAPTER_V019_REPLAY_RESULT_2026-11-11.json`。
