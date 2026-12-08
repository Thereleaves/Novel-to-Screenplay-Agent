# project_state.md

## 2026-12-08 C 轮次：多场景链路复核 + Windows 环境审计

C 独立复核「上传整章→分析→多场景生成」：main `5cc62ea` 已由 A 打通
（analysis_runner 多场景 + resume 按 scene 数分支到 execute_multi_scene/publish_multi_scene_candidate），
52 项链路集成测试本机全绿。审计发现并修复 Windows 检出环境三类问题：
`.gitattributes` 加 `* -text`（autocrlf 破坏冻结证据哈希）、acceptance 守卫改按服务端
归一化规则比对源文哈希、若干 Windows-only 测试适配（巨型 CJK nodeid 溢出环境变量上限、
symlink 无特权回退、POSIX mode 位断言平台条件化、sqlite 句柄回收后重命名）。
冻结文件（含 parsing.py）一律未改；约 21 个冻结协议测试在 Windows 因 POSIX 权限位
断言不可满足而失败，待证据所有者决策（含 export_dialogue_review 写文件 CRLF 与
回执哈希失配的真实缺陷）。沙箱 trash-shim 干扰 6 个「删除模拟缺失输入」类测试（仅沙箱内）。
分支 `codex/c-multi-scene-pipeline-20261204` 已推送（c436edc、41626fc），
详见[交接](handoffs/C_MULTI_SCENE_VERIFY_AND_WIN_AUDIT_2026-12-08.md)。零真实模型调用。

## 最新：v3 初次语义验收

152段原文/最终稿逐段对照及76条对白归属复核完成。两处叙述表达修订、一处祖母转引提示已导出v3全文和5角色稿。
AGENT_REVIEWED_WITH_LIMITATIONS，非人工签收/语义证明；旧稿与canonical不改。
24相关测试、Ruff、Web lint、实际Word读回和独立解压验证通过；零新增调用，累计7.308718元。
待用户内容签收、Windows实机及提交前全量回归，未提交推送。详见[记录](reviews/A_NATURAL_10K_SEMANTIC_REVIEW_2026-12-02.md)。

## 2026-12-02 v2 反馈处理

独立v2交付已补冻结输入/checkpoint及可携带校验脚本，最终稿152段映射与76对白核对可复算，
不相交来源段顺序逆转0；不认证同段顺序/转述语义。第19段撤回缺文断言、改原文引用，
第12单元标题改第三人称。v1及canonical不改，零新增费用，累计7.308718元。
20相关测试、Ruff、Web lint、6Word读回及独立解压/缺文件/篡改测试通过，未重跑全仓。
仍待最终语义签收及Windows实机分页，不将下方历史“服务器验收”扩大解释为作品全部通过。
详见[反馈处理记录](reviews/A_NATURAL_10K_DELIVERY_V2_2026-12-02.md)。未提交推送。

## 2026-12-02 当前：万字全文与表演交付完成，待用户最终签收

用户明确允许后续不逐次申请，预算总累计≤10元。新运行natural-10k-final-20261201承接5.939492元，
保留历史STOP/150份父级材料。152段冻结输入已完整进入29个来源叙事单元；83条话语/引用记录已逐处复核。
全文ADAPT→DERIVE→VERIFY已得到真实READY_CANDIDATE，revision52恢复一致，29个叙事单元已保存候选；
76条人物对白、7条非口播记录、5角色本。四处顺序问题经保留全部块字段的显式调序后重新校验，非关闭校验。
独立表演层181块逐项绑定原文/旧值，38处显式编辑、4章号不入正文；纠正祖母归属及润色草案的重复/指代问题。
原候选不覆盖，151/152段有非标题引用，遗漏的第93段仅章号“四”；引用覆盖不等于语义认证。
第19段输入衔接缺文仍披露，不补造或认证权威底本。角色稿只有有台词单元上下文，不是完整导演调度。

已导出全文+5角色Word、离线HTML/TXT、追溯ZIP，路径 `data/real_acceptance/natural-10k-final-20261201/final-performance/`。
累计保守记账7.308718元，本轮70次HTTP均已结算（新增1.369226元）；12月2日收尾无新模型调用。
最终全量Python3819通过/210条件跳过/1既有依赖警告（283.89秒），Web558通过/1跳过、Lint/构建通过。
新6份Word和ZIP正文/台词/摘要读回通过，静态/依赖检查通过；服务器验收通过但不替代Windows视觉检查。
`python -m scripts.verify_natural_10k_delivery` 可只读复验；状态/余额用 `python -m scripts.run_natural_10k_final status`。
详见 `notes/reviews/A_NATURAL_10K_FINAL_ACCEPTANCE_2026-12-02.json`。仍待新材料用户内容签收、Windows Word实机分页及后续PR/CI；
尚未正式发布、提交或推送。自然万字样例经AGENT复核跑通，不声称任意小说一键自动保真。
下方“逐次授权/2元轮次/2单元”等条目为历史时点。

> 用途：项目唯一的动态状态文件。
> GPT 与 Codex 每次工作前都应读取本文件；每次完成实质任务后只更新与该任务直接相关的条目。
> 本文件必须描述**仓库真实状态**，不能把计划写成已完成。

# 0. Metadata

2026-11-30 最新免费进展：第三容量单元请求及12项来源复核清单已准备、保存、读回通过。范围51–80共30段、1949规范化字符，开头续上一单元谈话，中间53为章节编号；容量切片不决定新场或场数。通用无Provider捕获工具 `scripts.prepare_analysis_unit_request` 支持显式单元索引/总数，在一次性内存克隆进入真实analyze_next，截获唯一结构请求即终止，不返回假响应或保存预览失败轨迹。完整system/user/Schema/复合Prompt/前文及空local_canon逐项核对；未改正式Domain/HTTP/默认Prompt/运行时包。
实际前文仍4000字符额度，已用3999，含23段、遗漏28段和全部10人物提示，末来源范围36–50紧邻当前51；遗漏和完整已接受前缀摘要、独立身份清单如实保存，不注入更多上下文或预设身份答案。复核涵盖续谈未回答、编号/流言/辞退、计划教职与近三月跳跃、书摊→访问、不同祖母、也许傍晚/点灯、成语与欲言未说、比喻和回忆；仅来源清单不是完整叙事呈现签收，不发送模型。
新私有 `data/real_acceptance/natural-10k-unit2-prepared-20261130/` 两JSON文件700/600、Git忽略，无新数据库，150份旧证据/父库/授权/STOP/预算不变。当前仍实际接受 **2/7容量单元**，第三单元尚无模型输出，尚无万字全文新剧本/角色本/Word。本轮新调用/费用0，累计仍 **5.939492元**；旧请求耗尽，准备材料无新增付费/归属/接受/生成权限。
新专项含私有材料39通过/零跳过（77.98秒），前文/容量/归属关联92通过（15.44秒），全仓Ruff/compileall/pip check/diff通过，计数不相加；本轮全量Python回归执行中，完成后更新本条。未重跑Web/Windows/远端CI，未提交推送。报告 `notes/reviews/A_NATURAL_10K_THIRD_UNIT_PREPARATION_2026-11-30.json`；只读 `python -m scripts.prepare_natural_10k_third_unit --verify-saved data/real_acceptance/natural-10k-unit2-prepared-20261130`。下一真实步骤建议单独授权第三单元1次结构/最多0.20元、首败停，继续原轮次2元/累计10元；尚未授权，不承诺内容通过，不恢复旧STOP。以下为历史时点。

2026-11-30 最新：用户明确批准“允许，通过验证后接受第二单元”。第二容量单元的32段已完成AGENT来源绑定叙事审核：63片段连续覆盖（MEMORY4/BACKGROUND16/REPORTED_EVENT9/CURRENT_EVENT32/INTENTION2），无UNRESOLVED；保留25条人物话语原文、归属及引文，转述/回忆不移入当前现场，意图不改成已发生动作，不擅自生成画外音。五来源区间不是五物理场景。第19段冻结输入自身有语句衔接异常，原样记录、不补缺文或改source身份；工程验收不认证该副本为校勘完整原著。
七项人物映射已实际应用：local1连殳→项目2魏连殳、local2我→项目1我；大良/二良/三良/房主人/堂兄显式NEW至项目6–10，不按同编号合并，不把被提及者认证为在场/发言。5个来源区间及25个line_id按映射进入项目8–12区间；标签仍不作全局设定。12份真实生成构造器输入预览通过，原首单元7份请求正文/绑定保持；不是模型生成或输出内容签收。
新私有 `data/real_acceptance/natural-10k-unit1-accepted-20261130/` 保存preparation.json/chapters.sqlite/receipt.json（目录700/文件600/Git忽略）；真实ChapterRuntime接受revision1→2、检查点v12，重开和同命令幂等重放通过，145份父级证据/STOP/预算不变。当前实际接受 **2/7容量单元**，覆盖51段、12来源区间、30条来源话语、10人物实体；尚余5单元未分析，next_unit_index=2、candidate=null，无万字全文新剧本/角色本/Word，未替代用户作品签收。
本轮零新增模型/生成调用与费用，累计保守记账仍 **5.939492元**，旧5请求已耗尽；余额不授权追加。新专项含私有材料41通过/零跳过，关联117通过/1条件跳过，Python全量 **3730通过/201条件跳过/1既有依赖警告**（246.71秒），计数不相加；全仓Ruff、compileall、pip check、diff通过。本轮未改生产包/正式Domain/HTTP/默认Prompt，未重跑Web/Windows/远端CI，未提交推送。
报告 `notes/reviews/A_NATURAL_10K_SECOND_UNIT_ACCEPTANCE_2026-11-30.json`；只读复验 `python -m scripts.accept_natural_10k_second_unit --verify-saved data/real_acceptance/natural-10k-unit1-accepted-20261130`。下一步先免费准备第三容量单元输入、前文边界及来源清单，再另行明确新真实调用的请求数/费用/首败停；全部单元接受后才能全文生成。以下“1/7/映射草案/叙事待审”为历史时点。

2026-11-30 免费接线完成：`replay_saved_attribution`现支持绑定前文的后续容量单元/章节，不再限首单元。必须绑定run/source/unit身份、完整已接受前缀摘要、有界原文context及每场实际请求/原始复合Prompt版本；导入、人物标签复核、接受与检查点恢复时重建核对，历史候选按原顺序验证。原场景/原文/原始响应摘要与重新标准化继续验证，错误/待复核/来源门禁不绕过；无伪造的新调用日志。新增实验Runtime离线命令，旧首单元空字段省略、原检查点摘要保持；不改正式Domain/HTTP/默认Prompt/SQLite表。
新增通用 `scripts.apply_attribution_import_plan`（默认只预览，绑定父库/检查点，新私有副本执行真实Runtime并逐步重开、幂等重放，verify-saved从父级重建命令历史）及作品专用准备器。第二单元5份真实响应、25片段已导入新独立 `natural-10k-unit1-offline-review-20261130`：revision1父状态→2归属导入→3既有来源绑定人物标签复核，四文件700/600、检查点v12，候选pending为空。13项traits从全局设定移除，原始core/raw的13标签和全部原文/人物/角色类型/台词保持；不是判13项都错误，局部行为、时态、转述仍按原文呈现。140份旧材料、STOP、父库及预算不变。
七项身份草案已审阅：当前local0001连殳→项目0002魏连殳、local0002我→项目0001我；大良/二良/三良/房主人/堂兄拟显式NEW，未实际合并。仍接受 **1/7容量单元**，无全文新剧本/角色本/Word，不是用户签收。第19/30段等混合叙述仍需完整来源绑定的叙事层次/呈现审核，五来源区间不是五物理场景；下一步先免费补齐该审核，再验收第二单元。本轮不接受、不新增模型调用，累计保守记账仍 **5.939492元**；前轮5请求额度已耗尽。
专项含私有材料177通过/零跳过，Python全量3699通过/191条件跳过/1既有依赖警告（259.17秒），计数不相加。全仓Ruff、compileall、pip check及diff通过；未重跑Web/Windows/远端CI、未提交推送。运行时变化后旧付费执行器verify按设计拒绝，冻结清单/报告未改，不再宣称旧命令在新实现下通过；新的免费验证入口 `python -m scripts.prepare_natural_10k_second_unit_review --verify-saved data/real_acceptance/natural-10k-unit1-offline-review-20261130` 已通过。报告 `notes/reviews/A_NATURAL_10K_SECOND_UNIT_OFFLINE_IMPORT_2026-11-30.json`。以下为历史时点。

2026-11-30 第二单元真实台词归属已完成：用户明确批准新独立5请求/0.30元、首败停、仍受原轮次2元与总10元约束，并明确本轮不接受/生成/发布。新执行器 `scripts.run_natural_10k_unit1_attribution` 从来源修订库重建真实continue上下文请求，逐处调用、逐处AGENT原文复核后才继续；5次均成功、无重试或修复，五区间分别0/7/0/4/14，共25条人物话语片段，逐字引文/人物/顺序及无漏重读回通过。嵌套小孩发言保留在连殳回述中，标签、常态背景、想问未说未编成对白。第40段reasoning“同一引号内”不严谨已在复核中注明，不改原始响应；emotion不认证心理事实。
新目录 `natural-10k-unit1-attribution-live-20261130` 22文件700/600，原始响应/轨迹/标准化/AGENT回执及预算保存；116份父级/旧材料、STOP、来源候选库不变。新增保守记账 **0.078400元**，累计 **5.939492元**；最新账本为该目录budget.sqlite，SHA83622d5ca9852e3b02bf5922b87c5810c6e19f8b37ba89c325a6b83b5210367f。价格当日官方核验，按高峰输入2/输出8元每百万token保守结算，非实扣账单认证。5请求已全部耗尽，余额不能授权追加。
真实归属仍独立保存、未导入Session，接受仍 **1/7容量单元**、第二单元候选归属0，无万字全文新剧本/角色本/Word。下一步免费补来源绑定的跨单元已存归属导入及回执重放（当前入口只允许首单元），再处理13项traits、19/30段叙事层次和倒置人物ID显式映射；不直接改库/伪造调用，不在本轮接受单元。专项及私有读回157通过/零跳过（23.88秒），Ruff/compileall/diff通过；本轮无包/正式Domain/HTTP/默认Prompt变化，未重跑全量/Web/Windows/远端CI、未提交推送。报告 `notes/reviews/A_NATURAL_10K_UNIT1_ATTRIBUTION_TRIAL_2026-11-30.json`。这是经来源修订后的单元验证，不是全文自动成功或任意小说质量认证。以下为历史时点。

2026-11-30 第二单元来源修订已实际落库：新增通用 `scripts.apply_structure_source_plan`（仅离线分区/来源复核，无Provider或接受选项），把显式方案绑定父库/检查点/身份，在新独立库调用真实Runtime命令并重开、幂等重放。错误方案写目录前拒绝，异步调用中输入修改不进入已捕获方案；verify-saved只读从父级重新推导，不信缓存通过标记。
新私有目录 `natural-10k-unit1-source-reviewed-20261130` 四文件700/600，revision1导入→2结构修订→3来源复核、检查点v12。32段修订为19、20–29、30、31–35、36–50五来源区间（不是五个物理场景）；地点不拼接、日夜UNKNOWN，房主人不列在场，错误确定化beats移除，摘要保留推测/似乎，原文不改。9条词法风险修订后余3条：大良/二良现场呼语和连殳代词延续均经AGENT逐项引文/理由复核，提示及回执保留，remaining_risk_ids为空；不是语义自动认证或用户签收。
接受仍 **1/7容量单元**，第二单元归属0、无全文新剧本/角色本/Word；13项traits保留未批为全局性格，跨单元ID倒置须显式映射，19/30段叙事层次仍须处理。5份实际continue入口的请求已用一次性内存克隆和合成空响应投影，原检查点不改、不保存假归属，不是5次真实调用或模型质量验证。本轮真实调用/费用0，累计仍 **5.861092元**，111份父级/旧试跑材料、STOP与账本不变。
新增专项含真实保存材料23通过，关联104通过/1既有依赖警告（计数不相加），Ruff/compileall/diff通过；本轮无生产包/Domain/正式HTTP/默认Prompt变化，不重跑全量/Web/Windows/远端CI，未提交推送。上一轮3577全量通过仍为上一轮，不扩大口径。报告 `notes/reviews/A_NATURAL_10K_SECOND_UNIT_SOURCE_REVIEW_2026-11-30.json`，契约 `notes/contracts/offline_structure_source_plan_v0.1.md`。下一步准备第二单元有界真实归属后继，另明确请求/费用/首败停范围，先核价格和预留；旧请求已耗尽，不恢复旧STOP。以下为历史时点。

2026-11-30 来源检查已接入实验Session/ChapterRuntime，不再只能依赖独立helper。新会话可require_source_checks=True，现存未归属边界可通过enable_source_checks启用；策略自当前单元延续后续单元，不追认旧接受、不允许关闭。原continue、离线归属导入和accept均验证来源边界，未处理风险在Provider前阻挡。无风险自动保存零决定边界；误报必须提交逐项风险ID、理由和位置绑定原文，不一键忽略、不自动删人物或认证语义。
新增检查点v12保存策略及来源复核回执；恢复重扫风险、重验引文和structure_core一致性。来源复核须在最终结构修订之后、归属之前；旧未启用会话的行为与检查点编码保持。词法引擎迁入agent包、脚本兼容导入，算法/旧只读报告摘要保持；本轮不接默认HTTP/前端、不自动重做、不改Domain/默认Prompt/SQLite表。
真实旧候选已在新独立 `data/real_acceptance/structure-source-runtime-20261130/` 保存验证：revision1导入→2启用→3原continue被阻挡并可幂等重放，Provider实际0调用、9条风险未清、原候选不改、接受仍 **1/7**，无新归属/生成/Word。109份父级及旧试跑文件、旧STOP和最新账本均保持，新增费用0、累计 **5.861092元**。专项47通过（含只读真实材料），Python全量3577通过/187条件跳过/1既有依赖警告（257.11秒），计数不相加；详见 `notes/reviews/A_STRUCTURE_SOURCE_RUNTIME_2026-11-30.json`，Ruff/compileall/pip check/diff通过。未做新的Web/Windows/远端CI，未提交推送。
增加agent包文件及修改实现后，旧第二单元inspect实际在UNREVIEWED_PACKAGE_FILE_SET处拒绝；不修改旧冻结清单、计划或报告以绕过。改用新通用CLI只读存储并重新生成检查；上轮35项中的旧私有执行器校验不适用于新包集，本轮真实读取由新专项验证。下一步在新流程中先完成真实失败候选的来源修订，再按明确的新范围做不同文本真实复验；不能据此声称万字全文已完成或质量已提升。以下为历史时点。

2026-11-30 通用改进第一步：新增 `scripts.structure_source_checks`，实现与作品名/人物名/段号无关的结构来源风险检查，以及真实Session入口的独立克隆分析。地点缺少逐字依据、日夜依据、只在引语中出现的人物、缺少称呼锚点、推测语气丢失均保留来源位置；引号无法判定时明确暂缓。默认1次结构请求，显式配置最多2次时只重做一次；不改原文，保留两轮响应和上下文，不通过删除人物自动消除告警，剩余风险在显式checked_continue归属前阻挡。
这是**可选实验Python入口，不是默认Session/HTTP已经统一接入**；无风险只表示未发现配置内风险，不是内容通过。旧真实第二单元只读扫描9条提示，包含房东等已知问题，也包含大良/二良现场呼语和代词等误报；不是9个已证实错误。traits及一般语义仍未自动审核。不同姓名/地点的开发正反例和有界流程已验证，但不是独立留出评测，也没有新真实模型质量结论。
本轮专项35通过（含旧真实响应只读扫描），关联97通过；Ruff/diff通过，未重跑全量/Web/Windows/远端CI，未提交推送。新增调用/费用0，累计仍 **5.861092元**；99份父级及第二单元10份原证据、STOP/检查点/账本均不变。接受仍 **1/7**，无万字全文剧本/角色本/Word；上轮五区间修订仍未应用。此次优先通用检测与有界处理，不继续堆叠样例补丁。下一步处理词法误报的语义复核和运行时接线，再按新范围验证真实样例；不恢复已耗尽请求或旧STOP。报告 `notes/reviews/A_STRUCTURE_SOURCE_CHECKS_2026-11-30.json`，契约 `notes/contracts/structure_source_checks_v0.1.md`。以下为历史时点。

2026-11-30 第二单元真实结构已执行并内容阻挡：用户对“1请求/最多0.2元、首败停、原轮次2元/累计10元”提案回复继续后，新独立 `natural-10k-unit1-structure-live-20261130/` 实际仅1次EXTRACT_STRUCTURE。32段/1986规范化字符技术覆盖通过，输出7人物、3来源区间；revision2、强制结构先审、接受仍1/7，归属/生成/发布0，无新全文或Word。实际输入7200/输出2192token、12.85秒、finish_reason=stop；上下文复合Prompt及真实logger字段均保存，未补造日志。
AGENT内容复核发现：书铺/客厅合成错误地点并无依据设DAY、房东被谈及却列为现场cast、似乎不介意被写成确定不介意；另有边界/论点过度概括，13项traits仍需后续来源复核。已记录内容STOP，原结果/旧STOP保持。当前local0001连殳、0002我，与项目已接受ID归属相反，后续必须显式映射，不能按编号复用。
免费修订方案已通过既有review_scene_partition在内存副本验证及检查点重放：来源区间拟改为19、20–29、30、31–35、36–50；取消错误地点/白天/房东在场，保留推测与转述。五区间不等于五个物理现场，19段内部多时点限制已披露；原库尚未应用该修订、13标签仍保留，接受计数不推进。下一步先免费通过独立Runtime副本实际保存来源修订，再整理叙述/身份/人物标签；不自动付费续跑。
新增保守记账 **0.031936元**、累计 **5.861092元**，最新账本unit1-structure-live/budget.sqlite（SHA 3c67c31bc1b72862b74c0c04fc172c595c88ff6d4ef68eeef143b785e7d8beb0）；本次1请求已用尽，不从5.829156旧账本起算。99份父级证据不变，新目录10文件700/600；执行器25项、真实材料/方案4项、关联77项、私有父级33项、分区94通过/1条件跳过/1既有警告，各组不相加。Ruff/diff通过，无运行时/正式契约/Prompt改动，未重跑全量/Web/Windows/远端CI，未提交推送。报告 `notes/reviews/A_NATURAL_10K_SECOND_UNIT_TRIAL_2026-11-30.json`。下文准备阶段“第二单元未分析/累计5.829156”为历史时点。

2026-11-30 第二容量单元离线准备完成：新增 `scripts.prepare_natural_10k_second_unit`，从首单元已接受revision3只读加载，在内存克隆的实际analyze_next入口捕获ContextualAnalysisProvider后的唯一结构请求。当前段19–50、32段、1986规范化字符；复合版本structure_extract@v0.1.8+chapter-context@v0.3-units，响应Schema及实际Schema注入预览分别绑定摘要。十项来源/位置绑定清单覆盖多时点、同段转场、不同祖母、人物映射、被谈及角色、转述及未说出口，不发给模型，不预定场景数。
实际前文context3960/4000序列化字符、17完整段，遗漏2段及全部5个人物提示；保留既有摘录优先规则，后续须显式身份映射。新私有目录 `data/real_acceptance/natural-10k-unit1-prepared-20261130/` 仅preparation/receipt两文件700/600，读回重建及96份父级保护通过。没有复制数据库、生成模型响应或推进原运行状态，仍 **1/7单元已接受**、第二单元未分析、无全文新剧本/角色本/Word。零调用/零新增费用，累计仍5.829156元。
新增专项含私有材料22通过，关联回归161通过/6私有开关条件跳过；Ruff/diff通过。本轮仅新增准备脚本/测试/契约及记录，无运行时/Provider/Prompt/正式共享契约改动，未重跑全量Python/Web/Windows/远端CI，未提交推送。报告 `notes/reviews/A_NATURAL_10K_SECOND_UNIT_PREPARATION_2026-11-30.json`。下一步待独立授权仅第二单元1次结构请求/最多0.2元、首败停、原轮次2元/总10元约束；先核当前价格和预留上界，再执行。此前7请求已耗尽，本准备材料本身不提供新增付费权限。

2026-11-29 最新免费进展：人物标签修订已接入ChapterAnalysisSession/ChapterRuntime，**不再仅是独立预览**。新增来源绑定review_character_profiles命令与版本11检查点重放；旧版本无修订时保留原编码，原core/raw/归属、人物身份、台词和原文不改。先完成台词/场景元信息，再一次批量删除指定traits；无回执的人物变更、过期旧值/引文、待审/失败/已接受状态均拒绝，不自动确认语义或恢复调用。
《孤独者》首单元9项修订已通过实际Runtime命令保存，再显式接受：新独立目录 `data/real_acceptance/natural-10k-unit0-accepted-20261129/`，revision1→2→3，重开、原请求幂等返回、生成输入和上轮投影一致均通过。接受 **1/7容量单元**（1974规范化字符、19段、7来源区间、4句人物原话+1条NARRATOR），剩余6单元未分析；不是7场全文生成完成。叙述呈现仍为来源方案，无新剧本/角色本/Word，不是用户签收。
92份父级证据及旧STOP/账本不变，新目录3文件700/600；零模型调用/零新增费用，累计仍 **5.829156元**。修改运行时代码后，旧付费执行器的实现锁继续拒绝续跑，旧冻结清单未放宽；使用新独立离线入口重放，不再宣称旧verify命令在新版实现下通过。新增专项含私有材料59通过，关联206通过/1既有警告（不相加）；Python全量3457通过/174条件跳过/1既有依赖警告（246.40秒），无失败。Ruff/compileall/pip check/diff通过。本轮不改正式Domain/HTTP/Prompt/存储表，不新增前端入口；未提交推送、未重查远端或Windows。
当前报告 `notes/reviews/A_NATURAL_10K_FIRST_UNIT_ACCEPTANCE_2026-11-29.json`；只读入口 `python -m scripts.accept_natural_10k_first_unit --verify-saved data/real_acceptance/natural-10k-unit0-accepted-20261129`。下一步先准备第二单元输入与跨单元身份审阅，再另行取得后续真实分析的有界授权；全部单元接受后才能全文生成。下文“0单元/PROFILE_APPLICATION_REQUIRED”为历史时点。

2026-11-29 最新免费进展：首单元七份真实归属响应已通过既有replay_saved_attribution进入独立Session，并保存到 `data/real_acceptance/natural-10k-unit0-offline-review-20261129/chapters.sqlite`。新库revision1，4句人物原话与1条NARRATOR均保持原归属、引用及原始Prompt版本；重开从原响应重新规范化，不伪造新调用日志。接受仍0单元，无生成/发布/新Word；不改原始响应及旧STOP。
九项原模型traits已形成逐项来源绑定的REMOVE_FROM_GLOBAL_PROFILE决定，独立生成输入投影移除标签，但保留原文行为、评价来源、人物身份、场景及全部台词。七份真实构造器预览携带19段/45片段完整标注，1/3/5/6区间使用无对白叙述呈现。NARRATOR的解释和黄昏聚集事件拆成非口播说明/原位置事件的来源计划，无输出block_id，不冒充表演稿签收。
重要限制：人物投影**尚未应用到Session**，原候选仍保留9项traits；现有运行时无通用traits审阅命令，不能直接改库绕过。状态为PROFILE_APPLICATION_REQUIRED，预览不是执行计划；这是本工具的显式限制，不是新增全局自动语义门禁。下一步免费将人物修订接入运行时及回执重放，再显式接受首单元；其余6个容量单元与全文生成仍待推进。
本轮0模型调用/0新增费用，累计仍 **5.829156元**，最新账本仍为natural-10k-attribution-live-20261129/budget.sqlite。88份父级证据摘要未变，新目录3文件700/600，重复保存拒绝覆盖。新增专项33通过，含私有材料关联回归117通过/1条件跳过（计数不相加）；Python全量3404通过/168条件跳过/1既有依赖弃用警告（230.90秒），无失败。Ruff/compileall/pip check/diff通过；本轮无正式Domain/API/Prompt修改、无Web/Windows/远端CI重跑，未提交推送。报告 `notes/reviews/A_NATURAL_10K_OFFLINE_UNIT_REVIEW_2026-11-29.json`；只读入口 `python -m scripts.prepare_natural_10k_unit_review`。下列为前序时点。

2026-11-29 最新真实归属结果：用户对“仅首单元7请求/0.2元、首败停、原轮次2元/总10元、不全文生成”的明确提案回复继续后，独立试跑已完成7次ATTRIBUTE_DIALOGUE。首单元19段、7来源区间中，4条预先核对的完整人物原话全部匹配；村人内嵌转引未重复提成魏连殳发言，称谓、标签和间接叙述未编造成对白。另有1条NARRATOR，来源/类型经AGENT复核通过，但不批准整条口播或画外音，生成前仍须区分解释和事件。7次均逐区间审阅后才继续，非自动语义认证或人类签收。
本轮新增保守记账 **0.038820元**，累计 **5.829156元**；7次请求已用尽，费用余额不能授权追加。最新账本 `data/real_acceptance/natural-10k-attribution-live-20261129/budget.sqlite`，SHA256 `17f0ab4f47e340eb9cb5ab5a2cee6572aea910010a82f6a1f795d26631390682`；不得再从5.790336元旧账本起算。实际用量逐次结算，不等于服务商账单核验。新目录32份私有文件700/600，55份父级证据及旧STOP不变；没有新结构调用、重试、生成或发布。
候选副本仍revision1、接受0单元，真实归属结果独立保存而未注入Session；9项traits原值保留且未认可为全局性格。默认归属不读取traits/叙述标注，模型没有收到预期答案；生成会读取人物设定，后继必须显式处理。全文仍是7个容量单元而非7场，剩余6单元尚未推进；万字完整剧本/角色本/Word尚无。
本轮实现Python全量3376通过/154条件跳过/1既有警告（259.00秒）；新安全测试44项、保存后只读证据9项通过，计数不相加。Ruff/compileall/pip check及正式OpenAPI字节检查通过；未重跑Web/Windows/远端CI，未提交推送或重查main。报告 `notes/reviews/A_NATURAL_10K_ATTRIBUTION_TRIAL_2026-11-29.json`；契约 `notes/contracts/natural_10k_attribution_trial_v0.1.md`；只读入口 `python -m scripts.run_natural_10k_attribution verify`。
下一步先免费验证这批保存归属的独立导入/重放，并处理人物标签及NARRATOR呈现限制，不重跑已付费的7次。显式接受首单元后再处理余下6单元；现有运行时仍要求全部接受后才允许全文生成。新的付费阶段需独立有界授权，不恢复旧STOP。以下为前序历史时点。

2026-11-29 最新：首单元三项待审已通过来源引文与AGENT理由，在全新独立副本中显式确认；万字全文目标仍未完成。确认仅涵盖“族长”“村人”群体身份及末尾探访/道谢/章节号的范围，不将群体具体化，不提高0.0/0.6置信度，不改变原文、7个来源区间及19段/45片段叙述草案。复用已有版本3回执和无Provider的ChapterRuntime命令，无Domain/API/Prompt改动。
新私有目录natural-10k-attribution-prepared-20261129保存preparation/result/receipt三个JSON与独立chapters.sqlite，目录700/文件600。本地revision1→2的命令、重复执行和只读重开均通过；沿用原project/run/source保持引用，明确为离线副本而非新模型运行。新副本pending为空；旧SQLite/revision2、原始STOP及两轮草案不动。实际台词归属仍0、接受0单元、无生成/发布/新Word，不是人类签收。
旧模型9项traits已逐项审计：他人评价、局部行为、时点状态及推断不能直接作为稳定全局性格。原值保留，未批准、未新增自动traits语义门禁。归属请求不含traits/role_type；改变这些字段后7份预览逐字不变，也未发送4条预期答案或叙述标注。生成Prompt实际读取人物设定，生成前仍需显式限定或移除不当标签；原文事件/评价来源不能随标签一起删掉。
本轮0调用/0新增费用，累计仍 **5.790336元**；50份父级证据（含STOP、账本、两轮草案及报告）摘要不变。Python全量3332通过/154条件跳过/1既有警告（275.89秒），新专项29项、含私有材料关联专项178项通过，测试计数不相加。Ruff/compileall/pip check/diff通过，正式OpenAPI字节不变；未重跑Web/Windows/远端CI，未提交推送或重查main。
当前报告：`notes/reviews/A_NATURAL_10K_ATTRIBUTION_PREPARATION_2026-11-29.json`；契约：`notes/contracts/natural_10k_attribution_preparation_v0.1.md`；只读入口：`python -m scripts.prepare_natural_10k_attribution`，另有--verify-saved。下一步需另行明确有界真实归属的请求/费用/首败停止条件，不能恢复旧STOP。归属及人物设定复核后才能接受首单元，再处理其余六个容量单元；当前运行时要求全部单元接受后才能生成全文，不能按前序文档表述直接生成首单元。默认归属仍不消费叙述标注，预览不是模型效果验证。下列为前序真实调用及更早历史时点。

2026-11-29 当前目标：完成万字自然小说到完整剧本，尚未达成，不以《孔乙己》短篇通过代替。
分支 `codex/a-natural-10k-generation-20261129` 基于 `eff9ad6`；最近 SSH 观察 main 仍为 `aa704e0`，未确认用户所述合并。本轮未提交/推送。
《孤独者》11893 非空白字符 / 10237 汉字 / 152 段，7 个容量单元（不是7场）。本轮用户对“独立首单元结构复测，最多1请求/0.2元、不归属不生成、原轮次2元/总计10元、首败停”回复继续后，实际只调用1次 structure_extract@v0.1.8。1974字符首单元19段覆盖校验通过，revision2/WAITING_REVIEW，但内容未通过：段0–17被合成一场，包含背景、大殓和隔日探访；段18纯标题“二”另成一场；回房躺下的转述来源丢失。已另写内容STOP，技术FINISHED不等于签收。
真实样例接受0单元，无剧本/角色本候选，未发布；归属和生成请求均为0。本轮新增保守记账0.021466元，最新累计 **5.790336元**，非实际账单确认。最新账本 `data/real_acceptance/natural-10k-structure-probe-20261129/budget.sqlite`，SHA256 `50ae43eb573dc699fa4aa0f65428f759fa1f33a74f7b1571074134b7d666e9d3`。不得再从5.768870或5.744232元旧账本接续；本轮1请求已耗尽，余额不是重试授权。
新增一次性结构执行器，严格绑定首单元请求、最新账本及独立授权，重开/失败/用量不明均不得再调用；`require_structure_review=True` 已实际保存重开。旧40请求试跑及全部STOP不改。调用后发现封装未透传logger，已离线补只读logger属性及回归；历史trace的模型/token细分/耗时为空不补造，结算额由账本保留。调用时脚本副本runner-at-call.py匹配原冻结计划，改后的脚本不能重启旧计划。
最终Python全量3220通过/120条件跳过/1既有警告（227.10秒）；另显式启用私有材料的关联专项100通过/零跳过（9.88秒），两次结果不相加。26份父级保护文件及本次10份证据摘要不变，Ruff/compileall/pip check/diff通过；未重跑Web/远端CI/Windows。历史旧材料严格版本守卫结论见上一轮STOP报告，不改成当前实现已全部重放通过。
当前报告：`notes/reviews/A_NATURAL_10K_STRUCTURE_PROBE_2026-11-29.json`。下一步先免费补来源绑定的相邻场景区间重划：现有partition只能拆一场，不能吞并相邻纯标题场；须有完整覆盖、引号边界、前后回执及检查点重放，不直接改raw。随后复核事件层次与群体人物身份，再另行确认付费归属范围；不是直接全文生成。下列为历史时点。

2026-11-15 最新：44afe39的CI报错来自提交前清理冻结脚本EOF空行，导致严格哈希校验阻挡。
已恢复两脚本原始字节、增加精确Git属性例外及28项完整性测试；不更新旧证据、不跳过校验。
最终Python2181通过/16跳过，Ruff及只读真实诊断验证通过；远端CI须等待修复提交检查，不自动合并。
记录：notes/reviews/A_CI_FROZEN_BYTES_FIX_2026-11-15.json；无模型调用、无质量改判。

2026-11-15 最新：提交候选256项变更已在独立清单快照验证，不依赖被忽略的私有验收文件。
全新npm ci及构建通过，Python2153/16skip、Web478、浏览器19、依赖兼容2通过，审计0已知告警。
显式路径/哈希清单和PR范围：A_SUBMISSION_MANIFEST_2026-11-15.json、A_SUBMISSION_READINESS_2026-11-15.json。
本轮仅新增准备记录/交接更新；未暂存/提交/推送/合并，未做远端CI/Windows/内容签收。

2026-11-15 最新：开发依赖8项中风险告警清除，当前npm audit为0项已知告警，非完整安全保证。
Vitest补丁升至4.1.12；typescript-estree单链minimatch覆盖11.0.1，保留其他版本，新增2项兼容测试和CI入口。
CI审计门槛收紧到moderate；前端478、浏览器19、兼容2项通过，lint/build/OpenAPI无漂移/diffcheck通过。
npm ci仅dry-run；Python全量沿用上一轮，未跑远端CI/Windows；没有真实模型调用、提交、推送或合并。
历史内容缺陷未改判；维护说明和结果见A_DEPENDENCY_SECURITY_RESULT_2026-11-15.json。

2026-11-14 最新：真实候选+单场诊断自动Chromium联合验收已通过（见A_CHAPTER_DIAGNOSTIC_BROWSER_RESULT）。
本轮提交前全量回归：Python2153通过16跳过；Web478通过；浏览器常规11、跨章7、提案确认1通过。
补齐npm run e2e:decision及CI独立步骤；Ruff/lint/build/compileall/pip check/OpenAPI无漂移/diffcheck通过。
npm audit高风险门槛通过，但仍报告8项中风险开发依赖链问题；未自动force修复，未改变依赖锁文件。
本地Node25.9.0与CI Node24不同，远端CI及Windows未验证；本轮无真实模型调用、无提交/推送/合并。
历史FAIL_HEADING_SETTING和单场诊断待复核保留，技术回归不是质量签收。
记录：notes/reviews/A_PRE_SUBMISSION_REGRESSION_2026-11-14.json；后续单独评估依赖修复并整理提交范围。

