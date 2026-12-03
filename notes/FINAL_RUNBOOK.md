# 期末版本启动与验收指南

## v3 优先使用

最新文件为`data/real_acceptance/natural-10k-final-20261201/final-performance-v3/孤独者-万字全文最终候选包-v3.zip`。
已完成AGENT逐段初次内容复核；解压后`python verify_bundle.py`可验证材料绑定，不替代阅读与Word实机检查。
请重点检查单元22/23的叙述与单元27的引语提示，详见[本次验收指南](reviews/A_NATURAL_10K_SEMANTIC_REVIEW_2026-12-02.md)。
以下v2及更早材料保留追溯，不作为最新验收对象。

## v2 优先使用说明

请使用`data/real_acceptance/natural-10k-final-20261201/final-performance-v2/孤独者-万字全文最终候选包-v2.zip`。
解压后在该目录运行`python verify_bundle.py`，无需仓库或联网。包内映射通过不等于最终语义验收。
然后用Windows Word打开全文及5角色稿，核查人物/台词连排、长台词分页、字体和间隔。
详见[本轮记录](reviews/A_NATURAL_10K_DELIVERY_V2_2026-12-02.md)。以下v1说明仅供历史追溯。

## 2026-12-02 最新万字交付

用户已允许不再逐次申请调用，累计不超过10元。旧STOP不改、不重建账本；新执行器逐请求保守预留，
从5.939492元承接，仅凭有效usage单次结算，未结算请求阻止后续请求。余额不是新费用，不相加重复计费。
当前7/7容量单元已接受，29叙事单元全文生成READY_CANDIDATE，累计7.308718元。
本批完整交付位于 `data/real_acceptance/natural-10k-final-20261201/final-performance/`：

- `孤独者-万字全文最终候选包-v1.zip`：下载后解压，先读包内“先读我.txt”。
- `word/孤独者-万字全文表演稿-v1.docx`：全文；同目录另有5份角色稿。
- `孤独者-万字全文表演稿-v1.html`：浏览器直接打开，无需SSH、服务或模型调用。
- JSON保留冻结来源、原候选、181条显式改编决定及原校验范围，不将原候选错误隐藏或改判。

只读核对（可重复执行，不收费、不改数据库）：

```bash
python -m scripts.run_natural_10k_final status
python -m scripts.verify_natural_10k_delivery
```

本批已导出，不要重跑付费准备或 `--save`/导出脚本覆盖它。生成过程使用原阅读导出、来源绑定表演复核及
共用Word渲染器；完整记录在 `notes/reviews/A_NATURAL_10K_FINAL_ACCEPTANCE_2026-12-02.json`。

用户验收：在展示电脑用Microsoft Word打开全文和5份角色稿，核查人物/台词跨页、长台词分页、三类字体、
角色名冒号与台词后间隔；抽查第3单元祖母归属、第8单元来源缺文提示、第19/20单元回忆与第24单元误猜。
不让非口播提示、书信或心里话自动变成演员台词。29编号是叙事单元，不是29个物理布景。
本批服务器检查不能代替Windows Word实际分页及用户作品签收；未发布、未提交推送。
以下启动说明包含历史状态，不再代表最新授权或进度。

## 最新开发：第三容量单元免费准备（尚未真实分析）

当前仍2/7单元已接受。第三单元51–80共30段/1949规范化字符，已在真实analyze_next入口的
一次性内存克隆中捕获唯一EXTRACT_STRUCTURE请求；不返回假响应、不保存预览日志、不改父库。
新增通用捕获函数支持显式索引/总数，核对完整消息/Schema/空local_canon/复合Prompt。
实际4000字符前文已用3999，含23段，遗漏28段/10人物提示；前缀摘要和审阅用人物清单单独保留，
不自动扩大上下文或把缺失解释为人物不存在。末来源范围36–50仅提示紧邻，不授权继承场景。

12项来源清单逐处引文/Unicode偏移校验，覆盖续谈未回答、编号、流言和辞退听说、计划教职与时间跳跃、
书摊→到访、不同祖母、也许傍晚/点灯、成语/欲言未说、比喻与回忆；清单不发模型。
没有当前local人物ID/身份决定、预定场数或模型效果结论，不等于完整叙事审核/作品签收。

私有材料 `data/real_acceptance/natural-10k-unit2-prepared-20261130/` 两JSON，目录700/文件600/Git忽略，
无新数据库；150份旧材料/父库/授权/STOP/账本不变。只读复验（无Provider和费用）：

```bash
python -m scripts.prepare_natural_10k_third_unit \
  --verify-saved data/real_acceptance/natural-10k-unit2-prepared-20261130
NATURAL_10K_THIRD_UNIT_EVIDENCE=1 \
  python -m pytest tests/test_prepare_natural_10k_third_unit.py -ra
```

新专项含私有材料39通过，关联92通过，全仓Ruff/compileall/pip check/diff通过；全量回归执行中。
本轮零新调用/费用、累计仍5.939492元，无新剧本/角色本/Word，未改正式Domain/HTTP/默认Prompt/生产包，
未新增Web/Windows/远端CI验收，未提交推送。旧付费授权耗尽，准备包无execute/accept/generate选项。
下一真实步骤建议单独批准第三单元1次结构请求/最多0.20元、首败停、原轮次2元/总10元限制；
尚未授权，调用前仍需核价格/上界与最新账本，不归属/接受/全文生成，不恢复旧STOP。
报告 `notes/reviews/A_NATURAL_10K_THIRD_UNIT_PREPARATION_2026-11-30.json`；
契约 `notes/contracts/natural_10k_third_unit_preparation_v0.1.md`。以下均为此前时点。

## 最新开发：第二容量单元已通过验证并接受

用户明确批准后，第二单元32段已完成AGENT来源绑定叙事审核：63片段连续覆盖，
背景/回忆/转述/现场/意图区分，25条人物话语不改，不自动批准内心口播或画外音。
七项人物映射已应用：连殳→项目魏连殳、我→项目我，其他五项显式NEW，不按同编号合并。
五来源区间不是五物理场景；第19段冻结输入原有衔接异常记录但不补写，此验收不认证原著完整性。

新私有 `data/real_acceptance/natural-10k-unit1-accepted-20261130/` 保存三文件（目录700/文件600，Git忽略），
Runtime导入revision1→接受revision2，检查点v12；重开、幂等及从父级重建历史通过。
145份旧证据/STOP/账本不变。当前实际 **2/7容量单元已接受**，51来源段、12来源区间、
30来源话语、10人物实体；candidate=null、下一单元索引2，无万字全文剧本/角色本/Word。
12份生成输入预览验证通过，原首单元7份请求/绑定不变；预览不是生成授权，也不替代作品签收。

只读复验（无在线Provider，不改库、不增加费用）：

