# structure_extract v0.2 Prompt 质量实验

> 日期：2026-09-20
>
> 基线：`origin/main@8001ad4`
>
> 冻结快照：`origin/codex/structure-extract-v02-experiment@294431855f7cbf016adc6e87dc058d49ad19d8f6`
>
> 状态：`FROZEN_EXPERIMENT / NOT_WIRED_TO_VS1A / ALL_QUALITY_GATES_FAIL`

## 1. 范围与安全边界

- 只评估 Golden Chapter 的 structure 范围，不运行 dialogue、one-scene、full 或 screenplay。
- v0.2 不修改输入 payload、RawStoryStructure schema、Domain、normalizer 或 orchestration。
- 所有真实响应仅在进程内存中用于 validation、normalization 和指标计算；不保存、不打印 raw
  response、原文、完整 Prompt 或 API key。
- 本记录只保存安全聚合指标和实验结论。

## 2. SDU Provider 诊断

| 项 | 结果 |
|---|---|
| Endpoint | `https://xplt.sdu.edu.cn:4000/v1` |
| Model | `SDU-AI/DeepSeek-V4-Flash` |
| 默认代理路径 | connect timeout |
| 临时绕过代理 | TCP/TLS/HTTP connected |
| 最小请求 | HTTP 200 / PASS |
| VS1A STRUCTURE，timeout=300，retry=0 | `APITimeoutError` / FAIL |
| Provider calls | 1 |
| ONE_SCENE / FULL | NOT_RUN / NOT_RUN |

真实 STRUCTURE schema 注入后的消息正文为 36,655 chars / 53,065 UTF-8 bytes；官方 usage 表明
约 16k prompt tokens。SDU 8192-token streaming 观察 300 秒仍未得到 finish reason，因此 SDU
当前不能满足 VS1A STRUCTURE gate。

## 3. Official v0.1 质量基线

Provider：DeepSeek Official / `deepseek-v4-flash` / thinking disabled / JSON object / 8192 max tokens。

| 指标 | Precision | Recall | F1 | Gate |
|---|---:|---:|---:|---|
| Character | 0.667 | 0.667 | 0.667 | FAIL |
| Alias | 0.308 | 0.133 | 0.186 | FAIL |
| Scene Boundary（±1 paragraph） | 0.250 | 0.500 | 0.333 | FAIL |

该单样本为 12 predicted Characters、8 predicted Scenes，存在明显 scene over-segmentation。

## 4. v0.2 最小 Prompt 改动

1. Character：canonical mention 必须来自输入，不得用外部知识补全；未具名但持续参与的人仍建模。
2. Alias：角色识别后回扫全章；aliases 排除 mention 自身；多实体称谓必须 ALIAS_CONFLICT。
3. Scene：按连续时空/制作级转场切分；人物进出、话题或调查阶段变化不得产生 micro-scene。

未写入 Golden 的角色数、场景数、角色名或标准边界。

## 5. Official v0.2 exactly-once

参数：thinking disabled、JSON object、temperature 0.1、8192 max tokens、timeout 180、retry 0。

| Provider 指标 | 值 |
|---|---:|
| TTFT | 1.938s |
| Wall-clock | 11.542s |
| Prompt tokens | 16,495 |
| Completion tokens | 3,231 |
| Total tokens | 19,726 |
| Raw validation | PASS |
| Normalization | PASS |

| 质量指标 | TP / FP / FN | Precision | Recall | F1 | Gate |
|---|---:|---:|---:|---:|---|
| Character | 7 / 4 / 5 | 0.636 | 0.583 | 0.609 | FAIL |
| Alias | 9 / 1 / 15 | 0.900 | 0.375 | 0.529 | FAIL |
| Scene Boundary（±1 paragraph） | 3 / 2 / 1 | 0.600 | 0.750 | 0.667 | FAIL |

Golden / predicted：Characters `12 / 11`，Scenes `4 / 5`。

## 6. v0.1 → v0.2

| 指标 | v0.1 | v0.2 | Δ |
|---|---:|---:|---:|
| Character F1 | 0.667 | 0.609 | -0.058 |
| Alias F1 | 0.186 | 0.529 | +0.343 |
| Scene Boundary F1 | 0.333 | 0.667 | +0.334 |

Alias precision 和 Scene over-segmentation 明显改善，但 Character 退化，三个 gate 均未通过。
两个结果都是单样本，且 v0.1 历史基线没有与 v0.2 完成严格同参数多次配对，因此这些变化只能
作为方向性证据，不能证明 Prompt 因果提升或批准 runtime 升级。