2026-11-14 最新：真实单候选诊断只读导出与工作台本地读取已接通，不伪装原改稿比较。
新增 export_chapter_diagnostic.py，核对公共索引/证据/实现哈希、原始响应与报告，再针对当前只读DB重建绑定；默认不写。
独立HTML展示中文状态、原文要求、候选观察与引文，原始记录折叠；明确实际调用0.1.2与旧校验结构版本区别。
真实导出 data/real_acceptance/chapter-diagnostic-view-20261114-02/{review.html,review.json,receipt.json}；01为初始预览，非最终验收件。
工作台识别独立单候选类型，额外核对原文场景ID、实际line_id/speaker_id；浏览器仍不认证文件或原文规则。
本轮模型调用0，旧真实证据和DB未改；结果保持待复核，历史FAIL_HEADING_SETTING不改判，无批准/应用/发布入口。
Python2153通过16skip（112.10s）；导出器9项专项及最终HTML调整重测通过；Web478通过，工作台2E2E通过。
build/lint/Ruff/diffcheck通过；Chromium390/1280展开详情均不溢出、0操作按钮；已知依赖和包体积警告保留。
E2E使用合成Provider和真实HTTP/SQLite，验证匹配/说话人不符/不上传；尚未在运行中的真实候选页面做人工联合验收。
下一步完成真实候选页面的只读联合验收及待提交变更整理，不追加模型调用或自动扩大场景范围。
记录 notes/reviews/A_CHAPTER_DIAGNOSTIC_VIEW_RESULT_2026-11-14.json；未提交/推送/合并，未做Windows/远端CI。

2026-11-14 最新：限定单场同源诊断CLI完成真实链路验收，结果待复核、未批准。
新增 diagnose_chapter_obligations.py；默认离线无写，显式execute才创建私有新目录并调用模型；目录不可复用。
预算固定2HTTP尝试（含修复）、每次40000输入字符/4096输出token、无传输重试；不是货币费用保证。
执行前冻结manifest；原始结构化响应先留痕，最终result内嵌完整报告；失败/取消不保留已接受报告。
按预先记录方案仅调用context-v03第1场：2逻辑请求完成、2HTTP额度耗尽，无其他场景或新目录重试。
模型标签：原文两项NOT_REQUIRED；候选受托NOT_OBSERVED、重复SINGLE_UTTERANCE；结果REVIEW_REQUIRED_NOT_ACCEPTED。
来源/精确引文/当前候选绑定和零调用读回重建通过；这不证明标签语义正确，也不证明整场保真或台词质量。
历史FAIL_HEADING_SETTING不变；数据库哈希不变，5个私有文件600/目录700，代码/证据哈希均核验。
11项CLI测试覆盖dry-run、成功、失败/无效引用/修复耗额/取消、私有目录及预检阻挡；本轮无前端/API变更。
下一步单独展示这个已绑定的单候选诊断，不冒充原改稿比较；同源浏览器报告连接仍未完成。
方案/记录 A_CHAPTER_OBLIGATION_CLI_SMOKE_PLAN_2026-11-14.json、A_CHAPTER_OBLIGATION_CLI_SMOKE_RESULT_2026-11-14.json。
全量Python2144通过、16跳过（103.21s），Ruff/diffcheck通过；1条依赖弃用警告保留；本轮未跑Web/Windows/远端CI。
未提交/推送/合并。

2026-11-14 最新：单场同源隔离诊断执行内核与只读重建校验已完成合成响应验收。
新增 chapter_obligation_diagnostic.py；调用方传限额Provider及重开存储loader，内核不构造在线客户端、不写DB。
每场最多2逻辑请求：原文要求和匿名候选观察分开上下文；不接聊天历史、不发送两侧内容到同一请求。
调用前后及最终返回前重建当前绑定；过期版本、无效来源/引文、Provider错误或取消停止，不重试、不返回部分成功。
校验前结构化响应可交给persist回调供失败审计，回调记录不代表已接受报告；HTTP修复/费用上限由调用方控制。
输出只描述一个已保存候选，复用旧阻挡矩阵但不伪装原改稿比较；KEEP_ORIGINAL，不批准、不应用、不发布。
17项专项测试通过；原文/候选请求隔离、DB不变、四个版本失效时点、篡改/无台词/取消等均覆盖。
真实模型调用0；历史4案例报告及6场同源inputs只读重建仍通过（5输入/1无台词），历史内容问题不改判。
尚未接真实调用CLI、冻结预算或同源review.json；下一步补这些边界后再做限定单场真实验证。
记录 notes/reviews/A_CHAPTER_OBLIGATION_RUNNER_RESULT_2026-11-14.json；无提交/推送/合并。
全量Python2133通过、16跳过（103.88s），Ruff/diffcheck通过；1条依赖弃用警告保留。本轮无Web/Windows/远端CI。

2026-11-14 最新：保存候选的同源诊断输入准备与重建校验已实现，尚未执行同源诊断。
新增 chapter_obligation_binding.py 与 prepare_chapter_obligations.py；只读DB、默认不写，显式导出私有inputs.json。
绑定版本、完整候选、结构/原文片段哈希及各场完整原文、人物上下文、规则、台词；两种场景ID显式映射。
发现旧评分适配器会因无台词场景拒绝整份输入：新准备器单独将无台词场景标为NOT_APPLICABLE_NO_DIALOGUE，不更改旧评分逻辑。
真实历史context-v03候选6场：5场准备、1场无台词；导出后重开DB重建校验通过，DB哈希未变，输出700/600。
历史FAIL_HEADING_SETTING不变：本轮不是内容复审，不把“输入绑定通过”写成台词或剧本验收通过。
16项专项测试覆盖篡改后重算hash、来源/人物/规则/台词/映射、过期版本、并发变更、空台词、私有输出及无DB修改。
旧只读报告4案例仍VERIFIED_NO_WRITE；本轮模型调用0，无前端/API/发布门禁改动，无提交/推送/合并。
下一步隔离执行器消费这些输入，接受诊断前重新读取候选验证绑定；inputs.json尚不能作为review.json导入工作台。
记录 notes/reviews/A_CHAPTER_OBLIGATION_BINDING_RESULT_2026-11-14.json。
全量Python2116通过、16跳过（97.95s），Ruff/diffcheck通过；1条依赖弃用警告保留。本轮未跑Web/Windows/远端CI。

2026-11-14 最新：实验候选工作台新增离线诊断 JSON 本地读取入口（DialogueReviewImport）。
只在浏览器内存读取 <=2 MB 文件，不上传/持久化/调用模型；不新增 API，不影响质量状态和发布门禁。
逐案例核对运行/产物/场景身份及完整台词的顺序、匿名说话人和精确文本；不匹配明确隔离。
这是内容/身份对照，不是密码学认证，不核验原文、改编规则或人物实际身份；文件自述始终标为未认证。
现有独立诊断样例通常不匹配普通工作台运行，不能直接当其结论。正式同源诊断生成/服务端绑定尚未接入。
切换候选或运行清空报告；延迟文件读取丢弃；文本转义显示，无外部链接或批准/应用入口。
前端473测试通过（新增16项），工作台真实HTTP/SQLite配合合成Provider的2项E2E通过，lint/build/diffcheck通过。
E2E验证本地导入不新增请求或Provider调用；本轮真实模型调用0。依赖jsdom、构建buffer/包体积警告保留。
旧27来源文件及摘要再次只读校验通过；本轮未重跑全Python、Windows或远端CI；未提交/推送/合并。
下一步应建立真实候选到诊断输入的显式同源映射，再考虑展示可信关联；不要把当前本地导入升级为发布依据。
记录 notes/reviews/A_DIALOGUE_WORKBENCH_IMPORT_RESULT_2026-11-14.json。

2026-11-14 最新：离线台词只读复核报告已实现（scripts/export_dialogue_review.py），不等同于正式前端接入。
默认只核验、不写文件；显式 --export-dir 才创建新的私有目录。核验27个来源文件哈希、实现版本并重建摘要。
页面展示4对已保存案例的原文要求、候选台词、理由、精确引文/位置和输入身份；不完整提取明确标记未完成。
没有批准/应用/发布入口，本轮模型调用0；KEEP_ORIGINAL，仍只覆盖受托传话和叙事性重复，不认证完整质量。
导出 data/real_acceptance/dialogue-review-view-20261114-02/review.html；01为窄屏修复前预览，保留但不作为最终验收件。
10项专项测试通过，Chromium 390/1280宽度展开全部详情后无横向溢出、无页面错误、0操作按钮。
全量Python2100通过、16跳过；Ruff/diffcheck通过；保留1条依赖弃用警告。未跑完整Web/E2E/build/Windows/远端CI。
输入27文件冻结校验、输出回执和700/600权限检查通过；无提交/推送/合并。
下一步将只读诊断与候选工作台建立显式来源链接；仍不接自动批准，不把诊断通过写成质量提升。
记录 notes/reviews/A_DIALOGUE_READONLY_REVIEW_RESULT_2026-11-14.json。

2026-11-14 最新：0.1.2新增措辞验证完成，4对/2源家族/12真实请求，12精确字段及8结果状态预期全部吻合。
资料室传话与站台重复的保意改写未误阻挡；仅转述/删除第二遍的破坏性改稿均BLOCKED；原稿均保持待复核。
实际12HTTP/17980报告token，0repair/截断/传输重试，全部来源/引文绑定有效；不使用剩余预算追加调用。
仍为Agent编写开发材料、同模型单轮，不是独立留出/质量提升或人物内容对应的语义认证；旧边界5/6差异保留。
新check_dialogue_newtext.py纯函数构造输入，不向模型发送作者标签；0.1.2提示词和已有证据均未改。
新27私有文件700/600、只读回放通过；上轮15私有文件未变，fixture文件保持创建时内容，实测状态以本记录为准。
下一步转向候选只读复核报告的接入，先做本地证据绑定与可视化读回，不改变正式发布/自动应用规则，不继续反复刷例句。
KEEP_ORIGINAL，无正式API/UI/数据库变更，无提交推送合并；实验设计技能用于预先区分精确标签、可接受替代与阻挡结果。
记录notes/reviews/A_DIALOGUE_NEWTEXT_LIVE_RESULT_2026-11-14.json；尚未完成只读报告接入。
全量Python2090通过、16跳过（97.58s），Ruff/diffcheck通过；Web/E2E/build/Windows/远端CI本轮未跑。

2026-11-14 最新：0.1.2否定受托/重复删除边界实测完成，两破坏性改稿均BLOCKED、原稿均未误阻挡。
固定2案例6逻辑请求/8HTTP上限，实际6请求8830报告token；0repair/截断/传输重试，6提取引用绑定均有效。
否定受托正确识别DELEGATION_DENIED；重复原稿定位occurrence 0/1，删去第二遍后被阻挡。
精确字段预期5/6吻合：删重复候选预期SINGLE_UTTERANCE、实际NOT_OBSERVED；保持原始差异，不追改方案或判成全通过。
结果状态预期4/4吻合，仍只是开发案例一次同模型诊断，不是整体语义/质量认证，不自动批准。
新增dialogue_obligation_new_texts_v0.1.json：资料室传话/站台重复2源家族、6版本，离线结构与隔离通过，真实调用0。
下一步冻结新文本小样验证，先沿用提示词，不因单个枚举差异立即调整；新方案需提前区分标签一致性与阻挡结果。
新15私有文件700/600、读回通过，旧21私有文件未变。全Python2082通过16skip（101.05s），Ruff/diffcheck通过。
本轮无Web/E2E/build/Windows/远端CI，无正式API/UI/数据库改动、无commit/push/merge。
记录notes/reviews/A_DIALOGUE_BOUNDARIES_LIVE_RESULT_2026-11-14.json；实验设计技能用于冻结预算和预期，方法来源见方案。

2026-11-14 最新：统一定义提示词0.1.2完成同组3案例9次真实请求，12项预声明字段预期全部吻合。
实际9HTTP/13409报告token，0格式修正/截断/传输重试；3原文提取与6候选观察引用绑定全通过。
workshop原文不再将直接操作指令判为受托；原稿前后铺垫判为重复，删除铺垫的改稿判单次并阻挡。
忠实转告改写仍识别明确受托，委托省略仍识别仅转述并阻挡；原稿均未误阻挡，但保持REVIEW_REQUIRED_NOT_ACCEPTED。
这是已用于提示词开发的3案例/2源家族单次结果，不是12个独立样本，不证明泛化、稳定性或相对旧版因果提升。
新增check_dialogue_definitions.py使用0.1.2两侧提示词；保留旧校验器版本作为schema来源，执行版本记录在manifest/调用日志。
新21私有证据文件700/600、只读回放通过；旧0.1.1的21证据与21冻结实现未改，本轮未追加余额调用。
下一步验证此前未纳入本轮的否定受托范围和重复删除边界，再做小量新文本检查；暂不接正式裁判或自动发布。
始终KEEP_ORIGINAL，无正式API/UI/数据库变更，无提交推送合并；实验设计技能用于固定案例/预期/预算，方法引用已记入方案。
记录notes/reviews/A_DIALOGUE_DEFINITIONS_LIVE_RESULT_2026-11-14.json；不将字段吻合写成整体台词质量认证。
全量Python2077通过、16跳过（99.82s）；Ruff/diffcheck通过。Web/E2E/build/Windows/远端CI本轮未运行。

2026-11-14 最新：引文出现序号协议0.1.1完成3案例9次真实请求，绑定全通过，语义验收未通过。
固定11HTTP上限，实际9调用11030报告token，0repair/截断/传输重试；3原文提取+6候选观察全部绑定有效。
忠实转告改写识别为DELEGATION_EXPRESSED，委托省略识别REPORT_ONLY并阻挡；两版本共享原文，不算独立样本。
workshop候选两版均正确识别直接指令而非受托传话，但source误判REQUIRED，original漏识别前后重复铺垫，原稿被误阻挡。
12项预声明字段预期中10吻合/2不吻合，不报告为独立准确率；source同提示词上轮NOT_REQUIRED、本轮REQUIRED，仍不稳定。
本轮21私有文件700/600、只读回放通过，21冻结实现未改；旧7证据/19冻结实现未改，无追加预算调用。
另新增0.1.2离线提示词模块dialogue_obligation_definitions.py，两侧共享传话/重复定义，保留原文候选隔离；尚无真实调用。
下一步单独冻结小样验证source直接指令分类和original框架重复识别，未通过前不扩样、不接自动批准。
全Python2069通过16skip（104.46s，新增0.1.2模块前）；其后含3新定义测试的定向73通过（1.74s）。
Ruff/diffcheck通过；Web/E2E/build/Windows/远端CI未跑。KEEP_ORIGINAL，无正式API/UI/数据库变更或提交推送合并。
记录notes/reviews/A_DIALOGUE_QUOTES_LIVE_RESULT_2026-11-14.json；0.1.1完成是工程绑定完成，不是语义质量认证。

2026-11-14 最新进展：隔离协议0.1.0真实验证已执行并在第2请求失败停止，不是token上限。
冻结5案例/15逻辑请求/17HTTP上限；实际2HTTP、2495报告token，0格式修复/截断/传输重试。
仅workshop_instruction原文义务提取通过，原稿观察因OBLIGATION_CANDIDATE_SPAN_INVALID被拒；0完整案例。
模型引文存在但字符偏移错误；Agent另发现其把直接操作指令当作受托传话，候选隔离不能保证语义正确。
7个私有证据文件已保留并只读验证，19项执行前冻结实现未改；未使用剩余额度继续调用。
新增独立0.1.1离线适配器dialogue_obligations_quotes.py：模型给出精确引文和出现序号，由程序定位；
不模糊匹配、不改分类、重复必须独立不重叠，并明确直接操作指令不等于代为传话。
0.1.1尚未实测，不将旧失败响应自动修复后充当新通过；继续KEEP_ORIGINAL，不发布或认证语义/质量改善。
下一步冻结0.1.1独立小样验证方案，优先验证定位协议和直接指令分类，再考虑其余开发对照。
本轮无正式API/UI/数据库改动、无提交推送合并。详见A_DIALOGUE_OBLIGATIONS_LIVE_RESULT_2026-11-14.json。
最新全量Python：2064通过、16跳过（95.62s）；Ruff/diffcheck通过。Web/E2E/build/Windows/远端CI未重跑。

2026-11-14 当前：独立原文义务/候选观察协议已完成离线工程验收，真实模型验证尚未执行。
新增dialogue_obligations.py：源请求只读原文S库/规则/范围，两个候选请求分别只读本版台词/范围，
行/人物ID映射L/P局部编号；不发原文、角色背景、规则、另一版、源义务或旧评分给候选观察器。
受托表达/仅转述/否定受托/未观察到/不确定分开，重复需两个不重叠实际位置；Unicode精确引文校验。
对照源要求和候选观察单独生成BLOCKED/REVIEW，不回写原判断；节选缺失不直接算整场遗漏。
即使观察到支持也不认证人物/受话人/传话内容对应，始终KEEP_ORIGINAL、未认证语义或质量提升。
observe_pair三独立请求编排已用合成Provider测试，先验pair绑定、逐步检查、失败即停并保留原始响应。
inspect_dialogue_obligations.py默认0调用0写入，无execute；7开发版本预检最大2277字符（含schema）。
include-saved只读核验旧45文件并逐项重现21响应：20有效/1workshop重复FAIL但遗漏PASS矛盾，反向仍未执行。
旧共同上下文意见未冒充独立观察；本轮新模型调用0、真人0、不催整套评分表、无正式库/API/UI修改或提交推送合并。
旧317证据/14前序报告/17冻结实现hash未变。新50/相关226通过；全Python2044通过/16skip（99.61s）。
全仓Ruff/diffcheck通过；Web/E2E/build/Windows/远端CI未跑；记录A_DIALOGUE_OBLIGATIONS_OFFLINE_RESULT_2026-11-14.json。
下一步另冻小规模真实验证方案/预算，检验隔离是否减少委托脑补、保意换词误报和重复删除漏判，不用旧余额刷结果。
独立提取的关系分类与claim仍可能错；后续还须核对人物和传话内容对应，不能把工程隔离/位置正确当语义通过。

2026-11-13 当前：原文编号裁判0.2.2已实现，21真实响应来源绑定通过；第21项语义/硬约束矛盾被拒，未完成整轮验收。
新增dialogue_pairwise_source.py/check_dialogue_pairwise_source.py：程序按句末/换行/240代码点完整分段，
S编号+精确偏移+hash可重建原文，保留JSON包装/转义/空白/重复；候选A/B证据分域，不让模型自由抄原文。
ID仅证明来源，不认证结论；解析后继续原有严格检查，不替换原判。旧0.1/0.2/0.2.1及失败未改。
固定11对22项/24HTTP上限，实际21请求126832报告token，0repair/截断/传输重试；20有效报告/10完整镜像对。
workshop_instruction的proposed-first判narrative_repetition=FAIL却no_missing_dialogue=PASS，
SEMANTIC_CONSTRAINT_CONTRADICTION拦截；第22反向未执行，无余额续刷或自动补判。
7开发版本双向均完成：4保意版无硬约束误报；3破坏版中2版目标双向FAIL，delegation_omitted仍PASS/FAIL分歧。
quoted_reminder两方向判委托保留但理由仅证明转述，Agent异议独立记录不追改模型；历史锚点本轮识别“的”和逗号。
雨中重试两次偏好改稿不等于采用；保持KEEP_ORIGINAL，独立裁判/真人签收/质量改善仍未认证。
新data/real_acceptance/dialogue-pairwise-source-20261113-01共45文件，700/600、gitignored、全hash与读回通过。
旧272证据/14前序报告/15冻结实现hash未变；新代码执行前冻结且未改，无正式库/API/UI变更、无提交推送合并。
新34/重点176通过，全Python1994通过/16skip（94.06s），Ruff/diffcheck通过；Web/E2E/build/Windows/远端CI未跑。
计划/结果A_DIALOGUE_PAIRWISE_SOURCE_{PLAN,RESULT}_2026-11-13.json。实验设计技能固定对照/预算/停止规则并已引用。
下一步：区分原文要求的委托关系与候选本身保留的关系，禁止拿原文补足候选删去的含义；允许忠实换词。
另立版本先离线测试结构化关系与显式冲突，不自动修正结论；新预算另冻，不重跑本轮或催组三人填完整表。

2026-11-12 当前：浅层裁判0.2.1已实现，首个真实JSON/模式有效，但候选台词冒充原文引文被拒，仍未完成验收。
新增dialogue_pairwise_flat.py/check_dialogue_pairwise_flat.py：14检查行+2语言行+共享引文ID，合成JSON深度7→4；
无损展开复用原0.2源/台词引用与自洽校验，不补括号、不补结论、不替换错误引文。旧实现hash保持不变。
固定同11对22项、24HTTP上限；真实仅1HTTP/4854报告token，0repair/0截断/0传输重试，failure即停。
delegated_message/faithful_paraphrase的proposed-first中，A的source_quotes填成候选‘我妈托我告诉你的…’，
该句不在共同原文，触发SEMANTIC_SOURCE_CITATION_MISMATCH。0有效最终报告/0完整镜像对，不算语义通过。
合法JSON这一次观测也不能宣称整轮格式稳定；21方向尚未执行，不填PASS或FAIL、不用余额追加。
新证据data/real_acceptance/dialogue-pairwise-flat-20261112-01共5文件，700/600、gitignored、hash只读重建通过。
旧267证据（包含前轮7失败文件）与14前序报告未变，未改正式库/API/UI、未应用发布、未提交推送合并。
新37单测/重点142通过；最终全Python1960通过/16skip（124.18s），全仓Ruff/diffcheck通过。
计划/结果A_DIALOGUE_PAIRWISE_FLAT_{PLAN,RESULT}_2026-11-12.json；Web/E2E/build/Windows/远端CI未跑。
下一步：程序给原文精确片段分配S类编号，让模型选ID，与A/B候选证据分域；先离线检查来源/完整性，另冻真实预算。
编号只防来源错引，不认证所引片段支持结论。无需组三人重做整表；实验设计技能固定对照和停止条件，引用已记录。

2026-11-11 当前：新diff+语义子项裁判0.2已实现并执行一次有界诊断，因JSON格式失败停止，尚未完成模型验收。
新packages/agent/dialogue_pairwise_v2.py与scripts/check_dialogue_pairwise_v2.py不修改旧0.1/逐字层。
同ID diff按本次A/B重新映射，不传作者标签/来源/旧评分；委托与叙事重复分别给原文/台词引文及结论。
显式子项FAIL/UNCERTAIN与对应硬约束矛盾即拒绝，语义与语言分开；这些工程检查不是自由文本语义认证。
固定2来源7开发版本+4旧真实提案，22逻辑项/24HTTP上限；只有既有deepseek-chat，无独立裁判配置。
真实3HTTP（1repair）、15996报告tokens、无截断/传输重试；1有效单方向、0完整镜像对，第2任务即停。
失败是delegated_message/faithful_paraphrase的original-first；JSON漏闭合且偏好字段错层级，repair内容原样重复。
finish_reason均stop，不是token上限；只在内存探查，未补写/采用错误JSON。第一方向两版约束PASS、语言偏好原稿。
不得把这1意见写成7版本通过；3破坏版及4真实提案本轮尚未调用。保持KEEP_ORIGINAL、无人类签收/自动采用。
新证据data/real_acceptance/dialogue-pairwise-v2-20261111-01共7文件，700/600、gitignored，部分结果只读重建通过。
旧260证据及14前序报告hash不变，旧实现hash不变；未提交推送合并，不改正式API/UI或正式数据库。
新33单测、重点105通过、全Python1923通过/16skip（94.24s），全仓Ruff/diffcheck通过。
方案A_DIALOGUE_PAIRWISE_V2_PLAN_2026-11-11.json；结果A_DIALOGUE_PAIRWISE_V2_RESULT_2026-11-11.json。
下一步优先减少输出嵌套并提高格式稳定性，先离线协议测试，再另冻预算做新一次验证；不能接着刷本轮。
不用催组三人重填完整表；实验设计技能用于固定对照、相关单位与失败停止，引用已写计划/报告。

2026-11-11 最新：逐字差异/显式语义观察点离线层已验收，新增Provider调用0，未改上一轮模型结果。
新增dialogue_change_audit.py及inspect_dialogue_changes.py：同ID逐字增删、Unicode代码点左闭右开偏移、
标点/空白/字词变化分开、精确重建原稿与候选。旧pairwise实现/提示词/hash均保持原样。
默认0调用0写入；include-saved先校验旧39文件与汇总/结构响应；execute只写新私有JSON/静态HTML，
verify-dir离线重建。正式API/UI组件未接此层；独立inspection.html为组织者审计页，不是盲评包。
历史锚点明确增“的”和逗号，两个Agent显式定位的“只加逗号”断言均与字面差异冲突；不改原PASS。
workshop_instruction与quoted_reminder的绑定原句锚点1→0，列出今日重复/母亲委托转告复查问题。
观察点/断言是Agent明确登记，非自动语义识别；变词不判FAIL、命中不判PASS，无观察点为NOT_CONFIGURED。
新增两来源七版本开发对照：4作者预期保意、3预期破坏，含忠实换词和关键词在否定内的反例。
本轮语义模型验证NOT_RUN；离线测试通过不代表模型正确识别七版本，也不是新留出或真人签收。
data/real_acceptance/dialogue-change-audit-20261111-01含audit.json/inspection.html，均已读回一致。
真实Chromium16案例/36行对及全部增删标记精确匹配、桌面/390窄屏通过、外网0/JS错误0，无脚本表单。
浏览器证据独立dialogue-change-audit-browser-20261111-01，Agent查看两截图；没有Windows验收。
旧255冻结文件（前216+pairwise39）hash不变，新目录700/文件600且gitignored。
Python1890通过/16skip，重点72，新44；Ruff/lint/diffcheck通过。应用E2E/build/全Web单测/远端CI本轮未跑。
设计A_DIALOGUE_CHANGE_AUDIT_PLAN_2026-11-11.json；结果A_DIALOGUE_CHANGE_AUDIT_RESULT_2026-11-11.json。
实验设计技能用于并列正反对照及限制样本解释，方法出处已写入记录。KEEP_ORIGINAL、未提交推送合并。
下一步再以独立新版本让裁判读取确定的字面diff并分别核对语义义务；先冻结协议和预算，不能改旧报告或刷分。
独立裁判仍需明确配置，不因缺配置重启整套三人评分收件；新七版本尚待未来有界模型验证。

2026-11-11 最新（优先于下方人工收件计划）：按用户确认改为行为测试 + 换位成对比较 + 少量抽查。
完整七组三席位评分不再是开发前提；旧包/旧真实回执原样保留，本轮真人答卷仍为0，不催收完整表。
新增dialogue_pairwise.py及check_dialogue_pairwise.py：五项约束与语言偏好分字段，不打总分；
AB/BA独立上下文、来源映射私有、引用/全行覆盖/输入与量表绑定；机械检查ID/说话人/顺序，
语义NOT_CERTIFIED。默认0调用0写入，verify-dir离线重建；错误即停，不覆盖目录或自动发布。
separate需LLM_JUDGE_API_KEY/BASE_URL/MODEL三项，未配置不静默fallback；当前仅DeepSeek。
本轮显式同模型诊断：固定9对/18调用，18/20HTTP，81730报告token，0repair/截断/传输重试；
按冻结日程完成，不续剩余额度。3旧控制目标3/3检出、2新自编控制2/2，均要求两个方向FAIL；
正常版0误报/0不确定，但新seal_condition两项非目标约束换位不一致，不能称全判断准确。
四组真实提案：rain_retry两次偏好改稿、全约束PASS；workshop_instruction偏好原稿但
关键对白/规则判断FAIL与PASS不一致；quoted_reminder与历史锚点偏好换位不一致。
Agent读理由还发现转告稿不再明确“母亲委托转告”、历史锚点新增“的”和逗号却被说成只加逗号。
这些异议独立记录，不回写原模型意见或假装真人签收；有两个一致PASS也不能证明含义完全保留。
后续短问队列3定向+1固定随机清晰组（本轮仅生成，未分发或代答）；KEEP_ORIGINAL，未认证改善。
新data/real_acceptance/dialogue-pairwise-20261111-01有39冻结私有文件，700/600、gitignored；
旧216文件（177生成导出+13新版包+20合成浏览器证据+3旧ZIP+3真实回执）hash不变。
报告notes/reviews/A_DIALOGUE_PAIRWISE_RESULT_2026-11-11.json；冻结设计A_DIALOGUE_PAIRWISE_PLAN_2026-11-11.json。
Python1846通过/16skip，重点157，新28；Web457/36文件，Ruff/lint/diffcheck通过；只读重建通过。
未commit/push/merge；Windows/远端CI/E2E/build本轮未重跑，不继承旧结论。
下一步补可审计的逐字差异和受托转告/叙事性重复最小对照；新版本另冻计划，不能重称已看样例为新留出。
有明确独立裁判配置后再作有界交叉比较，不因缺裁判配置而催组员重做完整评分表。

2026-11-11 最新：v0.2量表三席位七组人工评阅材料已生成并工程验收，本轮真人回执仍为0。
三组新真实措辞提案、一组历史锚点、三组合成对照全部纳入，每人评价全部7组两版；
固定seed20261111，隐藏模型分数/来源/对照预期，近似平衡A/B和顺序，非完全盲评或独立小说样本。
scripts/prepare_dialogue_v2_review.py默认零写入预检，核对冻结hash/原manifest-result绑定、
原提案精确重建、成对评分、历史锚点与对照；显式execute才出全新私有包，不调用模型或写正式库。
四组真实提案保留8份v0.2评分；对照仅改动版有本轮评分，不造原版评分或成对差值。
新包data/human_review/dialogue-v02-seven-pairs-20261111-01/reviewer-{1,2,3}.zip各附新版指南，
页面显示量表0.2/三人版/7组，可离线下载草稿分段完成。只发各自ZIP，不发整目录或私有资料。
新study哈希73e1fc1ed19dbbdb63bb69b4df40081a7bce638d12c9dd790e0ad29d7be7cf1b。
新七组及旧四组真实Chromium各三席位草稿/回执往返PASS，外网0/JS错误0；答卷全部SYNTHETIC，
隔离在独立测试目录，未混入正式status。三人收齐也仅NEEDS_DISCUSSION，1+3仍缺2号。
旧3ZIP/3真实回执及177生成导出证据文件hash不变；旧2号按用户要求不用于旧轮主要解读，
新轮三席位从零收集，不把旧回执改标签、不擅自剔除新2号；旧真实回执均被新绑定拒收。
Python1818通过/16skip，重点100通过；Web457/36文件、Ruff/lint/node语法/diffcheck通过。
报告notes/reviews/A_DIALOGUE_V2_HUMAN_MATERIALS_RESULT_2026-11-11.json；组员只读
notes/handoffs/TEAM_DIALOGUE_V2_REVIEW_GUIDE_2026-11-11.md，不提前读报告或README组织者细节。
下一步收新回执后逐项核对依据与分歧，分别解释新样本/旧锚点/对照；继续KEEP_ORIGINAL、未校准、未发布。
本轮0模型调用、未commit/push/merge，Windows Word/远端CI未验；未重跑应用E2E/build，不借旧结论。

2026-11-11 当前：v0.1.11真实在线文件候选的页面/Word/JSON验收完成，0新增模型调用。
新增serve_generation_readback.py及默认关闭的/chapter-generation，验证冻结报告/父证据/门槛，
原始响应规范化必须与保存场景相等，再零调用重派生角色本/VERIFY，完整结果逐字段一致。
独立generation_source=ONLINE_GENERATION_FILE；不冒充OFFLINE_REPLAY/旧revision8，不造SQLite检查点。
强token/回环只读、所有写请求拒绝；页面/Word/JSON保留在线run、结构来源run、文件hash、
原在线请求数、当前读0调用及未发布/未真人签收说明。刷新清令牌/旧候选，无自动重试。
真实Chromium6场/3角色本/Word×4/完整JSON通过；Word所有段落/重复/顺序精确等于页面，
JSON完整候选及来源精确等于冻结数据，5WARNING+6INFO保留，未授权401/写403/外网0。
旧7场离线重放也重新读回/导出3Word+JSON通过，原失败来源不变；旧164个冻结文件hash均未变。
完整记录notes/reviews/A_NARRATIVE_V0111_READBACK_RESULT_2026-11-11.json；新产物在私有
data/real_acceptance/narrative-v0111-readback-20261111-01/，不是正式发布稿或Windows排版验收。
Python1797通过/16skip、Web457通过/36文件，Ruff/lint/diffcheck及默认/实验两种构建通过。
下一步准备v0.2量表真实人工校准材料；Windows Word实际分页待本机检查，不用导出一致性代替。
本轮未提交/推送/合并；下方“新候选页面/Word未验”为历史，不追改既有报告或失败结果。

2026-11-11 当前结论（优先于下方历史）：v0.1.11受话提示已做单场及整篇真实复验通过。
第四场1请求13630token，5提示/5对白/22正文段通过；另冻新生成run，6请求48253token，
全6场/3角色本READY_CANDIDATE，0修正/截断/重试。整篇59正文段（只拆对白外层引号）逐字一致，
15句台词文字/人物/引用/顺序和11处受保护提示通过；6个中性标题匹配已接受元数据。
Agent按冻结oracle阅读确认关键事件/因果顺序、有限签字及未解决疑问保留，不是真人签收。
同一6305字符自编故事回归，复用v03已接受结构，不是重分析/外部小说泛化或艺术质量认证。
完整JSON及6场文件落盘，零调用重建candidate/plan/角色本/VERIFY逐字段一致；5WARNING+6INFO保留。
本轮累计7请求61883token，阶段结束不续用预算；旧142冻结文件不变，新单场5/整篇17文件冻结。
新候选未生成SQLite检查点，也未做页面/Word验收，不借用旧候选导出结论。未commit/push/merge。
结果及测试：notes/reviews/A_NARRATIVE_V0111_GENERATION_RESULT_2026-11-11.json。
下一步为这份真实在线生成的文件候选接独立只读来源/页面/Word/JSON验收；不标成离线重放或旧revision8。
之后才补新量表真人校准材料；Windows排版、远端CI仍待。下方“v0.1.11尚未实测”为历史记录。

2026-11-11 最新续推：v0.1.10中性标题已做单场及完整6场真实验证，全部标题通过。
首个单场目录因验收工具给URL额外加尾斜杠造成profile hash不符，在0请求处停止；保留STOP，
修正工具后另冻相同输入/标准和累计2请求上限。新单场用1请求10193token通过16正文段/5台词。
再复用已接受原文/结构另开生成run，不重分析、不复用旧生成前缀；完整6场/3角色本，7/10请求，
52374报告token（含第三场1次结构修正，无截断/网络重试）。本轮合计8请求62567token。
但第四场漏掉5个受话提示：源段29/31/36/41/45，删除“对许宁/对陈岳/对周岑/对两人”。
15句台词文字/人物/引用/顺序保持、54/59正文段精确一致、源顺序不变，仍不能替代受话完整性。
内容FAIL并STOP；原result仍READY_CANDIDATE、自动VERIFY通过，5WARNING+6INFO保留，不回写/发布。
结构修正前的无效文本未捕获，不能说已查明具体无效字段；六份留存是各逻辑调用最终结构输出。
离线新增v0.1.11 required_recipient_cues：仅精确整段、唯一引语、明确canonical说话人与
姓名/两人等受话对象，生成紧前同源原文ACTION；缺失/改写/移位/错源用安全码阻挡，不自动补文。
不匹配的代词/复杂句式仍需复核；不是通用语义识别。content契约v3绑定缓存，旧产物不改。
保存的6份真实输出离线normalize：第四场VS1B_RECIPIENT_CUE_REQUIRED，其余5场通过；0新调用。
新提示尚未真实复验。真实候选只做结果文件读回，未接新SQLite/页面/Word，不借用前轮导出当本轮验收。
测试及冻结哈希见notes/reviews/A_NARRATIVE_V0110_GENERATION_RESULT_2026-11-11.json；旧115文件不变。
最终Python1777通过/16skip，重点242通过；Web445/36文件、常规浏览器11、跨章浏览器7通过，
Ruff/lint/diffcheck及TypeScript/Vite默认构建通过。跨章首轮6通过/1失败是两套测试并行共用
输出目录导致trace文件ENOENT；独立临时输出目录重跑7项通过，未改产品代码/断言，服务已停止。
以上浏览器是route模拟或真实HTTP/SQLite+假模型，不是本轮真实候选浏览器内容验收；既有警告保留。
下一步先对第四场受话提示做新有界真实验证，通过后再完整生成。不重开本轮STOP/改旧报告或追加预算。
台词量表真人校准、Windows/远端CI仍待后续；本轮未commit/push/merge。下方v0.1.10未实测是历史。

2026-11-11 最新续推：v0.3同场接续真实复验通过，并完成《借来的灯》整篇6场/3角色本生成。
另冻新run从原文分析，1章/3单元/6305字符/60源段/15对白；非外部小说盲测。两个切片接续
解释正确，第三单元角色局部ID1/2反向时显式映射到canonical2/1，未按数字直接合并。
15/26请求、91724报告token，0repair/截断/重试；revision8 READY_CANDIDATE且文件读回相等。
全部60源段/15对白的覆盖、文字、人物、引用及顺序通过；去除对白外层引号后59正文段逐字相同。
但首场标题错误写为“外景 - 旧剧院前厅 - 黄昏”，正文是室内；Scene无已确认内外景字段，
旧提示强制猜前缀，validator只核地点/时间，不认证内外景。整体内容验收FAIL，STOP结束付费调用；
保留原READY_CANDIDATE/完整候选，不回写FAILED、不删响应、不发布/真人签收。5 WARNING+6 INFO保留。
随后离线升screenplay_generate@v0.1.10：统一“场景 - 地点 - 时间”；normalizer支持中性及旧
前缀，地点/时间/引用规则不变，content契约v2绑定缓存，旧候选不改。新prompt真实验证尚未执行。
真实Chromium只读验收刷新/6场/3角色本/Word×4/JSON通过，Word段落文字/重复/顺序与页面、
保存候选一致，JSON完整绑定一致；未授权401、写403、外网0、模型调用0，两个临时服务已停。
导出是包含已知标题错误的诊断材料，不是签收稿；Windows Word排版未验，台词量表校准未完成。
全量Python1715通过/16skip，标题/prompt/cache重点226通过，Ruff/lint/diffcheck/node语法通过；
本轮未重跑Web全量单测/build/常规E2E，远端CI未查，既有Starlette警告保留。未commit/push/merge。
报告notes/reviews/A_NARRATIVE_V03_RECHECK_RESULT_2026-11-11.json；新私有证据目录
data/real_acceptance/narrative-context-v03-20261111-01冻结34文件，前81个冻结文件hash不变。
下一步先另冻小预算v0.1.10中性标题真实验证，再新完整验收；不重开旧STOP目录/覆写失败/补预算刷通过。
下方“未生成、v0.3未真实验”的说法是前轮历史；最新生成通过仍不等于完整语义或泛化质量已认证。