```bash
python -m scripts.accept_natural_10k_second_unit \
  --verify-saved data/real_acceptance/natural-10k-unit1-accepted-20261130
SECOND_UNIT_NARRATIVE_EVIDENCE=1 \
  python -m pytest tests/test_accept_natural_10k_second_unit.py -ra
```

本轮专项含私有材料41通过/零跳过，关联117通过/1条件跳过，全量Python3730通过/201条件跳过/
1既有依赖警告（246.71秒），计数不相加；全仓Ruff/compileall/pip check/diff通过。
本轮零新增模型/生成调用和费用，累计仍5.939492元；旧5请求已用尽，余额不授权追加。
未修改生产包/正式Domain/HTTP/默认Prompt，未新增Web/Windows/远端CI验收，未提交推送。
下一步免费准备第三单元输入/前文/来源清单，再另行确认请求数、费用和首败停；全部单元接受后才能全文生成。
报告 `notes/reviews/A_NATURAL_10K_SECOND_UNIT_ACCEPTANCE_2026-11-30.json`；
契约 `notes/contracts/natural_10k_second_unit_narrative_acceptance_v0.1.md`。以下均为此前时点。

## 最新开发：第二单元离线归属及标签已接入Runtime

25条已保存真实话语片段已导入新私有 `data/real_acceptance/natural-10k-unit1-offline-review-20261130/`。
revision1父状态→2replay_saved_attribution→3review_character_profiles；plan.json、chapters.sqlite、
result.json、receipt.json四文件700/600。候选五区间归属齐全、pending为空；13个全局标签已移除，
原raw/core13标签、原文行为、时间限定和评价来源、人物/角色类型/台词均不改。
不把“爱吸烟”等全部判错，只限制为有原文依据的局部信息，不允许标签为新增动作/心理背书。

通用导入要求后续单元绑定完整已接受前缀摘要、实际有界原文context、run/source/unit身份及
原始请求/Prompt复合版本；导入/标签复核/接受/恢复都检查。旧首单元空字段不输出，旧检查点摘要保持。
实验Runtime新增无Provider命令，无正式HTTP/默认Prompt/Domain/SQLite表变更；不新增假调用轨迹。
通用本地工具apply_attribution_import_plan默认内存预览、--output仅新目录、--verify-saved从父级重建。

只读复验最新真实保存材料（不构造在线Provider、不追加费用）：

```bash
python -m scripts.prepare_natural_10k_second_unit_review \
  --verify-saved data/real_acceptance/natural-10k-unit1-offline-review-20261130
SECOND_UNIT_OFFLINE_REVIEW_EVIDENCE=1 \
  python -m pytest tests/test_apply_attribution_import_plan.py \
  tests/agent/test_context_bound_attribution_replay.py -ra
```

来源/请求/复核/账本与140份旧材料保持；逐步重开和重复命令无新写通过。
旧付费执行器verify因运行时变化按设计拒绝，不能修改旧冻结清单来宣称它仍通过；上节命令为新的免费验证。
本轮零新增调用/费用、累计5.939492元，前轮5请求已耗尽。专项含私有材料177通过，
全量Python3699通过/191条件跳过/1既有警告（259.17秒），全仓Ruff/compileall/pip check/diff通过；
没有新的Web/Windows/远端CI验收，未提交推送。

整体仍接受1/7。七项身份草案为local1连殳→项目2魏连殳、local2我→项目1，其他五项拟NEW，
没有实际合并/接受。第19/30段等仍需完整来源绑定的叙事层次/呈现审核，不得把五区间当五物理场景；
下一步先免费补齐，再验收第二单元，无全文新剧本/角色本/Word。
报告 `notes/reviews/A_NATURAL_10K_SECOND_UNIT_OFFLINE_IMPORT_2026-11-30.json`；
契约 `notes/contracts/context_bound_attribution_replay_v0.1.md` 和 `offline_attribution_import_plan_v0.1.md`。
以下均为此前时点。

## 最新开发：第二单元5处真实归属通过（尚未导入/接受）

用户明确批准独立5请求/0.30元、首败停、原轮次2元/累计10元约束，且本轮不接受/生成/发布。
五来源区间真实ATTRIBUTE_DIALOGUE均完成并逐处AGENT核对后才继续，25条人物话语片段
（0/7/0/4/14）逐字正文、说话人、原文段落、顺序及无漏重通过；不是5个物理场景或用户签收。
背景标签/想问未说不造台词，小孩的杀保留在连殳回述内，不另造现场小孩。
第40段reasoning措辞不严谨已注明，局部emotion不认证心理事实；原始返回不改。

新独立 `data/real_acceptance/natural-10k-unit1-attribution-live-20261130/` 共22文件700/600，
保留计划、预算、5份started/原始结构响应/标准化/复核；没有新候选库或归属导入。
116份旧证据/STOP/候选库不变。新增保守记账0.078400元，累计 **5.939492元**，非实扣账单认证。
最新账本为此目录budget.sqlite（SHA83622d5ca9852e3b02bf5922b87c5810c6e19f8b37ba89c325a6b83b5210367f）。
5请求已用尽，即使0.30元未花完也不能追加，不恢复旧STOP。

只读验收（不构造在线Provider）：

```bash
python -m scripts.run_natural_10k_unit1_attribution verify
UNIT1_ATTRIBUTION_REAL_EVIDENCE=1 UNIT1_ATTRIBUTION_LIVE_EVIDENCE=1 \
  python -m pytest tests/test_run_natural_10k_unit1_attribution.py -ra
```

verify重建实际continue入口上下文请求，核对来源修订Runtime历史、冻结实现/证据、原始返回、
确定性标准化、逐次usage/账本及AGENT复核绑定；读前读后文件不变。
专项与私有读回157通过/零跳过，Ruff/compileall/diff通过；未重跑全量/Web/Windows/远端CI。

整体接受仍1/7，第二单元候选dialogue_results仍空。当前replay_saved_attribution只支持首单元，
下一步先免费实现跨单元来源/上下文绑定的保存归属导入与回执重放，禁止改库或伪造真实调用。
再复核13traits、19/30段叙事层次及显式人物映射；本轮不接受单元，无全文新剧本/角色本/Word。
报告 `notes/reviews/A_NATURAL_10K_UNIT1_ATTRIBUTION_TRIAL_2026-11-30.json`；
契约 `notes/contracts/natural_10k_second_unit_attribution_v0.1.md`。未提交推送，以下为历史时点。

## 最新开发：第二单元来源修订已保存（尚未归属）

新目录 `data/real_acceptance/natural-10k-unit1-source-reviewed-20261130/` 为第二单元最新离线基线，
但不是新模型运行或旧STOP的续跑：plan.json、result.json、chapters.sqlite、receipt.json，700/600。
revision1独立导入→2分区修订→3来源复核，检查点v12；原父库/模型响应/账本和111份旧材料不改。

