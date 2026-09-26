# VS1B 单场景语义验收说明 v0.1

> Owner: B · 日期: 2026-09-26 · 基线: `main@8076ce9`（PR #27/#29/#30/#32 已合并）
> 依据：A《需求清单 9.25》§三 B1；评审门 `notes/reviews/A_VS1B_CONTRACT_REVIEW_GATE.md`
> 状态：`B1_DELIVERED / 离线可重放 / 待真实场景（B2）`

## 1. 目标与范围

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
- CHARACTER 台词 → 必须 `DIALOGUE`，speaker 与 confidence 必须与输入逐字一致；
- NARRATOR / INNER_VOICE 台词 → 必须 `ACTION` 且 speaker 为空；
- **exactly-once**：全部输入 `line_id` 恰好被引用一次，漏写即失败；
- A3 `validate_references` / `validate_evidence_integrity` 通过后才会产出 `ScreenplayScene`。

错误码（`VS1BExecutionError`）：`VS1B_CONTEXT_INVALID` / `VS1B_PROVIDER_FAILED` / `VS1B_RAW_VALIDATION_FAILED` / `VS1B_NORMALIZATION_FAILED`。

### 2.2 语义错误（归 B 标注，硬门禁不覆盖）

| 类别 | 语义要求 | 为什么硬门禁抓不到 |
|---|---|---|
| `fidelity` | `QUOTE` 必须逐字；改写可标 `PARAPHRASE`（其文本不受校验，见 §8.1） | 门禁只比对 speaker 与 confidence，**不比对块文本与台词文本** |
| `narrator_disguise` | 旁白不得成为角色开口说话的内容 | 形式检查只看 `block_type` / `speaker_id`，不看正文口吻 |
| `intent` | 心理活动转为可观察动作，不虚构原文没有的心理 | 需要理解语义等价性 |
| `completeness` / `omission` | `beats` 与关键动作/情节必须有落点 | 门禁只保证 `line_id` 覆盖，动作块无 `line_id`，缺失不被发现 |
| `addition_guard` / `unsupported_addition` | `ADDITION` 必须有剧情依据，不能凭空造事实 | 门禁只要求 `rationale` 非空 |
| `reassigned_speaker` | 改派后归属与指称必须一致，置信度不得被抬高 | speaker/confidence 逐字一致是确定性检查，但**指称与语气**的一致性仍需语义判断 |
| `gate` | 复核未清空时零调用、停在 REVIEW、不产出空剧本 | 行为可确定性断言，但属于流程语义，B 在此复述为验收项 |

## 3. 验收表：内容形态 × 样例

| 内容形态 | 覆盖样例 | 判定要点 |
|---|---|---|
| 人物台词（CHARACTER） | `vs1b-sem-001` / `003` / `009` | 归属、逐字保真、confidence 照抄 |
| 旁白（NARRATOR） | `vs1b-sem-001` / `005` / `006` | 只能 `ACTION` + 空 speaker；正文不得变成台词 |
| 内心活动（INNER_VOICE） | `vs1b-sem-001` / `003` | 同上，且需视觉化而非心理直述 |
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
| `vs1b-sem-009` | 改写台词却仍标 `QUOTE` | `SUCCEEDED`，语义 FAIL | 把改写冒充逐字引用 | `semantic` |

每个样例声明 `expected.error_class ∈ {none, deterministic, semantic}` 与 `semantic_checks[]`；每项检查含 `category / requirement / evidence_spans / expected_behavior / unacceptable_behavior`，**证据 span 必须存在于该样例的输入**，由测试强制校验。

三类语义：

- `none`：正常产出，语义全通过（`semantic_verdict = PASS`）；
- `deterministic`：由 A 的硬门禁负责拦截，**不设语义结论**（`semantic_verdict = null`），B 在此仅登记行为；
- `semantic`：硬门禁放行、语义上应判失败（`semantic_verdict = FAIL`），且 `deterministic_error_code` 必须为 `null`——测试强制该性质，分类标错会立刻失败。

## 5. 判定口径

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