2026-11-11 最新续推：独立连续叙事《借来的灯》真实验收在结构语义复核处停止，未生成完整候选。
新固定样本6305字符（含空白/标点）/60源段/15句对白/3角色/1章3单元；不是外部小说盲测。
check_narrative_chapter.py固定输入、独立oracle、模型/代码hash、18请求预算，逐步执行并私有
记录原始响应。前2单元49段/12句台词字面、人物、引用和顺序匹配，7请求35058报告token，
无repair/截断/网络重试。第2单元boundary_reason误称从前厅转到放映间，实际是继续末场
放映间源段21..25之后的第26段。location/time本身正确，错误在解释；命令SUCCEEDED不等于语义通过。
按冻结标准写STOP，未接受第2单元/未分析第3单元/未生成/未发布；库仍revision4 WAITING_REVIEW，
仅1/3单元接受。剩余11请求不续用，不把Agent工程复核叫真人签收。
离线改进chapter-context@v0.3-units：末场原文起止坐标+摘录paragraph_index，明确容量切片
不等于剧情转场，不把更早场景当紧邻前场；不自动继承地点/时间/身份，不把模型摘要当事实。
4000字符预算不变；真实输入离线背景3928字符，末场范围21..25正确，旧v0.2/v0.1策略兼容。
新policy尚未真实复验，不能声称模型错误已消除。旧检查点恢复逐字段一致，原响应/预算不改。
全量Python1706通过/16skip，新增32测试；Ruff/diffcheck通过，既有Starlette警告保留。
本轮未改前端，未重跑Web/E2E/build，Windows/远端CI未验；未commit/push/merge。
冻结计划/结果：notes/reviews/A_NARRATIVE_CHAPTER_{PLAN,RESULT}_2026-11-11.json，证据目录
data/real_acceptance/narrative-borrowed-light-20261111-01。此前66个冻结文件验hash不变。
下一步另冻有界v0.3接续验证，再完整生成；不重开此停止运行。预算按每单元结构+每场归属+
每场生成估计，不能把归属误算成每单元一次。台词评分有效性/真人校准仍未完成。

2026-11-11 最新续推：7场离线重放候选的只读页面/JSON/Word验收完成，本轮0模型调用。
新增serve_replay_readback.py，默认只验冻结证据，显式execute才起回环只读服务；无需模型密钥，
不写SQLite，不把旧FAILED检查点改成成功。启动核对父报告/原响应/输入/结果hash绑定，
用完整已存场景重建规范化、角色本和聚合VERIFY，结果必须逐字段相等；无在线Provider。
新增默认关闭的/chapter-replay，复用候选阅读/导出但无导入/生成/确认/发布按钮。页面及Word/JSON
明确OFFLINE_REAL_RESPONSE_REPLAY、原在线FAILED、原/新run、hash；展示格式版本不冒充检查点revision。
真实Chromium验证刷新清令牌、重新读取、完整剧本/两角色本切换，下载3份Word和1份JSON。
Word全部段落文字/重复次数/顺序精确等于页面；JSON候选和来源精确等于冻结证据；7条WARNING+
7条INFO保留，未授权读取401/写403/外网0，旧60个冻结文件不变。不是新在线成功或真人内容签收。
全量Python1674通过/16skip、Web445/36文件；常规E2E11/跨章7/合成决定1及真实重放浏览器通过；
Ruff/lint/diffcheck及默认/实验双构建通过。既有环境/构建警告保留，测试服务已停止。
本机Word实际分页/Windows、远端CI未验；未commit/push/merge，保留前序改动。
详见notes/reviews/A_CHAPTER_REPLAY_READBACK_RESULT_2026-11-11.json；私有导出在
data/real_acceptance/chapter-v019-readback-20261111-01。README补启动/边界/操作。
下一步另冻独立自然叙事文本的端到端验收输入、预算和内容标准，不在旧样例/旧预算中刷通过；
台词评分有效性/真人校准仍未被本轮阅读一致性验收替代。

2026-11-11 最新（优先于下方“新提示词尚未真实复验”）：v0.1.9 第3场真实验证通过，
1请求/8688报告token；仅格式化已接受元数据的空引用标题正确标有理由ADDITION，正文不改。
另冻全部7场生成计划，复用已接受8632字符/117源段结构，不重做分析、不复用旧生成前缀。
用了7/10请求56958token，第7场单块重复同一来源ID而FAILED，内部6场，candidate=null；
无截断/repair/重试，已停止，保留原失败和7份600权限原始响应，不用剩余预算刷通过。
随后确定性exact-ID清理：只合并单块内相同source_span_ids、保留首现顺序，不改正文/角色/
置信度/标签，不删未知/越界来源，不合并重复台词事件，不增模型调用；QUOTE修正先核保护字段。
VS1B返回安全计数回执并标策略v1，续场键v3绑定策略；旧局部前缀不跨策略复用，旧完整候选只读。
七份未改动真实响应零网络重放，完整7场/2角色本/16台词及聚合VERIFY/文件读回通过；92项编号
动作按序逐项对照，台词正文/人物/引用/置信度/顺序一致，保留7条PARTIAL+7条SCOPE_LIMITED。
仅固定自编样本AGENT工程核对，不是新的在线成功、自然小说泛化或真人签收，原失败不追改。
真实调用本轮合计8次65646token，随后全部离线。Python1658通过/16skip、Web433/35文件、
Ruff/diffcheck通过，既有环境警告保留；本轮未重跑E2E/build，未验该新候选UI/Word/Windows/远端CI。
报告A_CHAPTER_V019_REPLAY_RESULT_2026-11-11.json区分单场成功/在线失败/离线候选；
五组旧证据41个冻结文件哈希均不变。未commit/push/merge，前序改动保留。
下一步先零模型调用验证独立绑定的重放候选页面读回/导出，再另冻独立文本端到端方案；
不回写旧停止库，不把离线passed或模型高分当作完整质量证明，不代真人确认。

2026-11-11 后续最新：第3场有界诊断已执行，一次deepseek-chat请求，10412报告token，
无截断/repair/重试。新结构响应25块，首块标题PARAPHRASE但source_span_ids=[]，被既有证据
规则正确拒绝。原始响应私有留存；旧失败无响应，不能将新原因回填为旧失败确定原因。
新prompt v0.1.9明确标题证据/已确认元数据格式化的边界；无当前直接依据可按既有规则用
有理由的ADDITION，不伪造引用/地点/时间，不自动改标签。新安全码VS1B_BLOCK_EVIDENCE_REQUIRED，
单场detail带block_ordinal，多场返回对应code；拒绝仍无候选、不增加修复。新提示词尚未真实复验。
diagnose_saved_scene.py默认dry-run，固定旧revision/输入/profile/代码、一逻辑调用至多2 HTTP，
本次用1即停止；支持只读--replay无模型调用。旧两次失败和本次新响应/预算不改。
仅内存反事实修改标题两个字段后可通过既有VERIFY并派生2角色本，仍有顺序范围警告；
此副本不是模型新响应、不存候选/不发布，不等于真实长章通过。完整长章仍candidate=null。
详见A_SCENE3_DIAGNOSTIC_RESULT_2026-11-11.json及冻结PLAN。Python1632通过/16skip、Web433/35文件，
Ruff/diffcheck通过；浏览器E2E/构建未重跑，Windows/远端CI未验。未提交/推送。
下一步先冻小预算v0.1.9单场真实验证，再决定整章验收；不继续旧停止预算、不代真人签收。

2026-11-11 本轮最新（优先于下方历史）：系统复核门控和显式人工决定→独立候选版本已实现；
长章新真实复验已执行但失败，不能称容量问题已全部解决。门控保留原评分，FAIL/绑定BLOCK阻挡，
UNCERTAIN/null/无依据数字/2或4分需复核；全PASS仍需人工确认。显式AGENT发现绑定report SHA/摘录，
不靠关键词认证自由文本逻辑，真实workshop原PASS保留并单独阻挡。
确认接口绑定原稿revision/source/提案/评审/发现，逐项检查及风险理由；拒绝无新稿。确认只修改指定对白，
标PARAPHRASE并重派生角色本/VERIFY，append-only独立reviewed版本，原检查点/原评分不变、不发布。
保存拒绝并发占用/过期/冲突，重复请求幂等，读回重新构建；浏览器可Word/JSON导出及刷新查决定。
serve_proposal_review.py只在私有数据库副本启动，无Provider，默认dry-run；入口默认关闭。
所有确认测试均SYNTHETIC，不是真人签收；未对任何真实提案执行确认。姓名是自述，不是认证身份。
8632字符长章新目录segmented-recheck-20261111-01：117源段/4单元/16对白完成结构核对，3次显式
续场元数据复核；14/22请求、90908报告token，生成第3/7场VS1B_NORMALIZATION_FAILED，rev13，
candidate=null，无发布。仅内部2场前缀，未当完整导出。无截断/repair/重试，错误具体规则未知。
本次预算已停止；旧2026-11-07失败6份hash保持不变。新脚本v2为未来运行加规范化前600权限结构响应
留存，仅离线验收，不补回旧响应、不继续旧预算。下一步先有界诊断第3场，不简单归因于token上限。
本轮实现/验证见notes/reviews/A_REVIEW_GATE_AND_DECISION_RESULT_2026-11-11.json，真实失败独立见
A_LONG_CHAPTER_RECHECK_RESULT_2026-11-11.json；README补完整操作。分支未提交/推送，前序改动保留。
最终Python1611通过/16skip、Web433/35文件、浏览器常规11/跨章7/人工决定1通过；Ruff/lint/双构建通过。
远端CI、Windows排版、新量表真人校准均未验证；完整口径与限制见上述结果文件。

2026-11-11 最新：台词评分v0.2规则/提示词完善及有界真实试验完成，不能宣称人工校准完成。
已收3份原始人工回执；按用户决定主要参考1/3号，2号原样保留不作本轮主要解读，三人协议不改。
新增dialogue_quality_rubric_v0.2，prompt0.2.0；分清自然度与内容保真、人物依据null、语义/事件遗漏、
转述人与被引人物，禁止仅凭行ID、短句或增加标点判改进。新报告拒绝纯占位理由，不追改旧量表和意见。
3段新自编场景各生成一次真实措辞候选并分别评分，另复评1组旧提案、3固定风险对照；不是外部小说抽样。
首轮结构输出无效，含1次repair共2请求后停止；显式诊断续验只增加原始输出留存、共享原18请求预算，
使用14请求完成。合计16/18、71897提供商报告token；未隐藏失败、不重新分配额度，不再继续真实调用。
3个预设风险目标命中，但转述对照仍有说话人FAIL/事实PASS矛盾；workshop删重复存在歧义，
模型理由承认风险却给PASS；部分4分与无问题理由不符。全部KEEP_ORIGINAL、applied/published=false。
3新场景/1历史锚点分开，人物缺依据保持null，不算总分或推断总体效果；同模型自评不是独立裁判。
实验API/UI支持两版严格读回，拒绝混版/篡改；CLI可显式--rubric-version 0.2（默认0.1），
新独立试验脚本固定v0.2。离线人工页显示新边界；测试包SYNTHETIC，v0.2尚无真人回执。
Python全量1575通过/16skip，Web416通过/33文件，Ruff/lint、默认及实验构建通过；
三席位v0.2离线浏览器往返PASS、外网请求0；跨章浏览器7项通过（真HTTP/SQLite+假模型）。
首轮浏览器因旧prompt版本硬编码1项失败，已迁移v0.2夹具与断言并整组重跑通过；既有环境/构建警告保留。
离线重验11份真实评分与3提案通过绑定/引用/保护检查；v0.1量表、旧库、提案、评分和三回执字节哈希不变。
分支codex/a-chapter-import-entry-20261107，仍未提交/推送，前序未提交工作保留。
报告notes/reviews/A_DIALOGUE_QUALITY_V2_RESULT_2026-11-11.json，README含操作入口及限制。
实验设计/统计技能用于预先固定样例顺序与预算、分离独立场景/历史证据，不是有效性认证。
后续优先讨论PASS/理由矛盾、重复与受托转述的语义边界；新一轮评审须另冻新包，不改历史分数。
旧长章内容FAILED仍未再验，Windows/远端CI未验证，常规非跨章浏览器套件本轮未重跑。
下方2026-11-07的回执0为历史快照。

2026-11-07 最新：按用户三名组员改为三人独立试评，三份新ZIP均包含离线页/公开材料/操作指南。
新目录data/human_review/dialogue-pilot-three-reviewers-20261107-01，页面标“三人版”；
仍每人完整评4组双版，不拆场景分工。协议v2-three-reviewers与旧v1分离；旧包字节、公开材料
及绑定哈希均保持一致，新旧回执不得混用。CLI显式--reviewers 3，默认仍2以兼容旧流程。
第三席位另排顺序及平衡来源标签，单场只能2:1、全4组呈现整体6:6，不宣称完全盲评/顺序平衡。
必须收齐三份才PILOT_COMPLETE_NEEDS_DISCUSSION；任意两个席位可先显示分歧但仍AWAITING_REVIEW。
三人评分/约束/偏好按席位保留，null不补值、少数意见不被多数票覆盖；不自动改稿或认证质量。
新增23项回归（该模块65项）；全量Python1551通过/16skip、Web410/33文件、三席位离线浏览器
下载/草稿恢复/完整回执往返通过，0外网请求，Ruff/lint/diffcheck通过；既有警告仍在。
Windows/远端CI、应用全套e2e/build本轮未验证。八份旧质量证据哈希不变，无新模型调用或提交推送。
实际真人回执仍0；新浏览器测试目录中的SYNTHETIC答案不得计作真人。报告
notes/reviews/A_THREE_REVIEWER_PACKAGES_2026-11-07.json。以下两人版描述是历史阶段，当前发三人新版。

2026-11-07 文档补充：新增notes/handoffs/TEAM_DIALOGUE_HUMAN_REVIEW_GUIDE_2026-11-07.md，
可随各自ZIP分别发给两位组员；覆盖Windows打开、全4组双版独立评分、null/UNCERTAIN、引用、
草稿恢复、回执提交与排障，不透露样例来源/模型分数/预期答案。不改评分包、代码或原证据，
现有两个ZIP SHA与上一轮记录一致，实际状态仍AWAITING_REVIEW；未代发消息或提交推送。

2026-11-07 最新：台词人工试评工具与首批离线评审包完成，真实人工校准尚未完成。
仍在codex/a-chapter-import-entry-20261107（e556017/PR #52），本轮及前序改动未提交/推送。
新增human_dialogue_review纯校验/描述性对照、dialogue_human_review CLI和离线HTML；不接正式API。
固定3组风险对照+1组已保存medium真实模型改稿；后者重验数据库/提案/同0.1.3评分绑定，0调用。
种子20261107；双评审A/B对调、场景逆序；仅发各自ZIP，隐藏模型分数/版本来源及私有映射。
页面无需SSH/安装/密钥；空白默认、null/UNCERTAIN、理由/引用、事前接触声明、独立判断声明，
草稿下载恢复及回执JSON；无自动上传或保存。校验版本/席位/完整项/严格分数/逐字引用，重复席位
或代号拒绝；哈希不认证真人身份/独立性。完整双回执仅PILOT_COMPLETE_NEEDS_DISCUSSION，
保留分歧/缺失及逐项模型差值，不计算加权总分、不宣称量表可靠或质量提升、仍KEEP_ORIGINAL。
首批data/human_review/dialogue-pilot-20261107-01（ignored）是真实待填写包，status=AWAITING_REVIEW，
实际人工回执0；browser-test目录中的SYNTHETIC-TEST答案仅工程验收，不得冒充人工。
新增42项Python；全量1528通过/16skip、Web410/33文件、双席位文件浏览器往返通过且0网络请求；
Ruff/lint/diffcheck通过。既有Starlette/jsdom/Node警告保留；常规/实验全套e2e、build本轮未重跑，
远端CI/Windows未验证。旧量表/评分/提案/数据库与长章FAILED证据不改，不新发模型调用。
实验设计技能用于预先固定顺序/来源隐藏/不伪增样本量，README含方法出处和完整操作。
报告notes/reviews/A_HUMAN_DIALOGUE_REVIEW_2026-11-07.json；下一步收集独立人工回执、复核分歧，
可并行制定新目录/固定预算的真实综合再验计划，不在旧FAILED实验上重跑或先宣称内容已修复。

2026-11-07 最新：隔离跨章工作台新增显式场景地点/时间复核，已完成离线及浏览器验收。
分支codex/a-chapter-import-entry-20261107（e556017/PR #52）不变，本轮及前序改动均未提交推送。
仅当前候选在结构/台词阻挡解除后、接受前可操作；地点/时间逐项修改，确定值需逐字源段摘录与理由，
未知可明确保留，不自动补值。续场限定当前首场+同原章紧邻上一已接受场景，时间沿用还要求地点相同；
显式选择前段已确认值及前段证据，不按同名推断。证据只记复核记录，不污染当前场景/台词source IDs。
新review_scene_metadata命令复用revision/占用/幂等控制，不调用Provider，不自动接受、生成或发布。
原core结构保留，story仅地点/时间覆盖；修改时启用v5检查点并在恢复时重放复核记录。拒绝源段/摘录/
旧值不符、删记录降版本等不一致状态；合法旧v1–v4仍可读，不迁移/改写历史库。只读API写入明确403。
网页显示当前值、候选局部ID/前段全局ID、证据、确认框和历史；每次版本更新清空草稿，过期响应禁继续。
新增Python40、Web15、浏览器1。全量Python1486通过/16skip，Web410/33文件；常规浏览器11、
跨章7通过，Ruff/lint/默认及实验开关构建/diffcheck通过。既有环境/组件/构建提醒仍在。
只读重放原真实第2单元首场UNKNOWN，以第30段“白天”引用在内存改DAY，台词/来源范围不变；
原6份证据及冻结方案SHA不变，rev10/FAILED保留。本轮0真实模型调用，无远端CI/Windows验收。
README含操作步骤，记录notes/reviews/A_SCENE_METADATA_REVIEW_2026-11-07.json。下一步台词质量
人工校准流程与小预算新真实综合验收计划；本功能不认证人工理由、连续性或完整语义，不修复旧Word。
下方“下一步续场元数据复核”是此前阶段记录，当前已实现上述受限入口。

2026-11-07 最新：上轮真实产物暴露的乱码、标题时间和cue残留问题已加生成入口防护并离线验收。
仍在codex/a-chapter-import-entry-20261107（基线e556017/PR #52），本轮及前序改动未提交推送。
新增screenplay-content-v1：禁止新增U+FFFD/非XML控制字符/孤立代理项；U+FFFD仅允许所引源段的
完整逐字QUOTE。标题地点/时间严格绑定accepted Scene，UNKNOWN/null不能猜成夜，禁止额外标题。
提示词同步v0.1.8；错误用固定安全码，先于QUOTE修复检查，不追加修复调用。cue清理仅处理紧邻
精确对白且可由单一原文和cue_before确认的外层开引号，保留对白、嵌套引文和不明确情形。
续跑键升级v2并绑定内容契约，已有缓存进入调用前重验；旧完整历史候选只读兼容，不追改/重新签收。
离线重放上轮7场：第1场U+FFFD拒绝、第3场UNKNOWN→夜拒绝、另5场归一化通过（不是内容签收），
第4场两处cue仅在内存清理；原6份运行证据与冻结方案SHA全部不变，FAILED内容回执仍保留。
新增68项定向+3项正式HTTP无发布回归；全量Python1446通过/16skip，Web395/31文件，常规
浏览器11/跨章6通过，Ruff/lint/build通过。既有Starlette/jsdom/AntD/Node/构建提醒仍在。
本轮0真实模型调用，无新质量/容量实证，无远端CI或Windows验收。详见
notes/reviews/A_SCREENPLAY_CONTENT_GUARDS_2026-11-07.json。下一步显式续场元数据复核、
台词质量人工校准，再另定有界真实验收；当前防护不认证已接受元数据本身、内外景或完整语义。
下条“下一步离线修复”及未覆盖标题/乱码描述是修复前历史记录，不代表当前代码能力。

2026-11-07 最新：真实长章分段工程链路已跑通，内容验收未通过。分支仍为
codex/a-chapter-import-entry-20261107（基线e556017/PR #52），本轮及前序本地改动未提交推送。
新增受控验收CLI、27项离线测试及冻结方案。自编8632字符单章、117源段，按2600字符预算拆成
4单元；逐次核对/接受和显式人物映射完成，16句对白文字/归属/来源/顺序匹配。真实deepseek-chat
18/22请求、119828报告token，无repair、截断或失败重试。保存7个场景片段及2角色本（各8句），
原始source与分段完整，rev10 SQLite读回一致；没有自动拼回4个房间的语义场景。
内容复核发现两个P1：第1场压缩动作有3个U+FFFD替换字符；第3场accepted time UNKNOWN却被
生成成“夜”，原续场未给时间转换、room 2开始为白天。另两处cue保留多余开引号。当前校验未
覆盖标题时间/乱码，不能将validation.passed或对白oracle PASS理解为完整内容通过。
已保留原始7条SOURCE_ORDER_PARTIAL及7条SOURCE_ORDER_SCOPE_LIMITED，不改坏字/结果/评分；
内容复核单独记FAILED并拦截后续脚本命令，停止付费调用，不刷重试。真实只读浏览器刷新/重连、
令牌清空、写403及Word/JSON与保存候选一致通过（包括已知内容问题）；数据库及证据SHA不变，
临时服务已停。Word导出忠实性不是内容签收或Windows版式验收，不作为已验收演示稿。
Python1375通过/16skip、1391 collected，Web395通过/31文件，Ruff/lint/JS语法/diffcheck通过；
既有Starlette/jsdom/Node警告仍在，常规模拟浏览器11+6本轮
未重跑，远端CI/Windows未验收。工程方案/结果在notes/reviews/A_SEGMENTED_REAL_ACCEPTANCE_*
2026-11-07.json，原始数据在ignored data/real_acceptance/segmented-long-chapter-20261107-01。
优先下一步：离线回归+乱码拒绝、标题与已接受时间绑定（UNKNOWN不得猜夜）、cue处理，再评估
显式续场元数据复核；新真实调用另冻结预算计划，不改本轮证据。台词质量人工校准仍未完成。

2026-11-07 最新：长章完整段落分批已接入隔离实验API/Runtime/网页，默认关闭，显式
split_long_chapters=true或勾选“按段落拆分长章”后启用。仍在
codex/a-chapter-import-entry-20261107（基线e556017/PR #52），本轮与此前本地改动未提交推送。
新planner按完整段落及支持识别的引号组分批，保留SourceSpan ID、原文、顺序与原始章节索引；
预算含双换行，不在段内硬切。单段/引语组超长或长章引号不明则拒绝；非语义分场，ASCII单
引号/撇号等特殊写法不在可靠识别范围。总量20万字符/2000段及模型独立预算不变，非无限容量。
原始章数与单元进度分别显示，原章全部单元接受才计该章完成；同章各段仍要求结构/台词复核
和显式人物映射。可查看当前单元原文及分段范围；费用勾选/失败重试/最终整本校验仍有效。
前文背景新版本chapter-context@v0.2-units允许同章已接受前段，不允许当前/未来单元作为背景；
仅当前source_spans可作证据，4000字符背景预算不变。v4检查点固化分段契约/预算并重建校验；
未开启分段的旧v1/v2/v3行为保持，不修改历史数据库或真实评分/容量证据。
新增模拟模型验收：单章33328字符/33段→7单元，97968字符/97段→20单元，最大单元5048字符；
完成分析、人工决定的测试替身、逐单元SQLite保存/重开和完整候选生成，源段完整有序。不能
称为真实模型近十万字验收或全部对白/语义保真；生成模型使用固定测试输出，不衡量内容质量。
浏览器长章拒绝→显式分段→结构/归属复核→同人物复用→刷新恢复→两场生成/Word下载及OOXML
检查通过；第二单元分析失败重试和分段后生成只补剩余场景的后端回归通过。
最终Python1348通过/16跳过、Web395通过/31文件、常规浏览器11/跨章浏览器6通过；Ruff、lint、
默认及实验开关构建、diffcheck通过。曾发现v4尚未生成时generation=null导致进度读取异常，
以及旧context fixture无version的兼容问题，均修复并全量重跑。既有警告仍在，不宣称零警告。
本轮0真实模型调用、未提交推送、未检查远端CI或Windows排版。README包含操作/限制/复验步骤；
记录notes/reviews/A_CHAPTER_SEGMENTATION_2026-11-07.json。下一步固定预算/样例/停止条件，
做受控真实长章分段验收，再推进台词质量人工校准；不扩大已知质量证据、不自动采用高分提案。

2026-11-07 后续：实验逐场保存与失败续跑完成，基线仍main=e556017/PR #52，分支
codex/a-chapter-import-entry-20261107；本地改动（含此前导入入口）尚未提交推送。
ChapterRuntime按场在VERIFY后保存私有候选，在新模型调用前重验完整缓存前缀；复用键
绑定原文、已接受结构、目标格式、生成/修复prompt及显式Provider配置身份。变更配置或
身份未知不复用；旧库无场景记录则重做，旧完整候选读回兼容，只读访问不迁移历史数据库。
API只返回匹配内部场数，不暴露半套新结果；前端仍要求费用确认及失败重试勾选。
所有场景通过后重新派生整本角色本并统一校验，完整保存与命令回执原子提交，才可导出。
模拟10场第8场失败→重开只生成8–10场；真实子进程硬退出→第一场保留，但未知RUNNING
不自动解除。操作员确认进程停止与未知费用后才恢复；旧执行写入被拒绝。缓存损坏/错序/
归属或配置变化、保存失败/最终提交失败均有回归；复用场景不再扣请求，失败预留不退。
启动器新增--resume-existing，要求原chapters.sqlite/budget.sqlite及原预算；只读预检，
不补建缺库、不清空预算或占用，不在启动时自动调用模型；分档CLI多账本不走此入口。
验收Python1320通过/16跳过、Web378通过/30文件、常规浏览器11、跨章浏览器5；
Ruff/lint/默认与实验开关构建/diffcheck通过。浏览器真实HTTP/SQLite+模拟模型，正常流程
仍由既有fixture验证；不把本地测试当成真实模型恢复验收或远端CI成功。
本轮0真实模型调用；Windows排版/远端CI未验证。README已修正过期限制并补启动/续跑步骤，
技术记录A_CHAPTER_SCENE_RESUME_2026-11-07.json。正式API仍无持久逐场恢复，不自动发布；
旧snapshot.durable_recovery_supported=false保留兼容，实验进度独立generation_progress。
下一步优先超长单章安全切分/更大输入验证，再完善台词质量人工校准；大档完整真实生成、
无限容量、模型解释可靠性及质量提升均未得到新结论。下方保留此前入口阶段的历史记录。

2026-11-07 常规导入页跨章入口已实现并本地验收：PR #52已合并至main=e556017；
基于此新建codex/a-chapter-import-entry-20261107，本轮变更尚未提交推送。
开启VITE_CHAPTER_EXPERIMENT=true后，“导入文本”新增隔离工作区：TXT/粘贴副本、固定项目、
新实验run、逐次显式保存/模型确认/复核/人物映射/候选生成与下载。默认关闭入口；独立8001
服务与令牌要求不变，无正式源文档上传/运行创建/发布，也不在服务失败时回退正式API。
关闭销毁令牌、保留原页草稿及仅内存恢复信息；重开保留原文摘要/导入请求ID但重输令牌。
切换项目清空旧草稿与实验会话；TXT未读完不能打开，已取消读取不会覆盖后来草稿；DOCX暂
不支持跨章入口。刷新需用已记录项目/run/SHA及令牌显式恢复，不能将关闭当成服务端取消。
验收Python1289通过/16跳过、Web368通过/29文件、常规浏览器11通过、跨章浏览器4通过；
Ruff/lint/build/diffcheck通过。浏览器真HTTP/SQLite+模拟模型，正式项目元数据为响应fixture。
两章复核阻挡/复用人物/候选导出、503不回退和关闭恢复均通过；初次新增测试的模块拦截过宽及
错误提示断言已修正后完整重跑。0真实模型调用；不是新容量或质量提升实证。远端CI/Windows
未验收。说明见README跨章段落，记录A_CHAPTER_IMPORT_ENTRY_2026-11-07.json。
下一步逐场持久化及失败续跑；目前失败仍可能需要整本重生成，不自动发布候选或采用高分提案。

2026-11-07 提交阶段补记：用户要求先提交、PR由用户创建。容量/质量实验整套122文件
已提交为a655cb4（feat: add bounded chapter workflow and dialogue quality review），并通过
SSH正常快进推送至origin/codex/a-mainline-real-acceptance-20261104；未强推、未合并main。
提交前368份实现/配置/fixture代码指纹与上一轮集成验收一致，8份冻结数据及评分文件未变；
本轮未重跑全套测试，沿用已验证快照，不将提交成功称作新的测试通过或远端CI通过。
未上传data、密钥或node_modules，未创建PR。集成报告中的git_actions:false是提交前的
历史验收快照，以本条更新发布状态。PR说明见A_CAPACITY_QUALITY_PR_READY_2026-11-07.md；
用户创建PR后仍需检查最新head的Python/Web CI，不能直接把本地通过当成可合并结论。

2026-11-07 容量/台词质量集成验收与PR材料已整理：本地完整Python1289通过/16跳过，
Web361通过/28文件，常规浏览器11通过、实验浏览器3通过；Ruff/compileall/pip check/
lint/build/OpenAPI重新生成无漂移/diffcheck均通过。本轮0真实模型调用，仅文档变更。
另建不含.git/.env/data/旧node_modules的源码快照，fresh npm ci后Python1289/16skip、
Web361、lint/build、实验浏览器3再次通过；Python依赖仍复用现有环境，不冒充干净环境安装。
本机Linux Python3.13.5/Node25.9，CI Node24尚待远端验证；未重跑Windows验收。
npm audit high门槛通过但存在8项moderate（开发依赖），omit-dev审计报告0项；没有强制升级。
三档容量离线保存/精确读回重新通过，证据capacity-quality-integration-20261107-01；
medium六场24句评分输入绑定、保存措辞计划及pair dry-run通过，8份冻结文件哈希未变。
交接材料notes/handoffs/A_CAPACITY_QUALITY_PR_READY_2026-11-07.md写明：1.3万字符六章
仅固定合成样例真实生成通过；3.2万档仅导入通过；正式入口仍单章；质量指标未人工校准，
模型解释仍有误，提案KEEP_ORIGINAL。提供组员无SSH/无密钥复验和暂存/PR审查清单。
报告notes/reviews/A_CAPACITY_QUALITY_INTEGRATION_2026-11-07.json含代码指纹及复验范围。
检查时12个tracked修改/108个新文件（本轮两份材料另计）；未暂存/提交/推送/创建PR，
不声称远端CI通过或可以合并。下一步经授权完整提交并检查远端CI，再优先整合正式入口
与现有跨章流程；不继续刷模型分数，不把大输入导入成功当成完整生成或内容签收。

2026-11-07 离线程序字面对照实现与验收完成：只读评分页、提案页新增独立事实面板，
从当前accepted_structure.dialogues按scene_id/台词ID逐句比较保存原稿和提案；文字相等使用
原始字符串（含空格/标点），说话人ID变化单列。相同文字不同ID保留，重复ID/缺字段/
缺来源/跨场景匹配一律未知或不可计算；整场缺失仅指未包含原文ID，不推断关键对白或新事实。
纯函数另支持局部节选，未出现ID不当成整场遗漏；现有报告入口仅允许FULL_SCENE。
不检查原文抽取、顺序、因果、语义及质量，不修改或自动解释模型理由；旧响应清空机制沿用。
真实medium revision15网页读回：保存原稿4相同0变化、提案3相同1变化，均无缺失/未知/角色变化。
0.1.3原稿错误理由“个别措辞略有差异”仍保留，与程序事实并列；模型解释问题并未彻底解决。
浏览器核对每行实际文本/ID/统计、全部原始报告/版本/理由；写403、刷新令牌空、状态不变。
截图及result：data/real_acceptance/literal-dialogue-readback-20261107-01；DB、质量包、提案、
新旧pair、计划、评分模块和rubric共8文件SHA前后一致。无真实模型调用，无自动采纳/发布。
Web全量361通过/28文件（新增35项）、定向84通过；隔离浏览器3通过（真HTTP/SQLite、模拟模型）；
后端读回专项50通过。本轮未重跑全量Python。lint/build/JS语法/diffcheck通过，既有jsdom/
Node测试提醒及构建buffer/大chunk提醒仍在，未当成功能失败或隐藏。临时服务已关闭，未提交推送。
报告notes/reviews/A_LITERAL_DIALOGUE_COMPARISON_2026-11-07.json。下一步优先汇总容量与
台词质量链路的集成验收及可提交改动；保持KEEP_ORIGINAL，不能因程序相同或模型高分自动签收。

2026-11-07 评分prompt0.1.3完成限额真实复测与浏览器读回：同一medium revision15原稿/
已保存wording0.2提案，不重新改写，两个新评审同prompt/rubric，固定原稿→提案顺序。
预先冻结输入/检查项/停止规则；单一已知问题案例、同模型、非随机试验，不作因果或通用效果结论。
实际2/4HTTP、19305报告token、无repair，停止追加调用；新目录saved-wording-assessment-013-20261107-01。
提案报告未再说“未发生改写”，但原稿“关键对白不遗漏”理由声称“个别措辞略有差异”，
实际四句与original_dialogues逐字一致，也逐字存在于绑定原文段落；解释可靠性仍未解决。
原稿自然度/情境/表演/节奏4、人物5，提案五维5，双方约束全PASS；分数与复核标记均是
模型意见，不认证解释或语义，不自动采用。添加过程对白的建议超出既定单句计划，不实施。
真实网页精确读回新pair/原始理由/版本/限制提示，写403、令牌清空、状态不变；六项设计冻结
文件（评分模块、rubric、DB、旧评分、提案、旧pair）SHA不变，原提案仍KEEP_ORIGINAL。
新增回归覆盖“全5分+约束PASS+未触发复核”仍不采纳，并保留错误理由；Python专项76通过，
Web326通过/26文件，lint/build/Ruff/JS语法/diffcheck通过；本轮未重跑全量Python。
临时服务已停，未提交推送。预定设计/方法来源及结果分别在A_QUALITY_013_REAL_DESIGN_2026-11-07.json、
A_QUALITY_013_REAL_RESULT_2026-11-07.json。无人工签收或质量提升结论。
下一步离线实现独立字面对照事实：按绑定原文对白列出相同/变化/缺失/无法确定，与模型意见
并排显示；保留原报告，不把文本一致当成语义认证，不继续付费刷提示词或自动应用高分稿。

2026-11-07 评分规则分离与历史兼容验收完成（实现及回归于11月6日完成，本日补齐中断交接）。
新评分prompt0.1.3明确区分“评审器只输出评分”与“候选改编内容约束”；仅对完整历史固定模板
解释其操作前缀，不放宽其他显式逐字/禁止措辞修改规则。要求比较实际lines与原文，文字或
标点有变不能称未改写；保留事实/意图/归属/否定/顺序/关键对白/有意义重复，引用来自待评文本。
历史输入及计划hash不变。保存报告改用纯结构校验，不执行provider；读回仅支持0.1.2/0.1.3，
两版配对必须同prompt/rubric，未知或混合版本拒绝。网页显示版本、引用不能证明理由正确及旧版歧义提示。
保留原始错误理由、不改分、不重评、不自动采纳。新增回归特意保留“有修改却声称未改写”的
模拟错误，明确校验器不能认证理由真实性，不能把提示词修改写成模型问题彻底解决。
完整Python1289通过/16跳过、专项117通过；Web325通过/26文件、专项48通过；隔离浏览器3通过
（真HTTP/SQLite、模拟模型）验证当前0.1.3。真实历史0.1.2报告/提案/配对浏览器读回PASS，
原分数和理由与文件完全一致、写403、刷新令牌清空；证据quality-prompt-013-readback-20261106-01。
候选DB/旧质量包/提案/配对报告/计划的文件SHA前后相同；旧计划与提案CLI dry-run仍通过。
Ruff/lint/build/JS语法/diffcheck通过，临时服务均关闭。本轮0真实模型调用，未提交推送。
记录notes/reviews/A_QUALITY_RULE_SEPARATION_2026-11-07.json；0.1.3真实模型解释效果尚未验证，
没有质量提升或人工签收结论，之前的提案仍不采纳。下一步先冻结0.1.3限额验证方案，
再用原稿与已保存提案做两份新评审，重点查解释是否尊重实际差异；不跨版本拼对照、不刷高分。