32段划为19、20–29、30、31–35、36–50五来源区间，不认证为五物理场景；
第19段本身仍含回顾与访问，第30段含常态及听说往事，生成前须处理叙事层次。
去掉混合地点与无依据DAY，房主人不列在场，原文和7人物/13标签保留；标签未获全局性格批准。
修订后3条词法提示由来源复核保留现场呼语的大良/二良和代词延续的连殳，remaining_risk_ids为空。
原通用扫描CLI仅报告词法提示，仍可能显示REVIEW_REQUIRED；它不消费回执，不代表已保存复核失效。

只读验证最新保存修订，不发模型请求、不改库：

```bash
python -m scripts.apply_structure_source_plan \
  --parent data/real_acceptance/structure-source-runtime-20261130/chapters.sqlite \
  --plan data/real_acceptance/natural-10k-unit1-source-reviewed-20261130/plan.json \
  --verify-saved data/real_acceptance/natural-10k-unit1-source-reviewed-20261130
OFFLINE_SOURCE_PLAN_REAL_EVIDENCE=1 python -m pytest tests/test_apply_structure_source_plan.py -ra
```

工具不含固定作品/段号，接受显式方案并验证父库/检查点/身份，默认仅内存预览；
--output仅写全新私有目录，先通过既有Runtime分区再最终来源复核，逐步重开并验证重复命令幂等。
错误方案在创建目录前拒绝，保存中出错则保留部分副本供审查，不覆盖/删除或自动恢复。
--verify-saved从同一父库重建方案与命令历史，不信任缓存通过标记；没有Provider或接受/付费选项。

当前接受仍1/7，第二单元无真实归属或生成；原continue入口虽已完成来源准备，
也不等于付费授权。后续5份请求使用一次性内存克隆和合成空响应投影，已核实际构造器/上下文、
完整来源覆盖和不含traits/审核答案；克隆/合成归属未存入真实候选，不算模型效果验证。
local0001连殳应显式复用项目0002魏连殳，local0002我应复用项目0001我；不得按同编号映射。
先明确新的有界归属范围与请求/费用/首败停，再核价格和预留，不恢复旧STOP或已耗尽的一请求额度。

专项含真实保存材料23、关联104通过（关联1既有依赖警告，不相加），Ruff/compileall/diff通过；
本轮零真实调用/费用、累计5.861092元，未重跑全量/Web/Windows/远端CI、未提交推送。
报告 `notes/reviews/A_NATURAL_10K_SECOND_UNIT_SOURCE_REVIEW_2026-11-30.json`；
契约 `notes/contracts/offline_structure_source_plan_v0.1.md`。以下为此前时点。

## 最新开发：来源检查已接入实验会话和Runtime（v12）

结构检查现由 `packages.agent.structure_source_checks` 提供，原脚本兼容导入，不再让运行时依赖scripts。
算法/报告版本保持v0.1，旧只读报告逐字重算一致；脚本源码已改变，不能套用上轮实现摘要。
正式HTTP/前端未新增开关，旧未启用会话保持原行为和检查点编码；这不是全产品默认启用。

新Session显式传require_source_checks=True即同时要求结构先审。
已有Session必须处在无失败、无生成、未归属的边界才能enable_source_checks；不能在归属后追认，
不能关闭。ChapterRuntime新增两条**无Provider**命令，沿用现有CAS、请求排他、自动保存与幂等重放：

```python
await runtime.execute(
    project_id=project_id, run_id=run_id, source_sha256=source_sha256,
    expected_revision=revision, request_id=new_request_id,
    action="enable_source_checks",
)
# 重新load取得最新revision和snapshot；先逐项阅读current中的风险，而非全部确认。
await runtime.execute(
    project_id=project_id, run_id=run_id, source_sha256=source_sha256,
    expected_revision=latest_revision, request_id=review_request_id,
    action="review_source_checks", arguments={"review": source_bound_decisions},
)
```

启用仅从当前未接受单元起生效并延续后续单元，不追认此前已接受内容。
原continue、离线归属导入与accept都检查来源边界；不必改用上轮checked_continue才能受保护。
无风险时continue自动保存零决定的来源边界，无需多一次确认；有风险且未处理时在Provider之前拒绝。
本轮没有把自动重做接入Runtime，也不新增请求权限；上轮有界重做helper仍须显式调用并另限预算。

误报复核包为context_sha256加decisions，每项含risk_id、KEEP_WITH_SOURCE、AGENT/HUMAN声明、
不少于8字符的理由，以及span_id/start/end/quote逐字引文。必须逐项完整覆盖当前风险，
至少一条引文在该风险的当前场景中；允许补已接受前文，不允许未来/外来段落。
引文合法不等于理由正确，reviewer声明也不是认证；不自动判定语义通过。
**当前真实9条风险不能全部当误报。** 已确认的地点/在场/语气错误须先用既有结构修订命令修正。
最终来源复核后不能继续修改结构；台词/人物标签等下游复核保留原规则。

检查点v12保存策略起点、原结构边界和逐项回执；恢复重扫来源、重验引文并核对structure_core，
不信任缓存“已复核”标记。未启用会话仍写原版本，旧材料未批量迁移。

真实旧候选仅在新独立目录 `data/real_acceptance/structure-source-runtime-20261130/` 演示接线：
导入revision1→启用2→原continue被阻挡3，Provider实际调用0次、9风险待审、接受仍1/7。
chapters.sqlite和receipt.json为700/600私有材料；原候选、旧STOP、账本及109份父级/试跑文件保持。
没有新归属、生成或Word，不恢复旧STOP。

```bash
STRUCTURE_SOURCE_RUNTIME_REAL_EVIDENCE=1 python -m pytest tests/agent/test_structure_source_runtime.py -ra
python -m scripts.structure_source_checks \
  --checkpoint data/real_acceptance/structure-source-runtime-20261130/chapters.sqlite \
  --project-id natural-guduzhe-structure-probe \
  --run-id run:natural-guduzhe-structure-probe:20261129 \
  --source-sha256 996e21b2edc9e6840cf983e2e2d4d56c7629c05e1a257252c335129a76fbcfdb
```

专项47通过，含旧真实候选只读、同源误报复核、跨单元、失败/取消、Runtime重复请求及篡改回执负例；
Python全量3577通过/187条件跳过/1既有依赖警告，计数不相加；Ruff/compileall/pip check/diff通过。
不是新的真实模型效果验证，新增调用/费用0，累计仍5.861092元。
由于本轮增加agent包文件并修改运行时，旧第二单元执行器的inspect在实现锁处以
UNREVIEWED_PACKAGE_FILE_SET拒绝；不改旧清单来放行，也不能再宣传旧冻结执行器在新版实现上通过。
请用上述新只读入口，或在原冻结源码下复验旧执行；下节涉及旧inspect/私有开关的命令是历史记录。
报告 `notes/reviews/A_STRUCTURE_SOURCE_RUNTIME_2026-11-30.json`；契约 `notes/contracts/structure_source_runtime_v0.1.md`。

