# B：VS1B 场景 1 语义验收记录（真实样本）

> Owner: B · 日期: 2026-09-30 · 审阅基线: `main@8f84bb4`
> 判定依据：`notes/eval/vs1b_scene_acceptance_v0.1.md` §2.2 七类判据；`notes/eval/non_character_line_annotation_v0.1.md` §2；判读锚点为 `expected_structure.json` 场景 1 冻结 beats/location/time_of_day 与正例样例 `vs1b-sem-001`（SEM-001-2/3）
> 状态：`SCENE1_SEMANTIC_PASS / 放行单场景联合验收（B 侧）`

## 1. 材料与基线核对

- 被审产物：A 私有 `ScreenplayScene` JSON（场景 1，`scene:proj_golden:0001`），经受控渠道交接；SHA-256 `6d24af88c2058a8ef2c3aa337ed2a428bb964c0024ab95eaa9b6dc1a1221852c`，与 [A 诊断记录](A_VS1B_REAL_SCENE_DIAGNOSTIC_2026-09-29.md) 一致。
- 运行参数（引 A 记录）：`deepseek-chat` / `screenplay_generate@v0.1`；代码基线 `main@d05a072`；1 次物理请求、0 次 repair；输入 20 spans / 12 条 review-clear 台词（11 CHARACTER + 1 候选 INNER_VOICE）。
- B 侧独立机械复核：19 块 = 1 SCENE_HEADING + 11 DIALOGUE + 7 ACTION；12/12 台词 exactly-once；场景 1 的 20 个 span 引用 19 个（未引用 `src:golden_chapter_txt_c95c85b9:0:9`）；无越场引用；DIALOGUE 块 confidence 与块正文和输入 fixture 逐字一致。
- 工作底稿（含原文与逐块对照，本地不提交）：`.workbuddy/worksheets/B_VS1B_SCENE1_WORKSHEET_2026-09-30.md`。

## 2. 逐判据结论

| 判据 | 结论 | 依据 |
|---|---|---|
| 人物台词逐字与归属（11 条） | **PASS** | 11/11 归属与原文归属线索及 char 别名表一致；逐字与 confidence 由确定性门禁保证（A 已核，B 复核一致） |
| fidelity（PARAPHRASE 保义） | **NOT_COVERED** | 本场景 0 个 PARAPHRASE 块；QUOTE 标签口径缺口另记 O1 |
| narrator_disguise | **NOT_COVERED** | 场景 1 无 NARRATOR 输入；离线 vs1b-sem-001/005/006 已有规则覆盖，不计入真实生成通过 |
| intent（内心转可观察动作） | **PASS**（观察 O4） | 块 `block:screenplay-scene:proj_golden:0001:0009`；判定见 §4 |
| completeness / omission | **PASS** | 冻结 beats 三条（休假被召 / 摊旁听闻 / 判断儿童游乐场）分别由块 0002–0004、0005–0016、0017 落点；删句清单见 O2，均非关键拍 |
| addition_guard | **PASS** | 无 ADDITION 块；场景标题地点/时段来自冻结 `scene.location` 与 `time_of_day=DAY`，非新增事实 |
| reassigned_speaker | **NOT_COVERED** | 场景 1 无人工改派；离线 vs1b-sem-003/004 覆盖规则 |
| gate（复核未清零调用） | **NOT_COVERED** | 本次运行输入无 pending review，零调用路径未被触发；离线 vs1b-sem-002 覆盖规则 |

## 3. 逐块明细