2026-11-06 保存候选真实措辞提案→同期分别评审→网页读回完成，功能验收PASS，但不采纳提案。
冻结medium revision15第1场第3句及wording0.2计划后，模型仅将“第1号档案室登记核对完了。”
改为“第1号档案室的登记，核对完了。”；三处保护片段顺序/次数及其他三句均未变。
实际1次提案+2次新评审，共3/6请求、26363报告token，无格式修复；停止，不追加刷分。
原稿自然度/可表演性/节奏均4分，提案均3分，情境5→4、人物4→4；同模型单例固定顺序，
不能据此推断普遍提升或下降。两份报告硬约束全PASS也不等于内容认证或采纳条件。
提案评审误称“未发生改写”，不同维度理由也有矛盾；保留原始报告，原稿不改/提案不应用。
真实浏览器验证精确before/after、两份报告/理由/证据、约束优先、状态不变、写403、令牌清空；
截图及结果在saved-wording-assessment-20261106-01/browser-readback，临时服务已停。
新增前端回归确认“约束PASS但评分下降”仍待复核、不自动采纳；Python专项65通过，
Web320通过/26文件，Ruff/lint/build/JS语法/diffcheck通过。本轮未重跑全量Python，未提交推送。
预先冻结的试验设计、方法来源及负面结果见A_SAVED_WORDING_REAL_DESIGN_2026-11-06.json、
A_SAVED_WORDING_REAL_RESULT_2026-11-06.json。没有人工签收或质量提升结论。
下一步先区分“评审器只评分不改写”与“候选可按计划受控改写”的规则，补离线回归；
必须保留历史版本报告可读性，不直接覆盖历史证据或为修正解释立即追加付费重评。

2026-11-06 保存候选受控措辞入口完成：propose_saved_wording.py默认离线查看/校验，
显式execute必须提供SavedWordingPlan，绑定candidate revision/hash、评分包hash、场景、
输入hash、目标句、精确before及wording0.2版本；保护片段、顺序和次数沿用当前规则。
只允许1次逻辑提案/最多2次HTTP（含修复），4096输出token；不自动评分/重试/应用。
返回后重读候选、计划和评分文件，变化或违规仅保存失败诊断，无proposal.json。
NO_CHANGE是有效结果，下游score_saved_proposal显式execute也直接跳过，不构造评分provider。
新增25项测试覆盖离线/失配/失败/并发变化/额度/不覆盖以及两个CLI到鉴权读回的完整链路；
浏览器夹具改为当前wording0.2，真实HTTP/SQLite读回通过（输出和评分均模拟，不冒充模型验收）。
真实medium revision15的第1场第3句计划已离线通过，见wording_plan_medium_scene1_line3_v0.2.json：
仅尝试改善“第1号档案室登记核对完了”的连读，原顺序和出现次数冻结，不扩写事实或删别句。
本轮0真实模型调用；没有新的真实措辞提案或质量提升结论。最终Python1278通过/16跳过，
专项25通过，隔离浏览器3通过，Ruff/Web lint/compileall/diffcheck通过。生产前端源码未改；
未提交推送，临时服务已停。报告A_SAVED_WORDING_ENTRY_2026-11-06.json。
下一步按已验证计划做一次限额真实措辞验收；NO_CHANGE即停止，有修改才用独立输出目录
做两份新评审和只读浏览器验收，不用旧评分证明提升、不自动采纳或覆盖原稿。

2026-11-06 原稿/提案分别评审闭环已接入：proposal_assessment重建相同原文/人物/规则
上下文，仅替换已验证的提案台词；完整报告包绑定candidate revision/hash及proposal hash，
两份报告分别复核输入hash/rubric/版本/逐句证据，拒绝调换、复用原稿或伪造复核标记。
实验GET /proposal读取已保存包，不调用模型；前端分开展示原稿/提案硬约束与分项评分，
FAIL/UNCERTAIN优先，无总分和自动应用。分别调用不等于独立裁判，也不是盲评试验。
score_saved_proposal默认离线，NO_CHANGE直接跳过；显式execute才允许2次评审/最多4次
HTTP（含修复），每次4096输出token；候选或提案变化、任一步失败都不保存完整包。
本轮0真实模型调用。真实medium提案仍NO_CHANGE；有修改提案+评分的HTTP/SQLite浏览器
链路已通过模拟模型夹具验收，不冒充真实模型改写验收或质量提升。源码冻结/失败/过期
测试已覆盖。最终Python1253通过/16跳过，新增专项28通过；Web319通过/26文件，常规
浏览器11通过、隔离浏览器3通过；Ruff/lint/build/diffcheck通过。隔离回归已加入CI配置，
尚未提交推送，不能称远端CI通过；临时服务已关闭。报告A_PROPOSAL_ASSESSMENT_2026-11-06.json。
下一步将当前wording0.2措辞提案接到保存候选的限额CLI（现有保存候选提案CLI仍仅标点），
再选择确有表达缺陷的真实台词做受控提案和分别评审；不强求改动、不扩大自动采纳权限。

2026-11-06 隔离提案只读对照已接入实验网页：GET /proposal重建当前保存候选输入，
严格核对原文/运行/revision/candidate hash及提案完整内容，支持pause0.1与wording0.2。
前端点击读取才请求，区分NO_PROPOSAL/NO_CHANGE/PROPOSED；逐句核对before、归属和
未改行，旧响应隔离。仅展示修改前后/理由/事实、否定、顺序、重复及意图复核提示，
没有应用按钮；修改后评分明确NOT_PROVIDED，不能挪用原稿评分。
真实medium的已保存pause提案NO_CHANGE完成浏览器读回，状态未变、写403、令牌未持久化；
证据dialogue-pause-proposal-20261106-01/browser-readback。PROPOSED展示目前仅单测覆盖，
不能声称真实改写稿已浏览器验收。全量Python1224通过/16跳过（最后新增测试前），
最终提案专项12通过；Web306通过/26文件，lint/build/Ruff通过。本轮0模型调用，
临时服务已关闭，未提交推送。下一步为修改后文本绑定独立评审，再做真实有修改提案
读回验证；仍不自动接受、覆盖或发布，不代表人工内容签收。

2026-11-06 措辞保护与反例验证完成：wording prompt0.2新增默认保护片段出现次数，
减少次数必须显式occurrence_overrides，拒绝未知片段/0/负数/bool/超过原次数/顺序冲突。
保护仅覆盖计划指定片段，不是通用重复检测或语义认证。原冗余fixture显式许可2→1，
旧0.1真实记录不改、不重新生成。测试覆盖同句有意义重复、默认拒删及显式例外。
新增anchors评分诊断（否定范围/动作顺序各原稿与反转稿），seed固定/标签隐藏/预期
调用前冻结。独立6请求额度实际4次9704token无repair，4份报告均命中预期：原稿PASS，
错误稿FAIL；人物维度均null。顺序错误稿自然度/节奏/表演仍4分，证明不能用高分抵消
硬约束失败；不是一般准确率认证。未改原剧本或自动应用。实验设计技能与来源已记录。
证据dialogue-anchor-diagnostic-20261106-01（含review.txt）；总结A_WORDING_GUARDRAILS_2026-11-06.json。
全量1213通过/16跳过，专项26通过，Ruff/diffcheck通过。前端未改，未提交推送。
下一步把隔离提案的原稿/修改后对照和硬约束复核接入只读展示，避免持续增加简单样例
替代实际功能集成；仍不开放高分自动接受或覆盖canonical。

2026-11-06 固定冗余样例措辞提案/同期评分完成：新增dialogue_wording隔离单行提案，
绑定input hash、精确before、单目标、按顺序保留指定片段，其他行/身份/顺序冻结。
这些只是机械保护，不是语义认证；测试明确展示“包含片段但否定其含义”仍可能通过，
因此无自动接受/发布。原pause-only模块未放宽。新增check_wording_trial默认dry-run。
试验使用原创合成冗余句，不是真实medium候选；seed20261106固定先proposal后original
同期评分，相同上下文/ID、隐藏标签/旧分数，同模型并非独立judge。一次提案后停止，
最多4请求实际3次5537token、无repair。提案为“先核对，再登记。不要拆文件袋。”，
模型自然度2→5/节奏2→5/情境3→5/表演3→5，人物均null、约束均PASS，未自动采纳。
评审reason误称人物维度未标不可评，原输入实际已标；原始错误解释保留，不视为事实。
这是单一人为冗余样例的模型意见，不是普遍提升/语义认证/人工签收。未改正式产物。
记录wording-trial-20261106-01；总结A_WORDING_TRIAL_2026-11-06.json，技能方法来源已记。
全量1205通过/16跳过；最终专项11通过、Ruff/diffcheck通过。未提交推送、前端未改。
下一步验证有意义重复、否定和先后顺序反例，再扩大措辞提案范围；不能自动应用高分。

2026-11-06 真实建议保真复核与隔离标点提案完成：逐条核对5维建议，不自动扩写个人
语气/核对范围；拒绝精简“核对完再登记”以免丢先后关系。只试验第1场第3句停顿。
新增dialogue_proposal纯模块及propose_saved_dialogue CLI：评分包先与当前DB绑定核验，
计划绑定input hash，只允许指定一行至多一个逗号/顿号/分号修改，其他字符/词语/
数字/问号/归属/顺序不变；原稿不改，提案非canonical、永远待复核、不自动发布。
这不是通用措辞改写器，标点检查也不认证语义。空edits明确NO_CHANGE，不能强求改动。
独立2请求额度实际1次deepseek-chat、7041报告token，返回空edits/NO_CHANGE，无repair。
记录dialogue-pause-proposal-20261106-01；原候选仍revision15/hash229c9013…不变。
未证明台词质量提升，不追加调用。实验设计技能用于预先固定原稿对照/目标/停止条件，
来源及完整复核记录A_DIALOGUE_SUGGESTION_REVIEW_2026-11-06.json；并非人工内容签收。
全量1192通过/16跳过（最后2测试前），最终专项16通过；Ruff/diffcheck通过。前端未改。
未提交推送。下一步另选存在明确表达缺陷的固定样例，定义允许的措辞修改及事实锁，
再做原稿/提案的同期盲评；不拿旧分数作提升证明，不自动使用剩余额度。

2026-11-06 真实保存候选首次评分读回完成：medium revision15第1场4句，独立2请求额度
实际1次deepseek-chat，7769输入+1717输出=9486报告token，无修复。产物/版本不改，
其余5场仍未评分。新增score_saved_chapter默认离线、显式execute、只读DB、单场输入
绑定、保存原始结构响应，回读确认候选未变才落评分包；不自动扩场/重试/改写/发布。
网页真实报告读回PASS：部分覆盖/理由建议一致/约束优先/写403/刷新令牌清空/保存状态
前后相等。截图及记录data/real_acceptance/saved-quality-20261106-01/browser-readback。
模型硬约束全PASS、分项4–5，但精简“核对完再登记”的建议可能损失动作顺序信息，
不能自动采用；人物5分仅局部意见，不等于人物声音或审美校准。未人工签收。
Python全量1177通过/16跳过（最后dry-run测试前）；Ruff/Web lint通过，网页源码未改。
本轮临时服务已关闭，未提交推送。报告A_SAVED_QUALITY_READBACK_2026-11-06.json。
下一步优先对真实报告建议做保真复核，再决定受控改写试验；不为凑齐评分自动评剩余5场。

2026-11-06 实验网页评分面板已接入ChapterWorkbench：点击读取已保存评分才发GET，
不调用模型、不改写、不发布。硬约束先于分项评分，null明确依据不足，建议均待人工复核，
无总分/自动应用按钮。展示前复核运行/原文/revision/产物/场景、版本、键、逐条引用、
覆盖及安全标志；完整hash重建仍由后端负责。未读、未评分、部分评分明确区分。
切换state/连接或卸载会abort且隔离旧响应；重读失败清空旧报告，不显示为当前结论。
Web全量295通过（25文件），lint/build通过；实验Playwright 2通过（真实HTTP/SQLite、
模型为显式FakeProvider），新增未评分读取前后全状态相等、模型调用次数不变断言。
后端专项31通过。构建仍有既有buffer externalization/大chunk提醒，测试有jsdom提醒。
未新增真实模型调用、未给medium生成评分、未提交推送。下一步限预算对实际保存候选
生成评分包并端到端读回；目前有报告展示由合成单测覆盖，浏览器实测为未评分路径。

2026-11-06 保存候选评分只读接口完成：独立实验GET /quality，显式注入quality_bundle，
按当前数据库原文/结构/候选重建评分输入，核验项目、运行、原文hash、revision、候选hash、
场景、prompt/rubric/input hash、逐条引用及报告派生标记。内存回放仅验证已保存结构，
不调用网络模型、不改数据库、不发布。旧版/跨运行/伪造引用/重复场景拒绝展示。
serve_chapter_readback新增--quality-bundle显式加载；未配置返回NOT_ASSESSED，部分报告
返回PARTIALLY_ASSESSED，不以缺少报告冒充通过。哈希绑定不是来源真实性或语义认证。
真实medium复验revision15/candidate hash229c9013…不变，6场未评分，0模型调用。
全量1172通过/16跳过；随后补两个边界测试，最终专项16通过。网页未改、未接评分面板，
未新增真实候选评分，未提交推送。下一步接实验网页只读面板并验收过期响应隔离，
再单独预算生成真实候选评分；诊断合成样例不能冒充实际候选报告。

2026-11-06 重复遗漏补验完成：只选原meaningful_repeat_changed，固定输入ID/预期不变，
单独2请求额度实际1次/2616报告token。旧8请求账本未重置，complex跨轮累计9请求。
模型遗漏判FAIL、人物一致性null。结合前5份已覆盖6个固定样例，但不是同一轮6/6，
更不是一般质量认证。补验context_fit仍给5及多项保持现状建议，与遗漏FAIL不协调，
所以硬约束优先、建议不可直接用。原始记录全部保留。
新增read_dialogue_diagnostic离线可读文本：核验manifest/input/rubric哈希、产物归属、
prompt/scope、维度键、逐行引用及覆盖；优先展示硬约束/无依据评分，附原文/人物/
规则/台词和未审建议。不合成总分，不自动改写。生成两份review-with-context.txt，
报告A_DIALOGUE_REPEAT_SUPPLEMENT_2026-11-06.json。尚未接生产网页或完成审美校准。
未提交推送。下一步把只读报告接入已保存候选的展示与复核流程，不自动应用建议。
本轮Python全量1158通过/16跳过，Ruff/diffcheck通过；生产前端未改未重跑。

2026-11-06 独立复杂评分诊断：新增3原创场景×原稿/受控错误6样例，固定seed/预期/
建议审阅重点，标签不进judge。首轮1请求报告ValueError未留结构响应，第二轮1请求
确认模型省略unassessable维度；新增安全错误分类/被拒结构报告留存，未放宽校验。
prompt0.1.2明确缺依据维度必须保留并填null，沿用原预算再6请求，5报告有效且预设
判断匹配，最后重复删除样例触发格式修复但累计8/8已满，在HTTP前拦截。累计19794
服务报告token，不加预算不刷调用。3次目录dialogue-complex-20261106-01/02/03均保留。
5份有效报告人物一致性均null；有意义重复建议保留，转述归属建议正确，但虚构号码
的表演建议仍可能润色错误内容，不允许自动应用。不是整套通过或审美校准完成。
报告A_DIALOGUE_COMPLEX_DIAGNOSTIC_2026-11-06.json。实验设计技能用于预设对照/隐藏
标签/区分独立场景与变体，来源已记入报告。全量1155通过/16跳过（最后错误码helper
前）；最终专项46通过。未提交推送、未改剧本/前端。下一步剩余样例需单独记录新预算，
同时推进可读评分报告和建议保真审阅，不自动接改写。

2026-11-06 评分scope真实复测完成：相同4样例/原预期，prompt0.1.1明确FULL_SCENE，
实际4/8请求、9148报告token，全stop无repair。遗漏关键句本轮FAIL，连同意图反转/
说话人互换及baseline3项均符合预设。但详细审阅发现两份人物一致性在明确缺资料
时仍给3分，意图反转样例有建议顺应错误指令，遗漏样例规则项与遗漏项判断不一致。
保留原结果，不以预设项通过宣称评分可靠；报告A_DIALOGUE_SCOPE_RETEST_2026-11-06.json。
新增报告prompt_version/evaluation_scope；调用方可显式声明unassessable_dimensions，
程序保留模型原分但列unsupported_score_dimensions并强制复核，不篡改模型意见。
suggestions_actionable=false，建议不自动应用。不能自动发现所有缺证据或判断建议安全。
新缺证据声明字段仅离线回归验证，未再次调用模型；专项42通过。下一步独立复杂
场景及建议保真核查，再考虑评分展示/用户确认改写。现有剧本未改，未提交推送。
本轮最终Python全量1152通过/16跳过，Ruff/diffcheck通过；未改前端，未重跑Web。

2026-11-06 台词评分真实诊断：同一原创场景4变体，预先固定expectations并seed打乱，
标签不进judge消息；最多8HTTP实际4次，8908报告token，全stop无repair。意图反转/
说话人互换判FAIL，baseline预设3项PASS；关键对白遗漏判UNCERTAIN而非预期FAIL，
原因是模型不能确定输入是否节选。不能改oracle刷通过；该结果仍需人工复核，未放行。
人物一致性4份均null，未伪造性格依据。报告A_DIALOGUE_DIAGNOSTIC_2026-11-06.json。
据此新增QualityInput.evaluation_scope（默认FULL_SCENE，可显式EXCERPT），评分prompt
升dialogue-quality-0.1.1，明确整场缺句不能以可能节选为由判不确定；rubric版本未变。
新scope尚未真实模型复测，不声称已解决分类偏差。修改前全量1148/16skip，修改后
专项39通过；下一步有界复测再扩展独立复杂场景/人工偏好，不算审美校准完成。
未改写、未发布候选，未提交推送。实验设计技能用于冻结预期/隐藏标签/避免伪重复，
方法来源已记入报告。生产API和页面未改。

2026-11-06 medium浏览器读回/导出验收通过：读取真实revision15的6场景/2角色本，
刷新清令牌后重连正常；剧本及两个角色本DOCX下载并核验OOXML全部文本/原文hash/
警告/未发布声明，完整JSON与保存候选深比较一致；写命令403、版本不变。只读服务
无Provider，零新增模型调用，临时8001/15174服务已关闭。文件在容量验收目录下
medium-browser-readback，报告A_CAPACITY_MEDIUM_READBACK_2026-11-06.json。
新增inspect_capacity_quality只读准备6场/24句真实评分输入，绑定原文/人物/产物及
输入hash；没有打分或改写，不等于评分校准完成。Web277测试通过、lint通过，Python
专项39通过；Windows Word排版和人工签收未做。未提交推送，下一步复杂样例及评分
校准，不能把重复登记样例当一般文学质量证明。

2026-11-06 medium受控重试完成：显式generation-8192实验配置，分析仍4096；生成
独立8请求并同时扣原24请求累计账本，旧账本不重置。使用7请求（含第4场一次QUOTE
纠正；不是SDK重试或JSON repair），76020服务报告token，全部stop。第一场4169输出
token超过原上限但完整返回。6场景/2角色本保存读回revision15，24句台词文本/顺序/
归属全匹配，validation passed，保留6warning/6info。累计22/24请求，无追加运行。
第2–6场各把23条登记概括为一段，保留23段引用和逐项核对/未开柜/未移动文件袋；
agent检查可作为重复动作压缩，第2场编号相等表达较概括，不宣称完整语义保真。
字面marker仅23/138，oracle仍REVIEW_REQUIRED，未改判据刷通过。报告
A_CAPACITY_MEDIUM_RETRY_2026-11-06.json；旧失败证据保留。Python1141通过/16跳过，
Ruff/diffcheck通过；前端未改未重跑。未发布、未提交推送，生产限制未变。
下一步将已保存中档候选纳入阅读/导出验收，再推进更复杂文本和台词评分校准。

2026-11-06 medium容量验收：13006字符/6章全部完成真实分析及agent显式接受，24句
台词顺序/文本/归属匹配；第5章局部人物ID颠倒，经显式交叉映射复用全局人物。
生成在第3场失败：前两场输出3133/1480 token，第三场4096且finish_reason=length，
Provider记录LLMOutputTruncatedError。这是输出预算不足，不是已证实输入上下文不足。
累计15/24请求（分析12、生成3），未追加预算或重试。revision14重新读回无完整候选，
没有半套新产物发布。历史错误码仍VS1B_PROVIDER_FAILED，后续调用新增更精确的
VS1B_OUTPUT_TRUNCATED分类，保留停止/不自动修复/不泄露原始输出语义。
报告A_CAPACITY_MEDIUM_GENERATION_2026-11-06.json。下一步阶段化输出预算和有界重试
设计；当前不支持逐场持久恢复，重试会重做全部场景。中档完整生成未通过，大档未测。
以下按时间保留阶段记录，早期“中档未调用”等描述不代表最新状态。
本轮最终Python全量1136 passed /16 skipped；Ruff/diffcheck通过。前端未修改/重跑。
新增截断分类、单场/多场失败无部分候选与不自动重试回归。未提交推送。

2026-11-06 small容量档完整生成完成：3278字符/两章，逐章agent核对后显式接受并
复用人物，生成2场景/2角色本，revision6保存读回。新增4请求，连同首章累计6请求/
42127服务报告token；两个ADAPT输出1259/3452 token，均stop，4096输出上限未截断，
无重试/repair。八句台词顺序/文本/说话人全匹配，自动验证passed（2warning/2info）。
第一章17条登记被一个COMPRESS块概括，引用全部17原文段，保留编号对应/逐项记录/
未开柜/未动文件袋事实；第二章逐条保留。固定字面标记覆盖17/34，因此离线oracle
仍返回REVIEW_REQUIRED，不能把它改成自动通过。agent按现有允许压缩规则核对后认为
该重复样例的压缩可接受，不等于用户签收或一般语义保真。未修改候选、未刷调用。
新增evaluate_capacity_candidate只读评估；续跑CLI可显式指定容量档，按档独立预算及
证据名。报告A_CAPACITY_SMALL_GENERATION_2026-11-06.json；未发布、未提交推送。
下一步中档受限验证，继续区分传输完成、字面覆盖与可接受压缩；不取消生产限制。

2026-11-06 容量阶梯第一阶段：新增确定性自编登记核对样例（含模板重复，不代表文学
复杂度），3278/13006/32353字符，2/6/12章；实验入参验证、无损SQLite保存读回全通过。
最小档第一章1638字符真实deepseek-chat分析2请求/9172报告token、累计Provider延迟
6660ms；4句台词的顺序/文本/说话人oracle通过，无待审ID，但尚未显式接受本章。
未运行最小档第二章和生成，未调用中/大档模型，不声称已支持3万字完整生成。
正式入口仍12000汉字/单章；实验默认每章6000字符，超长单章不自动切分。容量检查
报告已区分生产限制与实验路径，并修正“跨章上下文未实现”的过时说明。
报告notes/reviews/A_CAPACITY_LADDER_2026-11-06.json，详细数据在本地忽略目录
data/real_acceptance/capacity-ladder-20261106-01。下一步完成最小档两章生成及输出预算
验收后再扩大，不直接跳到中/大档。未改生产限制、未提交推送。
本轮新增/相关容量测试16通过，Ruff/diffcheck通过；未重跑全量或前端（前端未改）。

2026-11-06 两章真实模型端到端工程验收通过：沿用157字符自编原文，在原运行续跑，
agent逐章核对后显式人物映射（不是用户最终内容签收），第二章复用第一章两个人物。
新4请求，连同原首章累计6请求/服务报告18250token，无repair；两场景/两角色本候选
保存至revision6，新store读回通过。预算续跑8请求只用4，不追加重试，不宣称实际账单。
报告passed，保留2warning/2info（顺序部分覆盖及范围限制）。只读无Provider服务的
真实浏览器验收：刷新重输token、剧本/两个角色本Word下载、完整JSON一致；写请求403。
服务已关闭，导出文件在data/real_acceptance/chapter-real-model-20261106-01/browser-readback。
结构/四句台词归属、文件袋转移及保持封口已由agent核对；非长文能力或质量评分证明。
证据汇总notes/reviews/A_TWO_CHAPTER_REAL_ACCEPTANCE_2026-11-06.json。专项23测试及
Ruff/diffcheck通过；本轮未改业务服务，未重复全量测试。未提交推送，未正式发布。
下一步按原顺序做阶梯式长文本容量验收，再评分校准；Word实际Windows排版仍未验收。

2026-11-06 候选阅读/导出推进：工作台增加可读剧本、按角色选择的角色本及完整
校验提示；下载当前范围原生DOCX及完整候选JSON。独立实验导出，不伪造生产
COMPLETED状态或发布。保留运行/原文SHA256/检查点版本/源产物/警告/未发布声明。
客户端校验结果归属、角色本完整和台词一致；错误/缺失候选不能展示导出。切换运行
或卸载取消过期异步下载；复用已有安全文件名下载工具。模型费用/服务器状态不变。
浏览器两章链路已覆盖生成后刷新读回、剧本和角色本Word下载、JSON下载，并检查
真实OOXML及模型调用仍6次（固定Provider）。未新增付费调用。下一步两章真实模型
端到端验收；不声称Windows Word实际排版或人工内容签收已通过。尚未提交推送。
本轮验收Web277通过（24文件）、浏览器2通过（13.0s，含实际DOCX/JSON下载）、
默认及实验开启build/lint/diffcheck通过。后端未改，本轮未重复Python全量。

2026-11-06 第二阶段推进：多章生成候选已接入generate命令、实验HTTP及工作台。
检查点v3保存生成绑定和完整结果，读取重建计划并重新校验原文归属、场景顺序、
角色本和报告；兼容v1/v2。候选与命令完成同事务，失败不存部分剧本，取消可读回，
显式重试重新生成所有场景；成功禁止重生成，同请求重放不再调用。事务失败回滚
候选并保留占用，禁止自动补调。仍不正式发布，不支持逐场断点恢复。
浏览器真实HTTP/SQLite两章分析复核→生成→刷新读回通过（固定Provider，6调用）；
新输出当前为JSON核对，不是正式阅读/Word导出闭环。下一项是可读结果视图与导出，
然后才做两章真实模型端到端验收。本轮无新增付费调用，未提交推送。
验证：全量Python1114 passed/16 skipped；随后新增事务回滚测试，生成存储专项10通过；
Web267通过，浏览器2通过（含生成刷新读回），build/Ruff/diffcheck通过。

2026-11-06 真实模型已接通（本条优先于下方历史状态）：新增独立loopback启动器
serve_chapter_experiment.py和默认dry-run的check_chapter_real_model.py。使用已有环境密钥，
自编两章原文只分析第一章，真实deepseek-chat请求2次（EXTRACT_STRUCTURE、ATTRIBUTE_DIALOGUE），
合计服务报告4609 token，无repair。SQLite新store读回一致、幂等重放不再调用通过。
证据在data/real_acceptance/chapter-real-model-20261106-01/{summary,result}.json（本地忽略目录）。
停在WAITING_REVIEW，pending_review_ids为空，仍需显式人物映射/章节签收；未自动接受。
新增持久请求预算：发送前原子预留，SDK重试关闭，repair/失败/取消占额度，重启不重置；
最多4请求、40000输入字符/请求、4096输出token/请求，不声称货币费用上限。
真实分析接入完成，不等于两章生成/长文容量/评分校准已完成。生成候选保存读取及
HTTP/UI接入仍是下一项。无生产限制变更、无正式发布、无提交推送。
本轮验证：Python全量通过（1105 passed /16 skipped），新增预算/CLI测试11通过；
改动文件Ruff、git diff --check通过。未修改前端，本轮未重跑Web/浏览器套件。

可写实验章节工作台（2026-11-05）：新增 ChapterWorkbench，先读保存状态+诊断并比对
版本/无占用，再允许显式分析。每次模型命令需费用确认，失败需显式retry；可逐项
结构确认、别名归属、台词确认/说话人改派及人物新建/复用。未审项/未知实体阻挡，
同名不自动映射，多对一拒绝；不自动连续调用。响应不确定/冲突清除可操作快照，
要求重新读取。GET实验运行带source_spans供原文核对，令牌/未提交选择不写storage。
真实浏览器→HTTP→SQLite两章流程已跑通，刷新页面后保留已保存进度，最终一个
复用角色/两个场景；固定fake Provider，无付费调用，尚无剧本生成发布UI。
本轮只启动隔离测试服务，非生产部署。全批仍未提交推送；下一步结果候选保存/读取。
验收：Python1094 passed /16 skipped（44.35s），Web266（36.62s，新增9项交互测试），
独立真实HTTP/SQLite浏览器2通过（9.6s：两章完整复核和第二客户端版本冲突），
默认关闭的正式浏览器回归11通过（31.9s），Ruff/lint/默认及实验开启build/compileall/
diffcheck通过。真实后端联调已完成，但模型输出仍为固定fixture，无真实质量结论。
已更新阶段报告 workbench_acceptance；其他旧计数和限制保留为历史。

按课程目标收敛推进（2026-11-05，当前结论优先于下方历史记录）：先统一验收，再接
多章操作闭环，再做有预算真实容量验收，最后校准评分/人工接受改写；不再优先增加
运维细节。本轮集中校正 README 的过时边界描述，补严格整数字符预算、候选源产物
归属检查、全局片段 ID 防御；测试确认已有 SourceSpan 模型本来就拒绝跨章伪造 ID，
不是原先允许非法 ID 穿透。新增6项边界用例。
开始多章操作第一段：实验 PUT source-text 复用 parse_text 解析，原文来源稳定，
保存与请求去重沿用 store。页面支持显式粘贴导入、回填摘要、读取；超限拒绝、不截断、
不覆盖已有运行、不自动调用模型。响应不确定时同页同输入保留请求 ID；刷新后需核对。
分析/复核/生成/发布的可写页面尚未接好，不把原文导入称为完整闭环。未进行真实付费
模型调用、未改生产上传限制，全批仍未提交推送；阶段PR材料/实际提交尚未完成。
当前全量 Python 1094 passed /16 skipped（48.96s）、Web257通过（46.37s）、开启
实验开关的浏览器11通过（34.2s），包括导入回填/无自动模型请求/刷新清令牌；浏览器
拦截模拟接口，不是真实后端联调。默认及开启实验构建、lint/Ruff/compileall/pipcheck/
diffcheck通过。保留既有Starlette/AnyIO、jsdom/AntD、docx buffer/chunk警告。
阶段证据追加到 reviews/A_CAPACITY_QUALITY_FOUNDATION_2026-11-05.json 的
latest_consolidation，旧验收/哈希保留为历史，不覆盖后续增量。

实验前端首期（2026-11-05）：新增 ChapterExperiment 只读诊断页与独立 transport。
进程环境 VITE_CHAPTER_EXPERIMENT=true 时注册 /chapter-experiment，Vite 开发代理
到127.0.0.1:8001；默认关闭、正式菜单不变。令牌页面内存保存，不写 URL/storage，
拒绝重定向；校验响应项目/运行/原文绑定，不读取正式 mock，不自动重试或轮询。
页面明确分析完成不等于剧本生成，CLAIMED 不代表 worker 活着；不能写入、生成、
复核或解除占用。下一步是可写实验工作台交互，不应宣称前端闭环已完成。
没有启动真实服务或模型调用，当前全部变更仍未提交推送。
验收：新增8项前端测试，全量Web254通过（39.67s）；CI模式原有浏览器10通过
（32.9s）；lint、默认关闭构建及开启实验开关构建均通过，diff check通过。
实验页用组件/fetch模拟测试，浏览器10项覆盖正式流程，不代表真实实验后端联调。
保留既有jsdom/AntD警告、docx buffer externalization与chunk大小提示，未改依赖。
本轮未改Python实现，未重跑Python全量。

隔离实验 HTTP 增量（2026-11-05）：chapter_experiment.py 提供独立 FastAPI 工厂，
默认 disabled，不挂到 production main。启用需独立 store + 至少32字符 ASCII 共享
token，所有端点校验 X-Chapter-Token；模型命令仅用显式注入的 Provider。初始化/
读取/诊断/五种分析复核命令可用，无生成、发布、人工解除占用 HTTP 接口。
命令参数按动作严格校验，冲突409、未配置模型503；200 回执仍须检查 status。
共享令牌不是多用户权限或公开部署方案，只建议回环地址；没有后台执行/前端接入。
生产 main/OpenAPI/上传限制不变，未启动服务、未真实调用模型、未提交推送。
验收：Python 全量1084 passed / 16 skipped（43.07s），之后新增两章逐步重建 app/store
验收用例并重跑接口12项全部通过。使用 fake Provider：两章显式复用同一角色、每步
从数据库恢复、台词复核保留、共4次模型调用，仍不允许发布。不是实际进程重启或真实
长文质量验收。Ruff/compileall/diff check 通过；未改/重跑 Web，1条既有弃用警告。
下一步统一实验接口的前端适配与操作反馈；真实模型容量和评分校准仍待独立验收。

占用诊断/受约束中断恢复（2026-11-05）：新增 diagnose 与只读 CLI
scripts/inspect_chapter_execution.py，SQLite mode=ro，不创建缺失数据库、不迁移表，
不输出原文/执行 token。CLAIMED 不等于 worker 存活，liveness 恒为 UNKNOWN。
内部 recover_interrupted 绑定源文本与最新诊断指纹，要求操作员/原因、已停止旧执行
及接受调用结果未知的显式声明；程序不能验证这些声明，不能直接暴露为未鉴权 HTTP。
事务保留最后检查点、递增版本、标记原命令 INTERRUPTED、使旧 token 失效，并记录
恢复回执。相同恢复请求重放不回滚，旧 worker 即便带新版本也不可提交。无自动调用/
发布/重试，不保证外部调用未计费。未操作实际运行，只使用临时测试库。
下一步评估实验 API 的隔离开关和错误响应契约；生产多章上传限制仍不修改。
验收新增13项，Python 全量1073 passed / 16 skipped（49.07s），Ruff/compileall/
diff check 通过；1条既有弃用警告。未修改/重跑 Web，无真实模型调用，未提交推送。

命令互斥/自动保存增量（2026-11-05）：ChapterRuntime 支持显式 analyze/continue/
review_structure/review_dialogue/accept。SQLite 持久 claim + 每运行唯一执行约束，
执行期拒绝并发命令和直接 save，模型调用期间不持有写事务。完成后检查点与请求
结果原子提交；成功/可处理失败可按相同请求重放历史结果，无额外 Provider 调用。
取消保存后传播，硬退出/未知异常/提交失败保留占用；没有过期抢占或自动重调。
尚无人工解除占用工具，因此此情况仍需操作员核对，不应删除行后盲重试。
自动保存仅命令入口生效，原 session/store 仍是显式保存 API；不保证模型恰好一次。
未接 HTTP/生产数据库/前端/生成发布，未改上传限制，无真实调用，未提交推送。
下一步先提供只读占用诊断与受约束的中断恢复，再评估实验 HTTP 接入。
新增9项 runtime 测试通过，Python 全量1060 passed / 16 skipped（40.89s）；
Ruff/compileall/diff check 通过。未改 Web，未重跑 Web；保留1条已有弃用警告。
故障注入证明完成事务失败会同时回滚检查点更新与请求结果，保留 RUNNING 占用。

待复核恢复增量（2026-11-05）：v2 检查点支持结构/台词待复核、确认后待继续和归属
失败。保存复核前基线，恢复用现有复核函数重放决定，再比较完整候选快照；校验运行/
项目/源产物、本章原文、规范化结果和待复核列表。未复核内容仍阻挡接受，结构确认
不能跳过归属；恢复不调用模型，归属失败恢复后显式 retry 不重复抽取。兼容 v1。
本轮不接 API：还需明确请求事务与执行占用、自动保存边界，以及生成阶段的恢复策略；
SQLite CAS 只防保存覆盖，不是运行互斥锁。运行中/生成阶段仍不可保存，未保存工作
会丢失。无真实模型调用，全批仍本地未提交；以下旧限制/验收按各自历史阶段理解。
本轮新增11项（保存恢复共20项），全量 Python 1051 passed / 16 skipped（42.01s）；
Ruff、compileall、diff check 通过。有1条已有 Starlette/AnyIO 弃用警告。
未修改 Web，本轮未重跑 Web；并发保存测试验证两个相同版本写入只有一个成功。

章节边界持久化增量（2026-11-05）：实验协调器新增 checkpoint/from_checkpoint，
ChapterCheckpointStore 显式保存独立 SQLite 文件。恢复重新验证已接受候选并重建
身份映射，保留复核/尝试/上下文回执，失败不自动重试；CAS 与请求 ID 保护保存操作。
当前仅支持无候选、非运行中、未尝试生成的章节边界；未完成复核和生成恢复尚不支持。
未保存工作会丢失，未接生产数据库/API/页面，无真实模型调用，未提交推送。
校验和防意外损坏而非认证，保存文件含原文。下方旧验收是历史快照。
本轮新增9项测试，章节/上下文/保存合计45项通过；无 PYTHONPATH 全量 Python
1040 passed / 16 skipped（43.83s），全仓 Ruff、git diff --check 通过。
有1条现有 Starlette/AnyIO 弃用警告；未改 Web，本轮未重跑 Web。

跨章上下文增量（2026-11-05）：新增 chapter_context.py，实验协调器自第二章开始
向 EXTRACT_STRUCTURE/ATTRIBUTE_DIALOGUE 注入已接受前章的有界原文背景。默认
完整 JSON <=4000 字符，按近期原文整段选择，省略项显式计数；不使用模型摘要/
traits 作为事实，没有依据的角色条目不进入背景。背景置于 user 数据，system
明确背景不得成为本章证据/指令，规范化仍只接收本章 spans，因此旧引用输出被拒绝。
首次抽取、复核后继续和显式重试均记录 context hash / chars / 实际复合 prompt
版本；底层调用带 +chapter-context@v0.1，基础 VS1A trace 需与 context_receipts
一起解释。11 个新增测试通过，章节+上下文共36项。未调用真实模型，未接生产 API。
最终无 PYTHONPATH 的全量 Python 1031 passed / 16 skipped，Ruff/compileall/
pip check/diff check 通过。未改 Web，本轮未重跑 Web 验收；全批仍本地未提交。
此增量解决有限原文背景传递，不是完整跨章剧情/因果记忆；API、持久化、页面和
真实质量校准仍待做。下文报告/验收是此前快照，不覆盖本增量。