## 最新开发：通用来源风险检查与有界重做（可选实验）

当前优先通用检查，不只为《孤独者》改答案。新模块 `scripts.structure_source_checks` 不含固定作品名、
人物名、段号或预期分场；检查地点/时段依据、人物出现方式和推测语气，引用绑定来源位置。
引号不明确时保留待复核；现场呼语/代词等可误报，不自动删除人物。
报告仅有REVIEW_REQUIRED或NO_CONFIGURED_RISKS_DETECTED，后一种不等于内容签收。
traits、段内转场和一般因果/语义仍须另外检查。

以下命令只读旧检查点，不调用模型、不改库、不接受或发布：

```bash
python -m scripts.structure_source_checks \
  --checkpoint data/real_acceptance/natural-10k-unit1-structure-live-20261130/chapters.sqlite \
  --project-id natural-guduzhe-structure-probe \
  --run-id run:natural-guduzhe-structure-probe:20261129 \
  --source-sha256 996e21b2edc9e6840cf983e2e2d4d56c7629c05e1a257252c335129a76fbcfdb
STRUCTURE_SOURCE_CHECKS_REAL_EVIDENCE=1 python -m pytest tests/test_structure_source_checks.py -ra
```

已保存私有报告为 `data/real_acceptance/structure-source-checks-v01-20261130/report.json`（700/600），
9条风险同时含已知错误和现场呼语等误报，不要宣传为9个确定错误。
CLI可用--output保存全新600文件，不覆盖旧报告；没有付费运行选项。

Python调用方可显式使用checked_analyze(ready_session, bounded_provider)，默认1个结构请求；
max_structure_calls=2最多只增加一次重做，反馈加入user数据并附structure-source-recheck@v0.1版本。
两轮响应/检查、同一来源和前文上下文均保留，原Session不变；返回的是未持久化的独立Session。
删改人物或减少原cast来源范围仍送复核，不能仅凭词法告警消失放行。
checked_continue使用最新完整检查点绑定报告，在任何归属调用前阻挡剩余风险，不自动接受。
技术失败/取消不重试，反馈超过16000字符不截断或发第二次请求。

**这些helper尚未统一接到既有默认Session/HTTP。** 逻辑请求上限不是SDK重试或货币上限，
调用方必须独立提供预算/传输限制和有效授权；不要拿旧一次请求执行器试跑新重做入口。
本轮只用合成Provider验证流程，并只读扫描旧真实响应；没有新真实重做或质量改善结论。
专项35、关联97通过，零调用/费用、累计仍5.861092元；未推进旧STOP或1/7接受计数。
下一步为通用语义复核与运行时接线，再验证新的真实样例。
报告 `notes/reviews/A_STRUCTURE_SOURCE_CHECKS_2026-11-30.json`；契约 `notes/contracts/structure_source_checks_v0.1.md`。
下节是此前真实试跑的历史记录，不是新增调用许可。

## 最新开发：第二单元真实分析已完成，内容阻挡

`data/real_acceptance/natural-10k-unit1-structure-live-20261130/` 保存唯一真实结构请求的
原响应、日志、revision2检查点、费用和STOP。技术覆盖通过；书铺/客厅混用、房东误在场及
不确定语气丢失使内容未通过。当前1/7单元接受，第二单元尚无归属或生成。

```bash
python -m scripts.run_natural_10k_second_unit inspect
NATURAL_10K_SECOND_UNIT_TRIAL_EVIDENCE=1 python -m pytest tests/test_natural_10k_second_unit_evidence.py -ra
```

不要重新init/analyze。独占标记和预算均已消耗一次请求，任何错误或中断不能自动再跑。
新增保守记账0.031936元，最新累计5.861092元；最新账本在上述live目录，不从准备阶段旧余额接续。
四项真实材料测试同时验证调用用量、内容缺陷留存、重复执行阻挡及来源修订方案。
修订方案目前只在内存克隆验证为五个来源区间，未写入保存Session；五区间不是五物理场景。
下一步免费通过新独立Runtime副本保存修订，再处理人物映射、13标签及叙述层次；
当前/已接受0001与0002人物身份相反，必须逐人显式映射。新的归属调用另行限定授权。
报告 `notes/reviews/A_NATURAL_10K_SECOND_UNIT_TRIAL_2026-11-30.json`。

## 当前开发：第二容量单元请求已准备

最新准备目录 `data/real_acceptance/natural-10k-unit1-prepared-20261130/` 含两份私有JSON，
从下节首单元revision3基线只读恢复，保存实际入口的结构请求/响应Schema、Schema注入预览、
十项来源绑定复核清单及摘要回执。原库不复制、不改写，接受计数仍1/7。
当前32段/1986规范化字符，前文17段/3960字符；遗漏2段和5个人物提示，不能自动映射身份。
准备清单不发给模型；收到实际结果后再核多时点、不同祖母、被谈及角色、转述和内心来源。

```bash
python -m scripts.prepare_natural_10k_second_unit
python -m scripts.prepare_natural_10k_second_unit --verify-saved data/real_acceptance/natural-10k-unit1-prepared-20261130
NATURAL_10K_SECOND_UNIT_EVIDENCE=1 python -m pytest tests/test_prepare_natural_10k_second_unit.py -ra
```

默认不写，--output只接受新目录。CLI没有付费执行、重试、归属或生成选项。
专项22项和关联161项通过（关联6项私有开关条件跳过），96份父级证据不变；
本轮0调用/0费用，累计仍5.829156元，未提交推送。
后继提案：仅第二单元一次结构请求、最多0.2元、首败停，沿用原轮次2元/累计10元上限。
此前7次归属额度已耗尽；该提案仍需新授权，并在调用前核价格/预留上界，不能直接执行旧runner。
报告 `notes/reviews/A_NATURAL_10K_SECOND_UNIT_PREPARATION_2026-11-30.json`。

## 当前开发：人物修订已接入，首容量单元已接受

新目录 `data/real_acceptance/natural-10k-unit0-accepted-20261129/` 为最新接续基线：

- chapters.sqlite：来源绑定的9项traits修订已生效，首单元已接受；revision3、检查点v11。
- preparation.json：固定旧报告/92份父级证据、修订决定、显式身份决定及新实现摘要。
- receipt.json：新文件摘要与最终检查点摘要；这是AGENT工程复核，不是用户全文签收。

