# project_state.md

> 用途：项目唯一的动态状态文件。
> GPT 与 Codex 每次工作前都应读取本文件；每次完成实质任务后只更新与该任务直接相关的条目。
> 本文件必须描述**仓库真实状态**，不能把计划写成已完成。

# 0. Metadata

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