| 块 | 类型/标签 | 结论 | 说明 |
|---|---|---|---|
| 0001 | SCENE_HEADING/COMPRESS | PASS | 标题 = 冻结 location/time_of_day 的剧本格式渲染 |
| 0002 | ACTION/QUOTE | PASS（O1/O2） | 删 0:1 末两句读书细节并两处措辞压缩；非关键拍 |
| 0003 | ACTION/VISUALIZE | PASS（O2） | 删设施列举、公园规模句、西布施分局背景；均非本场景关键拍 |
| 0004 | ACTION/QUOTE | PASS（O1/O2） | 删 0:5 末句（店内无小孩身影）；其余逐字 |
| 0005 | DIALOGUE | PASS | 0:6 归属线索明示 char:0001 |
| 0006 | DIALOGUE | PASS | 0:7 说话人＝看报妇人＝char:0004，区别于 char:0005 |
| 0007 | ACTION/QUOTE | PASS（O1） | 合并 0:7 后半+0:8，删标题后小字句；标题仍支撑后续问句 |
| 0008 | ACTION/QUOTE | PASS | 0:12 内嵌引语按规定拆为台词 0003 的 DIALOGUE |
| 0009 | ACTION/QUOTE | PASS（O4） | 承载候选 INNER_VOICE，见 §4 |
| 0010 | DIALOGUE | PASS | 「好了」拆出正确，归属 char:0004 |
| 0011 | DIALOGUE | PASS | 0:13 明示归属 char:0004 |
| 0012 | ACTION/QUOTE | PASS（O1/O5） | 「多谢」拆出后正文以回指衔接；台词块先于付款动作属排版惯例 |
| 0013 | DIALOGUE | PASS | 「她指着大楼问」指向购物篮主妇＝char:0005 |
| 0014 | DIALOGUE | PASS | 0:15 明示「老板娘说」 |
| 0015 | DIALOGUE | PASS | 0:16 前半，归属 char:0001 |
| 0016 | DIALOGUE | PASS | 0:16 后半，拆分与 fixture 一致 |
| 0017 | DIALOGUE | PASS | 无标签句按对话轮次归属 char:0004；confidence 0.85 照抄输入 |
| 0018 | DIALOGUE | PASS | 交替对话归属 char:0001 |
| 0019 | DIALOGUE | PASS | 交替对话归属 char:0004 |

## 4. 候选 INNER_VOICE 结论（line 0012 / 块 0009）

- **候选标注：接受。** span 0:10 含显式内心动作标记，归属具体角色，符合 `non_character_line_annotation_v0.1` §2 全部判据。这是候选标注（B1 交付）首次经受真实输出检验，通过。
- **输出处理：接受。** 契约将 INNER_VOICE 固定映射为 ACTION + 空 speaker；块正文承载台词文本是 exactly-once 引用与 QUOTE 逐字校验的必然载体。该处理与离线正例 vs1b-sem-001 的既定样例一致（内心话入 ACTION 块正文，配可观察细节），不构成 vs1b-sem-006 型违规——本块无任何内容被挂到角色名下。
- **观察 O4（不构成 FAIL）：** a) 视觉锚在相邻块 0007（报纸与标题）而非同块；b) 模型 rationale 自称「画外音动作块」——在现行契约下 ACTION 块并非画外音通道，该自称不严谨；但 B 已于 2026-09-30 定向：内心话的期望呈现正是画外音（见 §7-2），若通道引入后该自称方向即正确。
- **给 A 的裁量说明与 B 的定向：** 现行验收说明 §3 写有「需视觉化而非心理直述」，其严格读法（同块锚定为硬性要求）将使块 0009 判 intent FAIL。B 作为该标准 owner 于 2026-09-30 裁定：不再以视觉化为默认取向，改为**默认画外音（V.O.）＋视觉化细分选项**（详见 §7-2）；标准文本与离线样例的修订随 §7-2 交 A 复核。修订生效前，本记录按现行契约与正例样例的既定处理对块 0009 维持 PASS，本次运行不以严格读法改判。

## 5. 观察项与口径缺口（均不阻塞放行）