接受1/7容量单元，保留19段/7来源区间、4句人物原话和1条NARRATOR来源；无全文生成或发布。
第一单元1974规范化字符，第二单元1986规范化字符尚未分析。七个区间不要误称七个容量单元。
9项标签删除不删除原文行为/评价来源，不把输入预览视为表演稿验收。

只读验证，不用Provider、不收费、不改库：

```bash
python -m scripts.accept_natural_10k_first_unit
python -m scripts.accept_natural_10k_first_unit --verify-saved data/real_acceptance/natural-10k-unit0-accepted-20261129
python -m pytest tests/agent/test_character_profile_review.py tests/test_accept_natural_10k_first_unit.py -ra
```

本机拥有私有证据时：

```bash
NATURAL_10K_FIRST_UNIT_EVIDENCE=1 python -m pytest tests/test_accept_natural_10k_first_unit.py -ra
```

默认只在内存重建；--output会在全新独立目录实际保存修订和接受，不能指向已有目录。
Runtime命令是review_character_profiles，参数仅review；需要在台词/场景元信息复核后执行，
每单元仅一次批量删除，不能用它新增性格、自动接受或解除失败。未增加正式HTTP/前端按钮。

重要：新运行时修改了旧冻结代码，因此下列历史付费/准备脚本的旧实现锁会拒绝新版执行。
这是有意保留的保护，不修改旧计划来“恢复通过”；当前只读验证使用上述新入口。
最新费用账本仍natural-10k-attribution-live-20261129/budget.sqlite，累计5.829156元，
本轮无新调用或费用授权。后继先免费准备第二单元，再单独确认付费范围；全部单元接受后才能生成全文。
报告 `notes/reviews/A_NATURAL_10K_FIRST_UNIT_ACCEPTANCE_2026-11-29.json`。

## 前序开发：离线归属已接回，人物修订当时未接线

最新目录 `data/real_acceptance/natural-10k-unit0-offline-review-20261129/` 保存：

- `chapters.sqlite`：通过既有离线回放接口建立的候选，revision1，4条人物对白和1条叙述来源；未接受。
- `preparation.json`：来源/父级绑定、9项人物标签移除决定、独立输入投影、7份生成预览、叙述呈现计划。
- `receipt.json`：保存时摘要与未接受/未应用人物投影边界；不是内容签收或新模型运行。

人物标签只在独立预览中移除，Session原值仍保留；当前状态PROFILE_APPLICATION_REQUIRED。
本工具不新增通用traits审阅命令，也不通过直接改库、清pending或提高confidence冒充接线。
下一步免费实现来源绑定的人物修订及保存恢复，再显式接受首单元。其余6个容量单元尚待分析，
全部接受前不允许全文生成；七份预览不是已授权或可执行的生成计划。

只读检查（不调用模型、不收费）：

```bash
python -m scripts.prepare_natural_10k_unit_review
python -m scripts.prepare_natural_10k_unit_review --verify-saved data/real_acceptance/natural-10k-unit0-offline-review-20261129
python -m pytest tests/test_prepare_natural_10k_unit_review.py -ra
```

本机有私有证据时可额外启用：

```bash
NATURAL_10K_UNIT_REVIEW_EVIDENCE=1 python -m pytest tests/test_prepare_natural_10k_unit_review.py -ra
```

默认只在内存重建。`--output <全新目录>` 才保存，拒绝覆盖；已有目录用verify-saved。
新目录/文件权限700/600，88份父级证据未变；累计仍5.829156元，无新预算库。
原七次归属请求额度已耗尽，不能因为完成离线接线就恢复付费或旧STOP。
报告 `notes/reviews/A_NATURAL_10K_OFFLINE_UNIT_REVIEW_2026-11-29.json`。

## 前序真实归属：已通过，尚未接受单元或生成全文

独立目录 `data/real_acceptance/natural-10k-attribution-live-20261129/` 已完成7次归属请求。
4句人物原话与调用前来源清单一致，嵌套转引不重复；另1条NARRATOR是原文评述来源，
AGENT只确认来源/类型，未批准口播或画外音。解释与事件在生成前仍须结合叙述层次处理。
输入仍为首单元1974字符/19段/7来源区间，不能说全文7个容量单元都已通过。

7次请求已用完，不再运行init或scene，不因为金额有余额而追加。新费用0.038820元，
累计5.829156元，最新账本为此目录budget.sqlite，SHA256
`17f0ab4f47e340eb9cb5ab5a2cee6572aea910010a82f6a1f795d26631390682`。
这是保守记账，不是服务商账单核验；旧STOP和55份父级证据不改。

执行器默认只做免费预检，verify只读验证32份保存记录、响应重建、审核绑定和账本：

```bash
python -m scripts.run_natural_10k_attribution verify
python -m pytest tests/test_run_natural_10k_attribution.py -ra
```

仅在本机存在私有证据时启用保存材料测试；测试禁止构造真实Provider：

```bash
NATURAL_10K_ATTRIBUTION_EVIDENCE=1 python -m pytest tests/test_natural_10k_attribution_evidence.py -ra
```

归属响应未注入Session，保存候选仍revision1/接受0单元；没有新剧本、角色本或Word。
9项人物traits仍待显式限定或移除不当全局标签；不能连同原文行为和他人评价来源删除。
后继先免费验证已保存响应的来源绑定导入/重放，再复核设定与叙述呈现；
显式接受首单元后，才推进其余6个容量单元。新付费阶段需独立有界授权，不能恢复旧STOP。
全部容量单元接受后才能调用generate_candidate，不可把本轮归属成功说成全文生成完成。
当前冻结实现不可改后续跑；如需修改，另建后继并保留本轮证据。
报告：`notes/reviews/A_NATURAL_10K_ATTRIBUTION_TRIAL_2026-11-29.json`；
契约：`notes/contracts/natural_10k_attribution_trial_v0.1.md`。

## 前序准备：首单元结构在独立副本确认（以下为当时状态）

`review_scene_partition` 已支持来源绑定的相邻范围重划及显式角色补录。
带 `added_characters` 的新决策生成版本3回执；不带该字段时仍用原版本1/2，旧编码不变。
契约见 `notes/contracts/scene_cast_additions_v0.1.md` 和 `adjacent_scene_repartition_v0.1.md`。
仅扩展实验接口，不改正式Domain/OpenAPI、默认Prompt或正式前端。新角色必须逐字出现在选区引文中，
不能与已有名字/别名/未解决身份冲突，且须有新区间参与依据；不接受补造性格、别名或置信度。

《孤独者》首单元仍为 `[0,4] [5,5] [6,7] [8,10] [11,14] [15,15] [16,18]`，
是7个来源区间，而非7场已签收现场。追加“族长”“村人”两个群体角色后，原有三人和SourceSpan不变。
19段/45个片段按背景、报告、预期、现场标注，均绑定修订后的Scene及原文；不选择画外音、不改对白人称。
“似乎睡熟”保留报告来源与不确定性，狼的比喻不视为事件，村人内嵌转引不单独计作魏连殳的另一句台词。