## 7. 决策与 Next Action

- v0.2 保持 `EXPERIMENTAL`，不接入 VS1A。
- 安全、可重复、固定参数的 A/B 评估器已实现为 `scripts/eval_structure_prompt.py`。它要求显式
  `--dry-run` 或 `--execute`，raw response 只在内存中参与验证，不进入报告或文件。
- evaluator 支持真实 Golden/runtime/schema 注入、v0.1/v0.2、Raw validation、normalization、
  Character/Alias/Scene 指标、冻结 gate、安全差异摘要及多次运行聚合。
- v0.1/v0.2 dry-run 均复用 219 SourceSpans；Ruff、67 项定向回归与 253 项全量回归通过。本步骤
  没有调用 Provider。
- 获得新的 Provider 调用授权后，再对 v0.1/v0.2 做同参数多次评估并报告均值、最差值与波动。
- Character/Alias/Scene 三个冻结 gate 稳定通过前，不设计生产升级、不运行 ONE_SCENE/FULL。

## 8. Official 同参数三次 A/B

固定参数：DeepSeek Official / `deepseek-v4-flash` / thinking disabled / JSON object /
temperature 0.1 / max tokens 8192 / timeout 180 / retry 0。v0.1/v0.2 各三次，共六次调用；均未
timeout，raw response 未输出或持久化。

| Prompt | Quality runs | Stop | Length | Raw VALID | Normalization PASS |
|---|---:|---:|---:|---:|---:|
| v0.1 | 0/3 | 1 | 2 | 1 | 0 |
| v0.2 | 2/3 | 3 | 0 | 3 | 2 |

| Prompt / run | TTFT | Wall | Prompt tokens | Completion tokens | Total tokens | Result |
|---|---:|---:|---:|---:|---:|---|
| v0.1 / 1 | 8.981s | 17.838s | 16,064 | 2,894 | 18,958 | normalization FAIL |
| v0.1 / 2 | 9.199s | 30.846s | 16,064 | 8,192 | 24,256 | length |
| v0.1 / 3 | 9.240s | 30.474s | 16,064 | 8,193 | 24,257 | length |
| v0.2 / 1 | 0.711s | 21.373s | 16,495 | 8,018 | 24,513 | quality run |
| v0.2 / 2 | 1.710s | 21.448s | 16,495 | 8,026 | 24,521 | normalization FAIL |
| v0.2 / 3 | 0.624s | 20.140s | 16,495 | 7,506 | 24,001 | quality run |

v0.2 两次可计分结果：

| 指标 | Mean F1 | Min F1 | Max F1 | Gate |
|---|---:|---:|---:|---|
| Character | 0.549 | 0.538 | 0.560 | FAIL |
| Alias | 0.507 | 0.500 | 0.514 | FAIL |
| Scene Boundary（±1 paragraph） | 1.000 | 1.000 | 1.000 | PASS |

本轮不能形成完整公平 A/B 结论：v0.1 无可计分样本，v0.2 也有 1/3 normalization failure。
Scene 边界表现稳定改善，但 Character/Alias 明显低于冻结 gate。v0.2 继续保持 `EXPERIMENTAL`，
不得接入 VS1A。下一步先离线增加安全的 normalization failure 分类并分析输出长度不稳定性，不追加
Provider 调用。

## 9. 安全失败诊断增强

本轮只修改 evaluator、对应测试和项目记录，Provider calls=`0`。没有读取或使用 API key。

normalization failure classifier 只允许输出以下固定 code：

- `UNKNOWN_SPAN_REFERENCE`
- `SCENE_BOUNDARY_REVERSED`
- `SCENE_EVIDENCE_OUT_OF_BOUNDARY`
- `SCENE_GAP`
- `SCENE_OVERLAP`
- `SCENE_INCOMPLETE_COVERAGE`
- `DUPLICATE_CHARACTER_MENTION`
- `ALIAS_CONFLICT_CANDIDATE_INVALID`
- `ALIAS_CONFLICT_INSUFFICIENT_ENTITIES`
- `AMBIGUOUS_CAST_MENTION`
- `INPUT_CONTEXT_INVALID`
- `OTHER_NORMALIZATION_ERROR`

classifier 可在内存中检查异常 message，但公开报告只保留 code 和异常类型，不保留 message。
`finish_reason=length` 时新增 `truncation_diagnostics`，仅包括 content chars、completion/max token
饱和比例、Raw schema 字段名出现次数、SourceSpan ID total/unique、JSON 根对象疑似重启次数；不输出
匹配到的 span ID、角色名、正文或 JSON 片段。