独立复验（2026-11-05）：当前实验性基础阶段验收通过，无新增阻断发现，未修改实现。
重新执行无 PYTHONPATH 的 Python 全量：1020 passed / 16 skipped；Web 单测 246、
CI 模式浏览器 10 passed（35.1s）；lint/build/OpenAPI 无差异/Ruff/compileall/
pip check/diff check 及容量 CLI 通过，npm audit 为 8 moderate、0 high/critical。
报告 acceptance_recheck 中记录实现 SHA256。允许按“实验性基础能力”整理 PR，
不允许据此开放生产多章或声称实测台词提升。未提交推送，远端 CI 尚未确认。

连续开发阶段验收（2026-11-05，覆盖下方下一步）：已实现隔离的
ChapterAnalysisSession → 显式人物映射 → 多场 ADAPT/DERIVE/VERIFY → 单场只读评分
输入适配。25 项章节测试验证两章共用角色、同名不同人、局部编号变更、原文引用、
陈旧映射/多对一拒绝、确认后仅继续 ATTRIBUTE、台词复核、失败保留、取消/并发阻挡，
以及第二场失败无部分候选、成功汇总全局角色本。使用 fake Provider，不是容量实测。
最终清除 PYTHONPATH 后 Python 1020 passed / 16 skipped；Web 单测 246、CI 模式
e2e 10 passed；lint/build/OpenAPI 无差异/Ruff/compileall/pip check/diff check 通过。
npm audit high 门槛通过，当前 8 moderate、0 high/critical；未修改依赖锁文件。
本阶段新增代码全部仍本地未提交，不调用真实模型、不修改数据库或生产上传限制。
操作接口与边界见 README 容量实验小节；完整阶段记录见
reviews/A_CAPACITY_QUALITY_FOUNDATION_2026-11-05.json。
下一阶段是跨章剧情上下文与持久化/API 接入，不是重复造人物 ID 映射。注意：当前
身份决定必须明确，复用不自动覆盖角色资料；未知实体仍阻挡；章内超预算拒绝。
进度只在内存、没有重启恢复、没有前端；生成失败重试从首场开始。真实容量/评分
质量仍未验证，rubric 未人工校准，禁止声称老师的两个问题已经完整解决。

只读台词评分增量（2026-11-05）：packages/agent/dialogue_quality.py 已提供实验性
assess_dialogue(provider, request, rubric=...)，显式注入 Provider，不默认联网。
严格校验五维评分/五条约束、分数类型、逐字引用、未知 ID、全台词引用覆盖；无效
输入在模型调用前拒绝，无效输出不形成报告，Provider 失败向上传播。不改写、不落库、
不发布，评分绑定运行/产物/场景及输入、rubric SHA256。高分不能覆盖 FAIL/UNCERTAIN，
缺上下文可 null，所有报告自动发布许可恒 false。评分是模型意见，不是语义认证；
引用存在也不证明理由正确。17 个 fake Provider 测试通过，加容量预检共 22 项。
清除 PYTHONPATH 后全量 Python 995 passed / 16 skipped；全仓 Ruff、diff check 通过。
本轮未改 Web，未重跑 Web CI。尚未提交推送。
目前未接 API/前端，未做真实模型评分或人工校准，不能宣称台词质量已提升。
跨章核查发现 _materialize_characters 每章从 raw_index+1 创建项目人物 ID；直接
循环单章分析会有身份碰撞风险。下一步须独立项目级人物登记、章节局部 ID 映射、
同名/别名冲突显式复核，不以同名自动合并；随后才能解除 runtime 单章限制。

新阶段授权（2026-11-05，覆盖旧不扩展多章节的计划限制）：用户决定由 A/Codex
集中开发容量扩展与台词评分，组员负责样例、人工盲评和独立验收。先测量、再分章
编排，评分先只读；未授权自动润色或无预算的大批真实模型实验。
代码核查：上传默认 MAX_SOURCE_HANZI=12000，analysis_runner 明确拒绝多章，
因此仅调高上传上限不能解决容量。新增 scripts/inspect_source_capacity.py 离线
预检，按章/完整段落规划字符预算批次，保留每个 SourceSpan 一次，超长段落明确
标记不截断。批次不是场景、字符不是 token、不代表模型能处理；尚未接入生产编排。
新增 notes/fixtures/dialogue_quality_rubric_v0.1.json：五维评分锚点、不可抵消的
保真约束、证据要求、缺上下文 null、只评分不改写；DRAFT_NOT_CALIBRATED。
本轮容量定向测试 5 passed、Ruff 通过；未调用模型、未运行人工盲评、未开放多章。
下一步：章节分析结果的稳定人物 ID/跨章别名复核与可恢复逐章执行设计；评分输出
结构校验及只读评分器。保持当前复核和发布门禁，不拿规划脚本冒充容量扩展完成。

CI 故障修复（2026-11-04，覆盖此前“可提交”的验收范围）：用户提供日志确认 Python
7 个失败均为直接运行 serve_real_acceptance.py 时找不到 scripts；本地 PYTHONPATH=.
曾掩盖此问题。入口现基于 __file__ 加入仓库根目录，子进程测试显式移除 PYTHONPATH。
Web 两个失败为过时测试：旧 Word HTML .doc 选项及旧结构空态文案。已同步原生 DOCX，
检查真实 ZIP 中的正文、运行标识和警告，并补角色本 DOCX；空态保持无写入断言。
最终本地回归：env -u PYTHONPATH python -m pytest 为 973 passed / 16 skipped；
Web 单测 246 passed，CI=1 npm run e2e 为 10 passed（30.2s，无重试通过）；lint/build、
OpenAPI 再生成无差异、Ruff、compileall、pip check、diff check 全通过。
npm audit --audit-level=high 返回 0，但保留 18 moderate、0 high/critical，不等于无漏洞。
使用现有依赖环境，未重建 GitHub runner；最新修复后的远端 CI 尚未确认。未合并。
此前定向真实浏览器读回不覆盖普通 e2e；今后提交前需执行完整 CI 检查项，不设置
PYTHONPATH 掩盖入口问题。历史失败报告不改写，已合并 PR 的旧红叉也不会被新提交抹掉。

发布状态（2026-11-04，覆盖下文未提交描述）：功能与验收变更已提交为 693c0c9，
已通过 SSH 推送至 origin/codex/a-mainline-real-acceptance-20261104。推送前 fetch
确认 main 仍为 5874800。未合并。GitHub API 连接器账号为 authurlord，访问正式
仓库返回 404；本机 gh 未登录。因此尚未创建 PR，也无法确认远端 CI。
用户可打开 https://github.com/Thereleaves/Novel-to-Screenplay-Agent/pull/new/codex/a-mainline-real-acceptance-20261104
选择 base=main，head=codex/a-mainline-real-acceptance-20261104；PR 标题和正文内容
见 reviews/A_PRECOMMIT_REVIEW_2026-11-04.json 的 pr_draft 字段。创建后检查 Python/Web
两项 CI；本地回归通过不等于远端检查通过。历史验收报告保留当时未提交状态，不改写。

提交前复审（2026-11-04，优先于下文）：补齐离线评测的同运行状态/快照绑定，
并拒绝结构复核后 continue 偷换角色或场景的证据，新增 5 个反例测试。
最新全量 Python 973 passed / 16 skipped；定向 68 passed；Ruff、diff check、
Web lint/build 通过。历史 11/11、四场长文本及真实别名结果在更严格检查下仍 PASS。
本次无新增模型调用，未改历史证据。审阅结论及 PR 草案字段见
reviews/A_PRECOMMIT_REVIEW_2026-11-04.json。当前仍本地未提交、未推送、未创建 PR。
下一步发布本批分支、创建 PR 并检查远端 CI；本地通过不代表远端 CI 已通过。

结构复核真实验收增量（2026-11-04）：新增 shared_shopkeeper / uncertain_hour
两份冻结原创样例。首次均 APIConnectionError，未产生模型候选；连通检查恢复后各
独立重试一次，保留原失败。shared_shopkeeper 真实触发 ALIAS_CONFLICT，固定作者
选择林澈为“掌柜”归属；保存无模型调用，旧版本/重复编号防护通过，显式 continue
仅 ATTRIBUTE_DIALOGUE，随后生成剧本和两本角色本，原文与置信度未改。
真实结果经 Chromium 首页重入、刷新、角色本和原生 Word 下载通过，GET only。
uncertain_hour 保留 UNKNOWN 时段，但场景 confidence=0.9，未触发低置信度复核；
记为 NOT_TRIGGERED，未改分数、未重复抽样、未为此生成剧本。该确认路径仍仅有
fake Provider/API/UI 覆盖，不是产品失败，也不能写成真实模型验收通过。
验收脚本新增 structure-review / structure-continue，离线复评支持带回执的分阶段
证据，并将尚未继续的结构复核记为 INCOMPLETE。全量 Python 968/16 skipped，
Ruff、Web lint/build、历史 11/11 基线通过。此次 7 条调用记录（含 2 条连接失败），
报告 12948 tokens，实际账单未查询；临时只读服务已关闭。详见
reviews/A_STRUCTURE_REVIEW_REAL_ACCEPTANCE_2026-11-04.json。当前分支两批修改均未提交。

最新验收增量（2026-11-04，当前开发分支尚未提交）：新鲜双场真实链路及浏览器
结果重入通过。真实歧义样例暴露纯说话人不确定被错报 ENTITY_UNSURE 的前置阻挡，
结构提示词明确职责后，UNKNOWN 台词复核、预设作者改派、继续生成通过。
新增冻结 tide_ledger：3029 汉字、4 场、8 条对白、2 名角色。v0.1.2 首次误拆 9 场，
v0.1.3 仍为 5 场；v0.1.4 补离场收尾反例和相邻边界自查后，分析、生成、角色本、
证据与顺序检查及四场浏览器读回通过。原文/oracle 未为迎合输出修改，失败全部保留。
真实别名归属/低置信度结构确认仍未获得新模型验收；台词复核不等于结构复核验收。
Python 961 passed / 16 skipped，最终定向 161 passed；历史 11/11 基线、Ruff、
Web lint/build 通过。37 条逻辑调用记录，122017 tokens，实际账单未查询。
详细证据、各次提示词版本及覆盖限制见 reviews/A_MAINLINE_REAL_ACCEPTANCE_2026-11-04.json。
下一步先审阅这批提示词变更与真实验收，再补真实结构级复核覆盖；不扩展演示包装。

当前主线状态（2026-11-04，覆盖下文历史状态）：PR #50 已合并，origin/main
为 5874800，包含 0cbef18 的结构复核、项目重入、原生 DOCX 与固定样本评测。
本地全量验收与导出增量验收已完成；用户提供的优化版截图显示中文正文及附录正常。
Windows 打印分页尚未实测；独立人工内容签收为可选确认，不作为提交 PR 的硬门槛。
新阶段从主线创建 codex/a-mainline-real-acceptance-20261104：先做当前代码真实模型
端到端验收，再补较长单章节真实样例，依据结果修复实际阻断。历史 11/11 基线不能
作为当前代码新模型验收；结构复核 fake Provider 证据不能冒充真实歧义触发。
继续暂停演示包装、多章节记忆及生产级断点恢复。远端 CI 状态本轮未独立查询。

当前增量（2026-11-03，覆盖下文旧 next action）：用户要求先补功能，演示包装延期。
首页状态/精确运行重入已实现并通过真实已保存双场结果的只读浏览器验收。
角色/别名复核最小闭环已接入：EXTRACT 后暂停 → 保存原始候选及规范结构 → 版本化
别名归属/低置信度确认 → 显式继续 ATTRIBUTE_DIALOGUE → 既有台词复核/ADAPT 发布。
接受接口不调用模型，复用决定编号内容不同时拒绝；原子保存、CAS、旧版本、损坏/跨运行
绑定和失败无新产物已覆盖。浏览器两条链（别名/低置信度）已通过，使用 fake Provider，
不是本功能的真实模型质量验收。未知实体、新增角色、规范名合并仍明确阻挡，不冒称支持。
无结果提示已区分未选择运行、待复核、执行中及失败，不再以“功能未接通”解释缺产物。
修改仍在当前开发分支本地，未合并 main。原生 DOCX 剧本/角色本下载及固定样本离线
评测入口已扩展为分析及生成的完整离线复评，保留来源指纹、失败及缺失覆盖。
已冻结 30 次历史尝试清单并保存完整审计：16 次完整通过、5 次 FAIL（2 次分析不符、
3 次旧生成结果被当前源顺序规则拒绝）、1 次分析失败、1 次生成失败、1 次未生成、
6 次证据无效。旧失败均保留，不代表最新代码发生相同回归。
另明确选定每个样本的一份历史验收结果；浏览器用 SQLite mode=ro 导出独立新快照，
原始 DB/文件哈希及与已有 browser readback 的精确一致性均通过，未覆写旧证据。
该复评基线 11/11 完整通过，0 新模型调用；附 A Agent 的逐项内容阅读，尚无人工签收。
内容呈现仍有冗余说话提示、文学式 ACTION/内心话的已知限制。下一步人工内容签收及
Windows Office 排版验收；演示包装仍延期。证据与重放清单见 README 的固定样本评测节，
及 reviews/A_FIXED_SAMPLE_{EVALUATION,BASELINE,CONTENT_REVIEW}_2026-11-03.json。
本批回归：Python 960 passed / 16 skipped（评测专项 23 项），Ruff/diff check 通过；
复核两份报告的输入哈希及原始浏览器库/文件均未变化。Web 无改动未重跑。
上一批回归：Python 941 passed / 16 skipped，Web 244 passed，开发/构建版各 2 条 Chromium
剧本/角色本 DOCX 下载通过；详见 reviews/A_NATIVE_DOCX_FIXED_EVALUATION_2026-11-03.json。

用户目标更新（2026-11-03）：期末课程展示，不以生产级产品为目标。暂停私有候选
持久化/断点续跑等深化；优先功能闭环、页面包装、样例与预生成备份、讲解材料。
本轮新增展示指南、首页流程、双场样例入口；移出未实现操作，明示能力边界；修复
前端短样例被旧 300 字门槛阻挡。README 新增组员可执行的展示流程与 PPT 素材要点。
下一优先级是首页恢复既有运行/结果、预生成素材包和 Windows 彩排，而不是 journal。
项目列表仍可能显示旧草稿状态，现阶段使用完整 ?run= 链接读回成果；尚未修复。
本轮回归：Python 905 passed / 16 skipped，Web 226 passed，lint/build/Ruff/diff check
通过。Linux Chromium 只读展示预演通过，无新模型调用，临时服务已停止；远端 CI 未核验。

最新增量（2026-11-03）：新增 10512 汉字/12 场/24 条重复台词的真实上传集成矩阵，
fake Provider 验证 8 种成功/后场失败/复核/取消/聚合/最终文件回滚边界。无生产缺陷发现，
没有真实模型长文本质量结论。已完成私有候选 journal + 显式新续跑任务的设计，尚未实现；
下一批先做私有候选持久化及崩溃边界，不开放自动续跑。详情见本轮 JSON 验收与设计契约。
全量 Python 904 passed / 16 skipped，Ruff/diff check 通过；Web 未改未重跑，远端 CI 未核验。

上一增量（2026-11-03）：每场 VERIFY 后持久化进度并 CAS 推进自有 claim，统一发布前
最多 95%；失败/取消保留进度，不发布半套结果。新增默认只读的孤立 ADAPT/RUNNING
收尾工具：确认全部 worker 停机 + 精确 checkpoint SHA 后显式 FAILED，拒绝旧任务
覆盖，不自动重试或删除产物。操作契约见 contracts/interrupted_run_operations_v0.1.json。
尚无持久候选断点续跑/自动存活检测；本轮只用测试库与 fake Provider，无真实模型调用。
Python 896 passed / 16 skipped，Ruff/compileall/diff check 通过。Web 未改未重跑，远端 CI
未核验；下一步扩充长输入/多场失败边界，并设计持久候选后再考虑断点续跑。

上一增量（2026-11-03）：首个冻结双场原创样例已通过真实模型上传链路及 Linux Chromium
只读验收（切场、刷新、完整 JSON 导出、跨场角色本）；5 次逻辑调用、零 repair，18 块、
2 本角色本，报告保留 2 WARNING + 2 INFO。见 reviews/A_MULTI_SCENE_REAL_ACCEPTANCE_2026-11-03.json。
尚不证明自然长章质量；逐场进度、强杀恢复、Windows 多场验收仍未完成。没有合并 main。
最终回归 Python 883 passed / 16 skipped，Web 224 passed；lint/build/Ruff/compileall/diff check
通过，远端 CI 未核验。临时只读服务已关闭。

上一增量（2026-11-03）：单章节上传现支持逐场分析→整批复核→多场景 resume→统一发布。
真实上传测试修复了发布器丢失源文件版本前缀的问题。双场成功、跨场重复台词独立 ID、
共享角色、后场复核阻挡、后场归属/改编失败无半套发布，均由 HTTP/SQLite/文件加 fake
Provider 验证。Python 876 passed / 16 skipped，Ruff/compileall/diff check 通过。
真实模型、多场景浏览器及强杀恢复尚未完成；Web 未重跑、远端 CI 未核验，不合并 main。

```yaml
project: novel-screenplay-agent
course: 人工智能应用实践（2026 秋）
owner_role: A - Tech Lead / Agent & Integration
current_scope: P0
last_updated: 2026-11-03
status: FUNCTIONAL_COMPLETION / FIXED_SAMPLE_BASELINE_REVIEWED / PRESENTATION_DEFERRED
repository:
  github: https://github.com/Thereleaves/Novel-to-Screenplay-Agent
  clone_status: OK
  read_access: VERIFIED
  write_access: VERIFIED_VIA_CONFIGURED_SSH_REMOTE
  push_status: LOCAL_EXPORT_IMPLEMENTATION_PUSHED_VIA_SSH / USER_REQUESTED_NO_MERGE
  code_commit: SEE_MULTI_SCENE_FEATURE_HEAD
  joint_acceptance_baseline_commit: fc2821a34b70d2926cf42ea9c4cb4b19f82cad3b
  inspected: true
  default_branch: main
  inspected_branch: origin/main
  working_branch: codex/a-multi-scene-plan-20261103
  inspected_commit: 280281b
  published_commit: SEE_REMOTE_BRANCH_HEAD
  remote_branch: codex/a-multi-scene-plan-20261103
  pr_status: PR49_MERGED / NEW_MULTI_SCENE_BRANCH_NO_PR
  pr_query_status: CONNECTOR_REPO_404 / REMOTE_CI_UNVERIFIED
  pr_creation: BLOCKED_CONNECTOR_REPO_404_AND_GH_UNAUTHENTICATED
  a2_ready: true
  a2_status: MERGED_MAIN_VERIFIED
clarification:
  status: MERGED_MAIN_VERIFIED
review:
  b_semantic_matrix: COMPLETE
  b_vs1b_scene1_semantic: B_REPORTED_PASS / A_ACCEPTED_ADR015_LEGACY_POLICY / B_RESIGNED_2026-10-21 / VISUALIZATION_NOT_COVERED
  b_final_review: MERGE_GATE_SATISFIED / APPROVAL_DETAILS_NOT_INDEPENDENTLY_QUERIED
  c_feedback_audit: COMPLETE
  c_final_review: PR7_MERGED_MAIN_VERIFIED
b_review_fix:
  blocking_contract: DIALOGUE_SCREENPLAY_BLOCK_REQUIRES_NON_EMPTY_SPEAKER_ID
  new_field_required: false
  status: MERGED_MAIN_VERIFIED
  contract_revision: v0.1.2
  publication: MERGED_VIA_PR_1
contract_clarification:
  agent_state_run_status: IMPLEMENTED_TESTED / CANONICAL_RUNTIME_CONTRACT_V0_1
  normalized_document: C_PRIVATE_P0_TYPE / OWNERSHIP_CLARIFIED
  chapter: C_PRIVATE_P0_TYPE / SHARED_MODEL_DEFERRED_TO_P1
  apps_package_discovery: IMPLEMENTED_VERIFIED
  need_new_domain_content: false
  a1_1_runtime_contract_change: NO_RUNTIME_CONTRACT_CHANGE
  a2_runtime_contract: IMPLEMENTED_TESTED_V0_1
a2:
  agent_state: IMPLEMENTED_TESTED
  agent_error: IMPLEMENTED_TESTED
  run_status: IMPLEMENTED_TESTED
  phase_task: IMPLEMENTED_TESTED
  transitions: IMPLEMENTED_TESTED
  review_bypass: IMPLEMENTED_TESTED
  c_alignment: MERGED_MAIN_VERIFIED
c_runtime_alignment:
  branch: feat/c-runtime-align
  pr: 7
  implementation: IMPLEMENTED
  persistence_compatibility: FIXED_BY_A_CROSS_OWNER
  tests: PASSED
  main_sync: COMPLETE
  merge: COMPLETE
  ownership_after_merge: C
cross_owner_fix:
  actor: A
  reason: C_UNAVAILABLE / MAINLINE_BLOCKER
  scope: C_RUNTIME_PERSISTENCE_COMPATIBILITY
  handoff: notes/handoffs/C_RUNTIME_ALIGNMENT_FOLLOWUP.md
  status: COMPLETE
a4_min:
  status: MERGED_MAIN_VERIFIED
  final_audit: PASSED
  pr: 12
  merge: COMPLETE
  alias_remap: IMPLEMENTED_TESTED
  reassign_speaker: IMPLEMENTED_TESTED
  apply_correction: IMPLEMENTED_TESTED
  review_resolution: IMPLEMENTED_TESTED
  affected_artifacts: IMPLEMENTED_TESTED
  review_to_adapt: IMPLEMENTED_TESTED
  full_a4_complete: false
b_ai_deliverables: MERGED_MAIN_VERIFIED / VS0_FIXTURE_CONSUMED
b_ai_audit:
  branch: B
  previous_audited_commit: 1f4581eb35f0b1ccf2123d3f51bdc7c1ff828c93
  audited_commit: 864bf32c95c6b77fe1b42c221957cfb286d6dfae
  previous_commit_ancestor: true
  behind_main: 0
  ahead_main: 2
  golden_changed: false
  golden_domain_validation: PASSED_INHERITED_REVALIDATED
  source_span_validation: 219_VALID_UNIQUE / 0_INVALID
  expected_structure: 12_CHARACTERS / 4_SCENES / 173_DIALOGUES / 0_INVALID_REFERENCES
  raw_character_mapping: FIXED
  screenplay_review_first: FIXED
  annotation_metadata: FIXED
  technical_blockers: []
  merge: MERGED_MAIN_VIA_PR_9
  vs0_input: INTEGRATED_MAIN / CONSUMED_BY_VS0_FIXTURE
  vs1_followup: RAW_SCREENPLAY_PAUSE_RESPONSE_CONTRACT
  issue_10_alternative_speakers: RESOLVED_BY_A / SUPERSEDED_DOCUMENTED
  public_release_risk: RIGHTS_SAFE_REPLACEMENT_REQUIRED_BEFORE_PUBLIC_OR_COURSE_RELEASE
pr13:
  branch: fix/b-issues-c1-c4
  previous_audited_commit: 0e18d2a27d20761bf758de3e2fa32af79553bfad
  current_commit: 9a284ba15b4a5bbd5db5d084236d6eab7493177e
  merge_commit: fb9014e8b5f47b5debdd4359ae24e959d3302031
  status: MERGED_MAIN_VERIFIED
  config_key: MAX_SOURCE_HANZI
  legacy_fallback: false
  focused_tests: 35_PASSED
  full_tests: 137_PASSED
  post_merge_regression: PASSED
  merge: COMPLETE
vs0:
  branch: feat/a-vs0-fixture-integration
  base: fb9014e8b5f47b5debdd4359ae24e959d3302031
  merge_commit: 5972ce77dc123ebe9f12285865d90a3ec4fefdc2
  status: MERGED_MAIN_VERIFIED
  main_sync: MERGED_ORIGIN_MAIN / CLEAN
  mode: FIXTURE_DRIVEN
  parser: PASSED
  source_span_count: 219
  source_span_match: PASSED
  story_structure: 12_CHARACTERS / 4_SCENES / 173_DIALOGUES / PASSED
  review_count: 3
  correction_flow: PASSED
  review_to_adapt: PASSED
  screenplay_fixture: TEST_ONLY_VALIDATED / REAL_ADAPT_GENERATION_PENDING
  screenplay_blocks: 11
  evidence: PASSED
  real_llm: NOT_USED
  candidate_normalization: NOT_IMPLEMENTED
  focused_tests: 3_PASSED
  full_tests: 140_PASSED
  pr: 15
  merge: COMPLETE
issue10:
  branch: feat/a-extract-structure-contract
  status: MERGED_MAIN_VERIFIED
  pr: 16
  merge_commit: 5719d165eaeb8be685676fc3757b0bade31c063b
  extract_structure_task: IMPLEMENTED_TESTED
  alternative_speakers: SUPERSEDED_DOCUMENTED
  openapi_impact: VERIFIED
  artifact_schema_version_changed: false
  domain_contract_revision: v0.1.3
  persistence_change: false
  c_production_change: false
  focused_tests: 5_PASSED
  full_tests: 144_PASSED
pr17_b_contract:
  status: MERGED_MAIN_VERIFIED / B_CONTRACT_COMPLETE
  pr: 17
  head: 8aa4d11285e0084dd7f837cefc30d466934ec980
  merge_commit: 9547d7c09b12c1e0f7a9d3ec0a76c154dcbcfbac
a5_1_structure_candidate_normalization:
  a5_1a: MERGED_MAIN_VERIFIED
  a5_1a_pr: 18
  a5_1a_merge_commit: 16eb9326d7494cace3f8acb7e41293896edec823
  branch: feat/a-vs1a-real-structure-v0.1
  base: ba96c6402195711008f540df36a6873155f0155e
  input: STRICT_RAW_STORY_STRUCTURE / SOURCE_SPANS / PROJECT_CONTEXT
  output: CANONICAL_CHARACTERS / SCENES / CAST_IDS / REVIEW_FACTS
  alias_contract: NORMALIZED_WHITESPACE_SCAN / CONFLICT_FILTER_BEFORE_MATERIALIZATION
  source_span_contract: KNOWN / ORDERED / GAPLESS / NONOVERLAPPING / FULL_COVERAGE
  deterministic_ids: PACKAGES_DOMAIN_IDS
  golden_core: 12_CHARACTERS / 4_SCENES / 0_BOSS_LADY_ALIAS_OWNERS / 0_INVALID_REFS
  a5_1a_post_merge_regression: PASSED
  a5_1b: MERGED_MAIN_VERIFIED
  a5_1b_pr: 19
  a5_1b_merge_commit: 39b15ebb340598aa615fc7bc6a9ea7c6ab8393b3
  speaker_resolution: IMPLEMENTED
  dialogue_deterministic_ids: IMPLEMENTED
  dialogue_source_span_validation: IMPLEMENTED
  pending_review_routing: IMPLEMENTED
  story_structure_assembly: IMPLEMENTED
  a4_integration: PASSED
  golden_dialogue_mechanics: 4_SCENES / 173_DIALOGUES / 0_SPEAKER_CAST_VIOLATIONS / 0_INVALID_REFS
  focused_tests: PASSED
  full_tests: 231_PASSED_ON_POST_MERGE_BASELINE
  real_llm: NOT_USED
prompt_runtime:
  status: MERGED_MAIN_VERIFIED / APPROVED_FOR_RUNTIME
  pr: 20
  merge_commit: ba96c6402195711008f540df36a6873155f0155e
  structure_extract: APPROVED_FOR_RUNTIME
  dialogue_attribute: APPROVED_FOR_RUNTIME
  prompt_runtime_asset_missing: RESOLVED
vs1a_real_structure_extraction:
  status: MERGED_MAIN_VERIFIED / REAL_STRUCTURE_DIAGNOSTICS_COMPLETE / QUALITY_GATE_NOT_SATISFIED
  branch: feat/a-vs1a-real-structure-v0.1
  pr: 21
  merge_commit: 8001ad4ab1eb6b8093da355afe8feeeec496be8f
  provider_interface: LLMProvider_DEPENDENCY_INJECTION
  modes: STRUCTURE / ONE_SCENE / FULL
  full_scene_spans: EXACT_COMPLETE_HARD_FAIL
  full_scene_cast: EXACT_COMPLETE_HARD_FAIL
  structure_task: ANALYZE / EXTRACT_STRUCTURE
  dialogue_task: ANALYZE / ATTRIBUTE_DIALOGUE_PER_SCENE
  pending_routing: STABLE_STRUCTURE_THEN_DIALOGUE / REVIEW_OR_ADAPT
  screenplay_calls: 0
  fake_focused_tests: 11_PASSED
  agent_tests: 110_PASSED
  integration_tests: 15_PASSED
  full_tests: 242_PASSED
  independent_audit: PASSED
  audit_scope: SMALL_ORCHESTRATION / TEST_ONLY_FAKE / DYNAMIC_1_PLUS_N / FULL_SCENE_CONTEXT / FAIL_FAST / CANONICAL_ROUTING / NO_SCREENPLAY
  synthetic_merge: PASSED
  cross_owner_diff: ZERO
  real_provider: OFFICIAL_STRUCTURE_TRANSPORT_AND_SCHEMA_PASS / NORMALIZATION_VARIANCE_OBSERVED
  semantic_quality: CHARACTER_ALIAS_GATES_FAIL / PROMPT_ONLY_ROUTE_STOPPED
  vs1b: ONE_SCENE_REAL_DETERMINISTIC_PASS / A_ACCEPTED_LEGACY_POLICY / FULL_CHAPTER_PENDING
vs1b:
  prompt_runtime: PR27_MERGED_MAIN_VERIFIED
  raw_normalizer_review_gate: PR29_MERGED_MAIN_VERIFIED
  one_scene_fake_integration: PR30_MERGED_MAIN_VERIFIED
  merged_main: d05a07207d25dcff5f4c7a8f7bb6bf4a59bfa262
  real_provider_calls: 1
  real_canonical_scene: GOLDEN_SCENE_1_PRIVATE_LOCAL / DETERMINISTIC_PASS / A_ACCEPTED_LEGACY_POLICY
  diagnostic_entrypoint: PR31_MERGED / GOLDEN_SCENE_1_12_LINE_REAL_PASS / PHYSICAL_CALLS_1
issue37:
  design: ADR015_AND_IMPLEMENTATION_SPEC_MERGED_MAIN / RUNTIME_NOT_IMPLEMENTED
  publication: REBASED_ONTO_MAIN_AND_MERGED_VIA_PR36
  verified_content_commit: d9dab6f690cef6d4c2c2287c94cffe4cfeb1232d
  latest_head: SEE_PR36_HEAD
  remote_ci: PR36_HEAD_PASSED_BEFORE_REBASE / REBASE_HEAD_CI_TRACKED_SEPARATELY
  issue_comment: REPLY_FILE_PUBLISHED / NOT_POSTED_OR_CLOSED
  remote_a_branch: codex/a-pr36-issue37-audit
  remote_pr36_branch: workbuddy/b-4a27757d
  legacy_acceptance: SPEC_REVIEW_FIXTURE_ALIGNED / B_RESIGNED_2026-10-21
  future_contract: VOICE_OVER_BLOCK / EXPLICIT_MODES / LEGACY_DEFAULT / REVIEWED_INNER_OWNER
  implementation_spec: WRITTEN_NOT_IMPLEMENTED / notes/contracts/inner_voice_v0.2_implementation_contract.md
  owner_review: SEPARATE_STATUS_EVIDENCE / SET_INNER_VOICE_OWNER_AND_REOPEN_SPECIFIED
  rolebook_marker: BLOCK_ID_PRESENTATION_SPECIFIED / NOT_IMPLEMENTED
  quote_display_risk: EXISTING_UI_EXPORT_CONSUMERS / TRACKED_IV_Q_01 / GUARD_SCOPE_UNCHANGED
  followup_tasks: IV_A_01_02 / IV_B_01 / IV_C_01 / IV_D_01 / IV_Q_01
  new_modes_runtime: NOT_IMPLEMENTED_OR_ENABLED
  profile_defaults: RESEARCH_ONLY / NOT_APPROVED
  reply: notes/handoffs/A_TO_B_ISSUE37_REPLY_2026-09-30.md
a_review_acceptance:
  status: IMPLEMENTED / PR32_MERGED_MAIN_VERIFIED
  pr: 32
  full_python_tests: 365_PASSED_WINDOWS_PY312
  static_checks: RUFF_COMPILEALL_PIP_CHECK_PASSED
  persisted_review_adapt: GOLDEN_SCENE_2 / 52_LINES / FAKE_PROVIDER_PASS
  api: accept_dialogue_review
  scope: DIALOGUE_CONFIRMATION_AND_SPEAKER_REASSIGNMENT
  pending_gate: CANONICAL_LINE_AND_RUN_STATE_RECONCILED
  final_state: ADAPT_PENDING / EXPLICIT_RESUME_REQUIRED
  persistence: C_REVIEW_ATOMIC_ADAPTER_PR34_MERGED
  http_receipt_replay: C_REPLAY_TESTED_MERGED / CORE_REJECTS_DUPLICATE_DECISIONS
  handoff: notes/requirements/A_P0_REVIEW_RUNTIME_CONTRACT.md
next_stage_coordination:
  status: BATCH1_MERGED / A_CANDIDATE_READY / C_FOUR_ADAPTER_PROPOSALS_PENDING
  plan: notes/handoffs/A_SCENE_CANDIDATE_MAINLINE_2026-10-09.md
  batch_1: PR34_PR38_MERGED_MAIN_VERIFIED
  batch_2: A_ORCHESTRATION_AND_VALIDATION / C_RUNTIME_AND_ATOMIC_PUBLICATION / D_REAL_API_ACCEPTANCE
  ac_internal_contract: CONFIRMATION_REQUIRED_BEFORE_IMPLEMENTATION
  validation_artifact_binding: DESIGN_REQUIRED / CURRENT_RESULTS_VALIDATION_IS_NULL
  production_implementation: A_IN_MEMORY_ONLY / C_HTTP_SCHEDULING_AND_PUBLICATION_PENDING
a_scene_candidate:
  branch: codex/a-single-scene-mainline-20261009
  base: 62192b3ea6316948d362a86c7cfe44fe1b1133e6
  status: MERGED_MAIN_PR39 / INPUT_BOUNDARY_FIX_ON_FEATURE_BRANCH
  merge_commit: 4a1d6f21e06dd945f3093ba65267f55fd7bbec78
  input_boundary_fix: codex/a-scene-input-boundary-fix
  api: execute_single_scene
  candidate_tests: 48_PASSED
  mainline_seam_tests: 5_PASSED
  python: 535_PASSED_16_SKIPPED
  frontend: 186_PASSED
  browser: 4_PASSED_ROUTE_SIMULATION
  shared_contract_change: NONE
  c_adapter: CLAIM_PUBLICATION_VALIDATION_BINDING_FINAL_STATUS_REQUIRE_C_REPLY
  handoff: notes/handoffs/A_SCENE_CANDIDATE_MAINLINE_2026-10-09.md
d_frontend:
  source_branch: codex/frontend-integration
  fix_branch: codex/a-d-frontend-audit-20261001
  pr: 38
  audited_commit: 94f7540d0aa015002ccf55e2337f355978b7e378
  merge_commit: 62192b3ea6316948d362a86c7cfe44fe1b1133e6
  joint_acceptance_dependency: fc2821a34b70d2926cf42ea9c4cb4b19f82cad3b
  source_behind_main: 1
  source_ahead_main: 0
  previous_recovery_pr: 25
  previous_recovery_merge: d856e4daf6ad2b348ce729ee06805cbdf0ad9837
  status: MERGED_MAIN_VERIFIED / LOCAL_GATES_PASS / PRODUCTION_E2E_PENDING
  closed_blockers: [CANONICAL_OPENAPI, REAL_REVIEW_QUEUE, DECISION_ID, EXPLICIT_RESUME, DRAWER_LOOP, NULL_VALIDATION, STALE_PROJECT_DATA, DEPENDENCY_AUDIT, ROLEBOOK_EXPORT_FALLBACK]
  open_blockers: [PRODUCTION_ADAPT_SCHEDULING, TRUE_API_E2E]
  remote_ci: NOT_INDEPENDENTLY_QUERIED_BY_A
  real_api_integration: FIVE_ENDPOINT_CLIENT_WIRED / PRODUCTION_E2E_NOT_PROVEN
  frontend_tests: 186_PASSED
  browser_tests: 4_PASSED_ROUTE_SIMULATION
  python_tests: 482_PASSED_16_SKIPPED
  lint: ZERO_ERRORS_ZERO_WARNINGS
  npm_audit: ZERO_VULNERABILITIES
  report: notes/reviews/A_D_FRONTEND_AUDIT_2026-10-01.md
  merged: true
  blocks_a2: false
parallel_batch:
  b_prompt_feasibility: PR22_MERGED / STOP_PROMPT_ONLY
  c_provider_runtime: PR23_MERGED / OUTPUT_BOUNDED / LENGTH_FAIL_CLOSED
  a3_deterministic_core: PR24_MERGED / VALIDATORS_AND_ROLEBOOK_DERIVATION_COMPLETE
  d_frontend_recovery: PR25_MERGED / MOCK_FIRST_ENGINEERING_CHAIN_COMPLETE
mainline_ci:
  owner: A
  status: IMPLEMENTED / LOCAL_GATES_PASS / PR_NOT_CREATED
  branch: codex/a-mainline-ci
  python_gate: PYTEST / RUFF / COMPILEALL / PIP_CHECK
  web_gate: NPM_CI / LINT / VITEST / BUILD / OPENAPI_DRIFT / NPM_AUDIT / PLAYWRIGHT
  results: 268_PYTEST / 27_VITEST / 3_PLAYWRIGHT / 0_NPM_VULNERABILITIES
  provider_calls: 0
```

说明：

- 2026-09-04 已实际检查正式 Git repository；基线 `main` 仅有两行 README。
- 正式仓库检查时没有 packages/apps/tests、项目配置或其他成员代码。
- A0 治理基线与 A1/A1.1/A1.2 Domain Schema v0.1.2 已通过 PR #1 合并到 `main`。
- C Runtime Foundation 已通过 PR #2 合并；PR #3 修复重复上传与 SQLite 目录问题，
  PR #4 修复 PR #2 引入的 16 条 Ruff errors。