前序只读草案 `data/real_acceptance/natural-10k-content-draft-20261129/` 含7个JSON：

- `decision/receipt/draft/summary`：补录与区间修订草案及版本3回执。
- `narrative_reviews`：全部来源的叙述层次草案，AGENT判断不等于语义认证。
- `speech_audit`：4条完整直接话语的来源预期，不是归属结果，不伪造DialogueLine。
- `attribution_previews`：真实默认构造器的7份请求预览，未授权、未执行；不混入审阅答案。

最新独立副本 `data/real_acceptance/natural-10k-attribution-prepared-20261129/` 已按引文明确确认三项：
“族长”“村人”的群体身份，以及末尾探访/道谢/章节号的来源区间。不把群体具体化为同一人，
不把“二”当现场；两角色0.0、末区间0.6置信度原值保留。新副本pending为空，但不是人类签收。
原SQLite仍revision2且保留原始问题；前序草案也未改。新副本复用原project/run/source身份，
通过既有无Provider命令从本地revision1到2，重复命令和只读重开已验证，不冒充新的模型运行。
新目录只有 `preparation.json`、`result.json`、`receipt.json`、`chapters.sqlite`，无预算库或付费入口。

原模型的9项traits已逐项审计，但未改写或认可为稳定人物设定。例如“孝顺”属动机推断，
“古怪”来自旁人评价，“年老病重”是时点状态；原文行为、评价来源和临时状态均保留。
归属默认请求不含traits/role_type，已验证改变这些字段不改变7份请求；叙述标注/预期答案同样未发送。
生成默认请求会读取traits/role_type，所以生成前仍须显式限定或移除不当标签。
这只是已绑定的审计待办，不是新增自动traits门禁；不能用“结构确认通过”宣称人物设定也通过。

无真实归属、接受、生成或发布；新增调用/费用0，累计保守记账仍 **5.790336元**。
原响应、STOP、账本、两轮草案及报告等50份父级证据摘要不变。契约见
`notes/contracts/natural_10k_attribution_preparation_v0.1.md`，本轮记录见
`notes/reviews/A_NATURAL_10K_ATTRIBUTION_PREPARATION_2026-11-29.json`。

免费回归（在仓库根目录；合成测试不需要私有材料）：

```bash
python -m pytest tests/test_prepare_natural_10k_attribution.py tests/agent/test_partition_character_additions.py tests/agent/test_scene_repartition_review.py tests/agent/test_chapter_scene_repartition.py -ra
```

本机有原私有证据时，额外验证内容草案和旧证据；没有私有文件的电脑不要开启此开关：

```bash
NATURAL_10K_STRUCTURE_PROBE_EVIDENCE=1 python -m pytest tests/test_prepare_natural_10k_attribution.py tests/test_prepare_natural_10k_content_review.py tests/test_natural_10k_repartition_evidence.py tests/test_natural_10k_structure_probe_evidence.py -ra
python -m scripts.prepare_natural_10k_attribution
python -m scripts.prepare_natural_10k_attribution --verify-saved data/real_acceptance/natural-10k-attribution-prepared-20261129
```

默认不写文件、不构造Provider。另存需显式 `--output <全新目录>`，拒绝覆盖，目录700/文件600。
`--verify-saved`每次从父级证据独立重建预期，不能只重算外层哈希使篡改材料通过。
旧 `python -m scripts.review_natural_10k_partition` 及 `prepare_natural_10k_content_review` 仍重建各自历史草案。

下一步：另行明确独立后继的首单元真实归属范围、请求数、费用及首败停止条件，
核对模型是否正确处理完整话语和内嵌转引；预览通过不能代表模型遵从。不得复用旧STOP或请求额度。
归属及人物设定复核后才能显式接受首单元，再推进其余六个容量单元。
现有ChapterAnalysisSession须全部单元接受后才允许generate_candidate，并不支持直接生成未完成全文中的首单元。
当前accept_current仍以LOCAL_REVIEW_REQUIRED阻挡，generate_candidate仍以ALL_CHAPTERS_MUST_BE_ACCEPTED阻挡。
万字全文剧本、角色本和Word尚未生成，不能沿用短篇的验收结论。

## 上一轮真实结构复测：内容未过，尚无万字完整剧本

当前目标是《孤独者》全文11893非空白字符，不以已验收短篇或合成测试充当完成。
源码分支为 `codex/a-natural-10k-generation-20261129`；上一轮SSH观察main为aa704e0，本轮未重查合并状态。
最新独立1请求/0.2元首单元复测已执行：v0.1.8的19段覆盖通过，但混场、纯标题另成场和转述层次仍不合格。
结构候选停在WAITING_REVIEW，AGENT随后写内容STOP；技术FINISHED不是内容通过，不可直接continue或确认标题场。
最新累计 **5.790336元**；账本及SHA见 `notes/reviews/A_NATURAL_10K_STRUCTURE_PROBE_2026-11-29.json`。
没有台词归属、接受单元、生成或发布。旧40请求试跑及本次1请求额度均不可恢复，不改raw/STOP/账本。

当前免费回归命令（在仓库根目录运行）：

```bash
python -m pytest tests/test_run_natural_10k_structure_probe.py tests/agent/test_required_structure_review.py tests/prompts/test_structure_extract_contract.py tests/prompts/test_prompt_doc_sync.py -ra
```

本机有私有证据时另跑只读回放（Linux/macOS 环境变量写法）：

```bash
NATURAL_10K_STRUCTURE_PROBE_EVIDENCE=1 NATURAL_10K_SUCCESSOR_STOP_EVIDENCE=1 python -m pytest tests/test_natural_10k_structure_probe_evidence.py tests/test_natural_10k_successor_evidence.py -ra
```

前者使用合成输入，不证明文学质量；后者禁止真实Provider，核对新旧STOP/账本/响应未变，技术覆盖通过不能变成语义签收。
`prepare_natural_10k_successor` / `run_natural_10k_successor` 对应旧已冻结试跑，不是当前可重启入口。
实现与提示词变化后，旧 `--verify-saved` 会拒绝当前实现与历史冻结包不一致；不能更新旧哈希或删目录使之通过。
`run_natural_10k_structure_probe` 的本次目录也已关闭：授权1请求已用尽。调用时脚本以runner-at-call.py保存；
调用后的日志透传修复及本轮区间重划使当前实现与旧冻结摘要不同，这是预期阻挡，不得改计划以重跑。
历史trace的模型/token细分/耗时为空，结算额已保存，不能补造细分值。