离线验证：v0.1/v0.2 dry-run PASS，定向回归 70 passed，全量回归 256 passed，Ruff、compileall、
diff check 与凭据扫描通过。历史 A/B raw response 已按安全策略丢弃，无法追溯判断历史两个
`ValueError` 的具体 failure code。

下一步建议：值得在单独明确授权后只对 v0.1 做一次相同参数的 Provider 诊断。无论结果是
normalization FAIL 或 length，新诊断都能产生安全分类信息；该单次调用不构成质量复测，不运行
v0.2，也不批准 v0.2 runtime。

## 10. v0.1 单次受控 failure diagnostic

按明确授权，仅对 v0.1 使用与 Official A/B 相同参数执行一次调用；没有运行 v0.2、VS1A、dialogue
或任何下游阶段。该调用只验证安全 failure classifier，不是质量复测。

| 项 | 结果 |
|---|---|
| Provider calls | 1 |
| Finish reason | stop |
| TTFT / wall | 1.153s / 21.743s |
| Tokens | prompt 16,064 / completion 8,103 / total 24,167 |
| Timeout | NO |
| Raw validation | PASS |
| Normalization | FAIL |
| Failure code | `ALIAS_CONFLICT_CANDIDATE_INVALID` |
| Length diagnostics | NOT_APPLICABLE |

诊断已成功明确 failure class：Raw JSON 符合 schema，但至少一个 `ALIAS_CONFLICT` candidate 无法
唯一对应一个 RawCharacter。异常 message、candidate 值、角色名、原文与 raw response 均未输出或
保存，因此当前不能进一步判断是“零匹配”还是“多重匹配”。

下一步只做离线 evaluator 增强：安全统计 invalid candidates 中的 zero-match 与 multi-match 数量；
不得输出具体值，不追加 Provider 调用，不修改 Prompt，也不设计 v0.3。

## 11. Alias-conflict 安全子分类

已完成离线 evaluator 增强。`ALIAS_CONFLICT_CANDIDATE_INVALID` 发生时，报告新增以下纯计数字段：

- `alias_conflicts`
- `candidates_total`
- `candidates_valid_unique_match`
- `candidates_zero_match`
- `candidates_multi_match`

计数逻辑与 A5.1a normalizer 一致：只做 whitespace normalization，以 RawCharacter 的 mention 与
aliases 建立 semantic owner 集合，再按 candidate 匹配 owner 的基数分成 zero、unique 和 multi。
报告不包含 candidate、mention、alias、角色名、SourceSpan、原文、异常 message 或 raw response。

新增测试同时覆盖纯计数逻辑、无 conflict 输入，以及完整 `execute_once()` 失败路径中的报告挂载与
敏感值排除。72 项定向测试、259 项全量测试、Ruff、compileall、diff check、v0.1/v0.2 dry-run
全部通过；本步骤 Provider calls=`0`。

历史 raw response 已按既定安全策略销毁，无法用新诊断回溯先前失败。下一步若要取得真实
zero-match/multi-match 分布，需另行明确授权一次 v0.1 Official 同参数 failure diagnostic；这仍不
构成质量复测，不运行 v0.2、ONE_SCENE、FULL 或 VS1B。

## 12. Alias-conflict 单次安全诊断尝试

本轮计划仅执行一次 v0.1 Official 同参数 failure diagnostic。调用前 evaluator 定向测试重新运行为
12 passed，Ruff 与 compileall 通过。随后仅检查当前 Codex 进程环境中的凭据存在性，结果为
`CREDENTIALS_MISSING`。

按执行边界立即停止：Provider calls=`0`，没有复用历史会话凭据，没有切换 Provider 或模型，也没有
运行 v0.1、v0.2、VS1A 或任何下游阶段。因此本轮没有新的 finish reason、Raw validation、
normalization 或 zero/multi 真实聚合结果，不能判断 zero-match 与 multi-match 哪类存在或占主导。

唯一下一步：在 `DEEPSEEK_API_KEY` 已由执行环境安全注入后，重新明确授权同一条 v0.1 单次诊断。

在随后一次相同授权中重新完成分支/文件核验与调用前测试（12 passed，Ruff/compileall PASS），但
当前执行进程仍返回 `CREDENTIALS_MISSING`，因此再次停止。两次尝试累计 Provider calls=`0`；没有
从磁盘读取凭据，没有新的安全聚合结果，zero-match/multi-match 分布仍不可判断。