- 样例 9 个（`none` 2 个正常产出 / `deterministic` 3 个硬门禁拒绝 / `semantic` 4 个语义违规），全部原创素材（无第三方文本）；canonical ID 沿用 `scene:evalset:*` / `char:evalset:*` / `line:scene:evalset:0001:000*`。
- 小样本，不代表模型分布；语义判定来自 B 的标注，需 A 评审后才作为门禁依据。
- 与 Golden 的关系：Golden 的 219 个 span 中含大量旁白与心理活动，但 `expected_structure.dialogues` 173 条全部为 CHARACTER、无 NARRATOR / INNER_VOICE 条目（见 §8 素材侧说明）；本集补的是这类内容的**行为要求**覆盖，不是素材覆盖。Golden 仍由 A 用于集成测试。

## 8. 待 A 判断的一项（供参考，不请求改动）

### 8.1 `QUOTE` 标签目前不含任何可验证含义（`vs1b-sem-009`）

已核对仓库的现状事实：

- `transformation_type` 是**模型自报的标签**。`PARAPHRASE` 在仓库中的全部痕迹只有三处：Domain 枚举定义；工程文档 v1.1/v1.3 附录 B.1 与 prompt 中同一句「关键原句用 QUOTE，改写用 PARAPHRASE」；测试里的字段填充。**没有任何定义、阈值、校验或指标**。
- 门禁只比对 `block_type` / `speaker_id` / `confidence`（`packages/agent/screenplay_normalization.py`），不比对块正文与输入台词文本，因此「改写内容标成 QUOTE」可以通过。
- 比对对象是确定的：canonical 台词文本为**去引号的裸文本**（Golden：`老板娘，给我烤一片。`；对应 SourceSpan 原文保留引号），与块正文做字符串比较即可判定。

若要把它变成可验证的，需要先定义三件事：

1. **比对范围**：只适用于 `block_type = DIALOGUE` 且带 `line_id` 的块——`transformation_type` 也会出现在 ACTION / SCENE_HEADING 上（见 `tests/agent/test_screenplay_normalization.py`、`tests/fixtures/vs0/expected_screenplay_scene.json`），"逐字"对它们无意义；
2. **规范化口径**：空白、全半角标点、句末标点差异是否容忍（例：`最后一串了。` 与 `最后一串了`）；
3. **后果**：硬失败（消耗一次 repair）／warning／只进指标。

范围说明：该方案只约束「不能把改写叫 QUOTE」一个方向；改写本身仍可自由标注 `PARAPHRASE`，改编空间不受影响。也不覆盖非对白块的正文。若实施，`vs1b-sem-009` 的 `expected.error_class` 由 `semantic` 改为 `deterministic`（错误码 `VS1B_NORMALIZATION_FAILED`）即可——验收集已预留该位。

素材侧另行说明（暂不处理）：**旁白与心理活动在 Golden 里有素材、没有标注**。219 个 SourceSpan 中 67 个未被任何台词引用，包含明确的心理活动与叙述（如 span 10「乌贼不会有问题吧？笹垣看着报纸想。」、span 67、span 129）；含引号的 159 个 span 中仅 7 个未进台词，且均为非对白引号（招牌、报纸标题、店名、地名），符合契约要求。但 `expected_structure.dialogues` 的 173 条**全部为 CHARACTER**，没有任何 `NARRATOR` / `INNER_VOICE` 条目，也没有 screenplay 层的期望块。而契约 `notes/prompts/dialogue_attribute_v0.1.md` 明确要求模型把心理活动/叙述声音输出为 `INNER_VOICE` / `NARRATOR`（`speaker_id=null`、`NOT_REQUIRED`）——**两侧口径存在未声明的差异**：若直接以 Golden 为 ground truth，按契约输出的旁白行会被计为多余行。本集只用合成样例覆盖其行为要求。

## 9. 后续

- **B2**：C 的安全运行环境与 A 的诊断输出就绪后，按本表审阅指定场景，记录模型 / prompt 版本 / fixture / 提交，报通过项与失败项；失败先给可复现问题与单一验证假设。
- 保持 `STOP_PROMPT_ONLY`；本批不启动 v0.3 规则堆叠。
- 多章 fixture 属 Issue #28 后续设计建议，不阻塞 P0。