下一次新建独立准备时，必须启用 `ChapterAnalysisSession(..., require_structure_review=True)`，并保存重开核对该字段。
新策略将每个有效结构停在台词归属前，即使 pending_review_ids 为空也要显式 `continue`；存在真实低置信/未解决条目时仍须先解决。
该开关不修复错误结构，也不自动判断语义正确。先按原文检查覆盖、真实在场人物、跨日/跨地、转述层次；不合格即停。
v0.1.8已做本次小样复测，但语义分场未通过。现在已完成免费相邻区间修订能力和保存响应回放；
仍须完成上文人物/叙述层次复核，不能只改提示词后反复付费抽样，也不能将离线区间草案冒充完整质量签收。
新付费后继必须绑定5.790336元最新账本并重新获准请求数/新增费用/首败停止，
原轮次绝对上限 7.348624 元、总累计 10 元继续有效。不得直接复用旧授权、旧 STOP 或旧准备包开始全文生成。

## 以下为已验收短篇与上一轮提交记录

提交前检查已通过，详见 `notes/reviews/A_FINAL_PR_READINESS_2026-11-29.json`。
用户回复继续后，代码提交b9b7f41已推送到 `codex/a-natural-10k-preflight-20261126`，main未合并。
GitHub API仍不可读，需网页创建/检查PR与CI；记录及入口见 `notes/reviews/A_FINAL_BRANCH_PUBLICATION_2026-11-29.json`。
已确认的Word不需要重新生成。仅克隆源码不会获得下列私有演示材料，
也不能把本地测试结果当成远端CI或Windows Word排版验收。

## 2026-11-29 新全文材料：先做离线 Word 验收

最新反馈：用户已报告本轮总体内容审阅无问题，见 `notes/reviews/A_KONG_YIJI_FULL_USER_ACCEPTANCE_2026-11-29.json`。无需重复总体内容审阅；以下流程中的最终Windows Word实机及逐文件检查尚未明确确认。

新材料是完整《孔乙己》的七个叙事单元，不再是此前“教写茴字”单场选段。
文件位于 `data/real_acceptance/kong-yiji-full-performance-20261129/孔乙己-全文表演验收材料-v1.zip`。
压缩包包含全文表演稿、孔乙己/短衣主顾/掌柜/小伙计四份角色稿、验收说明、来源与改编 JSON。
无需 SSH、后端服务或模型 Key；解压后可在 Windows 本机离线打开，只有 Git clone 不会获得这个私有材料包。

1. 用 Microsoft Word 的打印布局打开全文稿；应有七场，其中第一场为非口播背景，第七场含跨年。
2. 检查角色名冒号、黑体/宋体/楷体、每句台词后的间距；逐页确认角色名不孤立在页尾，中文不截断。
3. 内容重点：教字内心话不口播；分豆注明多次往事；年关与次年端午各有一句欠款对白；结尾保留“大约”。
4. 打开四份角色稿；对手台词不属于本角色。小伙计第六场虽无自己的台词，仍应看到温酒、端酒、接钱的动作。
5. 关闭后重开一次。反馈“文件名、页码、问题”；无问题则明确本次全文内容与 Windows 排版通过，并记录 Word 版本。

服务器已完成文字/字体/分页属性及保存读回检查，未做 Microsoft Word 实际排版认证。
这是独立离线表演副本，不是生产发布，也未接入下方的旧单场只读网页；不要将包内 JSON 当旧网页的复核文件导入。
旧三份短稿签收不自动覆盖新五份全文材料。完整摘要见 `notes/reviews/A_KONG_YIJI_FULL_PERFORMANCE_2026-11-29.json`。

## 以下为旧单场网页与备用路径

2026-11-29 候选复验：当前工作树基于 `aa704e0`（PR62），包含未提交修改，不应仅用 main SHA
代表本次验收代码。最新结果见 `notes/reviews/A_FINAL_CANDIDATE_ACCEPTANCE_2026-11-29.json`。
主展示仍使用已签收《孔乙己》；新版叙事呈现为实验，不替换主稿。真实只读表演导出与保存评分
浏览器复验已通过，Windows Word 实机尚待确认。下方基线表述保留原指南历史背景。

适用：A 本人展示；当前代码基线 main `8e74d6c`。优先复用已经验证的环境。本指南不安排答辩人员或 PPT。

## 1. 分清三条路径

| 路径 | 用途 | 模型与数据 |
| --- | --- | --- |
| 《孔乙己》只读实验工作区 | 查看真实模型保存候选、导入改编复核、导出两种稿件 | 无模型调用；需要本地真实证据 |
| 已保存台词评分工作区 | 查看模型评分、理由及工程复核异议 | 显式保存评分读回，零调用；不是历史执行重放，见第5节 |
| 旧 Windows 三轮 Demo | 成功、复核阻挡、失败保护的稳定备用演示 | fake Provider 固定样例；必须如实标注，不替代真实模型证据 |

不要同时启动占用 8001 的两套实验后端。旧 `scripts/demo/start-backend.cmd` 与 `start-web.cmd` 是中期固定样例脚本，不是本次真实文学稿的一键启动器。

## 2. 必备材料

源码、Python 环境与前端依赖之外，《孔乙己》需要仓库内相对路径：

```text
data/real_acceptance/literary-kong-yiji-cast-review-20261126/
  chapters.sqlite                 真实分析与生成检查点
  performance-state-v1.json        网页仅抽取其中 performance_review
  reading-state-v2.json            历史阅读复核与核对材料
  budget.sqlite                   保留的账本；只读展示不需要续用
  word-performance-v1/             三份已签收 Word 与原始 receipt
  word-reading-v2/                 原阅读稿及角色本
```

仅 Git clone 不包含这些私有材料。迁移时关闭相关服务后复制，保留相对路径与文件摘要；不带 `.env`、访问令牌、API Key，不自动上传到 GitHub。三份已签收 Word 摘要见 `notes/reviews/A_LITERARY_USER_ACCEPTANCE_2026-11-26.json`。

如需要全新环境：仓库根目录建立并激活虚拟环境，执行 `python -m pip install -e '.[dev]'`；在 `apps/web` 执行 `npm ci`。建议沿用 CI 的 Node 24。已有可用环境不要为演示随意升级依赖。本轮未重新验证 Windows 安装过程。

## 3. 启动《孔乙己》只读后端

在仓库根目录、已激活 Python 环境的终端 A 设置一个临时的至少 32 位 ASCII 令牌。仅填入本机网页，不发到聊天或仓库。

Linux/bash：

```bash
read -rsp '临时访问令牌（至少32位ASCII）: ' CHAPTER_EXPERIMENT_TOKEN
export CHAPTER_EXPERIMENT_TOKEN
python -m scripts.serve_chapter_readback --execute --workdir data/real_acceptance/literary-kong-yiji-cast-review-20261126
```

Windows PowerShell 可将第一步换为：