## 13. v0.1 Alias-conflict 子分类真实结果

凭据由当前执行环境提供后，严格按相同 Official 参数只执行一次 v0.1 failure diagnostic。该调用
不是质量复测，没有运行 v0.2、SDU、VS1A 或任何下游阶段。

| 项 | 安全结果 |
|---|---:|
| Provider calls | 1 |
| Finish reason | stop |
| TTFT / wall | 9.017s / 29.138s |
| Prompt / completion / total tokens | 16,064 / 7,816 / 23,880 |
| Raw validation | PASS |
| Normalization | FAIL |
| Failure code | `ALIAS_CONFLICT_CANDIDATE_INVALID` |
| `alias_conflicts` | 1 |
| `candidates_total` | 2 |
| `candidates_valid_unique_match` | 1 |
| `candidates_zero_match` | 1 |
| `candidates_multi_match` | 0 |

实际计数表明：无效 candidate 只有 zero-match，zero-match 占无效 candidates 的 100%；没有
multi-match 证据。该结论只定位本次 normalization failure 的基数类型，不评价角色、Alias 或 Scene
质量，也不批准 v0.2。

唯一下一步：离线审计 v0.1 Prompt 与 `RawUnresolved` contract 对 candidate grounding 的表达，形成
最小 prompt-only 实验方案；不追加 Provider 调用，不修改生产 Prompt，不设计 v0.3。

## 14. Candidate grounding 契约审计与最小实验方案

本步骤只做离线审计，Provider calls=`0`，没有修改任何 Prompt、schema、normalizer 或 production
code。审计结论如下：

1. `RawUnresolved` schema 对 `ALIAS_CONFLICT` 只要求 `candidates` 至少两项；JSON Schema 无法表达
   candidate 与 `characters[]` 之间的唯一引用关系。
2. v0.1 Prompt 要求歧义称谓进入 `ALIAS_CONFLICT`，但没有定义 candidate 应取何值，也没有要求它
   必须对应本次输出中的 RawCharacter。
3. 现有 v0.2 Prompt 已要求 candidates 是候选 mention，但仍未明确“逐字复制已输出的
   `characters[].mention`”、唯一匹配与不同实体三项约束。
4. normalizer 使用 whitespace-only normalization 建立 `RawCharacter.mention + aliases` 的 owner
   集合；每个 candidate 必须恰好匹配一个 owner，整个 conflict 必须识别至少两个实体，否则 hard
   fail。该语义前置条件目前只存在于 normalizer，没有完整上推到 Prompt/schema 契约。

因此，本次真实诊断中的 `candidates_zero_match=1` 与上述契约缺口一致；这只说明缺口能够导致已观测
失败，不证明它是所有历史 normalization failure 的唯一原因。

最小 prompt-only 实验计划（尚未实施）：

- 只修改现有、未接入 VS1A 的 v0.2 实验 Prompt 及其同步文档/测试；v0.1 生产 Prompt 保持不变，
  不创建 v0.3。
- 对每个 `ALIAS_CONFLICT`，`candidates[]` 每项必须逐字复制一个已输出且不同的
  `characters[].mention`；不得使用未列入 `characters[]` 的外部姓名、描述性短语、歧义称谓本身，
  也不得以 alias 代替 mention。
- 输出前自检：忽略首尾及连续 whitespace 差异后，每项 candidate 必须匹配且只匹配一个
  RawCharacter，全部 candidates 必须覆盖至少两个不同 RawCharacter。
- 不改变输入 payload、RawStoryStructure、normalizer、evaluator 指标、Golden 或 Provider 参数。

离线验收标准：v0.1 runtime 文本不变；v0.2 仍只改变 system Prompt；文档/runtime 同步；测试明确
覆盖 exact mention、唯一 owner、不同实体和不得嵌入 Golden 答案。未来若另行授权一次真实诊断，
安全验收只看 Raw validation、normalization、allowlist failure code 与聚合计数；candidate zero/multi
都应为 `0`。即使该诊断通过，也不等同于 Character/Alias/Scene 质量 gate 通过，更不能批准 v0.2
接入 runtime。

唯一下一步：按上述方案实现 v0.2 Prompt-only candidate-grounding 强化和离线契约测试；不调用
Provider。完成离线验证后，再决定是否申请一次明确授权的真实诊断。

## 15. v0.2 Candidate grounding 离线实现

已按 §14 方案完成最小 Prompt-only 改动：