- **O1 QUOTE 标签口径缺口**：验收标准只对引用 `line_id` 的块定义 QUOTE 逐字校验；无台词块的 QUOTE 是模型自报标签，无定义无校验（验收说明 §8.1 已交代）。本场景 5 个此类块（0002/0004/0007/0008/0012）在删句或拆引语后仍标 QUOTE。当前无下游消费者、不含误导性事实，记口径缺口；建议以独立变更定义非台词块标签语义。
- **O2 删句清单（均判非关键拍）**：块 0002（0:1 末两句读书细节＋两处措辞压缩）、0003（设施列举/公园规模句/西布施分局背景）、0004（0:5 末句）、0007（标题后小字句）。其中西布施分局背景对后续章节或有价值，属上游结构提取层议题，不在本场景扣分。
- **O3 span 0:9 未被引用**：背景交代段落；确定性层面合规（块必须有证据 ≠ span 必须用尽）。块 0009 的问句由块 0007 保留的标题落地，无理解损失。
- **O5 块序重排**：块 0011（台词）先于块 0012（含付款动作），原文顺序为付钱→致谢→取报；重排后回指成立、读感忠实，接受。
- **另记**：B 曾考虑将块 0004 的删句补标为内心活动；按标注口径该句为感知叙述、无发声性质，维持不标。如需调整口径，另提独立变更建议。

## 6. 未覆盖项汇总

`fidelity`（无 PARAPHRASE 样本）、`narrator_disguise`（无 NARRATOR 输入）、`reassigned_speaker`（无改派）、`gate`（本 run 无 pending review 输入）。离线 9 样例（`tests/fixtures/vs1b_semantic/`）仅证明规则已定义并有测试覆盖，不作为真实生成通过的依据。

## 7. 独立变更建议（交 A 复核，不阻塞放行）

1. 为无 `line_id` 块定义 `transformation_type` 语义与校验（如 QUOTE 仅限逐字、压缩转写用 COMPRESS/PARAPHRASE），或收窄该字段在 ACTION/SCENE_HEADING 块上的合法取值域；需 A 评估对 normalizer 与现有测试的影响。
2. **B 已定向（2026-09-30，待 A 评估实施）：内心话呈现改为「默认画外音（V.O.）＋视觉化细分选项」。** B 的理由：剧本语境下内心话的自然形态是 V.O.；视觉化适用于舞台剧/话剧剧本或有明确要求的改编剧本（且舞台剧亦常有旁白说明），不应作为唯一取向。建议形态：两项作为用户可选的细分选项，默认 V.O.，两个方向都要支持。涉及面（需 A 评估后版本化实施，B 不自行改动）：`screenplay_generate` prompt 规则与 `notes/eval/vs1b_scene_acceptance_v0.1.md` §3 文本、Domain `ScreenplayBlock` 的 V.O. 呈现表达（新块类型或标记字段，二选一由 A 定）、normalizer 的 INNER_VOICE 映射与校验（「DIALOGUE 必有 cast 内 speaker」的铁律需保留等价约束，防旁白伪装通道被滥用）、前端渲染、离线正例 vs1b-sem-001 的 SEM-001-3 及相关 fixture。本次验收不受影响：块 0009 按现行契约维持 PASS。
   - **扩展（2026-09-30 晚）：本条已与「旁白声部构成细分」（纯角色内心旁白 / 纯第三者旁白 / 混合，默认混合）及「目标剧本类型 profile」合并为体系化提案，见 Issue [#37](https://github.com/Thereleaves/Novel-to-Screenplay-Agent/issues/37)，待 A 审阅。**

## 8. 结论与边界

- **场景 1 单场景语义验收：PASS，B 侧放行。** 可与 C 的 PR #34 保存/API 结论独立汇合，进入单场景端到端联合验收。
- 边界：单次运行、单场景；不构成整章运行、上游结构提取质量或语义质量分布的结论；未计算任何 F1；候选标注的正式化与 §7 变更建议须经 A 复核后方可作为门禁依据。
- 本次未发现语义失败项，"最小问题样本/影响 ID/失败类别/修复假设"四要素不适用；保持 `STOP_PROMPT_ONLY`，未改动 Golden 期望与 Prompt。