```powershell
$env:CHAPTER_EXPERIMENT_TOKEN = Read-Host '临时访问令牌（至少32位ASCII）'
python -m scripts.serve_chapter_readback --execute --workdir data/real_acceptance/literary-kong-yiji-cast-review-20261126
```

服务只监听 `127.0.0.1:8001`，不配置 Provider，拒绝写操作。端口占用时先确认原进程，不强行关闭其他服务。

终端 B 进入 `apps/web`：

```bash
VITE_CHAPTER_EXPERIMENT=true npm run dev -- --host 127.0.0.1 --port 15174 --strictPort
```

PowerShell：

```powershell
$env:VITE_CHAPTER_EXPERIMENT = 'true'
npm.cmd run dev -- --host 127.0.0.1 --port 15174 --strictPort
```

本机浏览器打开 `http://127.0.0.1:15174/chapter-experiment`。若服务运行在 SSH 服务器，电脑上另开终端：

```text
ssh -N -L 15174:127.0.0.1:15174 202400390026@10.102.36.220
```

此地址来自既有环境，不保证异地可达；不要为访问方便把后端改成公网监听。浏览器访问电脑的同一 URL，API 通过前端代理，无需单独暴露 8001。

## 4. 页面操作

填写：

- 项目 ID：`literary-kong-yiji`
- 运行 ID：`run:literary-kong-yiji:v016:20261126`
- 原文 SHA256：`1983cd3968e9b7bd2fe6ac73bcbfc574d4b316dc1d9c3f0bd523bd492bea40c5`
- 访问令牌：终端 A 所设临时值。

1. 点击“读取操作状态”，确认已有候选。不要点击保存原文、分析、生成等写操作。
2. 默认阅读稿可查看与下载。直接切换表演稿，应提示复核缺失且禁用 Word。
3. 导入 `performance-state-v1.json`；页面只采用其中复核记录，不替换后端候选。
4. 确认表演稿正文使用“小伙计”、原对白不变、心理信息处理说明保留。依次下载完整稿和两份角色稿。
5. 下载完整候选 JSON，确认它仍是原候选，不混入本地改写。
6. 清除复核或刷新并重新读取：表演稿应重新锁定，再次导入才可用。

后端没有离线 `reading_review` 附件，因此在线稿与旧离线材料的附录可能不同；已验证三份表演稿正文一致，不要求整份 Word 二进制相同。网页中的“待验收”是通用导出声明，不会因本地文件自述自动变成人工签收；具体已签收文件以独立记录为准。

## 5. 评分与备用路径

默认历史严格重放仍会因旧实现指纹不符报 `FROZEN_IMPLEMENTATION_CHANGED`，该结果保留。当前使用新增的显式 `--saved-readback`：核对固定公开索引和私有文件摘要、当前候选/原文/版本/提示词/评分标准绑定，从已保存原始响应重建评分，并核对工程异议。不是重跑历史实验，也不产生新评分。

停止上述后端后，持有评分私有材料时先执行 `python -m scripts.serve_fresh_quality --saved-readback`。预检通过再按 README 设置独立的 `CHAPTER_ACCESS_TOKEN`，执行 `python -m scripts.serve_fresh_quality --saved-readback --execute --port 8001`；使用的是 `fresh-archive`，不要沿用《孔乙己》的运行 ID、摘要或复核文件。缺少私有材料或绑定变化时停止，不删除校验。

旧 Windows Demo 按 `notes/handoffs/MIDTERM_DEMO_WINDOWS_2026-10-21.md` 启动；标注固定样例和 fake Provider。它用来演示控制流程，真实模型能力由另行保存的运行与结果说明。

## 6. 失败与退出

- 缺材料：停止，不付费重跑补材料；只展示已有签收 Word，并说明网页条件缺失。
- 401：核对临时令牌。403：只读保护符合预期，不解除它。
- 复核不匹配：检查运行、版本和文件；不要手改摘要或删除校验。
- Word 显示异常：检查目标机字体与分页，保留原文件；不要把浏览器预览当 Word 验收。
- 退出时两个服务终端 Ctrl+C，关闭 SSH 隧道；清除终端令牌环境变量（bash `unset CHAPTER_EXPERIMENT_TOKEN`，PowerShell `Remove-Item Env:CHAPTER_EXPERIMENT_TOKEN`）。

自动复验可在 `apps/web` 设置 `PYTHON` 为项目解释器后执行 `node scripts/check-performance-export.mjs --backend`。它会自行启动服务，要求 8001 空闲；不应与手工后端并行。成功是保存候选只读联调通过，不是再次调用真实模型。

## 7. 私有材料备份范围与恢复核验

源码应另行保留对应提交号；未提交的本轮变更不能只用 main 的 SHA 表示。以下是两条只读展示路径的材料清单，不是全部实验历史的归档清单，也不是公开发布包：

| 仓库内相对路径 | 保存内容 |
| --- | --- |
| `data/real_acceptance/literary-kong-yiji-cast-review-20261126/` | 第2节列出的检查点、复核 JSON、账本与 Word 目录；保留各 Word 目录的 receipt |
| `data/real_acceptance/fresh-workflow-20261125-relay-fix/chapters.sqlite` | 评分对应的原候选检查点 |
| `data/real_acceptance/fresh-quality-20261125/` | 全部六个冻结文件：manifest、result、raw-1/2/3 JSON、budget.sqlite；勿向此目录添加额外文件 |
| `data/real_acceptance/fresh-quality-review-20261125/review.json` | 三条绑定的工程异议 |
| `notes/reviews/`（随源码保存） | 用户签收摘要、评分公开索引及验收说明 |

备份顺序：

1. 停止相关后端与写入任务，再复制，避免复制到 SQLite 写入中的不一致状态。若看到 `-wal`/`-shm` 文件，先确认连接确实关闭，不要直接删除它们。
2. 仅复制上述明确材料到个人受控备份位置，保持目录结构；不要打包整个工作区、`.env`、SSH 密钥、令牌或浏览器登录信息。材料包含原文及模型响应，不能当作公开脱敏数据。
3. 对源文件和副本逐文件计算 SHA256，并比较文件清单与摘要。校验清单存放在备份目录外层，不写入冻结的评分目录。摘要相同只证明复制一致，不等于已扫描全部内容并确认无凭证。
4. 在独立恢复目录放入匹配源码与私有材料，先运行评分 `--saved-readback` 预检，再按第3—5节做完整页面读回和下载。文学后端不加 `--execute` 只输出 dry-run，**不校验数据库内容**，不能当作恢复验收。
5. 记录源码 SHA、材料摘要、验收日期、操作系统、浏览器及 Word 版本。恢复成功后保留原始副本，不覆盖已签收文件。

本清单尚不代表已经完成异盘备份、凭证审查或最终电脑恢复演练；这些事项仍在冻结清单中待完成。