- 临时目录只保留迁移前成果，不再作为正式 source of truth。
- `notes/README.md` 已建立文档索引；工程设计 v1.4 为当前 P0 Agent Runtime Contract 基线。
- 2026-09-09 已验证 `main@595fb6d` 包含 PR #7 runtime alignment 与 PR #8 A2 contract。
- PR #7 post-merge regression 全部通过，C storage/API ownership 已返回 C。
- A4-min correction runtime 已通过 PR #12 合并；后续状态同步通过 PR #14 进入
  `main@33e11ed`，主线回归已验证。
- D PR #5 已完成一次 delta re-audit；仅 conflict marker 与 lint blocker 关闭，仍不可合并，
  且不阻塞 A2。
- B P0 AI 修订版已通过 PR #9 合并，Golden、parser、Domain 与引用验证结果已在 VS-0
  fixture slice 中重新消费。rights-safe 替换仍是公开/课程发布前风险；VS1B 暂停契约
  已通过 PR #27/#29 关闭。
- PR #13 已通过 `fb9014e` 合并到 main；`MAX_SOURCE_HANZI` 配置与 Hanzi 阈值回归已验证。
- fixture-driven VS-0 已通过 PR #15 合并到 main 并完成主线回归；它验证真实 parser、Golden
  StoryStructure、三条 review 的确认/修正流程与 test-only ScreenplayScene，但不代表真实
  LLM 改编已完成。
- Issue #10 已通过 PR #16 合并；新增 additive `Task.EXTRACT_STRUCTURE`，冻结 P0 structure
  task 语义并标注 `alternative_speakers` 的 raw/review-only 边界。
- B 的 structure/dialogue/cast/alias 最终 contract 修订已通过 PR #17 合并到
  `main@9547d7c`，`B_CONTRACT_COMPLETE`。
- A5.1a 已通过 PR #18 合并并完成 main 回归；A5.1b 已通过 PR #19 合并；B Prompt Runtime
  已通过 PR #20 合并，两个 runtime assets 均为 `APPROVED_FOR_RUNTIME`。
- VS1A 已实现 recording-fake orchestration、S0/S1/FULL、失败传播、完整 Scene spans/cast 和
  REVIEW/ADAPT routing；真实 Provider 因 `DEEPSEEK_API_KEY` 缺失尚未验证。
- 下列 `[ ]` 表示尚未验证完成。

# 1. Current North Star

第一阶段唯一验收目标：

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

当前原则：

> 先完成垂直切片，再扩展完整 P0。

# 2. Active Scope

## P0 Runtime / End-to-End Capability

本节 checkbox 表示能力是否已经进入可运行的端到端系统，不表示对应 Domain Schema 是否
已经定义。Domain contract 的实现与 review 状态见 A1/A1.1。

- [ ] txt runtime input
- [ ] docx runtime input
- [ ] SourceSpan runtime generation
- [ ] Character runtime extraction
- [ ] Alias runtime resolution
- [ ] Scene runtime extraction
- [ ] Dialogue runtime attribution / Speaker confidence
- [ ] Human Review runtime
- [ ] Local Canon / Correction Rules runtime
- [ ] Canonical Screenplay runtime generation
- [ ] Rolebook deterministic core runtime
- [ ] Rolebook enrichment runtime
- [ ] Evidence Mapping
- [ ] Deterministic Validator
- [ ] Semantic Validator
- [ ] Automatic Target Repair
- [ ] Markdown export
- [ ] Word export
- [ ] Docker startup
- [ ] B0/B1/B2 minimal evaluation

## Stretch

- [ ] Scene merge/split
- [ ] SSE
- [ ] Idempotency
- [ ] expected_version / 409
- [ ] stronger checkpoint recovery

## P1 — Hold

- [ ] Multi-chapter
- [ ] Project Memory
- [ ] Character Knowledge Boundary
- [ ] User-triggered Local Rewrite
- [ ] Generic artifact dependency DAG
- [ ] Vector retrieval
- [ ] TipTap rich editor
- [ ] Schema migration framework

P1 条目不能在 P0 vertical slice 完成前进入 active。

# 3. Team Ownership

| Owner | Role | Owned areas |
|---|---|---|
| A | Tech Lead / Agent / Integration | Domain Schema, AgentState, Graph, Corrections, Deterministic Validation, CI, ADR, integration |
| B | AI / Evaluation | Prompts, AI semantics, annotations, eval, error analysis |
| C | Backend / Runtime | Parser, ProviderAdapter, FastAPI, SQLite, artifacts, logging, cost, Docker |
| D | Frontend / Demo / QA | React, review UI, screenplay/rolebook UI, evidence UI, exporters UX, Playwright |

# 4. Shared Contracts

| Contract | Owner | Status | Current version | Notes |
|---|---|---|---|---|
| Domain Schema | A | MERGED_MAIN_VERIFIED | v0.1.3 | Additive `Task.EXTRACT_STRUCTURE`; artifact schema stays `0.1` |
| Agent Runtime | A | MERGED_MAIN_VERIFIED | v0.1 | `AgentState`, `AgentError`, `RunStatus`, lifecycle and transitions |
| Golden Fixtures | B | MERGED_MAIN_VERIFIED / PUBLIC_RELEASE_RISK | 0.1 candidate | Consumed by VS-0; replace/prove rights-safe data before public/course release |
| OpenAPI | C | MERGED_MAIN_VERIFIED | v0.1 | Canonical RunStatus endpoints |
| Prompt Contract | B | MERGED_MAIN_VERIFIED / VS1B_RUNTIME_APPROVED | v0.1 | `screenplay_generate` uses pre-Provider review pause and exactly-once line coverage |

任何 shared contract breaking change：

```text
proposal
→ impact list
→ owner approval
→ fixture update
→ contract tests
→ merge
```

# 5. A Workstream

## A0 — Repo / Governance

- [x] Inspect temporary workspace
- [x] Inspect formal GitHub repository
- [x] Confirm repository structure
- [x] Confirm `.gitignore`
- [x] Confirm `.env.example`
- [x] Protect / document `main` workflow
- [x] Create PR template or equivalent checklist
- [x] Create `docs/adr/`
- [x] Add notes document index and current design baseline
- [x] Create A feature branch
- [x] Push A feature branch
- [x] Create first PR
- [ ] Complete team Git/PR practice
- [ ] Practice one merge conflict intentionally

Exit criteria:

```text
all 4 members can branch → commit → push → PR → review → merge → pull
```

## A1 — Domain Schema v0.1

- [x] Define `SourceSpan`
- [x] Define `Character`
- [x] Define `Scene`
- [x] Define `DialogueLine`
- [x] Define `StoryStructure`
- [x] Define `ScreenplayBlock`
- [x] Define `ScreenplayScene`
- [x] Define `CanonicalScreenplay`
- [x] Define `Rolebook`
- [x] Define `CorrectionRule`
- [x] Define `ValidationIssue`
- [x] Define `ValidationReport`
- [x] Define enums
- [x] Add JSON examples
- [x] Add Pydantic validation tests

Important decisions:

```text
SourceSpan uses one key: id
Phase and Task are separate
CanonicalScreenplay is the only screenplay source of truth
Rolebook dialogue text references CanonicalScreenplay
```

Exit criteria:

- B fixture can validate；
- C API types can import/reuse；
- D mock JSON can follow the same contract。

## A1.1 — P0 Contract Closure

- [x] Add deterministic canonical entity ID helpers and ownership contract
- [x] Replace untyped CorrectionRule payload with typed discriminated variants
- [x] Add `schema_version = "0.1"` to all required top-level artifacts
- [x] Enforce `CHARACTER → non-empty speaker_id`
- [x] Enforce `ScreenplayBlock DIALOGUE → non-empty speaker_id`
- [x] Extend package discovery to future `apps*`
- [x] Create AI Semantic Contract Matrix
- [x] B completes task-by-task semantic decisions
- [x] Merge gate satisfied; review approval details were not independently queried
- [x] Publish A1.1 commits
- [x] Merge PR and pass main regression

Implementation boundary:

```text
NormalizedDocument = C private P0 parser type
Chapter shared model = deferred to P1
AgentState / RunStatus code = A2, MERGED_MAIN_VERIFIED
AI semantic review = COMPLETE / NO_NEW_FIELDS_REQUESTED
```

C feedback audit：

```text
AgentState / RunStatus = CANONICAL_RUNTIME_CONTRACT_V0_1 / C_ALIGNMENT_TESTED
NormalizedDocument = C_PRIVATE_P0_TYPE / OWNERSHIP_CLARIFIED
Chapter = C_PRIVATE_P0_TYPE / SHARED_MODEL_DEFERRED_TO_P1
apps* package discovery = IMPLEMENTED_VERIFIED
Need New Domain Content = NO
Runtime Contract Change = NO_RUNTIME_CONTRACT_CHANGE
```

AgentState 未实现曾不属于 A1.1 blocking defect；A2 现已冻结并合并 canonical runtime contract。
C alignment 已通过 PR #7 合并并完成 main regression。

## A1.2 — B Blocking Review Fix

- [x] Record B result as `BLOCKING_CHANGE_REQUIRED`
- [x] Require non-empty `speaker_id` when `ScreenplayBlock.block_type == DIALOGUE`
- [x] Reject missing, empty, and whitespace-only `speaker_id`
- [x] Keep non-DIALOGUE blocks unrestricted by this invariant
- [x] Keep artifact `schema_version = "0.1"`
- [x] Pass Domain/full pytest, ruff, compileall, and dependency checks
- [x] Publish fix and merge through PR #1

No field was added. This is a Domain Contract invariant refinement from v0.1.1 to v0.1.2.
PR #1 and post-merge main regression are complete; A2 and C runtime alignment are merged/verified.

## A2 — Agent Contract

- [x] Phase enum contract exists
- [x] Task enum contract exists
- [x] Integrate Phase into AgentState
- [x] Integrate Task into AgentState
- [x] Define strict serializable `AgentState`
- [x] Define `AgentError`, lifecycle and external `RunStatus`
- [x] Define pure deterministic transition helpers
- [x] Define REVIEW condition from `pending_review_ids`
- [x] Implement REVIEW bypass
- [x] Define separate error / validation state
- [x] Add state transition and public-contract tests
- [x] Complete A/C contract review and identify SQLite compatibility blocker
- [x] C aligns persistence and FastAPI run endpoints
- [x] Preserve physical `agent_runs.stage` without a migration framework
- [x] Add fresh/legacy SQLite persistence regression
- [x] Complete PR #7 final manual review, merge and main regression

Target:

```text
INGEST
→ ANALYZE
→ (REVIEW?)
→ ADAPT
→ DERIVE
→ VERIFY
→ (REPAIR?)
→ EXPORT
```

Implementation boundary:

```text
AgentState = internal runtime state
RunStatus = external direct projection (no RunEnvelope)
POST /api/projects/{project_id}/runs/analyze → RunStatus
GET /api/runs/{run_id} → RunStatus
LangGraph / tools / A3 / A4 / A5 = not included
```

## A3 — Deterministic Core

- [x] `derive_rolebook()`
- [x] `validate_references()`
- [x] `validate_rolebook_consistency()`
- [x] `validate_evidence_integrity()`
- [x] invalid-ID test
- [x] rolebook 100% consistency test
- [x] evidence ADDITION/rationale test

状态：`MERGED_MAIN_VERIFIED`（PR #24）。A3 提供纯确定性派生与跨产物校验；接入完整
ADAPT/DERIVE/VERIFY orchestration 仍属于后续 A5，不把库函数完成误写为完整运行时闭环。

## A4 — Corrections

P0 priority:

- [x] `ALIAS_REMAP`
- [x] `REASSIGN_SPEAKER`
- [x] `apply_correction()`
- [x] `get_affected_artifacts()`
- [x] `record_correction_resolution()`
- [x] fixed correction → affected-artifact mapping
- [x] REVIEW → ADAPT acceptance test
- [x] deterministic propagation tests

状态：`A4_MIN_MERGED_MAIN_VERIFIED`（PR #12；状态同步通过 PR #14 进入 main）。
这不表示 full A4 完成；以下 stretch 仍未实现。

Stretch:

- [ ] Scene merge
- [ ] Scene split

## A5 — Integration

2026-10-01 增量：A 内部 `execute_single_scene()` 已完成 ADAPT → DERIVE → VERIFY，
返回完整但未发布的候选包。新增 45 测试；全量 526 passed / 16 skipped。
生产 resume 仍未调用该入口，原子发布和 validation/run 绑定待 C 确认接入；
不宣称完整生产闭环、多场景或真实模型验证已完成。材料见
`notes/handoffs/A_SINGLE_SCENE_ORCHESTRATION_2026-10-01.md`。

2026-10-09：PR #34/#38 已进入 main@62192b3。A 候选编排移植到最新 main 基线的
独立分支，45 单元 + 5 主线接缝通过；全量 532 passed / 16 skipped，前端 186、
浏览器 4、其他门禁和 audit 0 通过。候选已通过 PR #39 合入 main，生产调度/发布待 C。
新测试验证手动调用入口后的无发布副作用，不替代 C 的 HTTP 自动执行验收。

2026-10-09 C 增量：A 候选编排已经 PR #39 进入 main@4a1d6f2；C 在
`codex/c-single-scene-runtime-20261008` 上把 `POST /resume` 接通该入口——
原子 claim、发布前 CAS、三类产物单事务原子发布与 validation 固定关联落地，
生产调度/发布不再待 C。新增 9 项生产链集成测试；合并 main 后 551 collected /
0 failed，Ruff、compileall、pip check 通过。方案与待 A 冻结项见
`notes/handoffs/C_INTEGRATION_PROPOSAL_2026-10-09.md`。

2026-09-30：在 C PR #34 基线的 A 隔离分支完成 HTTP 复核/receipt → 新 Session 读回 →
显式 resume → 测试直接调用 VS1B → 角色本派生/确定性校验 → 测试保存 → HTTP results
的离线联合验收，新增 12 项测试；全量 481 passed / 16 skipped。生产 resume 调度、并发领取
和原子结果发布仍未接通，不能将测试代码的直接调用标为端到端生产闭环。
交接见 `notes/handoffs/A_SINGLE_SCENE_JOINT_ACCEPTANCE_2026-09-30.md`。

- [x] Consume B golden fixture
- [x] Integrate C parser output
- [x] Integrate C provider/runtime entry
- [x] Integrate B StoryStructure output
- [x] Integrate Human Review correction
- [ ] Integrate one `adapt_scene`
- [x] Run fixture-driven VS-0 deterministic integration
- [ ] Run real-model VS-1 vertical slice
- [x] Add fixture smoke test / demo script
- [ ] Update architecture screenshot / logs for course materials

# 6. Dependencies on B / C / D

## Waiting from B