- `ALIAS_CONFLICT.candidates[]` 每项必须逐字复制一个已输出角色的 `characters[].mention`；
- candidates 必须指向至少两个不同角色；
- 禁止用 alias、未输出的人名/描述或歧义称谓本身充当 candidate；
- 输出前按 whitespace-only normalization 自检：每项恰好一个 owner，整条 conflict 至少两个
  不同 RawCharacter。

改动只涉及 v0.2 实验 system Prompt、同步文档与契约测试。v0.1 生产 Prompt、输入 payload、
RawStoryStructure schema、normalizer、Golden、evaluator 指标及 Provider 参数均未改变；未创建
v0.3，也未接入 VS1A。

离线验证：34 项 Prompt/evaluator/normalizer 定向测试通过，260 项全量测试通过，v0.1/v0.2
dry-run、Ruff、compileall、pip check、diff check 均通过。Provider calls=`0`。

唯一下一步：在单独明确授权后，对当前 v0.2 使用既定 DeepSeek Official 参数执行一次 failure
diagnostic。只判断 Raw validation、normalization、allowlist failure code 及 zero/multi 安全聚合；
即使 normalization PASS，也不视为质量 gate 复测或 runtime 升级依据。

## 16. v0.2 Candidate-grounding 单次真实诊断

按明确授权只执行一次 DeepSeek Official 调用，参数与既定实验一致；没有追加 run，没有运行 VS1A
或任何下游阶段。raw response 只在内存中处理，未输出或持久化。

| 项 | 安全结果 |
|---|---:|
| Provider calls | 1 |
| Finish reason | stop |
| TTFT / wall | 0.797s / 10.915s |
| Prompt / completion / total tokens | 16,559 / 3,534 / 20,093 |
| Content chars | 7,958 |
| Timeout | NO |
| Raw validation | VALID |
| Normalization | PASS |
| Failure code | NOT_APPLICABLE |
| `alias_conflicts` | 0 |
| `candidates_total` | 0 |
| `candidates_valid_unique_match` | 0 |
| `candidates_zero_match` | 0 |
| `candidates_multi_match` | 0 |

本次结果没有生成 alias conflict，因此 candidate-grounding 路径没有被实际覆盖；normalization PASS
不能证明 grounding 规则有效，结论为 `INCONCLUSIVE`。这次调用不作为质量复测，也不批准 v0.2。

调用后完成两项离线增强，Provider calls 不再增加：

1. evaluator 现在对每个 Raw VALID 结果都附加上述纯计数，不再只在 candidate-invalid failure 时
   输出，从而能安全区分“合法 conflict”“非法 candidate”和“完全没有 conflict”。
2. v0.2 增加通用 conflict-recall guard：不得把歧义称谓建成一个合并多个实体的 RawCharacter；只有
   全章回扫确认不存在跨上下文多实体称谓时，才允许没有 `ALIAS_CONFLICT`。这不是 Golden 答案注入。

当前 guard 已通过 34 项定向测试、260 项全量测试、v0.1/v0.2 dry-run、Ruff、compileall、pip
check 与 diff check，但尚未经过 Provider 验证。

唯一下一步：若再次获得明确 Provider 授权，对当前 conflict-recall guard 版 v0.2 恰好运行一次
相同参数 diagnostic；不得追加 runs，结果仍只用于安全 failure/coverage 诊断。

## 17. Conflict-recall guard 单次真实诊断

调用前 evaluator 新增并验证 `--diagnostic-only` 输出模式：只允许请求配置、时延/token、
validation/normalization 状态、allowlist failure code 和 conflict/candidate 纯计数进入 stdout；质量
差异中的角色/alias 标签、异常正文、原文、Prompt、schema 与 raw response 均不会公开。

按继续授权，对 conflict-recall guard 版 v0.2 恰好执行一次同参数 Official diagnostic：

| 项 | 安全结果 |
|---|---:|
| Provider calls | 1 |
| Finish reason | stop |
| TTFT / wall | 0.660s / 12.920s |
| Prompt / completion / total tokens | 16,626 / 4,171 / 20,797 |
| Content chars | 9,155 |
| Timeout | NO |
| Raw validation | VALID |
| Normalization | FAIL |
| Failure code | `ALIAS_CONFLICT_CANDIDATE_INVALID` |
| `alias_conflicts` | 1 |
| `candidates_total` | 2 |
| `candidates_valid_unique_match` | 1 |
| `candidates_zero_match` | 0 |
| `candidates_multi_match` | 1 |

本次成功覆盖 conflict 路径，且 zero-match 已消失；但一个 candidate 同时匹配多个 RawCharacter，
说明“逐字复制已输出 mention”并不充分：同一值仍可能出现在其他角色的 aliases/mention 中。该结果
仍是 failure diagnostic，不是质量复测；没有追加调用。

## 18. Owner-table candidate guard

诊断后仅做离线 Prompt 强化：在写入 unresolved 前，模型必须按 normalizer 相同的 whitespace-only
规则，用所有 `characters[].mention + characters[].aliases` 建立 owner 表。每个 candidate 除了复制
目标 mention，还必须满足 `owner_count == 1`；不同 candidates 必须属于不同角色。若冲突，先修正
角色或 alias 归属，不得输出无效 candidate。

该变更仍只位于 v0.2 实验 Prompt 及同步文档/测试；v0.1、payload、Raw schema、normalizer、Golden
和 Provider 参数未变。35 项定向测试、261 项全量测试、v0.1/v0.2 dry-run、Ruff、compileall、
pip check 与 diff check 均通过。Provider calls=`0`，当前 owner-table guard 尚未真实验证。

唯一下一步：若再次获得明确 Provider 授权，对 owner-table guard 版 v0.2 恰好执行一次相同参数
diagnostic；不得追加 run，不据此批准 runtime。

## 19. 可复现与安全汇报增强

调用前 evaluator 完成两项离线增强：

1. 对 schema 注入后、实际发送的唯一 system message UTF-8 bytes 计算完整 SHA-256；dry-run、execute
   顶层和每次 run 都报告 `prompt_sha256`，但不公开 Prompt 或 schema。
2. 新增与 `--diagnostic-only` 互斥的 `--quality-summary-only`：只允许 Character/Alias/Scene 的
   TP/FP/FN、precision/recall/F1、golden/predicted count 与 gate，不允许语义标签、边界明细、
   pending 对象、SourceSpan ID、异常正文、messages、Prompt、schema 或 raw response。

完全合成的安全回归覆盖上述 allowlist；调用前 38 项 Prompt/evaluator/normalizer 定向测试、两个
dry-run、Ruff 与 diff check 通过。项目状态中 conflict-recall guard 的旧 `NOT_PROVIDER_TESTED`
标记已修正为上一轮真实的 multi-match failure。

## 20. Owner-table guard 单次真实诊断与冻结决定

按明确授权只执行一次固定参数 Official diagnostic；使用 `--diagnostic-only`，没有追加 run，也没有
运行 v0.1、SDU、VS1A 或任何下游阶段。

| 项 | 安全结果 |
|---|---:|
| Provider calls | 1 |
| Prompt SHA-256 | `bd68892a48d5c2f75429b9c4125fe3e1c82142d930112cb93bc8629a21d97469` |
| Finish reason | stop |
| TTFT / wall | 13.694s / 25.876s |
| Prompt / completion / total tokens | 16,734 / 4,171 / 20,905 |
| Content chars | 9,134 |
| Timeout | NO |
| Raw validation | VALID |
| Normalization | PASS |
| Failure code | NOT_APPLICABLE |
| `alias_conflicts` | 0 |
| `candidates_total` | 0 |
| `candidates_valid_unique_match` | 0 |
| `candidates_zero_match` | 0 |
| `candidates_multi_match` | 0 |
| Owner-table gate | FAIL |
| Gate classification | `CONFLICT_RECALL_FAIL` |

虽然 Raw validation 与 normalization 通过，但本次没有输出任何 alias conflict，未覆盖 Golden 中
已知的冲突；因此不满足预先冻结的 gate。按照停止规则，本轮没有追加调用，也没有在调用后修改
Prompt。当前 v0.2 现已冻结：不再增加 Prompt 规则、不继续 Provider 调用、不执行三次质量复测，
也不接入 runtime。

冻结快照最终离线验证：59 项 Prompt/evaluator/normalizer 定向测试、264 项全量测试、Ruff、compileall、
pip check、v0.1/v0.2 dry-run、project-state YAML 与 diff check 均通过。两个 dry-run 的 fingerprint
稳定，其中 v0.2 与本次真实调用一致。

本实验不再追加修改或调用。冻结快照发布后，由 B 在独立分支离线评估 Prompt-only 路线是否仍然
可行；评估应综合多轮已观察到的 conflict omission、zero-match、multi-match、normalization 不稳定
及 Character/Alias gate 长期低于阈值，形成明确的继续/停止架构决策，不得设计或实现 v0.3。