- [x] Issue `notes/requirements/B_P0_AI_DELIVERABLES.md`
- [x] Receive and audit the first Golden Chapter submission
- [x] Receive 10 initial annotated snippets
- [x] Receive `structure_extract@v0.1`
- [x] Receive `dialogue_attribute@v0.1`
- [x] Receive `screenplay_generate@v0.1`
- [x] Validate the first expected `structure.json` against Domain v0.1.2
- [x] Correct the `RawCharacter.confidence/evidence_span_ids` to Domain mapping statement
- [x] Complete B delta re-audit and satisfy the Batch 1 technical merge gate
- [x] Merge B Batch 1 through PR #9 and consume it from main in VS-0
- [ ] Replace/prove rights-safe Golden and annotation sources before public/course release
- [x] Define the VS1B pre-Provider pause contract (PR #27/#29)

## Dependencies on C

| Capability | Current status |
|---|---|
| txt parser | `INTEGRATED_MAIN / TESTED` |
| docx parser | `INTEGRATED_MAIN / NO_DEDICATED_TEST_FOUND` |
| NormalizedDocument | `INTEGRATED_MAIN / PRIVATE_P0_TYPE` |
| Chapter | `INTEGRATED_MAIN / PRIVATE_P0_TYPE` |
| SourceSpan normalization integration | `INTEGRATED_MAIN / TESTED` |
| storage skeleton | `INTEGRATED_MAIN / TESTED` |
| agent_runs table | `MERGED_MAIN_VERIFIED / LEGACY_STAGE_COMPATIBLE` |
| ProviderAdapter / `generate_json()` | `INTEGRATED_MAIN / UNIT_TESTED_WITH_MOCK` |
| `apps/api` | `RUN_ENDPOINTS_MERGED_MAIN_VERIFIED` |

C-owned runtime foundation 和 PR #7 alignment 已进入 `main` 并完成回归。A 的 cross-owner
compatibility fix 已结束，storage/API/run persistence ownership 已返回 C。A4-min 未修改 C
production code。

## Waiting from D

- [x] Complete PR #5 delta re-audit at `4829f1f`
- [x] Clear conflict-marker blocker
- [x] Make ESLint runnable with zero lint errors
- [x] Add the single npm lockfile and pass clean `npm ci`
- [x] Fix production build
- [x] Fix Vitest imports and execute real tests
- [x] Fix Playwright config/dependency root and execute smoke tests
- [x] Mark mock types as UI-only instead of a second shared contract
- [x] Generate types deterministically from the published OpenAPI
- [x] Recover from latest main and pass A integration audit

历史 recovery 通过 PR #25 合并。最新增量（2026-10-01）：D 新交付 `29a935c` 已由 A
在隔离集成分支修复五端点契约、真实复核与展示路径，本地门禁通过。待 D 审查接收和
C/A 先决基线合并；浏览器 route simulation 不等于生产端到端系统，导出仍为本地功能。

# 7. First Vertical Slice Acceptance

必须满足：

- [x] 固定一章可由真实 C parser 导入
- [x] 输出 219 个稳定且唯一的 SourceSpan IDs
- [x] StoryStructure 通过 Pydantic
- [x] 包含 Character / Scene / Dialogue（12 / 4 / 173）
- [x] 动态发现 3 个低置信度 review item
- [x] 确认一条既有 speaker，并修正两条 Speaker
- [x] correction / confirmation 被 AgentState review bookkeeping 接收
- [ ] 整章运行中生成并持久化一场 Canonical Screenplay（单场景私有真实诊断已通过，整章接线仍待完成）
- [x] test-only ScreenplayScene 的 block 具有合法 `source_span_ids`
- [x] 运行过程可看到 REVIEW/ATTRIBUTE_DIALOGUE → ADAPT
- [x] 相关集成测试与 smoke runner 通过
- [x] 主分支可以复现

# 8. P0 System Invariants

这些属于“必须通过”，不作为平均质量指标：

- [x] VS-0 fixture 范围内所有 ID 引用合法
- [x] VS-0 fixture 的 `SourceSpan.id` 唯一
- [x] Rolebook line coverage = 100%（A3 deterministic contract/integration fixture）
- [x] Rolebook same-line text consistency = 100%（A3 deterministic contract/integration fixture）
- [x] VS-0 test-only ScreenplayScene Evidence references valid = 100%
- [x] ADDITION block 有 rationale
- [x] VS-0 review correction/confirmation flow tests = 100%

# 9. P0 AI Metrics

目标值来自工程设计基线，正式门槛需在 golden/eval 数据稳定后再冻结。

```text
Character F1            target ≈ 0.85+
Alias F1                target ≈ 0.85+
Scene Boundary F1       target ≈ 0.75+
Speaker Accuracy        target ≈ 0.85+
Key Event Preservation  target ≈ 0.90+
Evidence Coverage       target ≈ 0.95+
```

当前状态（B · 更新于 2026-09-27）：

- [ ] Dataset ready —— Golden 与 10 条片段集在库；旁白/内心活动期望已补：`expected_non_character_lines.json`（12 条，判据见 `notes/eval/non_character_line_annotation_v0.1.md`）；rights-safe 替换仍待发布前处理
- [ ] Metrics script ready —— 未开始（依赖 B2 的真实单场景运行）
- [ ] Baseline B0 ready —— 既有口径，本批未变更
- [x] Baseline B1 ready —— **PR #33 已合并**：9 个可重放样例、验收说明、alias/character 失败分类及 Golden 非人物台词候选标注；候选语义标注须经 A 确认后才作为正式门禁依据
- [x] Agent B2 场景 1 评审已交付 —— B 原报 PASS；A 按 ADR-015 的旧版兼容政策接受，内心来源保真通过、视觉化 NOT_COVERED，正式 V.O. 尚未实现。A 修订已落文档，待 B 复核签署；不替代整章、上游抽取或端到端验收
- [ ] First error analysis ready —— 分类框架已交付（AC-01..AC-13 含最小复现与建议归属）；首批回填：场景 1 真实样本确定性错误 0、语义失败 0（观察项与口径缺口见 B 记录 §5）；整章运行后继续回填

# 10. Decisions / ADR Status

| ADR | Decision | Status |
|---|---|---|
| ADR-001 | Single Orchestrator StateGraph | ACCEPTED_FROM_DESIGN |
| ADR-002 | CanonicalScreenplay is source of truth | ACCEPTED_FROM_DESIGN |
| ADR-003 | SQLite + versioned JSON | ACCEPTED_FROM_DESIGN |
| ADR-004 | Single chapter is P0 unit | ACCEPTED_FROM_DESIGN |
| ADR-005 | P0 Local Canon; Project Memory moves to P1 | ACCEPTED_FOR_IMPLEMENTATION |
| ADR-006 | DeepSeek ProviderAdapter | ACCEPTED_FROM_DESIGN |
| ADR-007 | JSON + Pydantic validation | ACCEPTED_FROM_DESIGN |
| ADR-008 | Phase and Task separated | ACCEPTED_FOR_IMPLEMENTATION |
| ADR-009 | P0 fixed correction propagation mapping | ACCEPTED / IMPLEMENTED_IN_A4_MIN |
| ADR-010 | SSE / migration / rich editor are non-blocking stretch/P1 | ACCEPTED_FOR_IMPLEMENTATION |
| ADR-011 | P0 Contract Closure: deterministic IDs, typed corrections, artifact schema versions, speaker invariant; RunStatus deferred to A2 | ACCEPTED / MERGED_MAIN |
| ADR-012 | Dialogue screenplay block requires non-empty speaker_id | ACCEPTED / MERGED_MAIN |
| ADR-013 | AgentState internal, RunStatus external, explicit lifecycle and deterministic routing | ACCEPTED / IMPLEMENTED_TESTED |

# 11. Risks

| Risk | Current level | Owner | Mitigation |
|---|---|---|---|
| Schema drift | HIGH | A | Domain contract + fixture + review |
| C becomes integration bottleneck | HIGH | A/C | Contract-first + mock-first |
| Prompt output instability | HIGH | B/C | Pydantic + repair + regression |
| Speaker attribution quality | HIGH | B | evidence level + human review |
| Evidence mapping gaps | MEDIUM/HIGH | A/B | invariant + schema |
| Rolebook drift | MEDIUM/HIGH | A/D | deterministic derivation |
| Scope explosion | HIGH | A | P0/P1 gate |
| Team Git mistakes | HIGH initially | A | practice before real coding |

# 12. Current Blockers

2026-10-01 增量：A 已审计 D 新分支 `codex/frontend-integration@29a935c`，修复正式
OpenAPI、真实复核队列、decision_id、显式 resume、Drawer 循环、旧异步覆盖、null
validation 与缺失角色本导出。本地前端 186、浏览器 4、Python 482 passed / 16 skipped。
修复分支吸收 C/A `fc2821a`，不是 main 已合并；C 原 head 的修复接收、生产 ADAPT
调度/原子发布与真实 API 浏览器联调仍未完成，远端 CI/审批未独立验证。以下为历史记录。

2026-09-30 增量：C PR #34 的原子 review 保存和响应模型已通过本地验收，但合法改派漏传
CorrectionRule.type，空 decision_id 改派返回 500；两点已在 A 分支修复，C 原 head
`c580323` 未被本轮更新。D `feat/frontend@77b0de0` 的 review/results 仍为 Mock，当前不满足
真实联调验收。B PR #36 的重新签字独立等待。以下历史条目不应覆盖这些最新增量结论。

- A2 已合并 main，没有已知 contract blocker。
- C runtime alignment 已通过 PR #7 合并并完成 main regression；没有已知 runtime blocker。
- A4-min 已通过 PR #12 合并并在最新 main 验证；没有已知 A4-min blocker。
- B Batch 1 已通过 PR #9 合并，Golden/StoryStructure 已由 VS-0 fixture slice 消费。公开/课程
  发布前仍需替换或证明数据 rights-safe；VS1B 暂停契约已由 PR #27/#29 关闭。
- PR #13 已通过 `fb9014e` 合并到 main；配置键、真实 Settings 读取、Hanzi 阈值和主线回归
  均已通过，没有遗留 PR #13 blocker。
- VS-0 fixture slice 已通过 PR #15 合并到 `main@5972ce7` 并完成回归；它未调用真实 LLM/API/DB，
  未实现 candidate normalization 或真实 ADAPT。
- Issue #10 已通过 PR #16 合并，B contract closure 已通过 PR #17 合并并完成 main 回归。
- A5.1a 与 A5.1b 已分别通过 PR #18、PR #19 合并并完成 main regression；B Prompt Runtime
  已通过 PR #20 合并，`PROMPT_RUNTIME_ASSET_MISSING` 已解除。
- VS1A 已通过 PR #21 合并。真实 Provider 诊断已证明网络、认证和 Official structured output
  路径可工作，但 Character/Alias 质量门禁未满足，且 normalization 结果存在方差；不能把一次
  schema/normalization PASS 写成 VS1A FULL 或质量 gate PASS。
- B 的 PR #22 已冻结 `STOP_PROMPT_ONLY`：当前 v0.2 只作为实验记录，不进入 production，也不
  继续通过累加 Prompt 规则设计 v0.3。exact invariant 归 A，completion/timeout 归 C，真实歧义
  归 Human Review。
- C 的 PR #23 已为 Provider 增加默认 8192 output cap、`finish_reason=length` fail-closed、可选
  thinking/reasoning/stream 控制和安全 telemetry；Golden 场景 1 已完成一次真实 Provider smoke。
- A3 已通过 PR #24 合并，确定性 Rolebook 派生、引用、角色本一致性和 evidence validator 已
  进入 main；尚未接入完整 ADAPT → DERIVE → VERIFY orchestration。
- D recovery 已通过 PR #25 合并，npm/build/Vitest/Playwright/OpenAPI 工程链恢复；页面仍为
  Mock-first，真实集成等待缺失的 P0 API endpoints。
- VS1B Prompt、确定性 normalizer/review gate 与单场景 fake-first 已通过 PR #27/#29/#30
  合并；PR #31 已合并到 `main@d05a072`。Golden 场景 1 经真实 Provider 生成的
  Canonical ScreenplayScene 已通过 A 的确定性验证，B 的语义验收仍待进行。
- PR #33 的 B1 评测包已合并；Golden 场景 1 的真实诊断使用 1 次物理调用、0 次 repair。
  本结果仅证明该场景的技术链路可用，不推定整章或人物/别名质量门禁通过。
  A 不据组员的完成口头汇报猜测完成度，以 main、handoff 和自动门禁为事实来源。

已验证的 repository inspection：

```text
Formal repository: /labmount/users/202400390026/projects/Novel-to-Screenplay-Agent
Remote: git@github-novel-screenplay:Thereleaves/Novel-to-Screenplay-Agent.git
Base: origin/main @ d856e4daf6ad2b348ce729ee06805cbdf0ad9837
Working branch: codex/a-mainline-ci
Python: 3.13.5
Project dependency: Pydantic >=2.10,<3 (tested with 2.13.5)
Domain tests: included in full main regression
Baseline full tests: 140 passed on main after PR #15
A4-min focused tests: 23 passed
A2 + A4-min + Issue #10 agent tests: 63 passed
Domain tests: 30 passed
Run API tests: 10 passed
VS-0 focused integration tests: 3 passed
VS-0 main full tests: 140 passed with one upstream Starlette deprecation warning
VS-0 smoke runner: PASS
Lint: ruff 0.16.6, passed
Dependency integrity: pip check passed
Run compatibility: fresh DB and legacy physical stage-schema DB passed; POST/GET SQLite smoke passed
Existing teammate code at inspection: VS1A PR #21, B PR #22, C PR #23, A3 PR #24 and D PR #25
are all ancestors of current main
Existing conflicting domain models: none
B revision delta audit: origin/B @ 864bf32, previous audited 1f4581e is an ancestor
B branch relation at audit time: behind main 0 / ahead main 2 / synthetic merge conflict none
B Golden validation: 219 parser spans, 12 characters, 4 scenes, 173 dialogues, 0 invalid refs
B fixed items: RawCharacter mapping / screenplay REVIEW-first / annotation metadata
B integration: merged through PR #9 and consumed by VS-0 from main
PR #13: merged through fb9014e; 35 focused / 137 full post-merge tests passed
VS-0: real parser 219/219 spans; StoryStructure 12/4/173; 3 reviews resolved; REVIEW → ADAPT
VS-0 screenplay evidence: TEST_ONLY ScreenplayScene with 11 blocks passed; real generation pending
VS-0 main sync: clean merge from origin/main; relation changed from behind/ahead 3/3 to 0/4
VS-0 merge: PR #15 / main@5972ce7 / post-merge regression passed
Issue #10: Task count 13 → 14; EXTRACT_STRUCTURE serialization/state/projection/checkpoint/OpenAPI passed
Issue #10 branch tests: 5 focused / 30 Domain / 63 Agent / 10 run API / 144 full passed
PR #16: Issue #10 merged through 5719d16
PR #17: B contract closure merged through 9547d7c; head 8aa4d11 is an ancestor
A5.1a: PR #18 merged at 16eb932; post-merge 19 focused / 9 B contract / 3 VS-0 /
30 Domain / 170 full tests passed
A5.1b: focused, A5.1a regression, A4 bridge, B contract and VS-0 regressions passed;
99 Agent / 30 Domain / 15 integration / 192 full tests passed
A5.1b Golden mechanics: 4 Scenes / 173 Dialogues / exact IDs / 3 dynamic pending reviews /
0 speaker-cast violations / 0 invalid SourceSpan refs
A5.1b scope: packages.agent + tests + three state/design docs; Domain/C/D/DB/API/Prompt/Golden unchanged
PR #19: A5.1b merged through 39b15eb and ancestry verified on current main
PR #20: Prompt Runtime merged through ba96c64; both assets APPROVED_FOR_RUNTIME
VS1A baseline: 39 Prompt / 9 B contract / 17 A5.1a / 21 A5.1b / 1 A4 bridge /
3 VS-0 / 30 Domain / 231 full passed
VS1A branch: 11 focused / 110 Agent / 15 integration / 242 full passed
VS1A audit: 9 focused review items passed / synthetic merge passed / merge-ready / PR not detected
VS1A quality: Ruff / compileall / pip check / diff check passed
VS1A real smoke: not run because DEEPSEEK_API_KEY is absent; no raw model output persisted
VS1A scope: Agent orchestration + tests + runner + state/design docs; Domain/Prompt/C/D/Golden unchanged
```

# 13. Next Action

最新行动（2026-11-03，多场景后台 resume 接线）：
后台遇到多场景结构时先全批预检/复核门禁，再顺序编排并调用严格原子发布入口。
每场前新 Session 比对整批 claim，期间无网络持有事务；版本失效停止下一场，
发布前再 CAS，不覆盖其他执行者的新状态。单场景分支保留。
失败仅写安全 MULTI_SCENE_EXECUTION_FAILED 及失败场景/已验证场景 ID/调用数；
无部分结果。取消条件化收尾 FAILED，协程继续传播；线程最外层消费 CancelledError，
避免无接收者的线程 traceback（初次新取消测试发现，已修复）。
7 项真实 HTTP/SQLite/文件 + fake Provider 集成覆盖：两场成功、首/后场失败、
场间 claim 变化停调用、取消、孤立 RUNNING 不重试、后场 canonical PENDING 零调用。
状态策略是整批 claim + 现有粗粒度进度；尚无持久逐场进度/断点恢复。强杀后
RUNNING 不会自动重试，也尚不能自动恢复，不能宣称 crash-recovery 完成。
重要范围：analysis_runner 仍 single_scene_only=True，本批只接已存在多场景结构
的 resume，不代表上传整章→分析→生成已打通。下一步审计多场景分析归属并接通
上传分析，再做浏览器和一次有界真实多场景验收；前端/共享 schema 未改。
最终 Python 869 passed / 16 skipped，Ruff/compileall/diff check 通过；新增测试
中的字符串枚举序列化警告已改为 ReviewStatus.PENDING，仅保留既有 Starlette 警告。
本轮零真实模型调用，Web 未改未重跑、远端 CI 未核验，不合并 main。

最新行动（2026-11-03，多场景严格发布边界）：
新增 publish_multi_scene_candidate，重新读取 claim 指定的结构/源文，验证项目、
目标格式、精确计划和全场覆盖；每场重跑 canonical normalization（含 QUOTE/
角色/台词约束），全局重派生角色本并重验完整报告，拒绝相信内存 passed 标记。
单场景与多场景复用同一私有原子写入实现；单场景入口仍先重验原契约，不放宽限制。
SQLite/真实文件测试覆盖成功后新 Session 读回、漏场/倒序/改正文/错角色/漏角色本/
删警告/错计划等拒绝，文件失败/commit 失败/晚到 CAS 冲突回滚，旧版本文件保留。
发布只在全套文件/索引/校验关联/checkpoint 同一事务成功后标 COMPLETED。
这不是生产 HTTP 多场景交付，也不保证跨文件系统数据库的分布式事务；进程强杀
可能留下未引用文件，沿用已有单场景限制。未新增 per-scene progress 或恢复调度。
下一步明确 claim/progress/中断恢复策略，再接后台多场景入口与 HTTP 失败矩阵。
本轮新增 15 项存储测试；全量 Python 862 passed / 16 skipped，Ruff/compileall/
diff check 通过；既有 Starlette 警告保留。无真实模型调用，Web 未改未重跑，
远端 CI 未核验。本分支继续开发，不合并 main。

最新行动（2026-11-03，多场景离线顺序编排）：
新增 execute_multi_scene，先全批预检/复核阻挡，首次 await 前复制并验证全部输入，
按计划顺序复用真实单场景 ADAPT→DERIVE→VERIFY；测试使用 fake Provider，零真实调用。
全部成功后聚合剧本，并从聚合剧本重新派生每角色一本角色本，scene_order 不重置，
再执行全局引用/证据/角色本/顺序校验。只有 READY_CANDIDATE 暴露完整内存候选；
首场/后场/聚合失败均不返回半份候选，只有已验证场景 ID、失败 ID/代码和调用数。
每场最多生成+一次 QUOTE repair，不增加场景重试，取消异常向上传递。未写数据库/
文件，不修改调用方 state，不标记 COMPLETED。新增 10 项编排测试。
生产 HTTP 尚未启用多场景；下步设计持久化 progress/claim 与严格聚合存储验证，再
接原子发布，验证后场失败/claim 过期都不发布。离线 dataclass 不能直接当可信入库请求。
初次 fake 测试误取 prompt scene.source_span_ids，改用实际 source_spans 字段后通过；
生产 Prompt/单场景接口未改。Web/API/schema 均未改。
本轮 Python 847 passed / 16 skipped；Ruff/compileall/diff check 通过，既有
Starlette 警告保留。Web 未重跑、远端 CI 未核验；无真实模型调用。

最新行动（2026-11-03，PR #49 后多场景第一批）：
远端 main@280281b 已包含 56d331f，祖先关系与文件树核验通过。旧 PR 未提交/禁止
该 PR 合并等历史状态不再代表当前；本轮不自动合并新分支，远端 CI 未重新核验。
从该 main 新建 codex/a-multi-scene-plan-20261103，新增离线多场景预检，不接生产。
固定结构版本，按源文坐标排序；拒绝重复 ID、跨文档/重叠范围、无效 cast/台词/
证据引用；任一场景 PENDING、UNKNOWN 或 checkpoint 待复核都阻挡整批。
返回不可变 ID 计划，不复制原文到诊断，不修改输入、不调用模型、不生成/发布产物。
范围限制：同段跨场景暂拒绝，READY 不证明语义保真/源文全覆盖；存储项目归属仍
须由后续调用方核验。生产单场景 resume 数量限制保持不变，不能声称多场景可运行。
设计边界见 contracts/multi_scene_execution_v0.1.json：第一版顺序执行，任一失败
不发布半份结果，全场验证后统一聚合和原子发布；调度/聚合/持久化尚待实现。
下一批先做离线顺序编排和后场失败测试，再接 claim/发布/HTTP，最后前端与真实验收。
本轮全量 Python 837 passed / 16 skipped，新增预检 18 项；Ruff/diff check 通过，
无模型调用，Web 未改未重跑。初次 Ruff pairwise 提示已修正，既有 Starlette 警告保留。

最新行动（2026-11-03，PR 前两项真实覆盖收尾）：
在干净 f3abf4a 上执行预先固定的 repeated_reply / written_quote 两份原创样本，
各一次 analyze + 一次 resume，均 VERIFY/COMPLETED，无 repair，无挑选重试。
重复台词保留两个不同 line_id/说话者，剧本和各自角色本归属正确；纸牌与纸条引用
保留为场景信息，未误提取对白。逐块核对关键动作先后、否定与未核实事实均保留。
两份分别产出 14/10 块剧本、各 2 角色本及报告；6 条 Provider 记录共 21,277 tokens，
账单/SDK 底层重试未核验。重复台词不具唯一位置，PARTIAL 警告正确保留。
样本包含明确叙述消歧提示，仅证明两项有界验收，不声称任意小说泛化。
Python 819 passed / 16 skipped、Ruff/diff check 通过；本轮无生产逻辑/Web 改动，
未重跑浏览器。报告 reviews/A_REPEAT_QUOTE_REAL_ACCEPTANCE_2026-11-03.json。
当前可以由用户提交 PR：main <- codex/a-real-input-acceptance-20261029；
提交不等于批准合并，远端 CI 仍待 PR 上核验。保持不合并 main，文体冗余仍非阻断。

最新行动（2026-11-03，按序收敛单场景候选）：
新增长提示动作倒置的真实 HTTP 后台发布测试，正确/倒置 × 有/无一次 QUOTE 修复
四组合通过。倒置 VERIFY 失败、数据库和文件无新结果、新 Session 读回为空；
重复 resume 409，不增调用。均 fake Provider，不能写成真实模型测试。
边界矩阵补四种引号与纸上引用提示的离线回归；重复/引号复杂输入的真实泛化仍未
建立，不把原有单样本通过扩展成全面通过。
只读浏览器支持 sound_booth，角色本数量从已归属角色集合导出，不再硬编码 3。
browser-readback-L9uKGU 验证最新真实产物刷新/证据/警告/三格式剧本下载/两角色本
下载和切换；零模型、仅 GET、结果 JSON 语义与旧记录一致，原结果哈希不变。
这是读取既有真实生成结果，不是重新做浏览器复核/生成；Windows 未测。
最终 Python 817 passed / 16 skipped；Web 224 passed / 16 files；模拟 Chromium
10 passed，真实结果只读 Chromium 1 passed；Ruff/lint/build/独立 TS/compileall/
diff check 通过。专用 18000 服务已停止，原 Demo 不动。
远端 CI 未核验：gh 未登录（exit 4），连接器调用参数绑定失败未取得状态；不将
本地成功替代远端检查。报告 reviews/A_SINGLE_SCENE_CANDIDATE_2026-11-03.json。
下一步：补真实复杂引用/重复输入覆盖，核验远端 CI；之后进入多场景最小闭环设计。
文体冗余非阻断但继续记录；保持不合并 main，不发布“整章已完成”等超范围结论。

最新行动（2026-11-03，歧义代词复核与顺序检查覆盖）：
sound_booth 原创样本及 oracle 在 63dd756 固定；分析正确输出 UNKNOWN/null/E4/0.3，
停在 WAITING_REVIEW，不按最近人名猜“他”。在 1cb2e40 上执行固定作者选择的合成
复核：resume 409、UNKNOWN 直接确认 422、幂等回放/冲突/旧版本拒绝均验证。
验收脚本新增整个结构比较，只允许目标行的 speaker_id/speaker_type/review_status
变化，保护原文、cue、置信度、证据与无关内容，新增 9 个回归场景。
一次 resume 完成 12 块剧本、2 角色本和报告；3 条模型记录共 10,935 tokens，无
repair，复核零模型。输出保留低声、指代未知、否定、纸张未核实和动作顺序。
随后扩大确定性顺序检查：较长、唯一、正确引用、句边界上的冒号片段，只有紧接
同场景唯一 canonical 台词的开引号才可锚定；不改正文、不推断角色、短/重复/错引
仍弃权。新增 12 项顺序测试含倒置检出。两份保存结果零调用只读重放各增加 1 锚点，
原产物/报告未变，PARTIAL 和 scope 提示保留；不是重写历史验收。
最终 Python 808 passed / 16 skipped；Ruff、compileall、diff check 通过，既有
Starlette 警告保留。初次 Ruff 嵌套条件提示已修正。Web 未改未重跑，远端 CI 未核验。
报告 reviews/A_AMBIGUOUS_CUE_ACCEPTANCE_2026-11-03.json；本地证据
data/real_acceptance/single-scene-073fc9xy。下一步继续独立复杂输入/引用提示语边界、
发布前顺序阻挡回归；纯提示语省略尚未作为强制门禁，不扩大 repair，main 不合并。

最新行动（2026-11-03，独立打印室真实样本）：
先提交原创原文和本地 oracle（c0808d1），干净工作树启动一次分析、一次 resume，
零诊断重试、零人工/自动复核。分析四句台词、三角色、场景和时间均符合预期。
真实生成 v0.1.7 完成，产出 14 块剧本、3 角色本和校验报告；3 条 Provider 记录，
11,622 tokens，无 repair，SDK 底层重试/实际账单未核验。
逐块核对受话人、低声语气、否定说话、左右纸堆及动作先后均保留；裸“陆衡说：”
仍为块 9，文体简化目标未达成，不因验证 passed 宣称成熟剧本质量。
19 个精确顺序锚点；块 3/6/9/11 未完全对齐，WARNING/INFO 原样保留。
全量 Python 786 passed / 16 skipped，既有 Starlette 弃用警告保留；Web 未改未重跑。
报告：reviews/A_PRINT_ROOM_REAL_ACCEPTANCE_2026-11-03.json；本地证据：
data/real_acceptance/single-scene-tir43zm4。新 run 未做浏览器/Windows 验收。
下一步：扩展未知身份和歧义指代的独立输入覆盖，再决定是否将纯提示语省略提升为
明确文体门禁；不自动删除正文、不扩大 repair、不重复生成挑选结果，main 不合并。

最新行动（2026-11-03，提示语保真边界修订）：
screenplay_generate 升为 v0.1.7，文档与运行时同步。仅明确归属相邻已确认
CHARACTER 台词且 speaker_id 一致的裸言说提示可省略；不能删除绑定台词块。
受话人、环境、未知身份、否定、被引用文字、动作和声调必须保留，不猜代词指代。
更正下文历史分析：dark_archive_browser 的块 3“对另外两人”和块 7“黑暗里有人”
并非纯冗余；块 11 也有动作/受话人，不应把删除这些块作为文体成功标准。
无输入/旧产物清理、schema/API 变化或 repair 扩容。新增 17 项提示词与无损切片
回归；不把字符串断言或 fake Provider 测试冒称真实模型效果。
本轮 Python 785 passed / 16 skipped；Ruff、compileall、diff check 通过。
初次 focused 测试缺失旧“不删除动作”保护措辞，已恢复；首次全量有两处版本断言
仍为 v0.1.6，已同步至 v0.1.7 后重跑全量通过。历史 repair 输入夹具仍保留旧版本。
本轮模型调用 0，Web 未改且未重跑；远端 CI 未核验。
下一步：固定独立复杂输入与验收预期，再执行有界真实生成，逐项检查信息保留、
动作先后和纯提示语处理；保留失败证据。旧导出验收仍有效，main 不合并。

最新行动（2026-11-03，本地导出入口与真实产物下载验收）：
接通剧本页/角色本页原来的空按钮，复用并加固对照视图既有 ExportPanel。角色本页
默认当前角色，切换角色/运行重置面板；导出名称从结构角色名解析，缺失角色本不
替换成剧本。适配器保留 validation.passed，只有匹配项目、COMPLETED、无需复核、
报告明确通过且无 ERROR 才能预览/下载；报告缺失仍可查看已有页面，但导出阻挡。
Markdown/HTML 字段转义，不再擅自大写转场正文/补箭头；文件名清理 Windows 非法
字符，Blob URL 延迟释放且清理。运行/结果产物标识和全部展示校验提示始终随文件
输出，关闭文档头也不隐藏警告。移除含义重复的“全部”选项，禁用无效选项，提示
只说“已发起下载”，不冒称操作系统已保存。JSON 为 VM，不是 canonical/项目备份；
Word 是 HTML .doc，不是原生 DOCX，未验证 Windows Office 打开效果。
既有真实产物只读下载完成：剧本 MD/.doc/JSON，陈砚及切换到另一角色的角色本 JSON，
正文顺序/行 ID/角色/校验提示检查通过。3 次只读成功，最终 browser-readback-COaSbd；
3 次真实数据测试开发失败保留（图标名称、Markdown 转义断言、隐藏单选框定位），
均零业务写入/零模型，未重新生成或改旧产物。新 --readback-label 可分开保存只读
服务日志且禁止覆盖；原数据库哈希 b1336458… 不变，结果等于上一批原结果。
Python 768 passed / 16 skipped；Web 224 passed；mocked Chromium 10 passed；
lint/build/单独 TS/Ruff/compileall/diff check 通过，OpenAPI 再生成零差异。已有
Ant Design/Starlette/包体警告保留，无新 Windows/远端 CI 核验，本批模型调用 0。
代码 c7869a5 已推送原分支；执行为 898818c + 记录的本地修改，非干净 SHA 实跑。
专用只读服务/Vite 已停止，原 Demo 未动，main 仍 c7698c4，不合并。
README 有实际导出/只读复查步骤；报告 `notes/reviews/A_LOCAL_EXPORT_ACCEPTANCE_2026-11-03.json`。
下一步：生成文体质量与独立复杂输入。先固定纯归属提示语的可省略边界，保留动作、
语气、受话人和不确定性，不通过导出删文伪造改善；原生 DOCX/原文归档/多场景另行推进。

历史行动（2026-11-03，从空项目到真实生成的完整浏览器验收）：
新增 `--fresh-upload` 与 Playwright `upload` 模式，在空隔离库实际创建项目、上传
TXT、点击开始解析，不预插分析或产物。扩展暗灯档案室原创样本满足现有前端最低
300 汉字限制；旧样本/标准答案不变，扩展样本不是独立剧情。调用前固定源文/oracle
哈希，浏览器上传后哈希一致。真实模型得到 UNKNOWN/E4/null/0.35/PENDING；
UI 与 API 409 复核阻挡有效，固定测试作者选择改派陈砚（非模型推断/真人复核）后
显式 resume，生成 1 剧本/3 角色本/1 报告，1 条复核回执，行身份/证据/置信度保留。
新辅助服务器串行限制单项目/源文/运行，固定样本质量不符则阻挡后续写入；不是生产
鉴权或通用语义门禁。两个 Provider 实例分别分析/改编，共 3 条调用记录、11,117 tokens，
无 QUOTE/JSON 修正，实际费用未核验。后端重启后 2 次只读通过，后一次补原文证据
面板核对；零写/零模型，结果与原结果/DB 索引/5 份产物文件一致，DB 哈希不变。
保留 2 个脚本开发失败：创建按钮含空格（发生在业务写入/模型调用前）；新增只读
断言误用展示字段而非 canonical normalized_text（零写/零模型）。修复后只读验证，
没有重置数据库或重复生成刷通过。本批 13 个剧本块的已对照事件未见倒序/遗漏，
但纯归属提示块 3/7、动作混提示块 11 仍在；PARTIAL WARNING 与 scope INFO 保留。
Python 765 passed / 16 skipped；Web 208 passed；mocked Chromium 7 passed；完整
真实浏览器 1 次通过、重启只读 2 次通过。build/lint/单独 TS/Ruff/compileall/pip check/
diff check 通过，OpenAPI 再生成零差异。保留已有警告；无新 Windows/远端 CI 验证。
代码 8ab234a 已推送原分支；运行基于 f537ea5 + 已记录本地修改，不伪称干净 SHA。
报告 `notes/reviews/A_FULL_BROWSER_UPLOAD_ACCEPTANCE_2026-11-03.json`；README 有
从空项目启动及重启步骤。专用后端/Vite 已停止，原 Demo 服务未动，main 仍 c7698c4。
下一批：定义纯归属提示语的保守省略规则并改善文体（不能连同动作/语气/受话人一起删），
扩充独立复杂输入。另确认“导出剧本”按钮目前无 onClick，不能宣称完整导出产品已完成；
导出、持久队列与多场景另行推进。不合并 main，不改旧产物、不降低保真守卫。

历史行动（2026-11-03，真实模型浏览器与后端重启验收）：
新鲜 dark_archive 分析由既有 TestClient 脚本执行，真实得到 UNKNOWN/PENDING、
confidence 0.3；之后 Linux Chromium 经独立 Uvicorn/Vite 实际改派陈砚、显式 resume，
生成 1 剧本/3 角色本/1 报告。无 route mock/测试 Provider，固定测试作者设定不是
原文推断或真人复核，上传/ANALYZE 尚不能声称由浏览器完成。
复核前按钮/HTTP 均阻挡、UNKNOWN 不能直接确认，复核不调用模型；生成后前端刷新
读回一致。停止后端后用只读模式重启，浏览器两次只读验收均通过（后一次含布局修复），
零写请求/零 Provider，结果与前次/数据库索引/文件一致，DB SHA256 不变。
实际发现并修复两个界面问题：真实数据被评审页无条件标成 Mock；场次目录两行文字
被默认菜单高度裁切。新增真假模式单测与浏览器几何断言。完整截图有宿主机视口外
绘制缺失，截图仅作为视口辅助证据，不伪称全页像素级验收；内容由 HTTP/DOM 另行检查。
本批仅 3 条真实模型记录/10,391 tokens，1 次 ADAPT，无 QUOTE/JSON 修正，费用未核验。
保留三个开发期浏览器失败记录（配置重复加载、图标按钮名、选择框点击定位）；均在
改派/生成之前，未以反复生成刷通过。后端、Vite 已停止，原 Demo 8000 服务未动。
Python 742 passed / 16 skipped；Web 208 passed；mocked Chromium 7 passed；
真实浏览器 1 个完整场景 + 同一结果重启后的 2 次只读检查。build/lint/类型检查/Ruff/
compileall/diff check 通过，保留 Ant Design/React 与包体大小警告。
代码 5b3c0c1，调用/浏览器运行基于 15ce3a5 + 本地修改，成功尝试保存代码哈希。
报告 `notes/reviews/A_REAL_MODEL_BROWSER_ACCEPTANCE_2026-11-03.json`，README 有完整命令。
main 仍为 c7698c4，远端 CI 未核验，按用户要求不合并。
下一批：完整上传→分析→复核的浏览器链路、独立复杂材料及纯归属提示语的文体改进；
先定义可省略范围再改善生成，不直接删旧产物/放宽保真门禁；Windows 尚未新增验收。

历史行动（2026-11-03，新鲜 UNKNOWN 复核与失败隔离）：
原创暗灯档案室样本在调用前固定源文/标准答案/测试作者选择；真实分析得到
UNKNOWN/null/confidence 0.4/PENDING，不注入或改写模型输出。实际 HTTP 验证未复核
resume 409、UNKNOWN 直接确认 422，探测不改状态、零 Provider。脚本按固定作者设定
将测试台词改派陈砚，仅用于原创样本，不能宣称原文可推断或真人已验收。
相同决定重放一致，不同内容复用 ID/旧结构版本均 409；只有一条持久化回执。
确认后保持 ADAPT/PENDING，显式 resume 才真实生成；产出 1 剧本/3 角色本/1 报告。
原 line ID/正文/证据/置信度和其他台词不变，角色本包含正确改派台词。
另起库房样本真实分析后注入本地 ADAPT 故障，FAILED/VS1B_PROVIDER_FAILED，
零 ADAPT 网络调用、零结果索引/文件，重复 resume 拒绝，原始异常标记不外泄。
两份新进程只读 SQLite + GET/results 读回与存储一致，全部文件/DB 哈希不变。
共 5 条真实模型记录/15,642 tokens，无 QUOTE/JSON 修正，费用未核验。
Python 733 passed / 16 skipped；Ruff/compileall/diff check 通过。前端未改、未重跑，
无新 Windows/真实模型浏览器验收；历史 Web/Chromium 数字不能算本批结果。
11 个生成块逐段对照关键事件顺序未发现错误，但纯归属提示语仍残留，报告保留
SOURCE_ORDER_PARTIAL WARNING/scope INFO，不能宣称完整润色/语义保真。
代码 22a4970；真实调用是 d77a01b + 已记录的本地修改，不伪称干净提交实跑。
报告 `notes/reviews/A_REVIEW_FAILURE_ACCEPTANCE_2026-11-03.json`；README 增完整复跑步骤。
最新远端 main 仍为 c7698c4，PR/远端 CI 未核验，继续不合并。
下一批：真实模型结果的浏览器复核/刷新读回验收、独立复杂文本和文体改善；
不自动确认真实用户的不确定台词，不放宽守卫，不扩为多场景/整本。

历史行动（2026-11-03，源文辅助分块与新鲜真实验收）：
新增 lossless source_order_plan：只对唯一精确且非重叠的输入台词标注边界，
不猜重复/缺失/重叠台词位置，切片拼接恢复原文；Prompt 内部输入扩一键。
先测试 v0.1.5 三份，再依据纯归属提示提前问题升级 v0.1.6；v0.1.6 新跑三份原样本
和一份调用前固定的原创库房/重复台词样本，四份各一次 ADAPT 完成，无专项修正。
关键动作与事件顺序人工对照未发现错误；库房两条重复台词独立覆盖且证据分别绑定。
温室等仍有“某人说”式提示语残留，文体合规不记全面通过；机器报告保留 WARNING/INFO。
共 7 次新运行、21 条模型记录、83,845 tokens；实际费用未核验。独立进程读回
每份 1 剧本/2 角色本/1 报告，与 DB/文件一致、零模型调用；旧证据不修改。
Python 711 passed / 16 skipped，Web 206、mocked Chromium 7、lint/build/Ruff/
compileall/diff check/OpenAPI 零漂移通过；无新真实复核、Windows/真实模型浏览器验收。
代码 f6bf97f 已推送；main 未合并，PR/远端 CI 未核验。真实调用为 a717d40 + 本地
修改，各步已存 hash/provenance；最终四次生成 Prompt/辅助代码哈希匹配提交实现。
报告 `notes/reviews/A_SOURCE_ORDER_PLAN_ACCEPTANCE_2026-11-03.json`。
下一批：独立复杂材料与真实复核/失败闭环验收，区分文体、语义和机器门禁覆盖；
继续单场景，不自动扩为多场景/整本，不合并 main，不用无限重试刷成功。

历史行动（2026-11-03，源文顺序门禁）：
用户要求先不合并，继续在原功能分支推进。新增确定性 source-order validator 接入
发布前 VERIFY：唯一精确源文锚点明确倒序即失败、无 candidate；不能对齐则 WARNING，
每个输出场景另附范围 INFO。不自动重排或新增修正调用，Domain/HTTP/DB/Prompt 不变。
5 份历史真实输出离线回放，3 份错误被发现（含最新档案室的块 3→4），2 份未发现
可证明倒序但仍不代表完整保真。输入 SHA256 前后相同，旧 DB/产物不回写。
真实 HTTP + fake Provider 回归验证失败无新产物；QUOTE 修正后再失败最多 2 次，
没有第三次；成功发布后的警告/范围说明可读回。Python 693 passed / 16 skipped；
Ruff/compileall/diff check 通过。无新付费模型、浏览器/Windows 或远端 CI 验收。
契约 v0.1.2；详情 `notes/reviews/A_SOURCE_ORDER_GUARD_2026-11-03.json`。
下一步：在新门禁下做新鲜真实生成与逐段顺序核对，处理未对齐改写/生成分块质量；
维持不合并，不通过放宽规则或无限重试获取通过结果。代码 e873ae2 已通过 SSH 推送
至原功能分支；本次没有执行 main 合并、创建 PR 或远端 CI 核验。

历史行动（2026-11-03，新鲜真实验收）：
三份原样本在 1e11d93 上分析/生成/发布/新进程读回均通过；人工发现两份存在动作
提前，不能将机器报告 passed=true 视为完整保真。screenplay_generate 已本地升级
v0.1.4，明确标签修正不能替代顺序保持。两个问题样本各复测一次：修表店通过顺序
对照；雨夜档案室主要因果顺序改善，但钥匙响声仍先于原本在前的对白，未全面通过。
报告 `notes/reviews/A_FRESH_REAL_ACCEPTANCE_2026-11-03.json`；本轮 17 条调用记录 /
69,016 tokens，实际金额未核验。5 个运行/旧失败证据全部保留，不原地改产物。
Python 671 passed / 16 skipped，Ruff/compileall/diff check 通过。没有新的真实复核
触发、浏览器或 Windows 验收。代码提交 `2b77164` 已通过 SSH 推送至原功能分支，
未合并 main；发布状态由后续文档提交记录。
下一步冻结顺序锚点/未对齐改写的处理规则，再补确定性时序检查；不自动重排剧情，
不扩展 QUOTE repair 范围。PR 未创建，插件 404、gh 未登录，远端 CI 未核验。

历史行动（2026-11-02，明确说话人冲突门禁）：
已实现 source-only 受限直接话语线索检查，冲突台词保留原 ID/置信度等并标 PENDING。
组装结构允许带内部冲突标记的高置信度 PENDING，其他复核规则不变。无共享 schema
或提示词版本变更，无自动换人或额外模型调用。此前真实错配输出回放仅第 4 句复核，
两份成功历史样本无新增复核；HTTP 集成证实复核前 resume 409/零 ADAPT，人工改派后
完整发布。Python 670 passed / 16 skipped；Ruff/compileall/diff check 通过。
本轮无付费调用，旧证据未改；不是新真实模型/浏览器验收。仅新分析受保护，旧结构
不回写、不自动追认为合格；复杂句式/代词等仍不保证。详见
`notes/reviews/A_SPEAKER_EVIDENCE_GUARD_2026-11-02.json`。
代码提交 `886293a` 已通过 SSH 推送至同一功能分支；未合并 main。
OpenAPI JSON/types 再生成无差异。下一步做新版本的新鲜真实输入与复核验收，
同时解决 PR 创建/远端 CI 核验；专用复核原因展示尚未扩展现有 API/UI。

历史行动（2026-11-02，独立样本回归）：
已支持三份原创样本、source/oracle 哈希绑定和本地完整性拒绝。温室首次全链路通过，
修表店回归发现标题分场及招牌误判，分别补 structure v0.1.1 / dialogue v0.1.2 规则；
最新仍有高置信度 speaker_id 错配（reasoning 与 ID 矛盾），样本验收未通过，停止付费重试。
本轮 8 条调用记录 / 22,311 tokens，旧证据保留；详见
`notes/reviews/A_INDEPENDENT_SAMPLES_2026-11-02.json`。本地 resume 前置核对阻挡
不是通用生产语义门禁，失败样本生产状态仍为 ADAPT/PENDING，未发布剧本等结果。
Python 645 passed / 16 skipped，Ruff/compileall/pip check/diff check 通过。
Web 206 tests、mocked Chromium smoke 7、lint/build、OpenAPI 无漂移通过。
npm audit high 门槛通过；开发依赖图 18 moderate、生产依赖 0，未改依赖。
功能代码提交 `76e3f00` 已通过 SSH 推送到当前同名远端功能分支，upstream 已正确绑定；
main 仍 c7698c4，未合并。插件仓库 404、gh 未登录，PR 未创建/远端 CI 未核验。
现有 CI 仅触发于 PR 或 main push，功能分支 push 本身不触发该工作流。
不直接合并；下一步开发说话人证据一致性与冲突复核路径，
需同时验证后置线索、代词、未知说话人、招牌与真正朗读，不按关键词静默改人。

历史行动（2026-11-02，有界修正授权后）：
QUOTE 专项修正已实现；每场景最多 2 次逻辑调用，第二次仅更正指定块的引用错误，
保护其他字段并重新执行所有校验，不放宽发布门禁。候选契约 v0.1.1，HTTP/Domain 不变。
Python 638 passed / 16 skipped，Ruff/diff check 通过。新真实运行在一次修正后
VERIFY/COMPLETED，剧本、两份角色本、报告已落盘，新进程读回一致。
本轮 4 次模型调用 / 20,904 tokens，证据 `data/real_acceptance/single-scene-1vumunt7/`；
详情 `notes/reviews/A_QUOTE_REPAIR_2026-11-02.json`。
下一步：提交修复供 PR/CI，扩充独立素材与修正成功率/成本测试。单样本通过不代表通用
稳定性，不新增 Windows/UI 验收结论。当前所有代码与记录仍未提交/推送。

历史行动（2026-11-02，有界修正授权前）：
dialogue_attribute v0.1.1、screenplay_generate v0.1.3 已本地同步文档/运行时；
验收脚本新增本地样本完整性检查，漏内心话时不再由脚本继续生成。
Python 622 passed / 16 skipped，Ruff 通过。新真实样本分析已完整抽出 6 句对白与
1 句内心话，但生成仍有 2 块误标 QUOTE，ADAPT/FAILED、无新结果发布。
证据 `data/real_acceptance/single-scene-ow861jiz/`；3 次调用 / 11,764 tokens，
详见 `notes/reviews/A_REAL_INPUT_2026-11-02.json`。没有新浏览器/Windows 验收。
建议下一步引入至多一次结构化错误反馈修正；当前一次逻辑调用预算是显式契约，
尚未修改，待用户确认是否扩展为最多两次。所有工作仍未提交/推送。

历史行动（2026-10-29）：PR #48 已合并，main=`c7698c4`。
最新后续：IV-Q-01 已补无 line_id QUOTE 的连续原文片段校验，Prompt v0.1.2；
Python 615 passed / 16 skipped，Ruff 通过。新的真实样本链路尚未通过：
上游漏抽 1 句内心话（6 句对白正确）；模型仍将 1 块拼接动作标 QUOTE，被新守卫
拒绝为 ADAPT/FAILED，无剧本/角色本/报告发布。新进程读回确认失败安全。
本轮 3 次调用 / 11,372 tokens，证据 `data/real_acceptance/single-scene-xyv8h7t7/`。
下一步优先处理生成标签遵从性及内心话抽取召回，保持守卫不放宽；再做完整链路验收。
仍未提交/推送；历史已生成产物未回写。下方 v0.1.1 成功不抵充最新规则下的验收。

前一轮记录（2026-10-29，v0.1.1）：
初测分析正确、resume 安全失败；内存诊断发现内心话 ACTION 漏 line_id，
且 QUOTE 拼入“陈砚心想，”。原始失败及诊断证据完整保留。
现已补最小回归，并将生成 Prompt 文档/运行时同步升级到 v0.1.1；不改 normalizer、
复核门禁、失败不发布或 shared schema，不自动补 ID，不增加语义 repair。
同一原创文本新运行的真实链路已到 VERIFY/COMPLETED：1 剧本、2 角色本、1 校验报告；
6 句对白归属正确、7 条引用恰好覆盖、内心话未进入角色本对白。新应用进程零模型调用
读回一致。新运行 3 次模型调用 / 11,037 tokens；Python 599 passed / 16 skipped，Ruff 通过。
仅单样本后端实测，不代表统计可靠性、低置信度真实复核、多场景或新的 Windows/UI 验收。
下一步：提交修复供 PR/CI 检查；明确没有 line_id 的普通动作引用规则（本次 5 个动作块
经过删改/拼接仍标 QUOTE，现有绑定台词校验未覆盖），再扩充独立样本。
详情与证据路径见 `notes/reviews/A_REAL_INPUT_2026-10-29.json`。
当前全部修复与材料仍为本地未提交、未推送；不需要等待 C/D 再交付答辩内容。

历史行动（2026-10-28）：用户确认答辩准备完成，A 转入真实输入功能开发。
已从 `origin/main@082074b` 新建 `codex/a-analyze-integration-20261028`；实现提交 `df045ee`
已推送同名远端分支，未合并。GitHub 连接器 404、gh 未登录，尚未自动创建 PR 或查询 CI。
上传 → ANALYZE → 单场景结构落盘已接入，后接既有复核 / 显式 resume / 三类结果发布。
上传与结构快照添加 `source_id` 绑定，前端等待分析完成并在刷新后恢复原文证据；生成契约已同步。
测试只替换 Provider，不预置结构；真实模型质量、预算、耗时仍未验收。
完整范围、限制与交接见 [AI_HANDOFF](AI_HANDOFF.md) 的 2026-10-28 当前结论。
下一步：用户网页创建独立 PR 或完成 gh 授权；CI 通过后，在独立测试项目执行获授权的小预算
真实单场景样本验收。多场景、结构级人工复核、持久队列和强制退出后的恢复另行迭代。
已准备好的 Demo 保持不变；不要恢复为“继续等待 C/D 答辩交付”。

历史行动（2026-10-21）：PR #44 已由用户合并，Git 确认
`main@cf4619b` 包含 C 的交付和 A 修复。用户截图显示 PR44 两项 CI 通过；未独立查询
当前 main push CI。C 最新 `1ea24e3` 仅更新 Vite，实际依赖已在 main；版本声明下限
由 A 本轮同步，不再等待 C/D 新交付。

A 在 `codex/a-midterm-rehearsal-20261021` 修复首次进入运行链接的项目加载竞争，
清除剧本/角色本写死的日期、修订说明与覆盖率声明，并完成 Windows 启动脚本与手册。
最终代码 `20ad94d` 的 Linux 真实后端三轮录像验收均为 7 passed / 0 skipped，
每轮独立种子并正常退出；前端 200 单测、lint/build 通过。Windows 答辩电脑实机三轮仍待 A 执行。
本轮分支尚未推送、未创建 PR、未合并；后续先发布独立分支走 CI，再冻结答辩版本。
部署方式已确定为 Windows 本机运行，不是服务器端口转发。
见 `notes/handoffs/MIDTERM_DEMO_WINDOWS_2026-10-21.md` 与
`notes/handoffs/MIDTERM_DEMO_RUNBOOK_2026-10-21.md`，完整本轮证据索引见
`notes/reviews/A_MIDTERM_REHEARSAL_2026-10-21.md`。

> **PR #39 已合并；完成 A 输入异常边界修复的独立 PR、Reviewer 和 CI 门禁；同时核查 C 的
> 领取版本、完整发布、validation/run 绑定和最终状态四项方案，由 A 定稿。C 再从
> 最新 main 接生产 resume，D 准备并在 C 就绪后做真后端浏览器验收。PR #34/#38
> 已合并，不再重复收尾旧阻挡；不把候选通过或 route 模拟标成生产闭环。**
>
> **PR #40 进展（C 修复轮，基线 main@dea2f44）**：A 已下发
> `C_PR40_FIX_GUIDANCE_2026-10-09.md`，就四项接入方案给出定稿决定（完整 checkpoint
> 原串作条件、三类产物同事务提交、`validated_by` 固定关联、发布后 VERIFY/COMPLETED、
> 失败诊断留在 `state.validation_issues` 不落产物、接缝测试屏蔽派发但链路测试必须真跑）。
> C 正在按必修一（领取一致性）、必修二（异常脱敏）、必修三（后台任务生命周期）
> 修复并补回归测试。详见 `notes/handoffs/C_INTEGRATION_PROPOSAL_2026-10-09.md`。

具体分工、回执模板和验收边界见
`notes/handoffs/A_SCENE_CANDIDATE_MAINLINE_2026-10-09.md`。A 内存候选已实现测试，
AgentState/OpenAPI 未新增共享字段。

# 14. Update Log

## 2026-10-21

- A 修复分支已通过 SSH 推送；远端 C head 仍为 d36de90，main 仍为 9dd540b。
  PR 创建及远端 CI 查询被 API 404 / gh 未认证阻挡，未合并任何 PR。
- PR #36（B 的场景 1 语义验收、A 的审计与 Issue #37 裁定、ADR-015 及 v0.2 实施契约）
  由 B 在 Windows 侧 rebase 到 `main@a79ae91` 后准备合入；`notes/project_state.md` 与
  `notes/README.md` 三周内已被后续工作改写，冲突按 main 为基底处理，只保留仍然成立的
  状态条目，不把 9 月 30 日的整体快照回滚。运行能力仍未实现，验收口径不变。
- B 完成对上述 A 修订的复核签署：逐条认可旧版兼容口径、exactly-once 与 QUOTE 的区分、
  状态条目拆分和 O1 下游影响修正；不追认原视觉化判据通过，无新真实调用。
  记录见 `notes/reviews/B_PR36_RESIGNATURE_2026-10-21.md`。
- 接收 C PR #43 独立服务及六种子环境，A 在独立工作树修复 single 首次建表、慢任务计时、
  停机释放/超时退出和旧目录误复用；没有生产 API/Domain 契约变化。
- 原 D01–D06 真实浏览器测试通过，A07 新增从复核到实际发布及刷新恢复的完整链路。
- 最终本地验证：574 pytest passed / 16 skipped；195 前端单测；18 次模拟浏览器回归；
  单任务顺序执行的 7 项真实浏览器验收；Ruff/lint/build/OpenAPI 比对通过，依赖审计 0 告警。
- 按用户决定，中期 Demo 后续全部由 A/Codex 接手；历史“等 C/D”条目不再作为当前前置依赖。
- 固定样例使用测试 Provider，不声称任意小说上传链路或答辩电脑彩排已完成。
- 追加真实验收发现同项目两任务同时发布会争用版本而安全失败；Demo 限定单任务，
  D01 完成后才执行 A07。并发问题尚未修复，后续开放多任务前须治理，详见本轮审计。

## 2026-10-16

- A 按用户要求代修 D PR #42 的 run URL 优先级、过期恢复响应、弱验收断言及 HTTP 记录。
- 新增 5 条单测/组件测试、2 条 route 模拟浏览器回归；全量 195 单测、6 条浏览器回归通过，lint/build/OpenAPI 零漂移通过。
- 缺种子时真实验收 6 skipped；后端不可达的 D05 1 skipped，均为 BLOCKED，不记 PASS。
- C 独立验收环境仍待交付；D04 慢响应、D05 关联异常、D06 断网/409 还须补真实证据。

## 2026-10-14

- A 复审 PR #40@52d6d14：554 passed / 16 skipped / 1 failed；定位后台测试串扰，
  并复现角色本修改后仍发布、目标类型被 short_drama 覆盖。
- 按用户要求代 C 修复：发布前完整契约重解析与独立副本，加载项目 target_format，
  共享测试环境释放数据库前等待任务结束，纯 HTTP 用例明确屏蔽派发。
- 新增 9 项回归，全量 564 passed / 16 skipped，专项 31 passed；Ruff、编译及依赖通过。
  无共享字段或数据库表结构变化；C 继续维护运行时，远端 CI 和 D 联合验收仍待确认。
- D 按 A 的联调指南执行 D1/D2：在 worktree `codex/d-single-scene-acceptance-20261014`
  （基线 785034e，PR #40 合入后 main）完成前端门禁（lint 0/0、vitest 14 files /
  190 passed、build、audit 0、OpenAPI 零漂移、route 模拟 e2e 4 passed，Node v22）。
- D2 实锤 run 定位缺口：URL 无 run_id、currentRun 无持久化、页面刷新后 runId 为空；
  已交付最小修复（MainLayout URL 保存 `?run=<runId>`，刷新后经真实 GET
  `/api/runs/{id}` 恢复，跨项目/失效/404/网络失败均有明确提示并清 URL），
  新增 4 条组件测试；共享契约无变更，OpenAPI 零漂移。
- D 新增真实后端验收工具（`npm run e2e:acceptance`，6 用例 D01-D06，env 驱动、
  BLOCKED 语义），并修复 vitest 配置排除 `tests/e2e-acceptance`（原会误收集
  Playwright spec，恢复全量 190 passed）。
- D 的真实联调 D01-D06 标记 BLOCKED：复核 origin/main、远端分支与本地均无 C 的
  `tests/acceptance/` 启动器/种子/fake Provider 服务，本机 8000 无监听；D 报告、
  矩阵与证据已入 `notes/acceptance/single-scene-2026-10-14/`，分支已推送待 PR，
  解除条件=C 交付环境就绪回执与 seed 清单。

## 2026-10-09

- PR #39 已合入 main@4a1d6f2。合并后审查发现输入副本校验在异常边界之外；
  修复分支将结构/span 校验失败转为零调用 FAILED，无效 checkpoint 抛出安全
  SingleSceneInputError。C 须按可信 run/claim 条件化收尾；本轮未修改 C/D 生产代码。
  新增 3 项回归；修复后全量 535 passed / 16 skipped，Ruff 和 diff check 通过。

- 核实 PR #34/#38 已进入 main@62192b3，合并后 Python 基线 482 passed / 16 skipped。
- 从最新 main 建立独立 A 工作树，移植原 6004aa9/ac3f035 为 8290fcc/242e597，
  不复制旧分支整个快照，不改变 C/D 生产代码、依赖锁文件、Domain、Prompt 或 CI。
- 新增 5 项主线 HTTP/SQLite 候选接缝测试（f419e4c），与 45 项候选单元一起通过；
  全量 532 passed / 16 skipped，前端 186、Chromium 4、lint/build/OpenAPI/Ruff/
  compileall/pip check 和 audit 0 通过。测试没有实施 C 的自动调度或结果发布。
- 同步当前交接、候选契约和设计边界，准备独立 PR 正文及 C 四项适配回执模板；
  没有新增共享字段或定稿未经确认的存储方案，原用户脏工作树保持不变。
- gh 已安装但仍未登录，PR 创建/远端 CI 不冒称完成；本 A 分支发布状态以远端 HEAD
  核实，后续进入正式 Reviewer 与 CI 审查。

- C 按 `C_D_NEXT_STEPS_2026-10-08.md` 完成第二批：建立集成分支
  `codex/c-single-scene-runtime-20261008` 并合并 A 的单场景编排
  （`origin/codex/a-single-scene-orchestration-20261001`，合并提交 `5c2a412`）。
- 新增 `notes/handoffs/C_INTEGRATION_PROPOSAL_2026-10-09.md`：原子 claim 与版本
  标识、一次性事务发布与回滚、validation 用 `ArtifactDependency` 固定关联（不新增
  共享字段）、发布后 VERIFY/COMPLETED 口径四项接入方案，附 4 项待 A 冻结的决策点。
- 新增 `packages/storage/single_scene_runtime.py`（条件 UPDATE claim / 文件先行+
  单事务发布+仅清理本次文件 / 按固定关联解析 validation）与
  `apps/api/single_scene_runner.py`（后台执行器：claim 继承 → 新 Session 读精确输入
  → `execute_single_scene` → outcome 分流发布/写回），`POST /resume` 由此真实接通
  A 的 ADAPT→DERIVE→VERIFY 生产链；202 仍只表示"已领取并派发"。
- 定位并修复生产链五个连环缺陷：①HTTP 层把 claim 前 PENDING 原串传给后台 job，
  导致 job 恢复错误状态、写回全部被判 stale（run 卡在 RUNNING）；②test-only fake
  返回 JSON 字符串，违反 `LLMProvider.generate_json` 返回 `response_model` 实例的
  契约（VS1B_RAW_VALIDATION_FAILED/TypeError）；③后台 job 内部另取全局 settings 的
  `project_data_dir`，与请求的 patched settings 不一致（跨用例 `os.link` 版本冲突）；
  ④`publish_candidate` 未写发布后终态（docstring 声称 VERIFY/COMPLETED，实际保留
  ADAPT/RUNNING）；⑤`_stage` 版本冲突不带路径，已改为明确报错。
- resume 守卫顺序调整：RUNNING 优先返回 `RESUME_ALREADY_RUNNING`（跨进程也成立），
  再判通用 ADAPT/PENDING → `RESUME_NOT_AVAILABLE`。
- 新增 `tests/integration/test_single_scene_runtime_chain.py` 9 项生产链测试（成功
  全链+新 Session 读三类产物、重复 resume 零额外调用、Provider 失败/伪造台词不发布、
  pending 阻塞、canonical PENDING 兜底、生成期间 claim 失效拒发布、多场景拒绝、
  run 间不串版本）；判定用"后台任务结束"而非特定终态，覆盖 BLOCKED_REVIEW 与
  ClaimStale 分支；重复 resume 用门控 Provider 保证在途确定性。
- A 的联合测试 `test_runtime_single_scene_acceptance.py` 新增 autouse
  `_no_production_dispatch`：resume 现在真派发（无 DEEPSEEK_API_KEY 时写回 FAILED），
  与其"显式调用 VS1B 前后 checkpoint 不变"的断言竞争；屏蔽派发以保留 A 的原始
  验证范围，生产调度改由 C 的链路测试覆盖——此改动属 A 文件，需 A 确认。
- 门禁：551 collected / 0 failed、Ruff check、compileall、pip check 全通过；
  本地未跑 web（lint/build/vitest/openapi 漂移/audit）与 Playwright，以远端 CI 为准。
- PR #40 与 main 的 5 处 `notes/` 文档冲突已解决（代码无冲突，A 的编排已随
  PR #39 进 main），合并提交 `bb642df`；合并后又发现 A 新增的
  `test_single_scene_candidate_mainline.py` 5 项受同一"resume 真派发"竞争影响，
  按该文件声明的 "NOT production scheduling" 加同口径保护。
- **A 下发 `C_PR40_FIX_GUIDANCE_2026-10-09.md`**（基线 `main@dea2f44`，已合 PR #39/#41），
  定稿原四项接入方案，并提出三个必修项。C 已按指导修复：
  ①领取一致性——`resume_run` 只读一次 checkpoint 原串，校验/构造/CAS 全用同一快照，
  冲突 → 409 `RESUME_ALREADY_CLAIMED`、数据库故障 → 500 `RESUME_PERSISTENCE_FAILED`；
  ②异常脱敏——固定文案表取代 `str(exc)` 截断，日志只带 run/受控 code/异常类型，
  失败收尾改用可信 claim 状态，接入 `SingleSceneInputError`；
  ③后台任务生命周期——启动前占位 + 按句柄身份回收、新增 `drain_jobs()`、
  派发失败条件化还原（不留 RUNNING）。发布侧补 `_verify_candidate_binding`
  （run/project/source/structure 归属 + 单场景 + 角色本完整性 + 报告通过）。
- 新增 `tests/integration/test_single_scene_claim_and_error_safety.py` 11 项：
  领取时序注入（修复前返 202、修复后 409）、并发 resume 最多一次、敏感标记
  （Provider 工厂/输入解析/失败清理）、派发失败与取消收尾、发布绑定篡改回滚、
  A FAILED 诊断保留。`test_runtime_openapi_contract.py` 按"只验 HTTP schema"
  显式注入不执行派发器。
- 门禁：全量 555 passed / 16 skipped、Ruff、compileall、pip check 通过；
  组合用例（契约+链+安全）单独复跑 26 passed，顺序无关。
  本地仍未跑 web 与 Playwright，以远端 CI 为准。

## 2026-10-08

- C 按 `A_C_D_NEXT_STAGE_EXECUTION_PLAN_2026-10-01.md` §3 完成第一批接收：在
  `feat/c-runtime-persistence` 上 ff 同步后合并 A 联合验收分支
  `codex/a-single-scene-joint-acceptance-20260930`（`9599f57` + `fc2821a`），
  变更范围核验仅含：REASSIGN_SPEAKER 必填 `type`、decision_id 请求模型 422 校验、
  12 项联合测试与 OpenAPI 同步；复核/持久化/receipt 原子语义未被改写。
- 接收后推送触发远端 CI：Python 通过；Web 因 `npm audit --audit-level=high` 失败
  （braces CVE-2026-93687 无补丁版本 + source-map-js CVE-2026-93749 < 1.2.2，
  均为 2026-09-18 新披露的高危 DoS advisory）。C 修复：
  `package.json` 新增 `overrides.source-map-js@^1.2.2`（postcss 传递依赖升级到已
  补丁的 1.2.2）；`@typescript-eslint/*` 7.18.0 → 8.71.1（v8 已用 tinyglobby/picomatch
  替换含漏洞的 globby→braces 链，eslint peer 兼容 ^8.57）。升级后 `npm audit` 0
  漏洞，lint/build/vitest 27 通过、OpenAPI 无漂移；本地 Python 门禁 481 passed /
  16 skipped、Ruff、compileall、pip check 全通过。本地未跑 Playwright（CI ubuntu
  自带 Chromium 执行），该门禁以远端 CI 结果为准。
- resume 真实 Provider 调度、validation artifact 物化仍为第二批范围，未随本批实现。
- [D 同步补充] 同日后半：C PR #34 第一批经正式流程合入 main（`0f5fa34`，含
  `9599f57`、`fc2821a` 与依赖安全修复 `4bba4aa`）；D 按 `C_D_NEXT_STEPS_2026-10-08`
  关闭 PR #38 依赖安全门禁——`@typescript-eslint/*` 7.18.0 → 8.71.1 +
  `overrides.source-map-js@^1.2.2`，基于整合后的 package.json 重新生成唯一锁文件，
  `npm audit` 0 vulnerabilities（提交 `c2371d9`）；随后同步 main、按事实整合本文件
  与锁文件冲突（不整份取任一侧）。真实 resume Provider 调度、validation artifact
  物化仍为第二批范围，未随本轮实现；D 真后端浏览器验收待 C 运行接入 PR 就绪后执行。
- [D lint 修复 + 全量门禁验证] 同日晚间：升级 ts-eslint 8.71.1 后暴露的前端 lint
  异常全部收敛——删除 client.ts MOCK-ONLY/DEMO 段 8 处裸参数表达式语句；7 处
  未使用参数按 `argsIgnorePattern: ^_` 加 `_` 前缀；EvidenceLevelTag /
  TransformationBadge 的 KNOWN_* 数组改为纯类型字面量。提交 `a005640`（在
  `492d679` merge 之上，3 文件 +9/−19）。全量门禁复验：lint 0 errors / 0 warnings、
  `npm ci` + `npm audit` 0 vulnerabilities、vitest 13 files / 186 tests passed、
  tsc + vite build 通过、OpenAPI 契约由真实 `apps.api.main.app.openapi()` 再生成
  零漂移、Playwright e2e 4 passed、pytest 482 passed / 16 skipped、ruff clean、
  compileall / pip check 通过、`git diff --check` 干净。

## 2026-10-01

- 补充完整 A/C/D 执行安排：第一批接收修复、第二批生产闭环、A/C 目录与接口边界、
  validation 当前为 null 的接线缺口、合并顺序、验收矩阵、通知和 Agent 提示词。
  已核实源分支 refs 未变化；本轮仅文档，不改运行代码，不执行付费调用或代为合并。
- 检查 D 新交付 `29a935c`，与 main 相差 100 behind / 4 ahead；隔离分支吸收 C/A
  联合验收基线，不覆盖原工作树用户文件、不修改成员源分支或 main。
- 关闭本报告列出的契约/队列/幂等/继续执行/循环/异步覆盖/null/导出阻断，未引入
  新 Domain、Prompt、调度实现或 v0.2 规则；还原版权资料与 .workbuddy ignore 保护。
- 验证：186 前端测试、4 Chromium route simulation、482 Python passed / 16 skipped；
  lint 0 errors / 0 warnings，build、Ruff、compileall、pip check、OpenAPI 稳定性通过，
  npm audit 0 vulnerabilities。保留大 chunk 和上游 deprecation 警告，不冒充远端 CI。
- 新增审计报告与 AI_HANDOFF，更新前端 README 和全局 Next Action；真实生产调度、
  原子发布、刷新恢复、C/A 合并与远端验收仍在后续范围。
- 实现提交 `a2c68e6` 推送到独立 A 修复分支，经 SSH refs 核实；main、D `29a935c`、
  C `c580323` 和 B `0211131` 均未改变。提交后再次生成 OpenAPI，无 tracked diff。
- 用户已把完整 A/C/D 分工文档发给组员；没有将发送通知等同于组员确认接收。
- 查询远端 main/C/D 源分支没有新提交，从后端 `fc2821a` 创建独立 A 工作树/分支，
  避免依赖未合入的 D UI，也保留原工作树用户 notes 的全部未提交改动。
- 新增 A-owned typed candidate pipeline、原创合成 fixture 和 45 失败/成功门禁测试，
  只接受整个结构为一个场景；不改 C storage/API、共享 Domain/Prompt 或前端。
- 通过全量 526 passed / 16 skipped、Ruff、compileall、pip check 与 diff 检查。
- 功能 `6004aa9`、调用计数修复 `ac3f035` 已推送本 A 分支；新增 AI_HANDOFF、
  内部契约和 C 接入 handoff。实际 logical dispatch 计数与第二次调用拒绝有回归证明。
- READY_TO_PUBLISH 仍为 VERIFY/RUNNING；生产 resume、原子发布、validation 绑定
  与 D 真后端验收未完成，没有新 PR、远端 CI 或 main merge 的完成声明。

## 2026-09-30

- A 基于 `origin/pr34@c580323` 建立独立联合验收分支，未修改原工作树的用户未提交文件。
- C 原有复核/持久化/API/OpenAPI 30 项通过；新增合法改派测试发现缺少必填 `type`，
  已显式传入 REASSIGN_SPEAKER；非法 decision_id 统一在请求模型阶段拒绝为 422。
- 新增 12 项合成数据联合测试，覆盖 CONFIRM/改派、receipt 重放、checkpoint 重新读取、
  旧结果失效、一次 VS1B、legacy 非人物台词、角色本/证据校验、HTTP 结果和失败不落库。
- Python 全量 481 passed / 16 skipped；Ruff、compileall、pip check、diff 检查通过。
- C/main-recovery 前端 lint、27 单元测试、构建、OpenAPI 生成、3 浏览器 smoke 通过；
  npm audit 0 vulnerabilities。不是对 D 旧分支的全量门禁，不冒充远端 CI 或真实端到端联调。
- C PR #34 的远端 head、D 分支及 main 未被本轮自动修改；A 的补丁、边界与 C/D 接收步骤
  写入 `notes/handoffs/A_SINGLE_SCENE_JOINT_ACCEPTANCE_2026-09-30.md`。
- A 补丁提交 `9599f57` 已推送到独立 A 分支，经 `git ls-remote` 核实；同次核实 main、
  C、D 与 B PR #36 的源分支 head 均保持不变。PR 创建、远端 CI 与合并状态未冒称完成。

## 2026-09-29

- C 按 `notes/handoffs/A_B_C_NEXT_STEPS_2026-09-29.md` 收尾 PR #34（分支
  `feat/c-runtime-persistence`）：
  - 先 `--ff-only` 快进到 A 的修复 `e09a311`（expected version 必填、checkpoint
    compare-and-swap 取写锁、`os.link` 不覆盖发布、失败不删已提交产物），再合并
    `main@8f84bb4` 解决 GitHub 不可合并状态（project_state 冲突以 main 为基底）；
  - 按 C/D Issue 为五个 Runtime 端点声明具名响应模型并经 `response_model=` 纳入
    OpenAPI：`StructureSnapshotResponse`、`SourceSpansResponse`、`AcceptReviewResponse`、
    `ResumeAcceptedResponse`（202 语义不变，`accepted` 只表示领取资格，真实 Provider
    ADAPT 调度仍留后续 PR）、`RunResultsResponse` + `ArtifactEnvelope`；嵌套内容复用
    `StoryStructure` / `SourceSpan` / `RunStatus` / `CanonicalScreenplay` / `Rolebook` /
    `ValidationReport`，未就绪字段用真实 null/空列表语义，不用 `Any`；
  - 产物内容按 artifact type 经 Domain 模型校验，坏内容返回 500 `ARTIFACT_CONTENT_INVALID`；
  - 新增 `tests/test_runtime_openapi_contract.py`（6 项：五个 schema 非空、共享类型引用、
    202 保持、真实响应过模型校验、物化内容校验）；
  - 修复 `tests/test_vs1b_runner.py` 在 Windows 本地因 POSIX 权限位模拟失败的断言
    （CI 在 ubuntu-latest 上仍执行 0o600 断言，不影响门禁）；
  - 合并后基线全量 469 passed / 16 skipped，Ruff、compileall、pip check 通过，
    `openapi:export` 导出的 JSON 含全部五个响应模型；Web `npm ci`/types/build 门禁
    在本分支补跑中。
- PR #31 已合并到 `main@d05a072`。A 在该基线上执行 Golden 场景 1 的真实诊断：
  `deepseek-chat` / `screenplay_generate@v0.1`，1 次物理请求、0 次 repair；生成
  19 个块，12/12 台词引用恰好一次。A 独立复核 Domain、跨产物引用和证据完整性均通过。
  输出仅保存在仓库外的私有本地文件；详情见
  `notes/reviews/A_VS1B_REAL_SCENE_DIAGNOSTIC_2026-09-29.md`。B 语义验收待完成。
- PR #31 与 `main@ea9ff13` 对齐后的最终 head `ee49404` 已通过 Python/Web CI；
  Golden 场景 1 的离线预检为 20 spans / 12 条 review-clear 台词，
  其中 1 条 `INNER_VOICE` 仍是 B 的候选标注，并非正式语义质量门槛。
  该合并前阶段真实 Provider 调用为 0；后续单场景真实结果见本日上一条。

## 2026-09-28

- PR #33 的 B1 评测包已合并；Golden 场景 1 的非人物台词候选标注为 1 条
  `INNER_VOICE`。PR #31 的诊断需从原 11 条人物台词扩为 12 条全台词，
  并保留原文顺序与 REVIEW-first 门禁；此处不表示候选标注已成为正式质量门槛。
- PR #31 与 `main@ea9ff13` 的状态文档冲突已作范围内协调；Golden 场景 1
  的预检为 20 spans / 12 条 review-clear 台词，全量 Python 测试、Ruff 与源码编译
  离线通过，真实 Provider 调用仍为 0。新 head 的 CI 仍待验证，不沿用旧 PR head 的绿色状态。

## 2026-09-25

- 从 `main@148cde4` 创建独立 `codex/a-review-acceptance-v01`，复核接受统一更新 canonical
  台词状态、运行待办和下游失效指针，避免 VS0 只清运行待办导致 VS1B 再次暂停。
- 新增 A/C Runtime 交付契约，明确新结构绑定、receipt 重放、过期版本、原子保存和显式 resume。
  C 现有两类保存 helper 各自 commit，原子事务仍需 C 实现；本批不宣称 HTTP/完整 P0 已接通。
- PR #32 已提交待审查；本地独立 Python 3.12 环境 365 项测试通过，Ruff、compileall、pip check 通过。
  持久化回归确认场景 2 的复核结果重读后可进入 ADAPT，并以假 Provider 完成 52 条台词。

## 2026-09-24

- 验证 `main@148cde4` 包含 PR #27/#29/#30：B 的 VS1B Prompt、A 的 raw normalizer/review
  gate 和一场 fake-first 编排。PR head 的 Python/Web CI 与合并前全量回归均通过；真实
  `ADAPT_SCENE` Provider 调用仍为 0，P0 垂直切片尚未完成。
- A-owned 单场景诊断入口已提交 draft PR #31：只选 Golden 场景 1（20 spans、11 条非
  PENDING 台词），预检拒绝待复核场景；传输重试关闭，最多一次结构修复。隔离 Linux
  环境的全量 Python 测试、Ruff、compileall 与预检通过；`--execute` 在凭据门返回
  `CREDENTIALS_MISSING`，真实 Provider 请求为 0。

## 2026-09-23

- 核验 `origin/main@d856e4d` 已包含 PR #21–#25：VS1A、B Prompt feasibility、C Provider
  runtime controls、A3 deterministic core 与 D frontend recovery 均已合并。
- 将历史 `CREDENTIALS_MISSING`/`A3 NOT_STARTED`/`D NOT_MERGED` 状态纠正为仓库真实状态；保留
  real VS1A quality gate 未通过、VS1B 未开始和 D Mock-first 的边界。
- 按 B 的 `STOP_PROMPT_ONLY` handoff 冻结 v0.2 production promotion：exact invariants 归 A，
  bounded completion 归 C，真实歧义归 Human Review，不创建 v0.3。
- 在独立 `codex/a-mainline-ci` worktree 开始统一 CI：Python pytest/Ruff/compileall/pip check；
  Web npm ci/lint/Vitest/build/OpenAPI drift/npm audit/Playwright。Provider calls 为 0。
- 本地复验统一门禁：268 pytest、27 Vitest、3 Playwright 通过；Ruff、compileall、pip check、
  npm lint/build、OpenAPI deterministic regeneration、npm audit 与 YAML parse 均通过。唯一已知
  非阻断项是前端约 1.20 MB bundle warning 与上游 Starlette/AnyIO deprecation warning。

## 2026-09-19

- 在独立 detached worktree 对 `origin/feat/a-vs1a-real-structure-v0.1@adf04ce` 完成只读审计；
  `origin/main@ba96c64` 是其直接基线，分支 ahead 4 / behind 0，synthetic merge 无冲突。
- 九项重点全部通过：`run_vs1a()` 保持最小 orchestration；Recording Fake 仅存在 tests；FULL
  动态执行 `1 + N` 次调用且 N 来自 canonical Scenes；完整 Scene spans/cast 精确传入并拒绝
  duplicate/missing；失败 fail-fast；pending 复用 `needs_review()`/`next_phase()`；production 无
  screenplay dependency。
- 复验 11 VS1A focused、110 Agent、15 integration、242 full tests 全部通过；Ruff、compileall、
  pip check、diff check 与 cross-owner scope audit 全部通过。唯一 warning 为上游 Starlette/AnyIO
  deprecation warning。
- 远端分支已发布，但 `refs/pull/*/head` 未检测到该 HEAD，因此状态为
  `VS1A_AUDIT_PASS / MERGE_READY / PR_NOT_CREATED`；本轮未修改或合并 main。

## 2026-09-15

- 验证 PR #18/A5.1a、PR #19/A5.1b、PR #20/Prompt Runtime 均已进入
  `origin/main@ba96c64`；两个 B runtime assets 均为 `APPROVED_FOR_RUNTIME`。在 clean detached
  baseline worktree 通过 231 项 full regression，未触碰原有脏工作区。
- 从该 main 创建 `feat/a-vs1a-real-structure-v0.1`，新增基于 `LLMProvider` dependency injection
  的最小 VS1A orchestration：structure 单次调用、canonical Scene 逐场 dialogue 调用、完整 spans/
  cast hard gate、A5.1a/A5.1b assembly、稳定 pending 合并和既有 `needs_review()/next_phase()` 路由。
- 新增 test-only recording fake 与 structure/one-scene/full smoke runner；11 个 focused 用例覆盖
  S0/S1/FULL、动态 `1 + N` 调用、无 screenplay、六类失败传播及 REVIEW/ADAPT。
- VS1A 分支通过 110 Agent、15 integration、30 Domain、242 full tests，以及 Ruff、compileall、
  pip check 和 diff check；Domain、Prompt、C/D production、Golden 与 screenplay 均未修改。
- credential gate 确认当前没有 `DEEPSEEK_API_KEY`，所以没有发起真实 Provider 请求、没有保存
  raw response，也没有声称 S0/S1/FULL real PASS；状态为
  `VS1A_IMPLEMENTED_TESTED / REAL_PROVIDER_CREDENTIALS_MISSING`。

## 2026-09-14

- 确认 A5.1a head 已通过 PR #18 合入 `origin/main@16eb932`；在独立 clean worktree 完成
  post-merge focused/full regression，未触碰原 A 工作区的未提交 notes。
- 从该 main 创建并发布 `feat/a-dialogue-normalizer-v0.1`。新增 strict per-scene
  `RawDialogueSet` adapter、speaker/cast policy、当前 Scene SourceSpan 边界验证、稳定排序、
  canonical DialogueLine ID、pending review routing 与 StoryStructure assembly。
- raw `reasoning`、`alternative_speakers`、`review_reason` 只保留为 adapter-local review payload，
  canonical `DialogueLine` 无 metadata leakage；Character、Scene、cast 与 shared Domain 未修改。
- A5.1b → A4 `REASSIGN_SPEAKER` → pending 归零 → `ADAPT` bridge 通过；Golden mechanical
  regression 精确复现 4 Scenes / 173 Dialogues / existing IDs 和动态 pending review。
- 通过 99 Agent、30 Domain、15 integration、192 full tests，以及 Ruff、compileall、pip check、
  diff check；未调用 LLM/Provider，VS1A 保持 `NOT_STARTED`。

## 2026-09-12

- 验证 PR #17 head `8aa4d11` 已通过 merge commit `9547d7c` 进入 `origin/main`；B focused、
  VS-0、Domain、full regression、Ruff、compileall 与 pip check 全部通过，状态记为
  `PR17_MERGED_MAIN_VERIFIED / B_CONTRACT_COMPLETE`。
- 从该 main 在独立 clean worktree 创建 `feat/a-structure-core-normalizer-v0.1`，未 stash、reset、
  clean 或修改原 A 工作区的未提交文件。
- 在 `packages.agent` 增加 strict B raw models 与纯确定性的 A5.1a structure-core normalizer：
  复用 Domain ID helper，严格验证 SourceSpan，先扫描/filter alias conflict，再 materialize
  Character/Scene/cast_ids，并保留 unresolved/pending-review facts；不生成 DialogueLine。
- 新增 raw shape、deterministic ID、输入不可变、SourceSpan、cast 与 alias A-E focused regression，
  并机械投影现有 B Golden 做 fixture-driven core 验证；Golden 文件未修改。
- A5.1a 通过 19 focused、9 B contract、3 VS-0、30 Domain、170 full tests，以及 Ruff、
  compileall、pip check、diff check；A5.1b、LLM、C/D、DB/API、Domain 均未实现或修改。

## 2026-09-04

- Created initial GPT/Codex collaboration context for member A.
- P0/P1 boundary set to Local Canon vs Project Memory.
- A owns corrections / deterministic validation.
- Phase / Task separation adopted.
- Inspected repository: only `notes/` existed; no Git metadata or implementation was present.
- Added minimal Python project, governance baseline, PR checklist, and ADR directory.
- Implemented and tested Domain Schema v0.1 in `packages/domain/`.
- Added strict evidence validation and Rolebook internal line-text consistency.
- Domain pytest: 14 passed; ruff and compile checks passed.
- Git branch/status/diff and team PR workflow remain blocked until repository initialization.
- Formal repository migration attempted: HTTPS clone failed because no credentials were available.
- SSH access also failed with `Permission denied (publickey)`; formal repository remains uninspected.
- A1 status changed to `IMPLEMENTED_TESTED_LOCAL_ONLY`; no formal branch, commit, push, or PR was created.
- Formal repository successfully inspected at `main` commit `8835660`; only README existed.
- Created `feat/a-domain-schema-v0.1` from clean `main` and migrated the scoped A0/A1 files.
- Preserved the formal README content and merged development/governance guidance instead of overwriting it.
- A1 revalidated in a fresh formal-repository environment: Domain/full pytest 14 passed; ruff, compileall, and pip check passed.
- A2 status wording corrected: Phase/Task enum contracts exist, while AgentState integration and transitions remain not started.
- Created local commit `c50eccb` (`feat(domain): add P0 domain schema v0.1`).
- Push to `origin/feat/a-domain-schema-v0.1` failed because the environment had no usable HTTPS GitHub credentials; PR was not created.
- Interactive HTTPS push later succeeded; remote branch `origin/feat/a-domain-schema-v0.1` was created at `858d6c6`.
- GitHub write access is VERIFIED and A1 status is now `A1_PUBLISHED / PR_PENDING`.
- Added `notes/README.md` to define document precedence and prevent v1.1/v1.2 ambiguity.
- Preserved engineering design v1.1 as history and added v1.2 as the current P0 engineering baseline.
- Added the team ownership supplement and updated stable/dynamic context to reference the formal notes set.

## 2026-09-05

- Verified local HEAD and `origin/feat/a-domain-schema-v0.1` both point to `775ef80`.
- Marked notes and status synchronization as published; no local commits were pending at inspection time.
- Added the next-stage decision gate: finish PR review/merge before starting A2.
- Recorded A2 as the next candidate only after Domain v0.1 is merged and revalidated on `main`.
- Re-audited the A1 branch against `origin/main`: 18 expected files changed, no B/C/D owner directories, and `git diff --check` passed.
- Re-ran formal-repository regression: Domain pytest 14 passed, full pytest 14 passed, ruff/compileall/pip check passed.
- Re-verified frozen Domain v0.1 fields and enum contracts by runtime introspection; no contract/documentation mismatch found.
- PR status could not be queried from Codex because no authenticated PR tool is available; PR remains `PENDING` and requires user action.
- Implemented A1.1 deterministic ID helpers, typed CorrectionRule payload variants, top-level
  artifact schema versions, CHARACTER speaker invariant, and future `apps*` package discovery.
- Added the AI Semantic Contract Matrix with all unconfirmed semantic decisions marked
  `PENDING_B_REVIEW`; no speculative AI fields were added.
- Created engineering baseline v1.3 and ADR-011; retained v1.1/v1.2 as historical baselines.
- Revalidated A1.1 locally: Domain/full pytest 25 passed; ruff, compileall, pip check, editable
  install, and git diff check passed.
- A2 AgentState/RunStatus implementation remains not started and gated on A1.1 review/merge/main regression.

## 2026-09-06

- Audited C's latest three review comments against the actual A1.1 branch.
- Classified AgentState/RunStatus as `DEFERRED_TO_A2 / KNOWN_NEXT_DEPENDENCY`, not an A1.1
  Domain defect.
- Verified `packages*` + `apps*` discovery and the prior successful editable install;
  no pyproject change was required.
- Clarified NormalizedDocument and P0 Chapter as C-owned private parser types, with shared
  Chapter modelling deferred to P1.
- Recorded `NO_NEW_DOMAIN_CONTENT` and `NO_RUNTIME_CONTRACT_CHANGE`; Domain v0.1.1 runtime
  files and tests were not modified.
- Added B/C dependency matrices, review closure checklists, and stage dependency graphs to v1.3.
- Aligned PR state by marking the existing first PR without marking review/merge workflow complete.
- Split repository push status, clarification publication status, and B/C review states into
  independent fields.
- Reframed P0 checkboxes as runtime/end-to-end capabilities rather than Domain definitions.
- Recorded C own-branch work as reported but not integrated or tested on main.
- Clarified Domain Contract revision v0.1.1 versus artifact `schema_version = "0.1"` and artifact
  revision `version`.
- Recorded B's final review result as `BLOCKING_CHANGE_REQUIRED` with one blocking item and no
  requested field additions.
- Added the `ScreenplayBlock` invariant
  `block_type == DIALOGUE → non-empty speaker_id`, including missing/empty/whitespace rejection
  and a positive contract test.
- Advanced the Domain Contract revision to v0.1.2 while keeping artifact
  `schema_version = "0.1"`; A2 remains not started.
- Revalidated the formal repository: Domain/full pytest 29 passed; ruff, compileall, and pip
  dependency checks passed. B re-review is still required.
- Integrated B's remote `ebf5f55` semantic matrix completion by rebasing the two local commits;
  the matrix is now `COMPLETE`, while B's recorded final result remains
  `BLOCKING_CHANGE_REQUIRED` until the v0.1.2 fix is re-reviewed.

## 2026-09-07

- Verified PR #1 merged A1/A1.1/A1.2 Domain Contract v0.1.2 into `main` at `1f34c02`.
- Verified PR #2 merged C Runtime Foundation into `main` at `7d1a501`.
- Audited the 16 Ruff failures at `7d1a501`: Domain scope passed; every failing line was introduced
  by PR #2; pre-PR main passed under the same Ruff executable and current configuration.
- Verified PR #3 merged duplicate-upload handling and SQLite parent-directory fixes at `3d281f6`.
- Verified PR #4 merged the 16-error Backend/Runtime lint fix at `523ea1c`.
- Configured the repository remote to use the repository-scoped SSH deploy-key alias and completed
  an authenticated `git fetch origin main`.
- Fast-forwarded local `main` to `523ea1c`; local HEAD and `origin/main` matched with a clean tree.
- Revalidated `main@523ea1c` in a detached worktree: Ruff 0.16.6 passed, full pytest reported
  57 passed, and `pip check` reported no broken requirements.
- Closed the A1 merge/main-regression gate and marked A2 ready but not started.

## 2026-09-08

- Verified that PR #6 merged the prior state-sync documentation; fast-forwarded `main` to
  `9d82102` and passed the 57-test, Ruff, and dependency baseline gate.
- Created `feat/a-agent-state-v0.1` from the clean, verified main baseline.
- Audited C's current runtime shape read-only: `AgentRun.id/project_id/stage/status/checkpoint/error/
  created_at`, no phase/task split, no typed run response, and no `/runs` endpoint.
- Implemented strict Pydantic v2 `AgentState`, `AgentError`, `RunLifecycleStatus`, `RunStatus`, public
  imports, deterministic review/projection helpers, and all P0 phase routes.
- Reused Domain `Phase`, `Task`, and `ValidationIssue`; Domain, C runtime, and D frontend files were
  not modified.
- Added ADR-013 because ADR-012 was already occupied by the dialogue-block speaker invariant.
- Created the v1.4 Agent Runtime Contract baseline and issued B's P0 AI deliverables handoff.
- Recorded D PR #5 as `BLOCKING_CHANGES_REQUIRED / D_FIX_IN_PROGRESS / NOT_MERGED`; it remains an
  independent frontend gate and does not block A2.
- Passed all A2 completion gates: agent 38 passed, Domain 29 passed, full pytest 95 passed, Ruff,
  compileall, pip check, and `git diff --check`.

## 2026-09-09

- Refreshed `origin/main` and `origin/feat/frontend`; audited D PR #5 at `4829f1f` from a detached
  temporary worktree without modifying D, main, or A2.
- Verified the previous audit SHA is still an ancestor; D added one fix commit and is currently two
  commits behind and four ahead of main. Synthetic merge inspection found no conflict.
- Closed B1 conflict markers and B4 lint. Lint passed with 25 warnings.
- Kept B2/B7 open because no lockfile exists and `npm ci` failed; kept B3 open because production
  build still fails TypeScript/Vite configuration checks.
- Kept B5 open because two Vitest suites fail import resolution and execute zero tests; kept B6 open
  because the Playwright script/config/dependency roots do not produce a runnable smoke test.
- Marked B8 and B9 partially fixed: provisional labels and some core names improved, but Domain
  v0.1.2 and A2 lifecycle/Task/RunStatus incompatibilities remain.
- Verified the dev server and seven SPA routes returned HTTP 200 shells; browser visual/runtime
  review remains required, and the stale `structure.dialogue_lines` access is a likely runtime error.
- Recorded the complete evidence and required D fixes in
  `notes/reviews/D_FRONTEND_PR5_DELTA_REAUDIT.md`.
- Verified `origin/main@f6a40ca` contains A2 through PR #8 and merged latest main into
  `feat/c-runtime-align` without conflict; no A2 or Domain code was changed.
- Reproduced the PR #7 blocker against the legacy physical `agent_runs.stage` schema, then retained
  that physical column, mapped it only to `AgentState.phase`, and kept Task checkpoint-only.
- Added a legacy-schema regression covering physical column inspection, canonical persist/load and
  HTTP GET projection; fresh run tests reported 9 passed.
- Passed A2 38 tests, Domain 29 tests, full pytest 108 tests, Ruff, compileall, pip check and diff
  checks. A separate real SQLite smoke passed project/source → POST analyze → GET run and confirmed
  the canonical OpenAPI schemas.
- Added ADR-014 and `notes/handoffs/C_RUNTIME_ALIGNMENT_FOLLOWUP.md`; storage/API ownership returns
  to C after PR #7 merge. B delivery and D blocker states were left unchanged.
- Pushed the synchronized compatibility fix, regression test and documentation commits to the
  existing `origin/feat/c-runtime-align` branch so PR #7 can enter final manual review.
- Verified PR #7 merged into `main@595fb6d`; post-merge A2 38, Domain 29, run API 9 and full 108
  tests passed with Ruff, compileall, pip check and diff checks.
- Marked the cross-owner runtime fix complete and returned storage/API ownership to C.
- Created `feat/a-corrections-v0.1` from verified main and implemented pure deterministic
  `apply_correction()`, `get_affected_artifacts()` and `record_correction_resolution()` helpers.
- Added ALIAS_REMAP, REASSIGN_SPEAKER, stale-input, idempotence, review bookkeeping, fixed affected
  artifact mapping, multi-review and final REVIEW → ADAPT tests.
- Passed 23 focused correction tests, 61 agent tests, 29 Domain tests, 9 run API tests and 131 full
  tests; Ruff, compileall, pip check and diff checks passed. Domain and C production code were not
  modified.
- Pushed `feat/a-corrections-v0.1` to origin; A4-min now awaits PR creation and final review.
- Re-fetched `origin/main` and `origin/feat/a-corrections-v0.1`; confirmed A4-min is based on the
  latest main with `behind=0`, `ahead=4`, no Domain or C/D production changes, and a clean scope.
- Re-ran the A4-min final gate: 23 correction tests, 61 Agent tests, 29 Domain tests, 9 run API tests
  and 131 full tests passed; public imports, Ruff, compileall, pip check and diff checks also passed.
- Confirmed the local and remote A4 heads both point to `27eafa9`. The environment has no `gh`
  executable, so PR creation remains manual; no PR number or merge state was fabricated.
- Synchronized the completed read-only B first-submission audit into project context without
  modifying branch B: its Golden parser/Domain/reference checks passed, while rights-safe data and
  the `RawCharacter` mapping statement remain merge blockers pending B's independent revision.

## 2026-09-11

- Completed the read-only B revision delta audit from `1f4581e` to `864bf32`; the previous audited
  commit is an ancestor, and B is behind main by zero and ahead by two commits with no synthetic
  merge conflict.
- Confirmed only the three reviewed prompt/annotation files changed; Golden, source spans and
  expected structure remained unchanged and their parser, Domain, reference and deterministic-ID
  checks were revalidated.
- Closed the RawCharacter-to-Domain mapping, screenplay REVIEW-first and annotation metadata
  blockers. The decision is `BATCH1_MERGE_READY_WITH_VS1_FOLLOWUP`, with no required B change
  before Batch 1 merge.
- Reclassified rights-safe replacement as a public/course release risk rather than an internal P0
  technical blocker. Kept the schema-valid screenplay pause response as a VS-1 follow-up and
  deferred Issue #10 alternative-speaker handling to A without requesting B changes.
- Verified B Batch 1 merged through PR #9, A4-min merged through PR #12, and the subsequent A4/B
  state reconciliation merged through PR #14 into `main@33e11ed`.
- Temporarily took over PR #13 and fixed its C3 environment-key drift by documenting
  `MAX_SOURCE_HANZI`; added config parsing and API Hanzi-threshold coverage. The branch head
  `9a284ba` passed 35 focused and 137 full tests and is awaiting delta review/merge.
- Created `feat/a-vs0-fixture-integration` from `main@33e11ed` and implemented a deterministic,
  fixture-driven VS-0: real C parser → exact 219 Golden spans → Domain-valid StoryStructure → three
  actual pending reviews → confirmation/two speaker corrections → REVIEW to ADAPT.
- Added a test-only 11-block `ScreenplayScene` fixture with valid evidence/reference checks and a
  concise smoke runner. No real LLM/API/DB, candidate normalization, Issue #10 handling or real
  ADAPT generation was implemented or claimed.
- VS-0 passed 3 focused integration tests, 61 Agent tests, 29 Domain tests, 9 run API tests and 134
  full tests, plus Ruff, compileall, pip check and diff checks before documentation reconciliation.
- Verified PR #13 is present in `main@fb9014e`; `MAX_SOURCE_HANZI`, real `Settings.from_env()`,
  Hanzi-threshold behavior, 35 focused tests and the 137-test main regression all passed.
- Merged `origin/main@fb9014e` into VS-0 without conflicts. Its main relation changed from
  behind/ahead 3/3 to 0/4 before this documentation commit, with no new production-scope delta.
- Revalidated the VS-0 semantics: exact 219 spans; 12 characters, 4 scenes and 173 dialogues with
  no invalid references; three reviews resolved as one confirmation and two corrections; final
  REVIEW to ADAPT; 11 TEST_ONLY screenplay blocks with valid speaker/evidence references.
- Passed 3 focused integration tests, 61 Agent tests, 29 Domain tests, 9 run API tests and 140 full
  tests after the main sync, plus the smoke runner, Ruff, compileall, pip check and diff checks.
- No existing VS-0 PR was discoverable and `gh` is unavailable, so PR creation remains a manual
  action. VS-0 itself remains unmerged.
- Verified VS-0 merged through PR #15 into `main@5972ce7`; the main baseline passed its 3 focused
  integration tests, smoke runner, 29 Domain tests, 61 Agent tests, 9 run API tests and 140 full tests.
- Created `feat/a-extract-structure-contract` from the clean verified main baseline and added the
  additive `Task.EXTRACT_STRUCTURE` value without adding a Phase, field, API enum or database column.
- Verified Task serialization/parsing, AgentState and checkpoint JSON roundtrips, RunStatus
  projection and generated OpenAPI enum impact. Existing Task values remain unchanged.
- Documented `structure_extract@v0.1` as one P0 monolithic `ANALYZE / EXTRACT_STRUCTURE` call;
  fine-grained structure tasks remain reserved and are not double-counted.
- Marked the v1.3 `alternative_speakers` requirement as superseded: it remains raw/review-only
  metadata and is not a canonical `DialogueLine` field. Artifact `schema_version` remains `"0.1"`.
- Issue #10 passed 5 focused, 30 Domain, 63 Agent, 10 run API and 144 full tests, plus Ruff,
  compileall, pip check and diff checks before final documentation reconciliation.
