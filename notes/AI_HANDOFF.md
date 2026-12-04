# AI 交接 A 候选编排主线同步

更新时间：2026-12-04；Owner：A。

## 最新：主线合并后《祝福》首次分析验证

### 2026-12-04 当前：修复 CI 上传字段 OpenAPI 漂移

用户提供的 Web CI 日志显示重新生成后仅上传字段新增 `format: binary`，因此契约 diff 检查退出 1。
本机 FastAPI 0.141.1 的 UploadFile schema 只有 type/contentMediaType；项目允许未锁定的 FastAPI 升级。
CI 的具体依赖版本未取得，不编造版本号；上一轮本机既有环境通过不代表新安装依赖的 CI 输出一致。

在 `apps/api/routers/sources.py` 用 Pydantic `WithJsonSchema` 对真实上传字段显式声明
type=string、contentMediaType=application/octet-stream、format=binary；仍使用 UploadFile 的实际校验。
不是导出后删字段，也没有关闭 CI diff 检查。运行时 `/openapi.json` 与导出快照同步。
重新生成 `apps/web/openapi.json`，只有预期一行变化；生成 TypeScript 类型无变化。
新增 5 项回归，覆盖上游仅 contentMediaType、仅 binary、两者并存三种形式，
文件/None 校验、非文件拒绝，以及运行时完整 OpenAPI 与仓库快照一致。
与实际上传、粘贴、runtime 契约、上传分析链组合共 53 项通过；全仓 Ruff、diff 检查通过；
连续两次完整 openapi:generate 的 JSON/TS SHA256 一致，TypeScript 检查与 Web 生产构建通过。
该修复固定上传字段约定，不保证未来所有依赖变动都不会产生其他 schema 差异；CI 继续负责发现这些变化。
参考：https://docs.pydantic.dev/latest/concepts/json_schema/#withjsonschema-annotation 。
未修改剧本、冻结包或预算，无模型调用；远端是否转绿仍须新提交的 CI 结果确认。

### 2026-12-04 当前：本地提交收尾

用户在提交准备完成后要求继续，本次将已验收的 86 个工程文件纳入本地提交。
范围包括通用生成保护、显式恢复/预算脚本、独立角色稿与包校验、相关测试及文档。
不包含私有 `data/`、冻结原文、数据库、验收 ZIP 或本地凭据，不修改 v1/v2 产物。
采用此前同一代码状态的完整回归与隔离副本验收结果；最后仅补充交接说明。
推送、PR 创建、远端 CI 和合并尚未执行；本地提交不等同于主线已更新。
后继先用 `git log -1` 与 `git status --short` 核对提交结果，不重复运行已冻结的生成脚本。
内容阅读反馈与 Windows Word 实机分页仍分开记录，底本两处字词疑点未静默改写。

### 2026-12-04 最新：v2 阅读检查收尾，准备工程提交

用户在再次检查后反馈“目前没什么问题，继续”。将此记录为当前版本的阅读反馈；
不回写冻结包内 `human_signoff`，也不推定用户已经完成 Windows Word 实际分页或舞台排演。
本轮不再改写正文，不重跑付费模型。v2 仍为独立试排稿，旧 STOP、父候选和 v1/v2 包继续保留。

再次检查：全文及角色关联覆盖无新增阻断；祥林嫂无台词场次、恐惧反应、接话上下文齐全。
三次“我真傻，真的”对应原文不同讲述时点，不按误重复删除。
28 项角色稿/包检查回归通过；11 文档的人物-台词配对与字体间距检查通过。
仍有两处来自冻结原文的字词疑点：“将地嫁到里山去”“刺柴上桂著”。
仅记为底本校订候选，不自动改成“她”“挂”，不因此重跑模型；以后校订应另建有记录的后继。
最长台词 324 字，70 条全文台词均使用 keepLines；未发现人物配对设置缺失，
但这不证明 Windows 下没有页尾留白或分页问题。当前无连接中的 Word 文档会话。

待提交分支：`codex/a-direct-generation-holdout-20261203`，本地 HEAD `4a73286`；未据此断言远端最新状态。
范围共 86 文件（27 已跟踪修改、59 新文件），建议作为同一工作分支提交，按以下内容说明：
- 通用保护：缺文占位拒绝、内心形式证据、跨日来源检查、时间锚点与旧版本恢复/新调用隔离。
- 显式恢复与计费：独立后继、请求绑定重放、未知 usage 保守全额关闭、生成前预检。
- 试排交付：显式角色关联与完整上下文、无台词角色稿、独立 Word 导出、可携带包校验。
- 配套合成/回归测试、契约提示词与审阅记录；具体《祝福》编辑方案不包装成自动出场推断。

私有 `data/real_acceptance`、ZIP、数据库及 `.env` 不在 Git 待提交范围，现有 ignore 生效。
86 文件常见私钥/token 格式扫描未命中；这不是穷尽式秘密审计。尚未 stage、commit、push 或合并。

提交可复现性补验：把 Git 已跟踪文件及非忽略新文件复制到独立临时目录，不带 `.git`、
`.env` 或 `data/real_acceptance`，确认实际导入的模块来自临时副本；全仓 Python 结果为
4100 passed、232 skipped、1 个既有 Starlette 弃用警告，254.95 秒。
相较带本地证据运行，私有样例缺失使跳过数增加，不伪称这些样例在 CI 中也已验收。
此检查复用现有 Python 3.13.5 依赖环境，没有重新安装依赖，不等同于 GitHub Actions 全新环境。
测试副本验收后清理；原工作区与 v2 ZIP 摘要保持不变。下一步可提交工程改动并在 PR 上等待远端 CI；
本轮只完成提交准备，不自动提交或合并，不为获得绿色检查而携带私有数据。

### 2026-12-04 最新：v2 后完整工程回归完成

用户继续推进后，补跑前轮未覆盖的完整回归；本轮未改生成逻辑、剧本文字或冻结验收包。
- Python 全仓：4120 passed、212 skipped、1 个既有 Starlette 弃用警告，280.89 秒。
  收集总数 4332；跳过项不计作已通过的真实模型或人工验收。
- Web 单元：558 passed、1 skipped；lint、生产构建、依赖兼容 3 项通过。
- Chromium：默认 smoke/export/run/review 11 项、隔离章节流程 9 项、显式决定流程 1 项，合计 21 项通过。
  章节与决定场景使用 fake provider / synthetic declaration，不新增真实模型效果证据。
- `npm audit --audit-level=moderate`：0 vulnerabilities；全仓 Ruff、compileall、pip check、diff 检查通过。
- 后端重新导出的 OpenAPI 与仓库文件逐字节一致；未重生成 TypeScript 类型、未执行 npm ci。
- `python -I data/real_acceptance/zhufu-rehearsal-v2-20261204/verify_package.py` 通过：
  109 来源段、239 块映射、70 台词、11 文档；v1/v2 ZIP SHA256 与上轮记录一致。

本机 Python 3.13.5 / Node 25.9.0；不是 GitHub Actions Node 24 的远端 CI 结果。
非阻断提示包括 jsdom 不实现伪元素 getComputedStyle、AntD 提示、Node localstorage 提示、
默认 smoke 无后端时的项目列表代理连接提示，以及生产 bundle 大小 / docx buffer 提示；测试和构建均退出 0。
本轮 0 模型调用、未提交/推送；Windows Word 实际分页仍未确认，未将工程回归升级为文学签收。
下一步审阅 v2 的祥林嫂无台词场次/接话上下文，并在 Windows Word 核对长台词分页；
无问题即可准备提交现有工程改动，不需为本包重跑模型或继续改写正文。

### 2026-12-04 最新：二轮审查修复完成，独立试排稿 v2

用户认可v1阅读内容后要求二轮审查，随后授权修复。二轮发现角色稿仅按有台词场次筛选、
遇对手对白清空动作上下文，遗漏祥林嫂受阻参与祭祀和被柳妈恐吓后的反应；另有两处措辞偏强。
已新增独立 `data/real_acceptance/zhufu-rehearsal-v2-20261204/`，不覆盖v1。
归档：`data/real_acceptance/祝福-全文试排稿-v2-20261204.zip`。
SHA256：`398c024ea9c973405a4aa2e6147871d31a440db65fe860827b5f5f1f51975e3d`。

`packages/agent/rehearsal_rolebook.py` 提供通用、stdlib-only的显式关联角色稿生成器：
校验完整场次/块ID/来源绑定、合法角色、全部说话人被覆盖；保留所选场次所有动作，
对手台词按原顺序标成上下文，不混入本角色对白。拒绝缺失/过期/未知映射，不靠姓名字符串猜出场。
`zhufu_rehearsal_choices.ROLE_SCENES` 明确32片关联及理由，包括无台词动作、必要接续和结局背景。
这不是连续在场证明；阿毛/贺老六只在转述出现，不新造现场角色；男短工不自动等同外层报信短工。
婆婆和阿牛有明确动作，新增2份无台词角色稿。最终全文1份+角色10份，共11份Word/HTML/TXT。

相对v1全文除版本标题外，仅两处变化：
- 四叔“没有挽留”改成“没有多加挽留”。
- “又过两个新年后的秋季”恢复“大约”。
70条人物台词文字/归属/顺序不变；239块去向不变；字面检查仍18 EXACT/85 NON_EXACT/3 NO_BODY/3 MULTISOURCE，
仍REVIEW_REQUIRED，不将有损改编说成全文语义无损。`revision-changes.json`逐条记录差异。
`inspect`与portable verifier已新增角色稿完整上下文比较；删去恐惧反应即使台词仍齐全也会失败。
校验包带独立helper，`python -I verify_package.py`通过且不在包中写缓存；不依赖仓库或第三方库。

验收：针对性66项Python通过、Agent测试集及相关检查通过（有预期跳过及既有Starlette弃用警告）；
Web导出5项通过；11份DOCX文本/冒号/字体/间距/人物保持检查通过；Ruff及diff检查通过。
新ZIP49文件与目录逐字节一致；旧ZIP41文件与目录逐字节一致，旧SHA保持不变。
累计账本只读检查仍8.752294元/152笔，本轮0调用；未提交、推送或发布。
未改Word长台词keepLines策略，Windows实机分页仍未验证；未接入默认模型自动出场判定。
后续优先审阅v2角色稿，不必重跑模型；任何新改稿另存独立后继。

### 2026-12-04 最新：全文独立试排初稿与9份Word完成（免费编辑）

在32/32完整候选上新增独立目录 `data/real_acceptance/zhufu-rehearsal-draft-20261204/`，
归档 `data/real_acceptance/祝福-全文试排初稿-20261204.zip`（368KB）。
ZIP SHA256：`af4f431338e2a42a8386b09a91c4298583f16688269f58c988a69fb5f3a62584`。
未覆盖任何旧STOP、原候选、数据库、原审计或《孤独者》文件；未提交/推送/发布。

`zhufu_rehearsal_choices.py` 是针对冻结《祝福》完整候选逐块阅读后的显式编辑方案，
不是自动分类、不是全局生成规则升级。`prepare_zhufu_rehearsal.py` 绑定父manifest和完整state摘要，
239个块全部有去向（32标题、70台词、137非对白），214进BODY、25进SUPPORT。
“我”只在角色显示与非对白中标为返乡客；台词内第一人称不替换。
心理猜想不演成事实、鬼神言论不当事实、68段间接告诫不增造四叔对白；
背景采用明确字幕，原文未给直接台词的寒暄/告知仍是言语动作，排演需安排。
保留12千大钱与近一年后12元鹰洋的区别，107段未知去向不补造；32片不等于32个物理场景。

已处理14段“自己想”的归属、20片重复引导、75/78段遗漏的说话提示。
后两处用独立source-bound舞台提示补回，不改70条台词。
新版report和edited-body-literal-coverage针对本稿BODY，不冒用原候选报告。
70条文字/归属/顺序一致；109段均可在正文或来源附件追溯。
字面覆盖仍REVIEW_REQUIRED：18 EXACT、85 NON_EXACT、3 NO_BODY_REFERENCE、3 MULTISOURCE。
明确是有损改编，不能把“引用可追溯”说成“观众获知全部内容”或“语义无损”。
parent-state内含冻结109段、原分析与原候选；包内可重算state和明确算法的原段拼接摘要。
历史manifest摘要只作旧实验定位，portable验收不依赖外部DB或联网。

全文1份+8个有台词角色稿，共9个DOCX，另有HTML/TXT。
复用现有Word格式：人物黑体+冒号、台词宋体+段后间隔、动作楷体、人物与下段保持。
未改Word长台词keepLines策略，实际分页仍待Windows Word验收，不声称本机模拟过。
`export-rehearsal-full.mjs`新增可选独立输入目录，默认旧目标不变；拒绝非法/重复输出名、拒绝覆盖word目录。
portable `python -I verify_package.py` 检查manifest、冻结绑定、239去向、全文投影、70台词、角色集合、
DOCX文本/人物保持/间距/字体通过；不证明文学内容或实际分页。

验收：关联Python 52通过（含私有证据本地用例）、Web导出5通过；
全局Ruff（packages/agent/scripts/tests）、导出脚本ESLint、git diff --check通过。
本轮没有跑全仓Python/E2E；Web仅既有localstorage启动警告。
本轮0模型调用，共享账本只读复核仍8.752294/10元、152笔已处理，余额1.247706元。
下一步是此独立编辑稿的内容/字幕长度/Windows分页审阅；若需更改已封包产物，用独立后继，不覆盖本包。
长期通用生成优化需另做规则与留出样例回归，不能把这份显式编辑方案宣称为默认生成已自动完成。

### 2026-12-04 当前：32/32 全文候选生成，进入输出内容收尾

本轮已逐段阅读109段，新增29个片段的显式AGENT叙事标注；原3份强制条件保持逐字段不变。
`review_holdout_generation_layers.py`绑定冻结manifest，使用显式段号/唯一原文切分锚点，不设未读段落默认分类。
32/32完整标注、155个片段覆盖全部来源；区分外层返乡、河边回忆、半生往事、旁人转述、惯常行为及心理猜想。
独立标注目录：`data/real_acceptance/direct-generation-narrative-reviewed-20261204/`。

首次全文调用目录：`direct-generation-screenplay-live-20261204`。
前25片通过并缓存，第26片模型把说话提示提到原台词之前，触发SOURCE_ORDER_INVERSION并按规则停止。
26次调用，累计由8.148952增至8.666802元；没有自动重试或发布部分剧本。
`recover_holdout_generation_order.py`明确核对86/87/88/96原段，只交换四对动作/台词块，
整块字段多重集合、人物、全部文字、引用和数量不变；免费重放该片通过。
在独立DB后继复用原25个成功片段，同一请求离线重放第26片修订，只有27–32片新增6次模型调用。
旧STOP、原响应、旧DB不改；非静默重试、非首次全自动成功。

最新完整候选：`data/real_acceptance/direct-generation-screenplay-order-successor-20261204/`。
状态READY_CANDIDATE；32/32缓存、完整剧本/角色本/校验结果保存；SQLite与完整checkpoint可重开。
累计8.752294/10元，剩余1.247706元；152笔已处理=151 usage结算+1历史全额保守关闭，非服务商账单核销。
本轮新增32次真实调用，共0.603342元。仍不保证总预算内完成后续一切试验，不增加预算。

独立输出审计：`direct-generation-screenplay-audit-20261204/`。
70条人物台词：ID、文字、说话人、顺序全部一致；109段均有非标题正文引用；32个来源片段顺序一致。
155个叙事标注片段都有非标题段引用，但引用不证明语义或排演表达完整。
逐字段引用不完全一致：第11片四叔台词来源原为35+36段，生成只引36段（正文直接在36段，35段为说话提示）。
因此`spoken_text_owner_order_exact=true`，`spoken_source_references_exact=false`，不得混称“所有字段完全一致”。
字面覆盖仍REVIEW_REQUIRED：87 EXACT、19 NON_EXACT、3 MULTISOURCE；55项WARNING/INFO（23 PARTIAL、32 SCOPE_LIMITED），无ERROR。
这不是全文内容签收，也不是万字新容量证据：本样例9173非空白字符。

已读出的收尾项（下一步免费显式编辑/审阅，不必重跑模型）：
- 14段省略“自己想，”；注意保持后文为自我猜想，不能当成事实或新台词。
- 第20片/64段开头重复了63段末卫老婆子说话引导；原63段仍完整存在，需处理跨片重复调度。
- 75段“她说”、78段“她开首说。”提示被省略；70条对白正文未丢。
- 46/49/53/54/58/70/72等说话提示顺序移动，以及39/90等引号/标点差异，不应仅凭字面比对自动判为情节错误。
- 18/81/83的MULTISOURCE不是漏台词；多源引用使单段拼接器无法逐字归集，应按line_id及引用单独判定。
- 原始候选仍大量保留第一人称小说叙述，最终表演稿需要显式角色称呼、动作/背景分流，不能把原稿直接称为排演终稿。

验收：Agent及关联回归1643通过/24跳过/1既有Starlette警告；标注与门禁48通过/1跳过；
重排+共享账本34通过（含可选真实证据免费复验）。输出审计/字面覆盖/生成保护组合33通过、2个可选证据测试跳过。
全局Ruff（packages/agent、scripts、tests）与git diff --check通过。
没有commit/push，没有修改既有《孤独者》试排包；不要重复执行已存在目录的--live。

### 2026-12-04 后续：历史恢复修复与生成预检

旧 v0.1 来源报告现在按原版本重算并完整核验，当前 v0.2 默认规则未回退。
版本从当前报告和完整来源回执交叉确定，篡改/未知/混用版本拒绝。
旧会话可重放历史本地决定，但禁止新分析、归属调用、接受及生成（包括生成复用键）；
报 `LEGACY_SOURCE_CHECKS_REQUIRE_INDEPENDENT_REVIEW`，不静默迁移旧证据。
显式开启 2026-11-30 离线归档测试已通过，两个原目录未写入。
来源相关组合 129 通过 / 2 跳过；新增旧版保护 8 项通过。

新免费预检目录：`data/real_acceptance/direct-generation-generation-preflight-20261204/`。
含 report、32 场来源/台词/人物核对 worksheet、实现与父文件摘要及 manifest。
5/5 分析结果 SQLite 与完整 checkpoint 再次一致；109 原段覆盖/顺序通过。
3/32 片段已有 FULL_SCENE 叙事分层，另 29 片段需区分背景、回忆、转述、惯常行为、当前动作及群体接话；
这份清单不是自动判断其内容错误，也不是新的人工审批要求，由 A 继续显式核对即可。
预检未改来源、未生成、未发布、0 模型调用；共享账本字节未改变。
`FinalBudget.request_quote` 与实际预留使用同一纯函数，计入真实 schema 注入。
当前基线请求逐笔全额预留合计 5.102816 元，剩余 1.851048 元；不是实际费用预测，
尚未标注场景加入标注后请求还会变长。实际 usage 结算可释放差额，不能因此保证额度内完成全文。
逐次真实调用仍须原子检查 10 元累计上限，不增加预算、不绕过首次失败停止策略。
新增预检/预算/旧版保护组合 31 项通过；完整 Python 回归退出 0，仅既有 Starlette 弃用警告。
全量收集结束后新增的 3 项预检和 1 项纯计费预检测试另行跑通；最终开启真实旧归档的重点组合 83 通过。
当前完整收集 4284 项，Ruff（packages/agent、scripts、tests）与 git diff --check 通过。
下一步：利用 worksheet 完成其余 29 片段显式来源分层，再冻结真实逐场生成输入；不要把分析完成说成剧本完成。

### 上阶段结论：5/5 分析单元完成，当时尚未生成全文剧本

连续推进至第三、四、五单元全部接受。最新独立目录：
`data/real_acceptance/direct-generation-all-units-accepted-20261204/`。
含原文、SQLite、完整 checkpoint、snapshot、report、3 份强制生成时间分层标注及 manifest；均可离线复读。
109 段 / 9173 非空白字符，5/5 单元，32 个分析片段，81 条记录（70 人物发言、11 非口播参考）。
各单元人物发言 12/11/19/11/17，按显式来源计划逐字核对文本、顺序和说话人；原段 ID 覆盖无遗漏、无重复、顺序一致。
分析片段不是 32 个物理舞台场景；9173 字符不充当万字容量证明；原段覆盖也不等于最终稿语义覆盖。

第三单元恢复严格复用前 5 个相同请求的成功响应，仅新增 2 调用，19 条发言核对通过。
58 段“四婢”保留原拼写，依据连续问答显式归四婶；63 悬空说话提示不编造台词，64 在下一单元承接卫老婆子。
第四单元去除跨单元带入的“四婢”疑问，区分间接告诫、祭祀及反复讲述；68 间接告诫改为非口播参考，79 接话保留未具名群体。
第五单元拆开腊月对话、求捐、近一年后捐款、冬至祭祖、后续衰弱及回到叙述者的时层；纠正模型 beat 中祥林嫂抬桌的误读。
100/101 的两个未具名发言以人们/大家集合保留，不断言同一具体人；原“一个”“应和”提示保留，后续排演不可合成同一个已知人物。
所有改动均为显式 AGENT 辅助修订，原模型响应、旧 STOP 和父证据未覆盖，不能算首次自动通过。

修复两个通用检查点恢复问题：无候选时保留并验证 candidate_review_offset；结构确认重放按历史顺序先于来源复核边界。
最终仍检查重建结构与来源回执一致，正常运行中禁止来源复核之后再改结构。归属 runner 在付费前增加完整 checkpoint 往返预检。
第五单元首个归属目录因恢复顺序问题在请求前停止，0 模型调用；保留旧目录，实际 8 次调用在 `unit4-attribution-v2-20261204`。
最终状态 COMPLETE_ANALYSIS，所有待复核项已处理，3 条生成时间条件重绑定通过；遗漏这些条件仍阻挡生成。
账本累计 8.148952 元 / 10 元；120 笔已处理 = 119 usage 结算 + 1 全额保守关闭，未核销服务商账单。
尚未执行本样例 ADAPT/DERIVE/VERIFY，未生成或发布全文，未提交推送。
下一步从最新目录开展生成前叙事分层与群体发言呈现检查，再进行预算内逐场生成和最终稿覆盖验收；禁止从旧 2/5 STOP 重跑。

补充回归与兼容性边界：默认全量回归首轮 4050 通过 / 210 跳过 / 1 失败，失败为 source plan 新可选字段被序列化成 null。
`apply_structure_source_plan.encode_plan`仅在嵌套 source_review 中省略空可选字段，保留旧 partition_decision=null；新增条件方案完整保存测试，关联 109 通过 / 2 跳过。
修复后默认全量重跑：4062 通过、210 跳过、1 项既有 Starlette 弃用警告（273.20 秒）；Ruff 与 git diff --check 通过。
另显式开启 `OFFLINE_SOURCE_PLAN_REAL_EVIDENCE=1` 检查 2026-11-30 归档，发现 v0.1/v0.2 来源报告版本导致 CHECKPOINT_STATE_MISMATCH。
诊断差异限于当前来源报告 version/report_sha256/context_sha256 与总 fingerprint；这是更早校验器升级的历史兼容缺口，不是本轮 5/5 结果损坏。
旧目录 `structure-source-runtime-20261130` 与 `natural-10k-unit1-source-reviewed-20261130` 未修改。
该历史兼容缺口已由本页最新补充解决：只按旧规则核验历史记录，不自动升级批准。当前新结果 manifest/完整重开仍通过。

以下为历史过程记录，进度与预算以本节为准。

2026-12-04 未知用量预算恢复已完成：`close_holdout_unknown_usage.py`固定第103笔与失败响应SHA，备份账本后显式全额计费关闭。
0.171060元全部保留，累计仍7.893706元，无退款、无新增模型调用；103已处理=102按usage结算+1保守关闭，实际用量仍未知。
`FinalBudget.close_unknown_at_full_reservation`新增原子审计表，绑定authority/原金额/失败SHA，拒绝重复关闭及后续伪造usage降费；全额费用仍计入10元上限。
`status`新增conservatively_closed_attempts/usage_settled_attempts，不能把settled_attempts=103解释为103笔均已知实际用量。
审计包`direct-generation-budget-closure-20261204/`含账本操作前副本、start、report；旧API失败STOP不变。
19项预算相关测试通过，Ruff/diff通过。下一步在新后继逐项绑定请求复用前5个成功响应，仅补缺失的归属请求，禁止直接重跑全部或混用不一致prompt/context。
仍2/5接受，未提交推送。

2026-12-04 实际复测：`probe_holdout_empty_speech.py`最多2调用，空提示场返回0条、完整对白对照返回1条且文本/说话人正确。
独立`direct-generation-empty-speech-probe-20261204/`保留输入/原输出/规范化结果/STOP；新增0.011242元至7.664840元。
随后独立v0.1.6整单元重跑`direct-generation-unit2-attribution-v016-20261204/`：前5调用有响应，第6次APIConnectionError，未发第7次。
结果ATTRIBUTION_FAILED，未接受/生成，旧目录未覆盖。台词专项通过不等于整单元重跑通过。
共享账本现7.893706元（保守口径），103次预留/102次结算；第103笔171060微元=0.171060元全额保留，缺用量，不得当0元退回。
不继续付费请求、不删除/重置ledger或旧STOP；当前DNS可解析，但不能从此断言失败请求未被服务端计费。
下一步先处理该笔未知用量的可审计保守结算策略或核对服务商用量，不能伪造成功usage；免费验收仍可继续。
本批runner/对照保护11测试通过；19条旧人物发言与显式原文顺序/说话人计划匹配，但58段“四婢”解释及跨单元边界仍须复核。
仍接受2/5，未提交推送。价格已按2026-12-04官方页核对，高峰2/8元每百万token与保守ledger一致。

2026-12-04：新增悬空说话提示约束，dialogue_attribute升v0.1.6并同步契约文档。
只有“甲对乙说：”而无正文时输出零条；同场完整发言保留，不从下一单元/常识补写。
规范化新增INVENTED_SPEECH_PLACEHOLDER：识别原文未提供内容等工程占位，且该line并非所引原文子串时硬拒绝，所有speaker_type一致。
不自动删除记录、不重标旁白；真实原文包含同句时不误杀。规则只覆盖已知占位形式，不是通用语义幻觉判定。
原第三单元末条冻结失败已免费复现；相关219测试通过，Ruff/diff通过。累计仍7.653598元，本轮0调用。
尚未真实验证v0.1.6，未接受第三单元。旧失败checkpoint可能因新硬校验不再可正常恢复，应保留并从分场后无台词checkpoint建立独立后继，不修改旧响应。
下一步验证新提示在末场能返回空lines，同时保留其余19条来源发言及跨单元说话提示；不能只删占位就宣称全文完成。
完整Agent及prompts回归：1731通过、23跳过、1项既有Starlette弃用警告（46.93秒）。

第3单元来源分场及真实归属已完成，仍2/5接受，未生成全文。
`review_holdout_third_unit.py`按39；40–43；44；45–50；51；52–62；63重分7片，25段原文摘要与顺序保持。
地点无确切统一依据留空，末场引用四叔家的堂前；绑架转述不列祥林嫂/卫婆子为当前现场，拜年问答不列婆婆/贺老六。
原7项来源风险清零，独立`direct-generation-unit2-partitioned-20261203/`重开通过；这不是语义认证，42转述/51惯常仍需生成分层。
`run_holdout_third_attribution.py`最大7次归属调用，禁止结构/生成请求、无自动重试；独立`direct-generation-unit2-attribution-20261203/`保留STOP。
7次真实调用新增0.092956元，累计7.653598元，95次均结算（未核销服务商账单）。
20条记录中19条人物发言，末场1条UNKNOWN/PENDING：模型新增“（卫老婆子絮絮地对四婶说的话，原文未引出具体内容）”。
该占位句不是原文台词，不能签收或转非口播后绕过；原63段只到说话提示冒号，需处理跨单元说话提示/无正文边界。
另原58段写“四婢还问”，模型归四婶需显式连续问答依据，不能把模型置信度当身份已核验；原文不改。
下一步先修复末尾无正文占位生成的通用约束，再对本单元逐句覆盖/归属复核，不能直接接受。
本批来源/复核测试100通过2跳过，runner保护4通过，Ruff通过。未提交推送。

第3单元结构调用及免费重放：原段39–63，真实1调用因两条完全相同的阿牛人物记录被严格规范化拒绝。
旧失败证据`direct-generation-unit2-structure-20261203/`保留（其report沿用旧SECOND_UNIT_ANALYSIS_FAILED名称，实际是索引2）。
本次新增记账0.036526元，累计7.560642元，88次均结算，非实际账单核销。
新增显式`structure_duplicate_review`：只允许逐字段完全相同人物行去重，字段不同的同名条目拒绝；不改变原响应或放松核心规范化。
`replay_holdout_third_unit.py`固定原输入/输出SHA、逐项校验请求、只重放一次，无网络provider；保存前后指纹及删除索引回执。
免费后继`direct-generation-unit2-deduplicated-20261203/`已重开验证；仍2/5，7项来源风险，未归属/接受/生成。
阿牛身份在第44段“他们的儿子阿牛烧火”有依据，不能误删；真正待审是转述绑架/再嫁与当前现场混合，以及时间地点来源。
下一步审阅第三单元4个候选场景的来源层次，保留两个旧目录STOP；不能以去重成功宣称内容通过。未提交推送。
本轮Agent全目录及第三单元/重放runner回归通过（含既有跳过及1项Starlette弃用警告）；修改文件Ruff与git diff --check通过。

持续推进批次：第2分析单元已接受，现2/5。最新可恢复目录`direct-generation-unit1-accepted-20261203/`。
`advance_holdout_second_unit.py`将2场来源重分8片，保留原段16–38的顺序和全文摘要，纠正现场人物及限定词；
唯一剩余的祥林嫂代词风险以32/35原段显式引用复核，未把自动词法无风险当语义证明。
真实归属8调用产生17条（11人物发言/6非口播待复核），独立STOP保留在`direct-generation-unit1-attribution-20261203/`。
新增记账0.094984元，累计7.524116元，87次均结算（实际账单未核销）。
`accept_holdout_second_unit.py`免费核对11发言文本/顺序/说话人、23段覆盖，6条转非口播参考且原文不改，移除12个局部/评价型traits。
我/四叔/祥林嫂映射已有身份，其余4人新建，全局7人；累计12场33条，重开通过，首单元时间生成条件仍保留。
8片中往事概述仍需后续生成分层，不宣称8个物理单时刻场景或全文剧本完成。
新增runner/接受测试；Agent及相关大范围1624通过/23跳过/1既有警告，最新专项98通过，Ruff/diff通过。
未提交推送；下一步从最新目录推进第3分析单元。已冻结父证据与所有旧STOP不修改。

第二单元真实结构分析已完成并停止：`direct-generation-unit1-structure-20261203/`。
原段16–38共23段/1911字符，1次EXTRACT_STRUCTURE，未执行归属。新增记账0.027008元，累计7.429132元，79次均结算。
结构仅2场，无低置信度pending/unresolved不代表可接受；来源检查5项：地点2、我仅为叙述非往事现场1、约数限定丢失2。
额外人工审查：当前段把被谈论的祥林嫂列为现场cast；回忆跨度冬初/年底/新年/约十几天，不能统一一个现场；
“很像夫家堂伯”在summary/beat中被写成看见堂伯；原文大约十几天丢了大约。下一步需来源绑定重新分场/演员/限定词，不能直接KEEP放行。
首单元accepted_structure及source条件回执未变，父目录SHA不变，新DB可重开；接受仍1/5，全文未生成。
新增4项runner测试，相关20通过，Ruff/diff通过；未提交推送。

首单元已在新副本接受：`direct-generation-unit0-accepted-20261203/`，当前1/5分析单元，非1/1全文。
`accept_holdout_first_unit.py`固定父证据SHA，16原段来源覆盖及顺序逐字一致；按明确人工阅读计划核对河边12段发言文字/顺序/人物，
另4条非口播引用保留。检查针对分析结构，不证明后续生成叙事无遗漏。
移除5个全局traits：我/回避责任、四叔/大骂新党、祥林嫂/花白头发/瘦削/沦为乞丐；原段及事件不删除。
前者是解释性推断或局部事件，后者是五年前/当前状态，不应固定至后续回忆的所有年代。
三位本地人物首次映射为新全局人物，checkpoint重开通过，时间分层条件按接受后场景重新绑定验证通过。
新增7项oracle保护测试，相关94通过，Ruff与diff检查通过。0新增请求，累计仍7.402124元。
未生成/发布/提交推送；下一步从此独立副本开展第2分析单元，保留所有旧STOP。

非口播复核独立后继已保存：`direct-generation-nonspoken-reviewed-20261203/`。
`review_holdout_nonspoken_successor.py`固定父SHA，只对2条指定PENDING INNER_VOICE执行显式NON_SPOKEN_REFERENCE，
canonical类型改NARRATOR/APPROVED；原文、ID、引用、置信度、原始dialogue_results不变，不指定画外音或新增动作。
新增DB重开与逐步重放通过，跨日required_narrative_review原样保留，父目录哈希未变。
当前本地pending为0，4场16条（12人物发言）；16条均为所引用原段的逐字子串，但不代表原文覆盖无遗漏。
新增7项保护测试，相关23通过；Ruff和diff检查通过。0新增模型请求，累计仍7.402124元。
未接受单元/生成/发布/提交推送；下一步核对首单元整体覆盖与人物身份映射后接受，再推进剩余分析单元。

已完成真实条件归属后继：`direct-generation-conditioned-attribution-20261203/`，独立DB/请求/原响应/STOP齐全。
新runner固定父证据SHA，绑定跨日四片标注条件，最多4次ATTRIBUTE_DIALOGUE，禁止结构/生成调用与自动重试。
结果BLOCKED_REVIEW：4场16条，2条INNER_VOICE仍PENDING（场3第6条“我在极短期的踌躇中，想…”；
场4第2条“但随后也就自笑，觉得…”）。未接受单元、未执行ADAPT、未生成全文。
本次4调用新增0.039776元，共享账本累计7.402124元，78次均结算；并非服务商账单核销。
条件回执v2随新checkpoint重开通过，父目录哈希未变，旧STOP不改。
runner新增4项测试；相关96通过/2跳过，Ruff通过。未提交推送。
下一步仅在新副本中来源复核这两条非口播记录，不强制转为人物口播；真实归属变化不能视为生成质量提升证明。

来源复核现支持可选`required_narrative_review`条件（回执v2，未带条件的旧v1编码不变）。
只用于跨日风险，必须完整覆盖对应场景、无UNRESOLVED、逐条风险带原文时间锚点。
条件随source review保存在checkpoint；生成、generation_key、恢复生成都强制检查，
接受单元后按精确来源范围映射场景ID，标注内容不可静默丢失或改写，新context另由prepare_reviews核验。
新增8项免费测试，相关170通过/3跳过，修改文件Ruff与diff检查通过。
本轮尚未给《祝福》旧STOP放行或新增付费请求，未生成剧本；下一步在新副本中应用条件审阅并继续归属。

已保存新的离线编排后继`data/real_acceptance/direct-generation-structure-reviewed-20261203/`。
`review_holdout_structure_successor.py`固定父DB/报告SHA、只读加载，拆开返乡当夜与随后数日概述，
其余两场逐字绑定地点并删除无依据的“回忆结束”断言；3场变4场，5风险剩1个段内跨日。
每项审阅可重放，独立DB重开一致，旧父文件哈希不变；仍未签收来源风险或接受单元。
跨日段四片完整覆盖与时间锚点作为显式AGENT标注草稿保存，尚未用于生成，不能等同于物理分场完成。
新增6项免费测试，关联174通过/3跳过/1既有弃用警告；Ruff及diff检查通过。
本轮0模型请求；共享账本7.362348元/74次已结算（非账单核销）。未提交推送，未生成新全文。
下一步需要把跨日层次的复核条件绑定到生成执行，再处理非口播归属；不能仅以KEEP_WITH_SOURCE清除风险后遗漏标注。

新增归属前单场修订`RESTATE_SINGLE_SCENE`，复用分场审阅入口与持久化链，回执v6。
必须显式选择，严格保留原段覆盖，地点/演员引用逐字核验，时段降为UNKNOWN且不提升置信度。
这是显式编排修订（会清空旧beats），不是自动分场；跨日来源风险仍阻挡归属，不允许用改时段绕过。
新增8项测试；关联回归323通过/3跳过/1弃用警告，修改文件Ruff通过。
此前3932项全量为上一轮结果，不包含本次新增。无新增模型调用、未改冻结后继/旧STOP/已验收稿件，未提交推送。

段内时间表达已新增到现有NarrativeFragment：可选time_anchor受原段码点及所属片段区间双重约束，
叙事适配器v0.3显式传入提示，锚点与版本参与请求指纹；不修改SourceSpan或默认入口。
《祝福》465字原段四锚点离线验证通过，仍PARTIAL_SCENE，未签收原NIGHT元数据、未实测模型遵从性。
无新增调用，旧试跑/已认可稿件保持不变。详见直接生成记录顶部。
本轮最终全仓Python：3932通过/210跳过/1弃用警告；全仓Ruff、compileall、pip check、diff检查通过。
尚未提交推送；未做新真实生成或Web验收，不宣称语义质量提升已获证实。

独立来源检查后继已保存至`direct-generation-checked-offline-20261203`：严格绑定原结构请求/响应，
只离线复用1次，0模型调用，检查前置阻挡得到验证，checkpoint重开一致，旧证据哈希未变。
3地点/1时段/1跨日风险未签收；不能把此状态称为生成成功。发现第2段内部跨日，当前分场契约仅支持段边界，
后续需来源绑定编排或段内切分设计，不以UNKNOWN时段冒充分场完成。累计仍7.362348元。

来源检查后继升级v0.2：同场跨日提示新增来源绑定风险；《祝福》原结构首场离线命中第二天/第三天。
13项对照及1项运行时阻挡新增测试；结构专项118通过/3跳过。不开新模型请求、不改历史输出。
只接入已有可选来源检查策略，默认入口不变；下一次需独立后继显式开启，不把风险提示当作自动分场完成。

后继离线更新：来源类型规则增加句界约束的“自己想，……”识别，16项正反例及只读回放测试。
旧16条记录重算后1条来源标记误报消除、3条仍需复核；旧checkpoint/STOP不改，不能算首次成功。
不自动指定心理所有者或口播，不接受单元；未解决跨日分场。零新增请求，累计仍7.362348元。

PR #64已合并至`4a73286`，当前开发分支`codex/a-direct-generation-holdout-20261203`。
首次真实分析4请求完成后被4条非口播类型复核阻挡，记录BLOCKED_REVIEW，未接受单元、未生成全文。
没有人工修文或自动重试；ADAPT提示v0.1.17尚未实测。保存独立STOP，不能将命令成功计为全文成功。
累计记账7.362348元，最新共享账本仍为`natural-10k-final-20261201/budget.sqlite`，74次均结算。
输出在`data/real_acceptance/direct-generation-holdout-live-20261203/`（ignored）；原试排ZIP与冻结计划不改。
详见`reviews/A_DIRECT_GENERATION_GUARDS_2026-12-02.md`顶部；当前新增记录器、测试和记录尚未提交推送。

## 最新：Web CI 依赖审计修复（2026-12-03）

上一批工程改动已提交并推送为 `a2f1e1e`；下方“未提交推送”属于当时的历史记录。
用户反馈 `npm audit --audit-level=moderate` 失败，本轮仅修复依赖及兼容性测试，未改剧本内容或生成规则。
锁文件更新：cross-spawn 7.0.6→7.1.2、minimatch 11.0.1→11.0.10、
react-router/react-router-dom 7.18.4→7.18.7、ws 8.22.0→8.23.1；相关 set-cookie-parser 更新为2.7.3。
同步更新 scoped minimatch override 及版本断言，增加字面 glob 转义测试；保留实际 parser project-service 边界测试。
未使用 `--force`，未降低审计门禁。重新 `npm ci` 后在线 audit 为0漏洞。
本地 Node25.9.0：3项依赖兼容测试、lint、558项单测（1跳过）、build、11项Chromium E2E全部通过。
已有 JSDOM/AntD/包体积等提示仍存在；这不是零警告认证，也不等于远端 Node24 CI 已通过。
本轮未重新跑Python全套、未调用模型。用户随后要求继续，依赖修复进入当前分支提交推送流程；
推送状态以Git远端为准，远端CI尚未验证，不执行合并。以下历史记录不代表最新提交状态。

## 最新：用户确认拜访片段样式，已扩展独立全文试排初稿

后续状态（2026-12-03）：用户已回复“这版可以”，记录为全文试排内容认可；Word实机分页仍待单独确认。
历史验收失败已修复：旧脚本原本调用实时session恢复，v0.1.16→v0.1.17系统提示更新导致请求指纹不符。
诊断进程仅换回旧系统提示即可恢复revision52，未改磁盘提示词或旧checkpoint。
新增`packages/storage/checkpoint_evidence.py`只读档案读取，要求外部固定整体hash、内部payload hash、
project/run/source/revision全部一致，返回普通dict而非可继续运行的session。
v1/v2历史复现脚本改走该通道，保留原冻结输入及父证据检查；实时resume仍拒绝不匹配指纹。
新增测试覆盖提示升级、档案篡改、来源/归属/版本不符、缺失库不创建及零额外provider调用。
相关79项测试全部通过，Ruff、diff检查和已认可试排包复验通过；ZIP哈希不变。未提交推送、无新增付费调用。

提交前全量检查（2026-12-03）：Python3874通过/210跳过/1失败，唯一失败为
`test_review_gate_prepares_one_offline_prompt_when_clear`旧版本断言，已改为v0.1.17。
修正后118项提示/归一化相关测试及`--lf`单项复测通过；不是第二次完整全量重跑。
Web558通过/1跳过、lint/build、11项E2E、2项依赖兼容、OpenAPI无diff、全仓Ruff/compileall/pip check通过。
未跑本轮npm在线audit或远端CI；保留已知JSDOM/大包体积/弃用提示，不冒称零警告。
当前仍在`codex/a-natural-10k-generation-20261129`，累计未提交改动较多；未git add/commit/push。
真实data证据与交付ZIP为ignored，不自动进入源码PR；工程文件凭证模式检查未命中，非完整安全认证。

用户认为v3叙述标签过多，确认局部样例后要求继续；本次不是默认生成能力验收。
新增`rehearsal_projection.py`显式分流及`prepare_rehearsal_full.py`全文编排，原v3不变。
产物位于`data/real_acceptance/natural-10k-final-20261201/rehearsal-full-draft-20261203/`，
同级ZIP为`孤独者-全文试排初稿-20261203.zip`，SHA256
`e167f5774b5c1a5b7ba5870df6729f190e0f0bcae4ff1d6156d97e481e6c789b`。
286块明确去向，76对白原文/归属/顺序保留；必要背景选择字幕，书信15原段选择投影，未新增VO。
全文和5角色稿均有HTML/TXT/DOCX；来源附件与父状态随包，`python -I verify_package.py`可复验。
17项新测试、Ruff和6份Word文字/配对/间隔检查通过；不等于语义、演出时长或Windows分页验收。
有损压缩及长信投影待内容验收；未接默认UI/生成流程、未提交推送、零模型调用。
当时用户确认的是先前局部样式；后续全文认可见上方更新。以下开发方向记录保留，不能把编辑成果计作首次生成改进。

扩展回归结果：41项中40通过、1失败。失败为
`test_real_final_edits_preserve_checkpoint_budget_and_dialogue`，在旧v1复现脚本调用当前运行时
恢复历史checkpoint时抛出`NARRATIVE_GENERATION_BINDING_MISMATCH`；不是本次新稿的文本绑定失败。
以上为修复前记录；已按上方更新解决，未绕过实时resume校验或改写历史checkpoint。79项相关回归不等于全仓回归。
新包在临时目录解压后以`python -I verify_package.py`独立复验通过。

## 当前开发方向：提升首次直接生成，而非继续修订展示稿

用户已同意将常见修复转成通用约束，再测未调试样例。默认提示升级v0.1.17，
新增工程标签正文阻挡，内容契约v7隔离旧缓存；未修改v3交付。
已冻结《祝福》项目留出候选：9173非空白字符/109段/5分析单元，输入预检通过，未调用模型。
不是严格模型盲测或新万字容量证明；首次结果和修订结果必须分开记录。
详见[直接生成改进记录](reviews/A_DIRECT_GENERATION_GUARDS_2026-12-02.md)。累计仍7.308718元，未提交推送。

## v3 初次内容验收完成（最新）

已逐段阅读152段原文/最终稿并核对76对白归属；两处叙述表达修订和一处转引提示形成`final-performance-v3/`。
未发现明确重大情节增删或非预期对白重复；AGENT_REVIEWED_WITH_LIMITATIONS，不等于人工签收或语义证明。
包内152条语义阅读决定绑定v3状态，独立校验、24相关测试、Ruff/Web lint通过。
仍待Windows Word与用户最终签收，未重跑全仓或提交推送，零新增调用。
详见[语义复核记录](reviews/A_NATURAL_10K_SEMANTIC_REVIEW_2026-12-02.md)。以下v2/v1为历史。

## 2026-12-02 v2 补证（优先于下方v1结论）

组员反馈后已生成`final-performance-v2/`独立交付，v1保留。冻结文件/checkpoint已入包，
新增可脱离仓库运行的`verify_bundle.py`及最终稿覆盖/顺序报告；20项相关测试、Web lint及孤立解压复验通过。
第19段撤回缺文断言、保留原文引用；第12单元标题改“申飞的寓里”。
最终语义签收和Windows Word实机仍待完成，不将旧候选报告当作最终稿PASS。
零新增调用，累计7.308718元，未提交推送。详见[本轮记录](reviews/A_NATURAL_10K_DELIVERY_V2_2026-12-02.md)。

## 2026-12-02 当前交付（优先于下方历史状态）

用户已明确免除后续逐次调用申请，仅限制总累计不超过10元。新私有运行
`data/real_acceptance/natural-10k-final-20261201/` 从旧账本5.939492元承接，旧STOP及150份父级证据保持原样。
《孤独者》152段、11893非空白字符/10237汉字的7/7容量单元已接受，真实Runtime revision52，
全文生成已达READY_CANDIDATE，29个顺序叙事单元、76条人物对白和7条非口播记录、5份角色本。
29单元包括背景/回忆/书信，不是29个物理舞台场景。已交付独立AGENT复核表演稿Word、5份角色稿、
离线HTML/TXT及追溯ZIP，位于同目录 `final-performance/`；原阅读候选仅供追溯，不是本版纠错后的表演稿。
181个非对白块逐块来源绑定；38处显式修订、4个章节数字不入正文。原候选祖母归属错误在独立表演层纠正，
润色草案抄入相邻内容/指代错误不采用；原响应、原候选和旧STOP不覆盖。第19段输入疑有缺文如实标记。
这证明本自然万字样例经AGENT复核可完成，不证明任意小说无需编辑或模型一次请求自动成功。
本轮新增70次已结算调用、保守记账1.369226元，累计7.308718元；不是供应商实扣账单认证。
入口：`python -m scripts.run_natural_10k_final status`；最新总额以同目录budget.sqlite为准。
当前工程修订包括来源绑定角色/话语形式复核、书信非口播边界、精确输入缓存、显式归属重试、
来源绑定块顺序复核。禁止静默删台词、编造响应、放宽校验或把旧阶段授权恢复为新调用依据。
只读交付复验：`python -m scripts.verify_natural_10k_delivery`，不重新导出或调用模型。
最终记录：`notes/reviews/A_NATURAL_10K_FINAL_ACCEPTANCE_2026-12-02.json`。
12月2日Python最终全量3819通过/210条件跳过/1既有依赖警告；12月1日Web558通过/1跳过，Lint/构建通过。
6份Word和ZIP只读读回通过，字体/冒号/间隔/分页属性及正文绑定核对通过；不等于Windows视觉分页。
仍待这批新文件的用户内容签收和Windows Word实机分页；未正式发布、提交或推送。
以下历史“等待逐次授权/2元子轮次/2单元”均不是当前权限与进度。

## 历史记录（2026-11-30及以前）

2026-11-30 最新：第三容量单元免费准备完成并保存读回，当前仍 **2/7已接受**，未调用第三单元模型。51–80共30段/1949字符，12项精确引文来源清单；开头续谈不误判转场，53编号不独立成场，祖母身份/欲言未说/回忆/转述及也许傍晚均须保留限定。没有预先定场数、local ID或REUSE/NEW答案，清单不发模型，不等于生成内容通过。

新增可复用 `scripts.prepare_analysis_unit_request`：真实analyze_next/上下文adapter后仅捕获一份结构请求即终止，不返回假响应、不持久化克隆失败日志，原Session不变。实际4000字符前文使用3999，23段入选、28段/10人物提示遗漏；完整前缀摘要和独立人物清单供后续审阅，不扩大模型上下文、不自动合并。

新私有 `natural-10k-unit2-prepared-20261130` 两文件700/600/Git忽略，150份旧证据/STOP/账本/父库保持；零新调用/费用、累计5.939492元。专项含私有材料39通过，关联92通过，静态/依赖检查通过；全量回归执行中。未改生产包/Domain/HTTP/默认Prompt，未新增Web/Windows/远端CI验收，未提交推送。报告 `notes/reviews/A_NATURAL_10K_THIRD_UNIT_PREPARATION_2026-11-30.json`；只读入口 `python -m scripts.prepare_natural_10k_third_unit --verify-saved data/real_acceptance/natural-10k-unit2-prepared-20261130`。下一次真实调用须另明确授权，建议仅第三单元结构1请求/最多0.20元、首败停、原轮次2元/总10元，归属/接受/全文生成不在范围内；尚未获批。以下为此前时点。

2026-11-30 最新：第二容量单元已在用户“允许，通过验证后接受第二单元”的明确范围内，通过来源标注及免费输入验证后实际接受。32段/63叙事片段完整连续覆盖，回忆、背景、转述、现场和意图区分，25条人物话语逐字保留，不将转述者放进现场或自动选择画外音。第19段原有语句衔接异常保留并记录，不补原文，不认证为校勘完整原著。

七项人物映射已应用，不再仅草案：连殳→项目魏连殳、我→项目我；大良/二良/三良/房主人/堂兄显式NEW（项目6–10），原首单元7份请求及身份不变。新私有 `data/real_acceptance/natural-10k-unit1-accepted-20261130/` 三文件700/600，真实Runtime revision1→2、检查点v12，保存/重开/幂等及从父级重建历史通过；145份旧证据/STOP/预算不变。

当前 **2/7容量单元已接受**，51来源段、12来源区间（不是12场成品）、30来源话语、10人物实体，candidate=null、下一单元索引2。12份生成输入预览不是生成授权；尚无万字全文新剧本/角色本/Word，也不是用户作品签收。本轮调用/新增费用0，累计仍5.939492元，旧请求用尽；下一步免费准备第三单元，再单独取得有界真实调用范围，不能自动用余额。

新专项含私有材料41通过/零跳过，关联117通过/1条件跳过，全量Python3730通过/201条件跳过/1既有依赖警告（246.71秒），不相加；Ruff/compileall/pip check/diff通过。本轮未改生产包/Domain/HTTP/默认Prompt，未重跑Web/Windows/远端CI，未提交推送。报告 `notes/reviews/A_NATURAL_10K_SECOND_UNIT_ACCEPTANCE_2026-11-30.json`；只读 `python -m scripts.accept_natural_10k_second_unit --verify-saved data/real_acceptance/natural-10k-unit1-accepted-20261130`。下文“1/7/尚待接受”为此前时点。

2026-11-30 最新免费进展：已实现通用后续单元离线归属导入，绑定完整已接受前缀+实际有界context+run/source/unit身份+原请求及复合Prompt版本，恢复/接受时独立验证，不能把同编号或相同裁剪context当成同一前缀。实验Runtime新增无Provider replay_saved_attribution命令，旧首单元序列化及检查点摘要兼容，正式Domain/HTTP/默认Prompt/物理表不变。

第二单元25条真实话语片段已通过实际Runtime进入新独立natural-10k-unit1-offline-review-20261130，revision1导入父状态→2保存归属→3来源绑定标签复核，四文件700/600。13标签从全局设定移除，原raw/core及事件/角色/引用/台词不改；不是认定13标签全部错误。逐步重开、重复命令不写库、verify-saved重建完整命令历史通过，140份旧证据/STOP/预算及父库字节保持。真实调用日志留在前轮证据；新候选只保留原结构轨迹，不伪造归属调用或前文上下文回执。

七项完整身份草案为两REUSE、五NEW：local1连殳→项目2魏连殳、local2我→项目1；大良/二良/三良/房主人/堂兄拟独立NEW，未合并。接受仍1/7，无全文新剧本/角色本/Word。第19/30段混合回顾/背景/当次动作仍需叙事层次审核，不能把五来源区间都当五物理场景；下一步免费补完整来源呈现审核再验收该单元，本轮不接受。费用/模型调用0，累计5.939492元不变，前轮5请求已耗尽。

专项含私有材料177通过，全量Python3699通过/191条件跳过/1既有依赖警告（259.17秒），不相加；全仓Ruff/compileall/pip check/diff通过，无新Web/Windows/远端CI，未提交推送。旧付费verify因代码锁按设计拒绝，不修改旧计划/清单放行；当前只读入口为prepare_natural_10k_second_unit_review --verify-saved data/real_acceptance/natural-10k-unit1-offline-review-20261130。报告A_NATURAL_10K_SECOND_UNIT_OFFLINE_IMPORT_2026-11-30.json，契约context_bound_attribution_replay_v0.1.md和offline_attribution_import_plan_v0.1.md。下列归属未导入/13标签未处理为历史时点。

2026-11-30 最新：获明确独立5请求/0.30元授权后，第二单元5份真实ATTRIBUTE_DIALOGUE均完成，逐处AGENT复核后才继续；0/7/0/4/14，共25条人物原话片段，逐字/人物/顺序/无漏重通过，无重试、引文修复或新结构请求。不把小孩的内嵌转述、被谈及人物、背景标签或未说出口的问题另造对白。第40段reasoning措辞不严谨与局部emotion限制写入复核，原返回不改；不是人类签收或自动语义认证。

新目录natural-10k-unit1-attribution-live-20261130共22私有文件700/600，116份旧证据/STOP/父候选库不变。新增保守记账0.078400元，累计 **5.939492元**；最新budget.sqlite SHA83622d5ca9852e3b02bf5922b87c5810c6e19f8b37ba89c325a6b83b5210367f。按当日官方最高2/8元每百万token保守记账，未核实账单。5请求已耗尽，旧/新余额都不是追加权限。

归属独立保存未导入Session，接受仍1/7，第二单元候选dialogue_results=[]，无全文新剧本/角色本/Word。本轮授权明确不接受单元。下一步免费实现来源绑定的跨单元已存归属导入与回执重放；现有replay_saved_attribution仅允许首单元，禁止直接改库或伪造调用。随后复核13traits、叙事层次及local0001→项目0002/local0002→项目0001显式映射。专项与私有读回157通过/零跳过，Ruff/compileall/diff通过；无本轮包/正式HTTP/默认Prompt改动，无全量/Web/Windows/远端CI重跑，未提交推送。报告A_NATURAL_10K_UNIT1_ATTRIBUTION_TRIAL_2026-11-30.json，契约natural_10k_second_unit_attribution_v0.1.md。下列“第二单元无真实归属/累计5.861092”为历史时点。

2026-11-30 最新：第二单元已在新独立natural-10k-unit1-source-reviewed-20261130通过实际Runtime保存来源修订和3项误报复核。32段、五来源区间19/20–29/30/31–35/36–50，地点与日夜不猜，房主人留实体但不列在场，原错误beats去掉，推测来源保留。大良/二良是现场呼语、后段连殳通过代词延续；逐项AGENT理由与位置引文保存，原3条词法提示仍保留但remaining_risk_ids=[]。不是五个物理场景或完整语义签收。

通用离线工具scripts.apply_structure_source_plan不含作品/人物/固定段号，仅接受显式分区/来源复核方案，绑定父库/检查点，调用Runtime保存并逐步重开/幂等重放；默认只预览，--output新私有副本，--verify-saved只读重建。新四文件700/600、revision3/v12；111份父级/旧试跑材料及STOP/账本保持。接受仍1/7，第二单元无真实归属/生成；13traits和local0001/0002倒置后续处理。一次性合成空响应克隆已投影5份真实构造器/上下文请求，不保存克隆或假归属，不能计为真实模型交付。

本轮0真实调用/费用，累计5.861092元；专项23、关联104通过（关联1既有依赖警告，计数不相加），Ruff/compileall/diff通过，未重跑全量/Web/Windows/远端CI、未提交推送。报告A_NATURAL_10K_SECOND_UNIT_SOURCE_REVIEW_2026-11-30.json，契约offline_structure_source_plan_v0.1.md；启动指南首节有只读命令。下一步准备有界真实归属后继并另限请求/费用/首败停，不沿用耗尽的旧额度或恢复旧STOP。下文修订未落库/9风险未处理为历史时点。

2026-11-30 最新：来源风险门禁已进入实验ChapterAnalysisSession/ChapterRuntime。显式require_source_checks=True或enable_source_checks启用，当前未接受单元起生效并延续后续单元，不追认过去、不允许关闭；原continue/离线归属导入/accept受保护。review_source_checks保存完整逐项KEEP_WITH_SOURCE理由和位置绑定引文，不自动判语义通过。无风险直接保存零决定边界，不多强制一次人工确认。来源复核必须在最终结构修订后；下游台词/元信息/人物标签流程仍沿用原复核。

检查点v12恢复重建风险和逐项回执，来源边界须与原structure_core一致。检查器迁入agent包供脚本兼容导入，旧算法/只读报告一致；本轮未接默认HTTP/前端、未接Runtime自动重做、不改Domain/默认Prompt/SQLite表。旧未启用会话保留原编码。由于包集/实现改变，旧第二单元inspect实际以UNREVIEWED_PACKAGE_FILE_SET拒绝；不能改旧hash放行，不能再套用上轮冻结执行器的私有测试开关验证新版。

新独立structure-source-runtime-20261130已实际保存revision1→启用2→continue被阻挡3；零Provider调用、9风险待审、原候选不变、接受仍1/7，无新Word。两文件700/600，109份父级/旧试跑证据及账本/STOP保持；累计仍5.861092元。本轮专项47通过，Python全量3577通过/187条件跳过/1既有依赖警告（257.11秒），计数不相加；完整记录见A_STRUCTURE_SOURCE_RUNTIME_2026-11-30.json，Ruff/compileall/pip check/diff通过，未新增Web/Windows/远端CI，未提交推送。契约structure_source_runtime_v0.1.md，FINAL_RUNBOOK首节有操作入口。下一步先在新流程中完成来源修订，再另限真实多文本验证，不把词法检查或合成测试当生成质量提升。以下为此前状态。

2026-11-30 最新优先项转为通用改进：`scripts.structure_source_checks` 提供任意结构候选的来源风险检查和独立Session分析，有界重做默认关闭、显式最多一次。反馈作为user数据发送，保留原响应/来源/前文上下文与复合版本；不能靠删人物消除风险。checked_continue重新校验整个检查点绑定报告，在归属调用前阻挡剩余风险。它是**显式实验入口，既有默认Session/HTTP尚未统一接线**；无风险不等于语义通过，traits与段内分场不由此认证。

旧真实第二单元扫描9条风险，包含已知错误和现场呼语/代词误报；原候选、STOP、账本不变，上轮五区间修订未落库。当前仍1/7接受、无万字全文剧本。专项35通过（含旧材料只读），关联97通过，Ruff/diff通过；无新真实请求/费用，累计5.861092元。99份父级与10份本轮旧证据均保持；未重跑全量/Web/Windows/远端CI、未提交推送。报告A_STRUCTURE_SOURCE_CHECKS_2026-11-30.json，契约structure_source_checks_v0.1.md。下一步先补词法误报的语义复核及运行时接线，再在明确的新范围内做真实样例验证；不要把合成Provider测试当真实质量改善，不能直接复用旧付费执行器/请求额度。以下是此前历史时点及当时计划。

2026-11-30 最新：获用户“继续”批准后，第二单元一次真实结构请求完成；7人物/3来源区间覆盖32段，结构先审暂停revision2、接受仍1/7，归属/生成0。内容STOP已落盘：混合书铺/客厅并设DAY、房东误列在场、似乎不介意被确定化。13标签和当前/项目ID倒置另须审阅。保留实际响应与调用日志，不自动接受。

新目录 `natural-10k-unit1-structure-live-20261130` 十文件700/600；新增记账0.031936元、累计5.861092元，账本SHA3c67c31bc1b72862b74c0c04fc172c595c88ff6d4ef68eeef143b785e7d8beb0。99份父级证据不变，本次唯一请求已耗尽。免费修订已在内存克隆用既有review_scene_partition验证：五来源区间保留背景/现场/转述及不确定性，未写入保存Session，仍需独立Runtime保存；五区间不是五物理场景。下一步完成这项免费落地，再整理人物/叙述材料，新的付费归属另行限定。只读 `python -m scripts.run_natural_10k_second_unit inspect`；不要analyze/init重跑。执行器25、真实材料4、关联77、父级私有33及分区94项通过（分区1条件跳过/1既有警告，不相加），Ruff/diff通过，无正式契约或Prompt改动，未提交推送。报告A_NATURAL_10K_SECOND_UNIT_TRIAL_2026-11-30.json。以下为历史时点。

2026-11-30：第二单元实际结构请求已离线捕获并保存在 `natural-10k-unit1-prepared-20261130`，含32段/1986规范化字符、复合Prompt、响应Schema、Schema注入预览及十项来源绑定复核清单。清单不进入模型消息，不创建身份决定或响应。前文3960字符/17段，遗漏2段及5个人物提示，人物衔接仍需显式映射。96份父级证据及旧库/STOP/账本不改；仍1/7接受，第二单元未分析，零调用/累计5.829156元。

只读入口 `python -m scripts.prepare_natural_10k_second_unit --verify-saved data/real_acceptance/natural-10k-unit1-prepared-20261130`。新专项含私有材料22通过，相关161通过/6条件跳过，Ruff/diff通过；本轮不重跑全量或Web/Windows。报告A_NATURAL_10K_SECOND_UNIT_PREPARATION_2026-11-30.json；无运行时/正式契约/Prompt修改，未提交推送。下一步提案为第二单元仅1次结构/最多0.2元、首败停、原轮次2元/累计10元，授权及实时价格/预留检查仍待；不恢复耗尽的七次归属，不自动归属或生成。以下为历史时点。

2026-11-29 最新：人物traits删除已通过新review_character_profiles命令接入实验Session和Runtime，并以v11检查点来源重放。旧core/raw/归属证据保留，修订进入候选与accepted_structure；旧无修订检查点编码不变。每单元先台词与元信息、后一次人物批量复核，再接受。无回执人物改动不能接受；只删指定标签、不造新性格，不把软件校验当语义认证。

真实首单元已在全新 `natural-10k-unit0-accepted-20261129` 保存revision1→人物复核2→接受3；9项标签实际删除，生成预览与上轮投影逐字一致，4句人物原话及1条NARRATOR保留。当前1/7容量单元接受、剩余6单元未分析，无全文剧本/角色本/Word，不是用户签收。副本沿用原run/source身份但不是新模型运行。92份父级证据与旧STOP/账本未改，新3文件700/600，累计仍5.829156元，零新增调用/费用。

旧付费执行器继续严格绑定旧实现，新运行时会被其版本锁拒绝；不更新旧计划/报告，不以新readback冒充旧运行可续跑。新的免费只读入口scripts.accept_natural_10k_first_unit，--verify-saved读上述目录。新增59项（含私有材料）、关联206项通过，计数不相加；Python全量3457通过/174条件跳过/1既有依赖警告（246.40秒），Ruff/compileall/pip check/diff通过。无正式Domain/HTTP/Prompt/数据库列变化，无新前端入口，未提交推送或外部CI/Windows验收。报告A_NATURAL_10K_FIRST_UNIT_ACCEPTANCE_2026-11-29.json。

下一步免费准备第二单元及跨单元身份材料，再另行明确真实分析请求/费用/首败停止范围；已耗尽的七次归属不能重用。当前未授权自动推进其余单元或生成全文。以下为历史时点，人物修订未接线/接受0单元的描述已被上述结果取代。

2026-11-29 最新：七份已审真实归属已通过现有离线回放接口接入独立Session，保存/重开revision1一致。新目录natural-10k-unit0-offline-review-20261129有preparation.json、receipt.json、chapters.sqlite（700/600）；4句人物原话及1条NARRATOR保留，未修改原响应、造新trace或接受单元。88份父级证据未变、零调用、累计仍5.829156元；最新ledger仍在natural-10k-attribution-live-20261129，不新建或重置账本。

九项traits逐项形成来源绑定移除决定，仅应用于独立生成输入投影与七份预览，**尚未应用到Session**。不把他人评价、局部行为、时点状态与推断当稳定性格；原文依据不删除，角色身份/role_type、场景、台词不改。19段45片段标注完整，四个无对白区间启用LABELED_PROSE_V1；额外NARRATOR有解释/事件的来源呈现计划，非口播、无输出签收。状态PROFILE_APPLICATION_REQUIRED，不要把预览当正式生成参数或直接替换检查点。现有accept不会自动消费sidecar，不能宣传为新全局语义门禁。

下一项免费开发为来源绑定的人物traits审阅命令及Session/检查点回执重放；之后才能按本任务计划显式接受首单元并推进剩余6个容量单元。不要重跑7次归属，不恢复旧STOP。冻结实现未改，旧只读验证入口继续有效。专项33通过，关联117通过/1跳过；Python全量3404通过/168条件跳过/1既有依赖警告（230.90秒），计数不相加。Ruff/compileall/pip check/diff通过，本轮无正式Domain/API/Prompt或前端改动，未提交推送或重查远端。报告A_NATURAL_10K_OFFLINE_UNIT_REVIEW_2026-11-29.json；契约natural_10k_offline_unit_review_v0.1.md。以下为此前状态。

2026-11-29 最新：首单元独立归属试跑7次已完成并逐区间AGENT审阅通过，4句完整人物原话与调用前来源预期一致，内嵌转引未重复提取；另1条NARRATOR只确认来源/类型，不批准口播或画外音。未向模型发送预期答案、叙述标注或traits。不是万字全文生成成功、自动语义认证或人类签收。

授权为用户对“首单元最多7请求/0.2元、首败停、原轮次2元/总10元、不全文生成”提案回复继续；7次已耗尽，不能追加。新目录 `natural-10k-attribution-live-20261129` 保存32份私有记录（700/600），实际用量逐次结算。新增0.038820元、累计 **5.829156元**，最新ledger为此目录的budget.sqlite，SHA256 `17f0ab4f47e340eb9cb5ab5a2cee6572aea910010a82f6a1f795d26631390682`。不从5.790336元或更早历史账本继续，旧STOP及55份父级证据均未改。

独立候选副本仍revision1、接受0单元、未注入归属；本轮只新增执行器/测试/契约与记录，不修改生产Prompt。9项不当全局traits和NARRATOR的解释/事件分层仍须在生成前处理。下一步免费完成已保存响应的来源绑定导入/重放，保持本次冻结实现不动；需要实现调整时建立后继，不改脚本后继续已冻结试跑。再显式接受首单元、处理其余6容量单元；当前必须全部接受后才可generate_candidate。无新剧本、角色本或Word。

本轮实现Python全量3376通过/154条件跳过/1既有警告（259.00秒），新安全测试44项和保存后证据回读9项通过，不相加；Ruff/compileall/pip check/OpenAPI字节一致通过。报告A_NATURAL_10K_ATTRIBUTION_TRIAL_2026-11-29.json；只读 `python -m scripts.run_natural_10k_attribution verify`，私有证据测试开关NATURAL_10K_ATTRIBUTION_EVIDENCE=1。未做新的Web/Windows/远端CI，未提交推送或重查main。以下为此前状态。

2026-11-29 最新免费阶段：首单元char0004/0005及scene0007已通过引文与AGENT理由，在全新副本显式确认。族长/村人仍是群体，末区间仍为探访/道谢及章节号，0.0/0.6置信度原值保留。新副本pending为空，不代表人类签收；原模型/旧STOP/原SQLite和两轮草案不改。19段、7来源区间、45叙述片段、4条完整话语预期不变，预期不是DialogueLine或真实归属结果。

新私有目录natural-10k-attribution-prepared-20261129含preparation/result/receipt及独立chapters.sqlite，700/600。沿用原project/run/source身份，使用既有无Provider的版本3复核命令保存revision2；重复命令、恢复和请求一致性通过。每次verify-saved从父级独立重建，不接受篡改材料重算外层摘要。接受0单元、归属0、无生成/发布/Word；默认命令只读，无付费CLI/预算库。

原始9项traits已审计但未改值或批准为稳定性格：古怪等属旁人评价，神色不动为局部行为，孝顺为动机推断，年老病重为时点状态。归属请求只读ID/名称/别名，改变traits/role_type后7预览逐字不变；生成Prompt则读取这些设定，生成前须显式限定/移除。该待办不是新增自动语义门禁，也不能据此删掉原文行为。未向模型发送叙述标注或审阅答案。

本轮0调用/0新增记账，累计仍 **5.790336元**。50份父级证据摘要不变；Python全量3332通过/154条件跳过/1既有警告（275.89秒），新增专项29项、含私有材料关联专项178项通过（计数不相加），详见A_NATURAL_10K_ATTRIBUTION_PREPARATION_2026-11-29.json。Ruff/compileall/pip check/diff和正式OpenAPI字节一致检查通过；未重跑Web/Windows/远端CI，未提交推送或重查远端。本轮无生产代码/Domain/API/Prompt改动，前序实现及报告哈希不改。

只读入口 `python -m scripts.prepare_natural_10k_attribution`；已有独立目录可--verify-saved，私有测试沿用NATURAL_10K_STRUCTURE_PROBE_EVIDENCE=1。契约natural_10k_attribution_preparation_v0.1.md。下一步先明确独立有界真实归属权限，保留旧STOP；归属及人物设定复核后显式接受首单元，再处理其余六单元。现有generate_candidate要求全部单元接受，不能直接生成首单元；上轮文档关于先生成首单元的顺序在本轮纠正。万字目标未完成，预览不证明模型效果。以下为前序时点。

2026-11-29 最新：独立首单元1请求/0.2元复测已获准并完成，未沿用旧40请求额度。v0.1.8覆盖19段通过、revision2/WAITING_REVIEW；但把段0–17背景/大殓/隔日探访混为一场，段18“二”单独成场，且回房躺下丢失转述来源，AGENT内容复核失败即STOP。结构先审策略已实际生效，未调用归属/生成，接受0单元、无万字全文剧本。报告 `A_NATURAL_10K_STRUCTURE_PROBE_2026-11-29.json`；旧失败报告保留历史状态。

新增保守记账0.021466元，总累计 **5.790336元**；最新ledger `natural-10k-structure-probe-20261129/budget.sqlite`，SHA `50ae43eb573dc699fa4aa0f65428f759fa1f33a74f7b1571074134b7d666e9d3`。原轮次绝对上限7.348624元、总10元仍有效，一次请求已用尽，不再从5.768870元旧账本启动。技术FINISHED明确待内容审阅，不能覆盖后来STOP。预算结算已保存，但调用封装漏透传logger导致本次trace详细模型/token/耗时为空；不补造。现已离线补logger只读属性及模拟回归，runner-at-call.py保留调用时字节，新代码因冻结摘要不同不能重跑旧计划。

最终Python全量3220通过/120条件跳过/1既有警告（227.10秒）；显式启用私有证据的专项100通过/零跳过（9.88秒），不与全量相加。26份父级文件及本次10份证据摘要未改；Ruff/compileall/pip check/diff通过，未做新增Web/Windows/远端CI。分支仍为 `codex/a-natural-10k-generation-20261129`（eff9ad6起），最近SSH观察main=aa704e0是前轮记录，不是本轮确认；未提交推送。

下一步免费补显式相邻场景区间重划及重放：现有partition只允许单场内拆分，不能合回相邻纯标题场，metadata也不能改边界。使用已保存失败响应做离线验收，不直接改raw、不确认低置信标题以绕过；再审查转述/跨日/群体角色后才提新付费方案。不能因区间合法就声称内容通过，不能恢复旧STOP或旧40请求权限。以下为历史时点。

2026-11-29 最新提交：用户在“下一步提交推送、检查CI”后回复继续，已将累计112文件提交为b9b7f41并通过SSH推送到codex/a-natural-10k-preflight-20261126，远端main仍aa704e0，未合并。代码/验收稿/账本摘要与上轮一致，本轮0调用，未重跑全量。GitHub插件查仓库及提交workflow均404、PR搜索422，gh未登录，故远端PR/CI状态未知，不能称绿灯。当前CI仅由PR或main推送触发，功能分支单独推送不触发push检查。推送记录与PR入口见A_FINAL_BRANCH_PUBLICATION_2026-11-29.json；本状态说明作为独立文档提交，不修改已冻结报告。下一步由用户网页创建/查看PR或修复API授权，再检查对应头提交；Windows Word实机仍待。以下“尚未提交推送”为此前时点。

2026-11-29 提交前收尾通过：本轮未改实现或验收稿，只补检查与状态记录。当前工作区及不含data/.env的独立源码副本均为Python3115通过/112条件跳过；Web558通过/1跳过，浏览器11+9+1项、私有保存材料37项通过。构建、Ruff/ESLint、依赖完整性/兼容性、OpenAPI无漂移、npm audit和diff检查通过。独立副本复用现有Python环境，不等于新电脑安装；本地Node25.9.0不同于CI24，远端CI尚未检查。详见A_FINAL_PR_READINESS_2026-11-29.json，覆盖此前累计111个待提交文件，不能只提交本轮Word脚本。

五份Word/ZIP、内容签收记录、原始回执及账本摘要均未变；0新增调用/费用。总体内容已通过，Windows Word逐文件实机检查仍待。下一步可按用户指示提交并推送当前批次，再检查对应PR；目前未暂存、提交、推送、合并或建发布标签，不上传data/与凭证。以下为历史时点。

2026-11-29 最新用户反馈：“审计发现没有什么问题”。已记录当前七场全文表演材料总体内容审阅通过，见A_KONG_YIJI_FULL_USER_ACCEPTANCE_2026-11-29.json。交付5份Word与ZIP摘要核对未变，没有删除年关/次年端午重复台词，没有改写生成时回执或重新导出。用户未逐文件确认，也未明确本次Microsoft Word/Windows实机排版；这两项不自动标完成，不重复索取已给出的总体内容反馈。本条仅记录签收反馈，零调用、未提交推送，下一步是提交准备与最终环境确认；以下为历史时点。

2026-11-29 最新全文表演交付：已对冻结七场阅读候选作51条显式输出绑定改编，35句对白逐字保留；现场我称小伙计，两条内心不口播，只用已有动作并披露未完全表达的含义。背景/动作/呈现说明分层，分豆保留多次往事，跨年欠款两句不合并，结尾大约不改死亡事实。新脚本prepare_kong_yiji_performance与export-kong-yiji-performance.mjs完全离线；独立包不是ChapterState/ChapterSession生成或发布，不改变模型自动生成规则。

五份Word与ZIP在kong-yiji-full-performance-20261129（word-v1目录）；全文35句、孔乙己14句、短衣主顾10句、掌柜10句、小伙计1句。小伙计另收入第6场无台词动作，其他人的话明确标作对手台词。共享chapterCandidateDocx仅抽取底层段落排版器，原候选/表演复核门禁不变。package摘要9425cd23b19870318e1a032313618f59616d2393fe2ab2c130bb756769da02b8，ZIP摘要63a42580f4cbce704cf9fbd66657566a70bcc58f967ad1688bc8df3e3ab9d832；旧响应、STOP、数据库、账本与已签收短稿未改。

验收：Python全量3115passed/112skip/1既有依赖警告（205.42s），保存新旧材料37项通过（6.93s，无跳过；含全量收集后补充的Word读回断言）；Web全量558passed/1skip（69.89s），导出68项、构建、Ruff/ESLint/diff通过，既有jsdom/Node/buffer/大包提示保留。5份Word文字、字体、冒号、段间距、分页属性及ZIP/SHA读回通过，不等于Windows Word实际视觉认证；未有用户全文签收，未提交推送或远端CI。报告A_KONG_YIJI_FULL_PERFORMANCE_2026-11-29.json。下一步让用户检查新5稿并独立签收；若使用网页展示还须显式接入新只读来源，不能冒充旧教字Session。

本轮0调用/0新增费用，最新账本仍generation-tail累计5.744232元，样例18请求已耗尽，无新增付费许可。以下为历史时点，不能把“暂无新Word”当成当前状态，也不能把已生成Word当作已完成人工全文签收。

2026-11-29 最新全文候选：用户对“独立补第5–7场、最多新增3请求、样例上限17升18且费用不变”回复继续后，实际3请求均通过严格引用/来源校验及逐场AGENT阅读内容复核。新第5场保留“一个喝酒的人说道，”的原逗号；第6场两次“温一碗酒”及第7场跨年的两次欠款对白均保留独立line_id，结尾“大约”未改成死亡事实。已离线整合7场、4份完整角色本，覆盖13段、35句人物对白及2条内心来源记录；不是一次新模型全文生成或发布的ChapterSession。

来源与范围：前4场保留screenplay_generate@v0.1.15原请求绑定，后3场为v0.1.16；叙事适配器均v0.2，原文/人物/台词/标注相同。run_kong_yiji_generation_tail独立验证每场raw/result/review/请求摘要，再整体验证并派生角色本；未放宽运行时缓存校验，没有将旧场冒充新版输出。完整候选在kong-yiji-generation-tail-20261129/assembled-result.json（c169aef452024804d013b2b4c3fd9220e4ac603083ddc3b218088db9ac5dd6fd），COMPLETE已封闭新试跑，旧STOP/账本/签收Word未改，原Session仍仅接受分析、generation_result为空。

当前预算：本次新增3请求/保守记账0.068634元，总累计5.744232元；孔乙己全文样例累计18请求/0.308756元。最新账本必须为kong-yiji-generation-tail-20261129/budget.sqlite（4aa961b622ca0157446d6fe753241022b552b9eb5bcc8258e8546e82818118ed），不再使用旧5.675598元账本启动新调用。18请求额度已全部用完，费用余额不构成新增调用许可；保留样例0.5元、原轮次2元、总10元上限，不是实际服务商账单核验。

验证与下一步：调用前75项专项通过；Python全量3094passed/106skip/1既有Starlette/AnyIO警告（205.51s）。调用后新补私有证据测试，并显式启用新旧材料读回共14项通过（4.84s，无跳过），不将两次结果混算。Ruff/diff通过，未提交推送、未检查远端CI。SOURCE_ORDER_PARTIAL/SOURCE_ORDER_SCOPE_LIMITED仍保留，AGENT复核不等于用户全文签收；当前没有新版表演Word。下一步无需模型付费：按真实输出块补全文阅读/表演复核，区分背景、现场小伙计、两条内心来源、多次往事和跨年结尾，再生成全文与四份演员Word并验收。旧教写茴字三份Word签收不扩大到全文。详见A_KONG_YIJI_GENERATION_TAIL_2026-11-29.json；以下为历史时点，不能覆盖上述结果、预算与调用边界。

2026-11-29 最新七场真实生成：用户授权独立7请求、样例请求上限17且费用仍0.5元/原轮次2元/总10元后，实际调用5次。前4场技术校验及AGENT阅读内容复核通过；第5场将“一个喝酒的人说道，”改成冒号却标QUOTE，严格引用检查阻挡。原VS1B试图quote repair但Provider在HTTP前拒绝，故历史结果为2次逻辑派发、实际仅1次第5场付费请求；不是token截断。已STOP，未调用6/7场，未发布或组装部分全文，revision1仍只有接受的分析输入。旧签收三份Word不变。

本轮新增保守记账0.118734元，累计5.675598元；孔乙己全文样例累计15请求/0.240122元。最新账本必须用kong-yiji-seven-scene-generation-20261129/budget.sqlite（a8c23d80d731f8f7ea0ab9d803a8cc87f56ff4fecbb85a25600a0aaff32d8358），不能再继承旧probe-v2的5.556864元。数值上余2请求不等于重启授权；补齐失败第5场及未调用6/7场至少需3请求，须重新明确独立后继授权、请求上限与混合来源方案，旧STOP永久保留。

离线修复：screenplay_generate@v0.1.16增加标点逐字引用反例，严格校验未放宽；单场入口新增allow_quote_repair=False，在构造第二请求前以VS1B_QUOTE_FIDELITY_FAILED返回块序号/规则。默认兼容原有一次引用修复，SDK/JSON修复另行禁用。旧试跑脚本/计划/原始响应保持历史状态，新提示导致旧准备包PREPARED_REQUESTS_CHANGED属预期，不能改旧摘要或把已保存4场冒充新版模型输出。258项专项通过（含私有真实响应只读回放、旧Word摘要），修复后Python全量3086passed/97skip/1既有依赖警告（199.34s），Ruff/diff通过；无STOP后新增模型调用，未提交推送。详见A_KONG_YIJI_GENERATION_TRIAL_2026-11-29.json。以下条目为历史时点，不能覆盖本条预算与STOP。

2026-11-29 最新七场生成准备：13段按来源位置完整标为30片段，区分背景/转述/现场/意图/多次往事和跨年时间。仅首场启用既有纯叙述标签呈现，其余保留35句人物对白+2条内心来源；表演计划将现场“我”称小伙计，复用原文动作而不让内心话自动口播，披露动作无法完整表达的语义，保留结尾“大约”。新prepare_kong_yiji_generation默认零调用内存预检，--save已保存独立kong-yiji-seven-scene-prepared-20261129 revision1，AGENT显式接受分析输入1单元，7个真实运行时请求重建一致；旧offline revision6仍接受0不改。不是生成结果或用户全文签收，表演计划没有伪造block_id/before，须待真实输出才能生成performance_review。114项专项通过/1自然万字私有测试条件跳过；Python全量3061passed/84skip/1既有依赖警告（206.95s），Ruff/diff通过。无新调用/新账本，累计仍5.556864元；本样例10请求/0.121388元。原15请求只剩5次，不足7场生成，须另行授权独立后继；不能从旧STOP或旧账本自动开跑。详见A_KONG_YIJI_GENERATION_PREPARATION_2026-11-29.json。未提交推送。以下为历史时点。

2026-11-29 最新离线七场整合：新增dialogue_replay及Session首单元显式导入，逐场原响应/提示版本/上下文绑定，不伪造新调用。前2场v0.1.4+后5场v0.1.3重新规范化为37条（35对白+2内心来源），13段有序一次覆盖。独立kong-yiji-seven-scene-offline-20261129/chapters.sqlite revision6保存并重开一致；通过既有metadata命令记录5次修改：移除丁举人在场、末次到店黄昏降未知、结尾摘要保留原文不确定性，并将开头/中秋前两场无依据DAY降未知。原core/raw/STOP/账本、已签收Word不改；接受0、未生成/发布。最终27项相关测试通过，旧短稿HTTP/Word2通过；最终Python全量3053passed/73skip/1既有依赖警告（198.60s），Ruff/diff通过。零新调用，最新付费账本仍probe-v2累计5.556864元。详见A_KONG_YIJI_SEVEN_SCENE_ASSEMBLY_2026-11-29.json，内含七场后续呈现复核计划；下一步免费制作来源绑定的叙事/表演决定，再讨论新授权真实生成，不能直接接受并使用旧余额开跑。未提交推送。

2026-11-29 最新真实小复测通过：用户明确授权2请求/0.10元，run_kong_yiji_attribution_probe只测前两场；SDK重试0、无付费repair、输出上限4096（不同于旧8192，非严格单变量对照）。第1场返回0行，不再把背景转述截为直接对白；第2场8句完整直接对白逐字/人物/段落核对通过，未误标叙述为INNER_VOICE，引用片语保留source而不另造完整台词。均为AGENT针对性复核，未应用旧Session、未七场生成/发布/用户全文签收。两次新增0.019424元，最新总记账5.556864元、样例10调用/0.121388元；最新账本kong-yiji-attribution-v014-20261129-v2/budget.sqlite，不能再用旧5.537440元账本。探针2请求已耗尽，原样例15次仅剩5次不足7场至少7次生成，继续付费需新授权。无后缀准备目录在0调用时为lint注释补齐而保留STOP并改独立v2，没重置收费额度。最终全量3031passed/71skip/1既有依赖警告（194.08s），另后加私有证据测试随16项专项通过；Ruff/diff通过。旧STOP/数据库/账本SHA不变。下一步免费设计七场来源版本绑定整合、metadata复核及生成计划，不直接手改旧DB混合响应。报告A_MULTI_SCENE_SOURCE_FORM_2026-11-29.json。未提交推送。

2026-11-29 多场景归属优化：新增通用来源形式门禁，拒绝“说我/说他”被截掉主语后制造直接对白；非人物低置信度/E5及缺少原文思考线索的INNER_VOICE进入PENDING，不能依靠标签免复核。dialogue_attribute升v0.1.4，补通用正反例，不注入验收答案。旧payload空字段编码不变，旧检查点只读兼容但不追认验收。130项专项与14项保存材料/接口关联测试通过；最终Python全量3019 passed/71 skipped/1既有依赖警告（195.15s），Ruff/diff通过。首轮旧NOT_REQUIRED契约断言失败已按新规则更新，不改历史fixture。真实七场旧响应回放：首场截句拒绝，第2场第11条新增复核，其余五场不改；重复对白及明确内心话保留。新三场fake流程验证首场失败不继续调用、SQLite重开仍阻挡accept/generate、显式确认可重放。旧短稿HTTP读回和Word摘要通过，零新付费，累计仍5.537440元，旧STOP保留。详情A_MULTI_SCENE_SOURCE_FORM_2026-11-29.json；新版提示词尚未真实验证，全文未生成/未验收。已询问是否授权最多2请求/0.10元独立小复测，未收到明确回复前不执行；此授权若获批仍计入旧样例/轮次/总预算。未提交推送。

2026-11-29 后继真实归属：用户授权本样例合计15请求/0.5元（保留原轮次2元/总10元）。run_kong_yiji_successor独立继承5.463020元，初始化七场方案后continue实际7调用成功、42条归属、pending空。审查发现转述“掌柜又说我干不了这事”截成掌柜直接对白、叙述“这回可是全是之乎者也之类，一些不懂了”误标INNER_VOICE。新STOP已写，接受0/未生成，不能因pending空宣称通过。新增0.074420元，样例累计0.101964元/8调用，总累计5.537440元；最新账本kong-yiji-full-successor-20261129/budget.sqlite，旧账本不得当最新。报告A_KONG_YIJI_ATTRIBUTION_REVIEW_2026-11-29.json。下一步免费归属负例与门禁改进，不自动重跑。

2026-11-29 免费恢复验收后继：新增summary经ChapterRuntime→SQLite重开→接受后重放测试，合成Provider对白不变，篡改before_value且重算checksum仍拒绝。此为合成接口测试，不是孔乙己真实对白归属完成。七场预计7次归属+7次生成，加已用1次分析至少15次，原授权8次不足；已询问用户是否允许独立后继、本样例合计15请求（剩14）、费用仍合计0.5元，原轮次2元/总10元不变。未得到回复前不建付费后继、不解除STOP。当前累计5.463020元；新样例已用0.027544元，若获批后继最多新增0.472456元而非重置0.5元。

2026-11-29 会话分场接线后继：分场decision可附带来源引用的低置信人物身份确认，整条决定原子重放；确认只说明人物身份存在，不确认在场，不改confidence，不隐藏unresolved。无确认字段的旧receipt编码保持兼容。真实孔乙己冻结SQLite只读加载到临时独立DB，经ChapterRuntime review_scene_partition产生7场，重开revision2快照一致，篡改引用且重算外层checksum仍拒绝。106passed/1skip/1既有依赖警告，Ruff/diff通过，原数据库SHA未变、零调用、接受0/不发布。此条取代“分场无法进入Session”的旧状态，但三项metadata修订仍仅纯函数验证，需在真实对白归属后走metadata接口；未声称整个七场稿完成。新增确认后再次分场仍受旧confirmed快照限制，当前仅一次合并式分场支持。STOP永久保留，未提交。

2026-11-29 免费修订后继：metadata增加严格summary修订，只允许替换为该场一个完整原文段，禁止断章、任意改写或跨场续接，不将原文引证当语义认证。check_kong_yiji_partition对七场纯函数候选继续验证移除丁举人在场、DUSK降UNKNOWN、结尾恢复完整原文；均未写入冻结Session。74项关联测试通过（含真实保存候选），零模型调用。完整会话复核顺序/存储恢复尚未打通，不宣称步骤2完成；特别是partition的未确认快照要求与低置信确认顺序需来源链设计，不能清pending或改置信度绕过。旧STOP/账本不变，未提交。

2026-11-29 免费后继：check_kong_yiji_partition 对冻结全文候选完成纯函数分场及JSON回执重放，原第2场拆为3至5段喝酒/背景、6段教字、7至8段多次分豆/评价，5→7候选场，13段严格有序一次覆盖。29项关联测试通过；零调用、原始账本/数据库/响应摘要一致、STOP不变。尚未应用到Session：仍有丁举人低置信复核，review_scene_partition会阻挡OTHER_STRUCTURE_REVIEW_REQUIRED；不能清空pending或伪造confident。metadata接口要等对白归属后，beat接口要等全部接受后，不能错序修订。还需来源绑定的在场/摘要/时间修订及完整会话恢复验证；当前不宣称七场剧本已生成或全文通过。

2026-11-29 全文试跑：用户已明确授权孔乙己全文0.5元/8请求且沿用原轮次2元/总10元上限。新增run_kong_yiji_full独立目录、继承5.435476元；首轮分析1调用成功，新增保守记账0.027544元、累计5.463020元。返回5场、13段全覆盖，但丁举人误列在场、教字分豆与喝酒跨次合场、结尾摘要强化为断定、下午标DUSK。内容未通过，STOP.json已写，接受0、未归属/生成/发布，不继续付费。详见A_KONG_YIJI_FULL_LIVE_REVIEW_2026-11-29.json，最新账本为kong-yiji-full-live-20261129/budget.sqlite；不要继承更旧账本漏记。本次STOP永久保留，下一步免费隔离修订验证；新后继付费需明确重启许可。

2026-11-29 后继：用户反馈此前三份 Word 已验收未发现问题，但指出仅一个场景。明确旧稿仅“教写茴字”选段，不是全篇；用户同意继续补完整多场景样例。已固定维基文库《孔乙己》全文 revision2605389，13段、2601非空白字符，输入完整有序覆盖通过；不是万字验收。新增 prepare_kong_yiji_full 及来源/13段检查清单 A_KONG_YIJI_FULL_PREFLIGHT_2026-11-29.json。无模型调用；已询问新样例是否允许最多0.5元/8请求并受原轮次2元/总10元限制，未回复前不付费。旧孤独者STOP与旧Word不改。上一条最终代码清单仅对应当时快照，当前新增源准备工具须单独回归。

2026-11-29 收尾：包含进度修复与私有材料测试的最终 Python 全量已完成，2964 passed / 65 skipped / 1 既有依赖弃用警告（196.28s）。服务器侧验收通过；下段“最终全量在跑”已被本条取代。用户确认仍用 Windows，尚未做本次实机检查，整体保持待验收。无追加模型调用、未提交推送。

2026-11-29 最终验收进行中：新版呈现真实1次成功，标签/主要人称改写改善但仍有生硬句与动作块夹杂评价，不能作为最终质量样例。新记账0.015222元、累计5.435476元，后续只可从guduzhe-presentation-v2-20261129/budget.sqlite继承，旧STOP不改，本验收停止更多付费调用。最终主展示收敛为用户已签收《孔乙己》+保存评分+明确fake备用流程。Web558/1skip、build/lint、常规E2E11、章节E2E9、确认E2E1、真实表演/评分浏览器均过；Python首轮旧版本断言失败已修，第二轮2963/63skip过，随后修scene_progress忽略narrative_reviews造成缓存数为0并30专项通过，最终全量在跑。两项私有文学HTTP/Word摘要验收过。报告A_FINAL_CANDIDATE_ACCEPTANCE_2026-11-29.json；Windows/远端CI/异盘备份未做，不标最终发布。未提交推送。

2026-11-26 最新输出开发：叙事适配器v0.2，显式presentation=LABELED_PROSE_V1仅FULL_SCENE且无dialogues。逐片段背景/转述/回忆/意图非口播标签及本场动作标签、PARAPHRASE、原顺序单段引用；首人称转写只在提示词约束，非机械替换。VS1B/逐场恢复/整批恢复检查格式。旧两次真实逐字ACTION输出作为负例，不能用新格式通过。仍未真实验证v0.2内容质量，标签正确≠语义正确；无新调用、账本起点仍5.420254元，旧STOP不改。详见A_NARRATIVE_PAIR_RESULT后继节。下一步新冻结小样例真实验证，不扩签收系统，不重跑旧冻结脚本；未提交推送。

2026-11-26 最新方向收拢：用户同意暂停扩展签收系统，优先真实生成改善。已跑第19段默认/标注各1次真实调用，均SUCCEEDED但正文均逐字原文ACTION/QUOTE，标注只合并背景块，未观察到表达改善。新增0.025062元，累计5.420254元；新预算起点必须为guduzhe-paragraph19-pair-20261126/budget.sqlite，原自然万字STOP不改。详见A_NARRATIVE_PAIR_RESULT_2026-11-26.md（摘要/成本/负例）。下一步直接改输出呈现要求和非台词第一人称，不继续签收基础设施。新脚本已冻结，不改后重跑，不自动新增调用；未提交推送。

2026-11-26 最新签收基础：narrative_output_review新增review_output/replay_content_receipt，来源重建摘要、片段完整决策、非标题块引用、未解决拒签、部分签收不全场批准；回执重放拒绝状态篡改。关联72通过，后补重放专项21通过。仅纯函数，未接签收命令/SQLite/前端。reviewer为声明非认证，未替真实内容签收。现有输出类型不含制作说明，不能用ACTION强行解除第55段阻挡；下一步独立制作说明表达/导出契约。无真实调用、STOP保留、未提交推送。

2026-11-26 最新输出审查后继：新增 narrative_output_review 只读清单，实验 GET 返回，SQLite重开按原文/标注/候选重建；段级引用不证明片段覆盖，始终 REQUIRES_CONTENT_REVIEW、不允许据此发布。第55段已阅读：疑问推测不能当事实，推测范围还含背景，保留UNRESOLVED；建议后继设计非口播动机说明，不擅加演员动作/画外音。详见叙事试点最新后继。无真实调用、未解STOP、未提交推送；下一步表达决策与签收流程，不要把清单当成语义验证器。

2026-11-26 最新：narrative_reviews 已接实验 HTTP generate→Session→多场景→VS1B；生成检查点保存标注/请求摘要，重开重验，章节缓存键与逐场候选均绑定标注。所有场标注在调用前验证，UNRESOLVED零调用拒绝。关联106通过，后增HTTP后专项7通过，Ruff/diff通过。不是独立标注编辑器；下一次失败重试需显式传所需标注，不自动沿用；无前端，无真实质量结论。原真实三个SHA不变、STOP保留、未提交推送。详见叙事试点文档“最新后继”；此条取代下方尚未接章节入口状态。

2026-11-26 叙事标注后继：VS1B 可选 narrative_review 已接实际消息构造和独立调用版本；失效/UNRESOLVED 零调用拒绝，QUOTE 修正保留标注，结果记录完整请求摘要。254 passed / 17 skipped，Ruff/diff 通过，原账本/检查点/响应 SHA 不变，零真实调用。尚未接 Session/HTTP/多场景缓存；请求摘要不等于缓存恢复绑定，不可宣称标注工作流完成。下一步实现持久化复核与生成恢复键，再开放上层入口；详见 A_NARRATIVE_LAYER_PILOT_2026-11-26.md 后继节。旧 STOP 保留，未提交推送。

2026-11-26 段内层次试点：新增narrative_layer_review，按normalized_text Unicode字符位置完整覆盖每个标注段，绑定Scene+全部来源；区分PARTIAL/FULL覆盖但不当作语义认证。独立build_reviewed_messages附加标注与约束，默认生成prompt保持原样；第19/30段验证消息传递，第55段推测标UNRESOLVED并阻止提示词构造。关联80项通过、Ruff/diff通过。详见A_NARRATIVE_LAYER_PILOT_2026-11-26.md。尚未接Session/HTTP/SQLite/VS1B，下一步考虑生成绑定与输出侧复核，不能宣称真实质量改善；原STOP保留，零新调用，未提交推送。

2026-11-26 首单元完整内容审计：81段划为11个审查区间（不是最终场景），写入A_GUDUZHE_UNIT0_CONTENT_PLAN_2026-11-26.json，明确不可执行/不可接受。确认19/30/55等段内背景与动作混合、56–59连殳尚未回来、69–70“大良们”不证明二良在场；匿名群体、转述、同单元后续延续仍待处理。清单引用与冻结响应、源文件摘要逐条核验，56项关联通过/1依赖警告。source_file_sha与runtime_source_sha分开记录，不混比。下一步第19/30/55段来源绑定叙事层次标注及生成约束试点；未启动新调用，旧STOP和账本/DB不变，未提交推送。

2026-11-26 分场接线完成：review_scene_partition接Session/Runtime/实验HTTP，检查点version9。实体回执终点绑定首个分场起点，多次分场逐条重放；归属后拒绝分场，不复用旧台词。有其他结构问题原子拒绝，实体复核必须在分场前；无实体回执的起点限原始version1。专项85通过，关联章节/实体/场景/接口/分段回归通过5跳过，1既有依赖警告；真实保存响应在临时SQLite组合拆分→分场→重开通过，接受0、无在线调用。原三文件摘要未改。此条取代上一条未接会话/存储状态；仍需完整内容方案，前端专用表单未做，旧STOP保留，未提交推送。详见A_SCENE_PARTITION_FOUNDATION_2026-11-26.md后继章节。

2026-11-26 分场修订基础后继：新增scene_partition_review纯函数，指定场景连续完整分区、引语不可截断、各场地点/人物引用、前文指代与本场行为证据分离、回执重放。真实保存候选只读最小切分18–35/36–52并验证人物拆分→分场顺序重放；18–35仍未完成内容签收，不能声明完整分场通过。专项79通过（含私有材料）、1既有警告，Ruff/diff通过，原三个证据文件摘要不变。详见A_SCENE_PARTITION_FOUNDATION_2026-11-26.md。下一步顺序化会话结构复核回执及持久化组合；目前分场纯函数尚未接Session/HTTP/SQLite，旧试跑STOP、零新调用、未提交推送。

2026-11-26 结构审计后继：跨章编号反序复用/再次误合并拆分两项恢复回归通过，many-to-one仍拒绝。真实保存候选第2场18–52合并客厅交谈与36段三月后叙述者寓所交谈，且把谈及的房东/堂兄列入cast；第3场含背景/旧书摊/到访，需区分层次。详见A_NATURAL_10K_STRUCTURE_AUDIT_2026-11-26.md。提示词及文档同步v0.1.7，补场内转场/关系称谓/在场自检，未宣称真实质量改善。关联232通过/1跳过/1依赖警告，Ruff和diff通过。下一步来源绑定场景区间修订及同span转场边界，仍不接受当前候选、不解STOP、不付费调用；原三个证据文件摘要一致。

2026-11-26 拆分接线后继已完成：ChapterAnalysisSession.review_entity_separation、Runtime/HTTP命令、version8检查点来源重放；同单元只允许一次最终实体复核，有其他结构问题整次拒绝。50项拆分核心/集成测试通过（包含私有真实响应→临时SQLite重开，无真实调用）；章节/运行时/场景复核/接口/分段关联回归通过，3跳过。原真实三个文件摘要未变。此条取代下一条“尚未接会话/HTTP/SQLite”的状态。前端专用表单、跨单元拆分复用场景和剩余内容审计待补；旧试跑仍STOP，不能直接付费继续，未提交推送。

2026-11-26 实体拆分免费后继：新增 entity_separation_review 纯函数及来源绑定回执重放。仅拆一个显式 ENTITY_UNSURE 对应人物为两个已有名称；完整名称分配、歧义别名退役、逐场 cast 指定、原文引用和快照校验，不复制混合 traits/role，不抬高 confidence。45项拆分/原身份复核测试通过（包含私有真实候选只读用例）；关联回归105通过/1跳过。尚未接 ChapterAnalysisSession、HTTP 或 SQLite 保存恢复，不能宣称完整拆分工作流已完成。下一步接入 CAS 操作与持久化回执验证，再检查归属继续/接受门禁。旧 STOP 和账本保持不变，零新增模型调用。

2026-11-26 首次自然万字真实请求已结束并内容复核停机：1次请求新增记账0.046568元，累计5.395192元；运行命令SUCCEEDED/revision2，候选WAITING_REVIEW，不是模型调用失败。模型角色“连殳的祖母”错误包含“大良们的祖母”别名，同时自身提出ENTITY_UNSURE；原文前者已死、后者仍在窗口说话，不能合并。已写私有STOP.json，未确认、未继续归属、未生成、未重试。详见A_NATURAL_10K_LIVE_REVIEW_2026-11-26.json。下一步免费设计来源绑定的实体拆分复核，禁止删STOP或复用旧授权继续旧试验；新执行需显式后继方案。

2026-11-26 续段引语后继：chapter_units严格分组优先，失败后仅将段首同类外层重开标记视作延续，必须最终闭合且整组仍受长度限制。旧合法分组不变，错误闭合/缺闭合/嵌套误续段继续阻挡，不改原文。孤独者152段分为5913/5947/331字符，原SHA不变，实际保存恢复通过；关联50项、运行时102项测试通过，旧评分saved-readback通过。用户明确授权新增最多2元/40请求/累计10元、首个失败即停。新增run_natural_10k，独立账本carry5348624微元，关闭网络重试和JSON repair，预算4项测试通过；首次真实分析已启动，结果以natural-10k-guduzhe-live-20261126下回执为准，勿在未读结果前重复调用。新脚本与实现已冻结，不修改后继续旧试验。

2026-11-26 自然万字补验：分支codex/a-natural-10k-preflight-20261126基于PR62/main aa704e0。新增prepare_natural_10k，默认显式本地读取或固定版本公共来源抓取，不接Provider，保存原文与预检，不覆盖目录；10项测试通过。祝福仅9173非空白字符，不算万字；孤独者11893字符/10237汉字，原文多段连续引号使chapter_units严格嵌套检查阻挡。原文及阻挡回执已私有保存、零模型调用；生产守卫不改。详见A_NATURAL_10K_PREFLIGHT_2026-11-26.json。下一步明确来源绑定的跨段引语处理并回归，再确认新试验额度；不能宣称自然万字已端到端通过。未提交推送。

2026-11-26 提交前收口：重新fetch远端、检查私有材料未进入Git；评分读回与启动器关联29项通过，真实保存证据预检通过、零模型调用。目录绑定比较使用as_posix以避免Windows反斜杠差异；这不代表已经完成Windows实机验收。本轮准备提交推送到codex/a-final-release-readiness-20261126，不合并、不创建最终标签。

本轮Python全量完成：2760通过、46跳过、1条依赖弃用警告（217.91秒）；新增私有评分负向用例在全量收集后加入，另以13项专项全部通过，不虚称已纳入该次全量。

2026-11-26 交付后继：补评分只读路径真实材料副本负向测试13项通过（含读取中变化），不修改原证据；Web全量558通过/1跳过、生产构建及全仓Ruff/Web ESLint通过。三份已签收Word摘要一致。启动指南补明确私有备份范围与恢复步骤，并强调文学后端dry-run不校验DB；尚未实际异盘备份。README历史导出命令注明冻结重放限制，避免与新只读入口混用。尚未提交推送、创建发布标签。

2026-11-26 评分展示后继修复：serve_fresh_quality 新增显式 --saved-readback，固定公开报告摘要与私有文件清单，从保存响应重建评分并验证当前候选/评分输入和工程复核；零模型调用。预检和真实只读浏览器联调通过，原证据不变。默认严格重放仍保留原失败，不自动回退。README 与最终启动/状态/冻结清单已同步。当前分支 codex/a-final-release-readiness-20261126 尚未提交推送；仍需最终环境彩排、证据备份和远端 CI。

2026-11-26 启动预检发现新增收尾阻碍：serve_fresh_quality dry-run退出2/EVIDENCE_VERIFICATION_FAILED，追踪到export_chapter_diagnostic.load_view的FROZEN_IMPLEMENTATION_CHANGED（评分→历史诊断重放依赖链）。当前评分只读服务不可列为可启动，历史验收不改判。已在三个期末文档明确，下一步处理冻结证据与实现兼容读回，不删除守卫、不改旧hash、不付费重跑。文学稿只读链路与签收Word摘要仍有效。

2026-11-26 期末交付整理：基于PR61/main 8e74d6c，新建FINAL_VERSION_STATUS、FINAL_RUNBOOK、FINAL_RELEASE_CHECKLIST作为当前入口，README顶端引导。历史记录不删改；明确20万合成容量、评分非认证、实验页边界和最新账本。用户已签收文件摘要再次匹配；不代表Windows环境签收或最终冻结，尚需目标环境彩排、私有备份和最终SHA确认。本轮无模型调用，不创建标签，不自动提交推送。

2026-11-26 真实只读后端联调通过：基于PR60/main cf30050，check-performance-export.mjs新增--backend，正式实验页面经真实API读取原SQLite候选。401/403门禁、三份表演稿正文、原JSON、当前阅读稿、刷新/清除全部通过；零模型调用、原检查点及账本摘要不变。后端无离线reading_review，不伪造附件或声明整份Word一致。详见 A_PERFORMANCE_BACKEND_ACCEPTANCE_2026-11-26.md；业务代码未改，分支codex/a-performance-backend-acceptance-20261126未提交推送。

2026-11-26 网页导出浏览器补验通过：实际组件+隔离Vite页+Chromium，三份表演Word与已签收样例逐段一致，阅读Word及原JSON不变；缺失/过期/错误引用均阻挡，清除/刷新失效。零外部或写请求、零页面异常、零模型调用；原状态/账本/检查点摘要不变。详见 A_PERFORMANCE_WEB_EXPORT_2026-11-26.md 与本地 performance-web-1795672414939/receipt.json。非后端联调或Windows视觉验收。ESLint/diff检查通过，分支尚未提交推送。

2026-11-26 网页表演导出后继（基于 PR59/main 8abe711）：ChapterCandidateView 新增阅读稿/表演稿模式与本地复核 JSON 导入。仅抽取 performance_review，基于当前候选验证，不采用导入文件的候选/来源字段。缺失或无效复核禁止表演 Word，阅读稿和原始 JSON 仍可用。导入仅在本页内存保存，切换运行/刷新清除；不新增后端写入或模型调用。此条取代下方历史“无网页切换按钮”的当前状态描述。

2026-11-26 用户签收：用户明确表示“当前版本我验收后感觉很完美了”，当前《孔乙己》表演稿及两份角色本的内容与呈现验收通过，详见 A_LITERARY_USER_ACCEPTANCE_2026-11-26.json。仅限该样例与所列文件摘要；未明确提供 Word 版本/操作系统，因此不追认特定 Windows 环境验证。历史 receipt 保持原始生成时状态，不覆盖原文件；不扩大为全部输入质量认证。

2026-11-26 表演v1：在阅读稿外新增显式 performance 导出模式，第一人称动作使用“小伙计”，对白不改；两处心理信息退出正文，未传达含义与原文引用保留在附录。不是全局代词替换或模型生成规则修改，目前通过离线导出脚本使用，无网页切换按钮。详见 notes/reviews/A_LITERARY_PERFORMANCE_2026-11-26.md。原候选/来源/预算/检查点不变，新增模型调用0，尚待用户内容及Windows排版验收，未提交推送。

2026-11-26 阅读v2：用户同意处理背景/现场分层、内心归属、角色接话提示。
新增来源绑定reading_review（同run/source/revision、原块不变、引用有效、INNER_VOICE行及角色存在），共享导出支持。
《孔乙己》原块在“有一回”拆分背景/本场动作，2处标“我／内心”，角色本补同场紧邻前一条对手对白。
这不是改写原著或自动推断所有样例，具体分层/归属有AGENT显式回执。canonical/DB/预算/旧Word摘要均未改。
材料word-reading-v2，55项关联测试/生产构建/ESLint/Ruff及实际Word文本核对通过；Web全量537通过/1跳过（70.89s）。
新版包literary-kong-yiji-cast-review-20261126/孔乙己-阅读验收材料-v2.zip，旧包保留。
详见A_LITERARY_READING_V2_2026-11-26.json。零模型调用，累计仍5.348624元；未提交推送，Windows视觉待验。

2026-11-26 出场人物复核落地：review_scene_metadata增加cast_ids决策，旧名单/角色/对白人物/原文引用/理由/复核者校验，
原始core、characters、dialogues不改，回执支持持久化重放；API及前端读回/历史显示支持，未新增图形编辑表单。
81项Python关联、58项Web关联、Ruff/ESLint、Python全量（含预期跳过）、生产构建通过；导出后再跑25项Python通过。
新导出测试对象曾缺transformation_type导致TS构建失败，补齐QUOTE后通过；既有大包/buffer提示非失败。
独立后继从上轮revision2分析迁移（不重新分析），明确复核掌柜仅背景、地点柜台旁；真实生成READY_CANDIDATE。
1场/2角色本/5原句对白/2内心话/8动作锚点；3份Word在literary-kong-yiji-cast-review-20261126/word-reading。
共享导出补INNER_VOICE标记，未改候选文本或选择画外音形式；首段仍偏小说叙述，不能称最终拍摄稿/文学质量已签收。
最新账本data/real_acceptance/literary-kong-yiji-cast-review-20261126/budget.sqlite：191笔全结算，5.348624元/10元。
本轮新增0.050920元，文学试验6次调用额度全部用完，不得回退旧账本或自动增加调用。后续读回/Word验收零模型费。
详见A_LITERARY_CAST_AND_READING_2026-11-26.json；未提交/推送/发布；Windows实际视觉仍待用户，旧冻结重验问题未消除。

2026-11-26 背景分层复测：structure_extract升v0.1.6，提示正文/文档/version测试同步，152项关联测试/Ruff/diffcheck通过。
真实新分析2次：5对白+2内心话仍正确，首beat已标“背景概述”；但掌柜仍进入本场cast，提示词仅部分改善。
新增固定样例cast检查，正确对白不等于内容验收；已STOP，未accept/生成/导出。无手改数据库或原始输出。
当前最新账本data/real_acceptance/literary-kong-yiji-v016-20261126/budget.sqlite：189笔全结算，5.297704元/10元。
本轮新增0.021482元，原文学试验剩余2次HTTP额度；任何后继不得退回187/185笔账本。
下一步：补来源绑定的显式cast复核（现有metadata仅location/time），保留背景角色实体和全部原始证据，再生成。
详见A_LITERARY_BACKGROUND_RETEST_2026-11-26.json。packages摘要已变化，旧冻结证据不改，不声称旧历史重验通过。

2026-11-26 文学样例已执行真实ANALYZE（2次调用），5句直接对白/人物归属、2处INNER_VOICE和无名“我”检查通过。
但首个beat把“掌柜每每打趣”的背景写成未标注层次的场景动作，AGENT记录潜在现场化风险，已STOP，未accept/生成/导出。
新增run_literary_trial.py与check_literary_analysis.py；8项离线测试、Ruff、diffcheck通过，非全量回归。
最新累计账本必须用data/real_acceptance/literary-kong-yiji-20261126/budget.sqlite：187笔全结算，5.276222元/10元。
本轮新增0.019724元，实际账单未核验。不得退回185笔父账本启动下一轮；后继最多沿用本轮剩余4次HTTP额度。
原运行脚本归档runner-frozen.py；当前脚本只整理了导入格式，旧plan保持不变，不得恢复停止试验。
详见A_LITERARY_ANALYSIS_RESULT_2026-11-26.json。下一步修背景/当次事件提示约束与反例，再独立冻结后继试验。
旧历史重验OTHER_FROZEN_TRIAL_FIELDS_CHANGED仍未解决，文学片段的局部检查不代替旧重验。

2026-11-26 文学样例分轨：用户指出AI原创验收文本台词生硬，同意改用真实文学片段。
已选鲁迅《孔乙己》教写茴字段（维基文库oldid=2605389简体显示，公有领域标记），
notes/fixtures/literary/kong_yiji_hui_20261126.txt及expected.json，380字/5直接对白/2内心锚点。
2项离线测试/Ruff通过；未真实生成或评分，未替换旧工程样例。无新增模型费用。
索引A_LITERARY_SAMPLE_PREPARATION_2026-11-26.json含后续步骤与185笔累计账本继承要求。
澄清：生成规则仅要求QUOTE逐字，支持显式PARAPHRASE/VISUALIZE，不能说系统一概禁止改写。
经典样例可能被模型记忆，不是盲测/现代口语质量基准；不为提分强行改写原著。

2026-11-26 Word实机反馈修复：用户截图确认人物名/台词跨页、过密、缺冒号、字体不区分。
chapterCandidate新增段落语义类型；chapterCandidateDocx给speaker黑体加粗+中文冒号、dialogue宋体、
narrative/cue楷体，正文12pt/18pt行距，台词段后18pt（一个行距）；speaker/cue/场景标题keepNext，
台词keepLines且不粘连下一段，widowControl开启。未改候选JSON或评分；不添加空段落来制造间距。
44项导出关联测试、构建、ESLint通过；真实浏览器导出四份Word通过，OOXML逐项验证15/6/4/5句的字体、
间距、冒号和分页设置。回执quality-workbench-browser-1795659591286/receipt.json；本轮未重跑全量。
新包data/real_acceptance/a-personal-acceptance-layout-20261126.zip，旧包保留。未调用模型/提交/推送。
Windows实际分页仍待用户复验；字体未嵌入，目标机缺字体时Word会替代，超长台词超过整页时无法保证不拆分。

导出可读性优化：chapterCandidate仅在同源、相邻且匹配说话人的纯提示语上合并角色标签，
保留“对某人/两人”，不处理动作、语气或历史转述；角色本cue不变。附录中文摘要置前，原始报告完整保留。
新版浏览器下载receipt：data/real_acceptance/quality-workbench-browser-1795613394604/receipt.json，
四份Word已检查OOXML、15句剧本/6+4+5句角色台词及全部原始报告，候选DB/评分账本摘要不变。
材料包data/real_acceptance/a-personal-acceptance-polished-20261125.zip，未覆盖旧版；Windows实际排版仍待A验收。
导出关联44项、前端全量521通过/1跳过（86.06s）、章节浏览器9项（54.4s）通过，构建/ESLint/diffcheck通过。
索引A_READING_EXPORT_POLISH_2026-11-25.json；本轮未修改Python、不重跑Python全量，未调用模型/提交/推送。
另：材料准备时旧verify_fresh_workflow_result完整重验报OTHER_FROZEN_TRIAL_FIELDS_CHANGED，尚未排查，
不可声称其本次重验通过；历史导出5文件SHA逐一匹配记录，评分只读服务/浏览器重验通过是不同范围。

本人展示收尾验收：用户明确由A自己验收/期末展示，不再制作组员分发包。
本轮Python全量2727通过/46跳过（223.17s），真实只读关联21项通过；前端513通过/1跳过，
常规浏览器11项、章节实验9项、提案确认1项通过。首次并行Playwright共用输出目录造成1个trace清理失败，
已隔离目录完整重跑章节套件通过；不是应用缺陷修复。真实评分浏览器再次通过，证据/账本摘要不变。
全仓Ruff、ESLint、构建、compileall、pip check、依赖兼容2项、OpenAPI无差异、npm audit零漏洞均通过。
索引notes/reviews/A_FINAL_ENGINEERING_ACCEPTANCE_2026-11-25.json；README已补本人操作清单。
内容确认和Windows Word实际排版仍待A操作；本轮零模型调用、未提交/推送，不代表远端CI已通过。

启动交付检查补充：serve_fresh_quality 在读取证据前校验令牌与端口，缺文件、绑定失败、
文件权限错误分别输出脱敏的明确诊断并以退出码2终止；不绕过冻结校验、不自动生成证据。
README补充处理方式，明确仅git clone不能获得私有真实评分样本。
新增tests/test_serve_fresh_quality.py；连同chapter_quality_view使用LIVE_BROWSER_EVIDENCE=1验证21项通过（2.90s），
包含真实只读HTTP及写方法拒绝测试；Ruff与git diff --check通过。
真实零调用预检再次VERIFIED_READ_ONLY，报告摘要仍为5e18973075d9977dc4fe7c10c63de339cd829b1e1fc9cc9e84a133a38c2185af。
本次未重跑全量，未产生模型费用，未提交/推送；下方全量数字是上一阶段验证结果。

最新工作台接线：/chapter-experiment 的 /quality 路由已改用 apps/api/chapter_quality_view.py，
不修改冻结packages运行实现；重建质量输入、拒绝报告/异议错绑，区分无台词与未评分，全部无台词返回NOT_APPLICABLE。
前端增加N/A列表和AGENT/HUMAN异议展示，异议只增加风险，不覆盖原始分数/理由或消除阻挡。
serve_fresh_quality默认只读预检，--execute需CHAPTER_ACCESS_TOKEN；回环8001、只读DB、禁止所有写方法、无Provider。
真实HTTP浏览器验收通过：3评分/1无台词/3异议，运行变化清空报告，零写请求、证据DB账本不变；临时端口已关闭。
索引 A_FRESH_QUALITY_WORKBENCH_2026-11-25.json。API关联28项通过；Web全量513通过/1跳过，生产构建通过。
Python全量2711通过/45跳过（213.69s，1项既有弃用警告）；启动器写请求拒绝测试在收集后新增，已含在28项关联验证中。
此处完成的是实验工作台读取已保存报告，不是普通项目路由部署/自动评分；启动时仍需显式提供评分和异议。
下方“主工作台未接入”为先前独立HTML阶段记录，不再代表这一实验路由的最新状态。

最新只读展示：export_fresh_quality在零调用重放后导出独立评分/异议页，4场15句、3条AGENT异议、1场无台词N/A。
私有 fresh-quality-view-20261125/review.html；JSON与HTML含候选/报告版本，不覆盖评分，不计算总分或提升率。
来源证明与完整review侧文件绑定，拒绝篡改/多余字段；所有自由文本HTML转义，CSP禁止脚本与外部请求。
浏览器1280/390、15个分数单元格/3异议/15台词/4场检查通过，无横向溢出，DB/账本/证据哈希不变。
索引 A_FRESH_QUALITY_VIEW_2026-11-25.json。此轮仍是独立HTML，不是主工作台或API集成，未增加模型费用。
39项关联测试通过（8.08s），Ruff/ESLint/diffcheck通过；本次展示层未重跑Python全量。

最新真实评分：固定3HTTP已完成，累计185次/5.256498元，余额4.743502元（原10元总预算，非新预算）。
唯一后续继承账本改为 data/real_acceptance/fresh-quality-20261125/budget.sqlite；182次父账本仅作历史证据。
run_fresh_quality三场15条台词评分与零调用重放通过，无修复/重试；1场无对白不评分。
模型第1/4场五维均5分，第3场人物一致性/可表演性4分，其余5分，15项约束均PASS。
但第1场错误声称将原文叙述转为对白；第3场两项扣分理由不足，均已由review_fresh_quality绑定AGENT异议。
原始意见不改写：门禁NEEDS_REVIEW/NEEDS_REVIEW/AWAITING_HUMAN_CONFIRMATION，不能把模型高分当已验收。
索引 A_FRESH_QUALITY_LIVE_PLAN/RESULT_2026-11-25.json；私有 fresh-quality-review-20261125/review.json。
本候选五维基线已有，改稿对比未做；暂无明确措辞缺陷，不为展示优化闭环强行改写。下一步优先只读展示/N/A兼容。
本轮全量2706通过/39跳过（202.97s，1项既有弃用警告）；复核sidecar在收集后新增，另含真实证据的34项测试通过。
Ruff、diffcheck、公开索引证据哈希和零调用重放通过；没有声称完成Web全套或主工作台集成。
下段评分准备记录属于前驱阶段；本轮未接主工作台、未提交推送，冻结试验不继续追加调用。

最新推进：prepare_fresh_quality 已在同一 revision8 候选上离线准备3场15句评分请求，1场无台词为N/A。
直接捕获现有评分器真实消息后停止，没有模型/模拟评分；旧诊断意见不进入评分消息。
默认只读重建绑定，--export首次创建私有目录；候选数据库与182次费用账本未改动。
索引 A_FRESH_QUALITY_INPUTS_2026-11-25.json，私有 fresh-quality-inputs-20261125/inputs.json。
本阶段含私有候选重验的105项关联测试通过（9.87s），Ruff和diffcheck通过；未重跑全量。
尚未真实评分或做改稿比较。legacy chapter_quality适配器仍假设每场有对白，主工作台接线未完成。
不修改已冻结运行实现；下一付费阶段另冻计划，从最新182次/5.164810元账本继续，不回退旧账本。

主线基点已核实为 PR #58 合并提交 2e662f66a8261c5cf4a0d711afb2a87fdf4ee46c；
当前分支 codex/a-fresh-workflow-20261125。本轮实现、测试和验收索引仍在本地，未提交或推送。

新原创 fresh_archive_20261117.txt（2129 字符、3 章）已通过正常浏览器 TXT 导入，从空分析库开始，
完成真实分析、逐章明确复核、4 场生成、3 角色本、进程重启读回及 JSON／4 份 DOCX 下载。
无旧分析复用、无假接口；分析中途 revision3 和生成后 revision8 两次重启均状态一致、零新增调用。
首次尝试发现先前安排的间接转述被抽取为不在场梁松的新台词；原失败目录和报告全部保留。
dialogue_attribute v0.1.3 和新 indirect_relay 原文守卫修复此类窄范围错误；
不能靠改成 NARRATOR／INNER_VOICE／UNKNOWN 或提高置信度绕过，不能静默删台词或擅改说话人。
引号内直接说话、没有先前安排标记的无引号说话、内心话及不唯一文本不由此规则认定。
最终静态复核发现仅有“上午/昨天/昨晚”时间背景仍可能误触发，已收紧为先前安排/交代的明确组合，新增4个反例。
这是付费试验完成后的离线小修：原始运行计划、响应和导出件不改，不声称小修后重新完成了付费生成。
只读 verifier 明确绑定试验时和当前守卫的两个哈希；任何其他漂移仍拒绝。
付费服务启动器没有放宽冻结规则，当前代码不能继续启动旧试验追加调用；旧成果由只读核验器检查。

修复后另开新运行，仅继承最新166次的累计费用账本，没有复用错误分析。
最终15条台词的文本、说话人、原文事件和顺序正确，3次“先别封。”仍是3个独立事件；10事件锚点/9顺序边通过。
39段正文32段精确、6段纯规范姓名提示语省略；另1段“老梁说：”依原文明确别名身份作单独非阻塞工程复核。
原始 REVIEW_REQUIRED、真实候选、SOURCE_ORDER_PARTIAL／SOURCE_ORDER_SCOPE_LIMITED 提示及下载件均保留。
这一处复核不是通用自动豁免、独立人工签收、完整语义认证或 Windows Word 实际排版验收。
索引：A_FRESH_WORKFLOW_RESULT_2026-11-25.json；失败前驱：A_FRESH_WORKFLOW_RELAY_FAILURE_2026-11-25.json。
verify_fresh_workflow_result 可只读重验；新增纯别名复核负例测试防止把对象、动作、否定或身份冲突一起豁免。

评分前的父账本为 data/real_acceptance/presentation-reference-diagnostic-20261125/budget.sqlite（最新账本见顶部）：
累计5.164810元、182次已结算尝试，原10元预算余额4.835190元，发票未核对。
生成阶段含失败前驱共13次、新增记账0.207328元；后续单场诊断另2次、新增0.018494元。
新版呈现范围真实原文请求另1次、新增0.013012元，引用失败停止，未发候选请求。
证据编号版另2次真实请求、新增0.024668元，无修复或重试。
父账本177次/5.108636元、179次/5.127130元、180次/5.140142元仅作冻结证据，不再作为新调用起点。
历史冻结协议中“下一步继承179次”已被本段替代，不能改写原始历史文件。真实证据不提交公开仓库。

同一候选已生成并重验 data/real_acceptance/fresh-workflow-obligations-20261125/inputs.json：
revision8，candidate_sha256=8f8004fcf9f31fdb376a6396fe8fd581adc0b91dd5480dfba6719088f9bc5362；
3个有台词场景准备就绪，1个走廊过渡场景明确无台词、不适用；第1场现已完成真实单候选诊断。
diagnose_fresh_candidate固定继承177次账本，最多2HTTP（含修复）、总数179、10元累计上限；输出目录不可复用或改名绕开。
原文上下文11785字符、候选1802字符；2次无修复调用成功，完整报告读回重建通过；没有改稿或五维质量评分。
原始结果BLOCKED：受托传话REQUIRED/NOT_OBSERVED，重复UNCERTAIN/SINGLE_UTTERANCE。
实际发现诊断范围错配：原文抽取涵盖叙事，候选观察仅有台词。src:chapter_experiment_txt_5ee86f53:0:8
已逐字存在ACTION block:screenplay-scene:fresh-archive:0001:0010，不能据“台词未观察到”认定整场遗漏。
export_fresh_diagnostic_scope附加只读原文/动作覆盖证明，保留原始BLOCKED和UNCERTAIN，不改稿、不自动豁免门禁。
覆盖证明拒绝原文实际台词、其他场景、改写/否定变化、多源引用、重复动作块和冒充对白。
私有页面 fresh-candidate-scope-view-20261125/review.html；其review.json仍为原始单候选报告，
额外scope.json/HTML说明未接入主工作台展示，不能宣称这一UI整合已经完成。
check-fresh-diagnostic.mjs已验证实际候选HTTP/SQLite匹配、错说话人拒绝、换run清理、零上传/写请求、
1280/390宽度范围页及所有证据哈希不变。仅项目导航列表为空列表桩，候选/诊断没有假模型替换。
记录：A_FRESH_CANDIDATE_DIAGNOSTIC_PLAN/RESULT_2026-11-25.json；范围及浏览器验收索引 A_FRESH_DIAGNOSTIC_SCOPE_RESULT_2026-11-25.json。
新增 prepare_presentation_scope 离线输入版本0.1.0：原文与全部候选块两条隔离流，包含无台词场；
本地保留来源/候选/版本绑定，不向候选观察器泄露原文、引用映射或旧意见。
同一真实候选只读重建4场/4标题/33动作/15台词，原转述动作已纳入观察输入。
候选引用拒绝错通道、错位置和伪造；范围可比检查不等于语义评审，不能凭其结果授权改稿或发布。
契约 notes/prompts/presentation_scope_v0.1.md；结果 A_PRESENTATION_SCOPE_INPUT_RESULT_2026-11-25.json。
新版本未调用模型、未改写原报告或候选。
新增 presentation_scope_protocol 离线响应协议：严格双流Schema、原文引文、候选逐块完整回执，
以及当前检查点重建绑定。漏块/合并重复句/类型冒充/错引用/重算外部manifest均拒绝。
完整回执只证明机械文本覆盖，不认证模型实际阅读、语义理解或原文义务穷尽性。
4场真实数据库上以测试构造的UNCERTAIN回执验过绑定；这不是模型输出或新版诊断效果证据。
契约 notes/prompts/presentation_scope_response_v0.1.md；结果 A_PRESENTATION_SCOPE_PROTOCOL_RESULT_2026-11-25.json。
原提示词/诊断/候选/账本不变，新增付费0次。
run_presentation_diagnostic执行器已接入：固定目录/精确计划摘要、最多2HTTP含修复、无重试、
取消/失败保留费用不接受部分报告，结束后重新读当前检查点，成功报告须从原始响应重建。
40项执行器/协议关联测试通过后冻结计划并核对官方高峰价格，发起1次真实原文请求。
返回段长78却给end79，另一个起点也不符，SOURCE_QUOTE_OFFSETS_INVALID被严格拒绝。
模型还把安排转述判为受托且必须对白，把说明句当作必须保留的重复；这些语义解释均未获接受。
候选请求0次，旧BLOCKED/候选不变，失败证据完整保留；固定试验立即关闭，不用剩余额度重试。
记录 A_PRESENTATION_DIAGNOSTIC_PLAN/FAILURE_2026-11-25.json；tests/test_presentation_live_failure.py零调用复现。
已新增 presentation_source_references v0.2 离线协议：程序分配E原文编号和D原始说话事件编号，
完整原段/位置由程序解析，模型不再提交原文偏移；旧响应不能自动转换，旧失败仍被拒绝。
伪造/重复编号、错事件来源拒绝；没有绑定说话事件却主张必须对白时保留原意见并标记待复核。
相同文本的不同事件不合并，引用成立/两个事件出现均不代表义务解释成立，所有结果仍requires_review。
契约 notes/prompts/presentation_source_references_v0.2.md；结果 A_PRESENTATION_SOURCE_REFERENCES_RESULT_2026-11-25.json。
四场共42原文段/15说话事件的合成响应重绑定通过，本轮新增付费0次。
后续独立 presentation_reference_protocol / run_presentation_reference_diagnostic 已实现并完成固定2HTTP真实试验。
计划摘要d3f8aacfe886a4580432d1ce45034dc3d7866d8aeb6d7a1e954062e12c396b52；两流完整回执及零调用重放通过。
状态SAVED_NOT_ACCEPTED，16候选块逐块绑定；原文REQUIRED/DIALOGUE_REQUIRED却无speech_event_ids，
保留DIALOGUE_REQUIREMENT_WITHOUT_BOUND_SPEECH_EVENT/CLAIMED_SPEECH_BASIS_WITHOUT_EVENT两项标记。
原文重复项NOT_REQUIRED/UNCERTAIN也保留SOURCE_OR_PRESENTATION_UNCERTAIN。
候选已观察到ACTION转述，但把ACTION动作说明与DIALOGUE解释成重复发言，工程复核不接受该推断为证明。
原始意见不重写，KEEP_ORIGINAL；旧BLOCKED不覆盖，不编造新台词；无本候选五维评分/改稿比较。
新增 export_reference_diagnostic 输出独立只读HTML，非主工作台可导入报告，1280/390浏览器检查通过。
私有路径 presentation-reference-review-20261125/review.html；浏览器证据 reference-review-browser-1795588827866。
公开索引 A_PRESENTATION_REFERENCE_LIVE_RESULT_2026-11-25.json；代码和原始证据已冻结，不再修补后声称同次试验通过。
本轮2HTTP额度已耗尽，不允许续跑/换目录重试；未来付费阶段须另冻计划并继承182次账本。
下一步先以原文说话事件与呈现形式区分诊断分歧，再准备独立质量评分；引用有效不能当作语义正确。
旧 diagnose_chapter_obligations CLI 仍只限制请求次数和输出 token，不能直接当作10元预算守卫。
保留既有诊断/导出器冻结字节，不为接入新候选覆盖旧证据；没有明确问题则保持原稿，不为展示闭环强行改写。

编号版真实执行核心 Python 全量2685通过、37跳过（206.38s），1项既有Starlette弃用警告；
含新增导出的最终全量2686通过、38跳过（196.55s），同一项既有弃用警告；见 A_PRESENTATION_REFERENCE_LIVE_RESULT_2026-11-25.json。
含私有失败回放、新版执行器和导出的30项关联测试通过。此前2659/36及50项记录保留为离线协议阶段结果。
旧私有证据未改写；编号版新增真实请求2次，非测试触发，重放和页面验收均0调用。
新增代码Ruff、浏览器驱动ESLint及diffcheck通过；独立HTML浏览器验收已完成。
没有修改前端应用源码，因此未重跑Web全套单测／构建，也未核实远端CI、Windows或独立人工内容签收。
记录完最终验证后临时端口8000、8001、15174均已关闭；累计账本与全部私有证据哈希再次核对不变。

## 历史记录（下列余额、分支及“下一步”仅对应当时状态）

2026-11-17 当前：主线基点为 PR #57 合并提交 7b28432，当前分支 codex/a-v014-browser-acceptance-20261117。
v0.1.14 整篇浏览器验收发现“老陈对两人说：”提示语遗漏；现已将已登记且无歧义的说话人别名纳入原文逐字保留规则。
说话人别名必须属于既有 dialogue.speaker_id；未知称呼、身份碰撞和代词不作为别名推断。
提示词 v0.1.15、内容契约 v6 同步更新并参与场景缓存绑定；两份真实失败输出的离线回放均被新规则拦截。

v0.1.15 已在已完成分析的真实检查点上，经浏览器复核后新生成 5 场、3 角色本，刷新读回及 JSON／4 份 DOCX 下载通过。
本轮不是新文本从导入开始的连续验收。15 条台词和 57/59 段正文精确保留；另 2 段仅省略既有规则允许的“许宁回答：”。
额外的原文“第二章 空白的记录”作为 ACTION 保留，按明确原文及预先排除的标题段作工程复核，记为非阻塞呈现项。
原始自动结论 REVIEW_REQUIRED、真实候选、导出件和旧失败结论均保留；这不是独立人工语义签收。
记录：A_V014_BROWSER_ACCEPTANCE_2026-11-17.json（旧失败）、A_V015_BROWSER_ACCEPTANCE_2026-11-17.json（最新逐项复核）。

最终回归 Python2503通过27跳过，Web506通过1跳过，普通浏览器11／跨章9／提案确认1通过；lint/build/Ruff/compile/diffcheck通过。
这些测试在前一轮实现后完成；本段与 README 的后续同步仅改文档，不重新宣称完整测试已再次执行。
最新费用账本 data/real_acceptance/borrowed-v015-browser-20261117/currency.sqlite：累计4.901308元、164次已结算尝试，余额5.098692元。
后续真实调用必须继承该账本，不能从旧余额重启；私有数据与实际下载件不提交到公开仓库。
当前代码与验收索引准备提交推送；远端 PR/CI 需单独核实，当前 gh 未登录。

接下来依次：提交并合并当前修复 → 新原创多章文本从零验收（含恢复和导出）→ 对同一真实候选验证台词诊断与独立修订／对比 → 整理可复用运行与交付。
优先完成这些连接，章节标签等呈现项集中处理。下列按日期保留的记录为历史进展，不作为当前未提交状态或当前余额。

2026-11-17 后续准备：本轮修复已以3e21447提交并推送到origin/codex/a-v014-browser-acceptance-20261117；GitHub连接器仍404，gh未登录，尚未代建PR或确认远端CI。
新原创文本fresh_archive_20261117.txt及独立expected.json已准备：2129字符、3章、42原文段、15台词、3次重复台词、10事件锚点/9顺序边。
check_fresh_workflow_fixture默认只检查公共原文/核对标准，with-budget才额外只读核对私有最新账本；两者均不写运行、不调用模型。
它不是从零真实分析/生成成功记录；新一轮需通过正常入口创建全新运行，并继承4.901308元账本。

2026-11-15 最新：修复44afe39提交前EOF清理引入的CI冻结哈希回归，非用户环境问题。
恢复check_dialogue_obligations.py和check_dialogue_pairwise_source.py的历史完整字节；不改旧证据哈希，不放宽运行时校验。
.gitattributes仅对这两文件保留原始换行并豁免blank-at-eof检查；其他空白检查保留。
新增28项冻结完整性测试，故障关联23项通过；最终Python2181通过16跳过（99.23s），Ruff/compile/diffcheck通过。
真实诊断只读验证VERIFIED_NO_WRITE、0模型调用；Web未改未重跑。修复将沿原分支推送，远端CI需针对修复提交确认。
旧提交清单对应44afe39，恢复后的哈希以A_CI_FROZEN_BYTES_FIX_2026-11-15.json为准；未改历史质量结论，不自动合并。

2026-11-15 最新：累计变更提交范围已整理，独立无私有数据快照通过安装/构建/回归。
测试起点62已修改+194未跟踪，共256项变更；复制745个git清单文件至临时目录，不含忽略数据和node_modules。
全新npm ci成功；Python使用现有环境但确认模块从快照加载。Python2153通过16跳过，Web478通过，浏览器19、兼容2通过。
lint/build/Ruff/diffcheck通过，npm audit零已知告警；常见密钥模式未命中（非完整安全审计）。
提交清单A_SUBMISSION_MANIFEST_2026-11-15.json含显式路径/哈希，故意不包含自身哈希；附带readiness记录列出PR范围/排除项。
未暂存、提交、推送、合并或检查远端可合并性；新增清单/回执和交接文档为测试后仅文档变化。
当前可以进入显式提交步骤，不要漏掉未跟踪文件，也不要把私有数据加入仓库。
历史内容问题、人工语义签收、Windows和远端Node24 CI仍未完成，不随技术测试通过自动关闭。

2026-11-15 最新：上轮8项中风险依赖告警已清除，npm audit当前0项已知告警。
Vitest4.1.11→4.1.12；仅对typescript-estree的minimatch定向覆盖11.0.1（跨主版本），未force降级或全局替换。
新增check-dependency-compat.mjs及npm/CI入口，2项测试验证CJS、glob边界与实际parser允许/拒绝行为。
CI审计步骤名称更正为运行+开发依赖，门槛high→moderate；上游修复后再评估移除覆盖。
Web478通过/37文件，浏览器跨章7+确认1+常规11通过，lint/build/OpenAPI无漂移/diffcheck通过。
npm ci --dry-run通过（非全新安装）；本地Node25.9.0，未验证远端Node24 CI/Windows。
Python未改且未重跑全量；已知UI/构建警告及历史FAIL_HEADING_SETTING保持，不冒充质量验收通过。
本轮0真实模型调用、未提交/推送/合并；结果A_DEPENDENCY_SECURITY_RESULT_2026-11-15.json。
下一步可整理当前累计变更提交范围；提交需包含未跟踪实现/测试/记录，私有数据仍排除。

2026-11-14 最新：提交前整体本地回归完成，并补齐提案确认测试的CI入口。
新增 npm run e2e:decision 与独立CI步骤；合成声明/假模型隔离运行，不混入普通跨章服务配置。
Python2153通过16跳过（112.60s）；Web478通过/37文件；跨章7、提案确认1、常规浏览器11全部通过。
Ruff、ESLint、build、compileall、pip check、OpenAPI生成无差异、diffcheck通过。
npm audit --audit-level=high退出0，但报告8项moderate（Vitest/mocker及minimatch相关开发依赖链），不能写成零漏洞。
未执行audit fix --force或降级依赖；中风险依赖修复应单独评估并重跑测试。
本机Python3.13.5/Node25.9.0，CI指定Node24；未声称远端CI或Windows通过。
真实候选自动浏览器联合验收已于上一轮通过；历史FAIL_HEADING_SETTING和诊断待复核状态不变。
本轮未调用真实模型、未提交/推送/合并。当前仍有大量未跟踪实现/测试/证据索引，提交时不能只用git commit -am。
记录 notes/reviews/A_PRE_SUBMISSION_REGRESSION_2026-11-14.json。下一步依赖风险修复或准备提交，勿追加模型刷分。

2026-11-14 最新：真实候选页面与真实单场诊断已完成自动 Chromium 联合验收。
新增 apps/web/scripts/check-saved-diagnostic.mjs；只读打开 context-v03 原DB，不配置Provider。
实际HTTP读取 revision8、6场候选；最终02版review.json匹配，篡改speaker_id后拒绝匹配，切换run清除旧报告。
导入零网络请求、浏览器零写请求、零pageerror；DB与5份真实调用证据及review.json哈希不变。
1280/390截图及回执：data/real_acceptance/chapter-browser-joint-1794663299229；临时服务已关闭。
本轮模型调用0、未应用/发布/改判；FAIL_HEADING_SETTING仍在，文件真实性与原文规则不由浏览器认证。
脚本最终重跑通过、ESLint/diffcheck通过、导出器VERIFIED_NO_WRITE；本轮未重跑全量套件、未做人工/Windows/远端CI。
验收记录 A_CHAPTER_DIAGNOSTIC_BROWSER_RESULT_2026-11-14.json；未提交/推送/合并。
下一步整理待提交变更及做提交前整体回归；不要把技术匹配通过写成整场语义/质量验收通过。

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

2026-11-14 当前优先：dialogue_obligations.py隔离源义务与候选观察已离线验收，未做新真实模型调用。
source请求包含原文S编号/规则/范围；candidate请求仅本版台词/范围，L/P局部行/人物编号，不含原文、
角色背景、规则、源提取结论、另一版或旧评分。observe_pair三次独立消息，无跨请求聊天历史，调用方提供有界Provider。
分类明确受托/仅转述/否定受托/未观察到/不确定；重复发言需两处不重叠精确位置；资料不足保留复核。
比较仅输出独立诊断BLOCKED或REVIEW，不改原判断、不发布；支持不等于人物/接收者/内容已对齐或保真认证。
新inspect_dialogue_obligations.py无execute，默认7公开版本预检最大2277字符含schema；include-saved只读旧45文件。
旧21响应仍20有效/1SEMANTIC_CONSTRAINT_CONTRADICTION，workshop反向未执行；绝不作为新隔离协议实测成绩。
新50测试/相关226通过，全Python2044通过16skip（99.61s），Ruff/diffcheck通过；无Web/E2E/build/Windows/远端CI。
旧317证据/14前序报告/17冻结实现未改，无正式API/UI/数据库变更、无commit/push/merge，本轮模型调用0。
记录notes/reviews/A_DIALOGUE_OBLIGATIONS_OFFLINE_RESULT_2026-11-14.json，含输入指纹、代码hash和旧只读审计hash。
下一步先冻结小规模真实验证方案/预算，再调用已有模型；不要直接以默认预检7版本×3请求当已批准的实验设计。
重点受托省略/忠实换词/否定范围及重复删除；需保留全部失败，不对语义结果重试刷分、不复用旧剩余额度。
关系分类/claim仍由模型给出，不证明实际推断正确；候选侧原文被隔离不等于能杜绝常识脑补。
人物/传话内容的跨提取对应尚待复核，尚未接正式裁判/自动改稿；不催三位组员重填完整评分。

2026-11-13 当前优先：source-ID裁判0.2.2已实现并有界实测，来源问题本轮未复现，但语义裁判仍未验收。
新dialogue_pairwise_source.py/check_dialogue_pairwise_source.py，原文完整分段为S编号，含精确Unicode偏移/hash，
不解码JSON或丢上下文，与候选A/B引文严格分域；只解析编号，不替换错误引文、修结论或改变旧语义门槛。
固定11对22方向/24HTTP；实际21调用126832报告token，0repair/截断/传输重试。21JSON与来源绑定均有效，
20最终报告/10完整对。第21workshop_instruction proposed-first叙事重复FAIL但关键对白不遗漏PASS，
SEMANTIC_CONSTRAINT_CONTRADICTION拒绝并停止；第22未跑，不补结果、不继续刷余额。
全部7开发版本镜像已完成：4保意版无硬约束误报；2/3破坏版目标双向FAIL，delegation_omitted一边PASS一边FAIL。
quoted_reminder两方向语义PASS仍疑似把引用母亲的话等同受托转告；Agent异议单独记录，未改模型意见。
历史锚点这次识别增删“的”和逗号但语言偏好不稳；雨中重试偏好改稿两次不代表允许应用或质量认证。
新私有目录data/real_acceptance/dialogue-pairwise-source-20261113-01共45文件，700/600、gitignored、读回全hash通过。
旧272文件/14前序报告/15实现hash未变；本轮实现冻结后不可修改冒充原轮。新34/重点176；全Python1994/16skip。
Ruff/diffcheck通过；Web/E2E/build/Windows/远端CI未跑，无正式库/API/UI修改或commit/push/merge。
方案/结果A_DIALOGUE_PAIRWISE_SOURCE_{PLAN,RESULT}_2026-11-13.json；实验设计方法已引用；KEEP_ORIGINAL。
下一步独立版本先明确“原文要求的委托关系”和“候选实际表达的关系”，不能用原文补回候选删除的信息。
允许忠实换词，不能退化为关键词必须照抄；结构化子项与硬约束矛盾应保留原判并显式阻挡，不自动补FAIL。
workshop未完整对不在自动摘要抽查队列，结果文件已另列风险任务；不将其遗漏解释成无需复核。
独立裁判未配置，不擅自换供应商；不催组三人重做完整评分，必要时只问具体争议关系。

2026-11-12 当前优先：浅层裁判0.2.1已实现但真实首项因来源错引拒绝，不能报告整轮或语义验收成功。
dialogue_pairwise_flat.py采用根偏好/共享引文表/14行checks/2行language，模型响应JSON深度降低，
无损映射后复用冻结0.2语义/引用检查；新check_dialogue_pairwise_flat.py保存并hash核对原始、结构化及失败证据。
固定11对22方向，上限24HTTP；仅1真实调用，4854报告tokens，0repair/截断/传输重试。JSON及模式通过，
但proposed-first的delegated_message/faithful_paraphrase候选A源引文是改写句，不在原文，
SEMANTIC_SOURCE_CITATION_MISMATCH正确拒绝。0有效最终报告/0完整镜像对，其他21方向未执行，未追加。
新目录data/real_acceptance/dialogue-pairwise-flat-20261112-01共5文件，700/600、gitignored、读回hash/清单/部分汇总通过。
旧267证据和14前序报告、0.1/0.2/逐字层实现未变；本轮代码执行前已冻结，后续不能修改其hash后冒充原轮。
计划和报告A_DIALOGUE_PAIRWISE_FLAT_{PLAN,RESULT}_2026-11-12.json；新37/重点142通过，全Python1960通过/16skip。
全仓Ruff/diffcheck通过；无正式库/API/UI变更，未重跑Web/E2E/build/Windows/远端CI。
未提交推送合并、KEEP_ORIGINAL、无人类签收/自动发布。下一独立协议优先原文S编号引用，和候选A/B证据分域。
原文编号必须由程序生成并可精确重建全部上下文，不夹带作者预期；选到真实片段仍不认证语义支持关系。
独立裁判未配置，不擅自加供应商；不催组三人重填全量评分。实验设计技能用于固定对照与停止规则，引用已记录。

2026-11-11 当前优先：已实现diff-informed裁判0.2并真实尝试，因JSON错层级/缺闭合失败停止，不可报语义验收完成。
新增dialogue_pairwise_v2.py/check_dialogue_pairwise_v2.py，旧0.1、逐字层及260旧证据和14报告保持不变。
同ID字面diff随AB/BA换向；两个语义子项delegated_message/narrative_repetition有源引文/台词引文，
FAIL或UNCERTAIN与对应硬约束矛盾即拒绝；无关键词自动认证，不把语言偏好当采用许可。
固定11对22项，实际3HTTP/24（其中一次格式repair），15996报告token，0截断/0传输重试。
有效1报告：delegated_message/faithful_paraphrase的proposed-first，双方约束PASS/委托PASS，偏好原稿。
反向JSON错误，repair与原错误内容相同；补尾括号的纯内存诊断显示偏好字段错误嵌在variants内，未采用或回写。
0完整镜像对，不能报告一致率或7版本识别成功，3破坏版和4既有真实提案在这轮都未调用。
停止证据目录data/real_acceptance/dialogue-pairwise-v2-20261111-01共7文件，部分读回验证通过。
冻结plan/result：notes/reviews/A_DIALOGUE_PAIRWISE_V2_{PLAN,RESULT}_2026-11-11.json；保持KEEP_ORIGINAL。
新33测试/重点105通过，全Python1923通过/16skip、全仓Ruff/diffcheck通过。无Web变更，未重跑Web/E2E/build/Windows/远端CI。
未commit/push/merge；不可覆盖本轮实现hash和失败数据。下一版本先降低输出嵌套做离线格式验证，再另冻计划。
独立裁判仍未配置，不新增账号/静默fallback；无需重启完整三人评分收件。本次方法技能与引用已记录。

2026-11-11 最新：已加零模型调用的逐字差异/显式语义观察点旁路，旧pairwise实现与模型输出不修改。
packages/agent/dialogue_change_audit.py保留精确Unicode/空白/标点与同ID增删；偏移单位为代码点，不是JS UTF-16。
scripts/inspect_dialogue_changes.py默认只验开发对照，include-saved校验39冻结文件并重建旧汇总后才读回。
execute只写全新data/real_acceptance子目录（父目录须存在）；verify-dir核对JSON/HTML重建一致，0调用。
静态inspection.html是组织者审计页，含模型偏好与Agent标注，不是独立盲评材料，无脚本/表单/外部资源。
历史锚点实际增“的”和“，”，两个已绑定模型“只加逗号”说明被程序反驳；其原PASS与意见不回写。
另外两处原句片段1→0，提示复查母亲委托与今日异常重复。观察点和待核断言是Agent显式登记，非自动语义识别。
新dialogue_semantic_minimal_pairs_v0.1.json有2来源/7版本，4作者预期保意、3破坏；含忠实换词和否定内关键词。
这些是开发回归，NOT_RUN语义模型验证，不将标签当实测；换词触发REVIEW不等于FAIL、命中不等于PASS。
新私有目录dialogue-change-audit-20261111-01两文件；browser目录另有2截图/结果，255旧文件hash均未变。
实际Chromium16案例36行对、增删标记/文本一致、桌面与窄屏/外网0/JS错误0通过；Agent已查看截图。
Python1890/16skip、新44/重点72、Ruff/lint/diffcheck通过；未跑全Web单测/应用E2E/build/Windows/远端CI。
计划及结果A_DIALOGUE_CHANGE_AUDIT_{PLAN,RESULT}_2026-11-11.json；Provider调用0、未commit/push/merge。
后续独立新提示版本可带入确定性diff，再分别验证委托关系与叙事性重复；先冻结新协议，不覆盖旧0.1或旧结果。
不同模型裁判未配置，不自动fallback或追加调用。无需催组三人填整套评分表；必要时只抽查具体争议句。

2026-11-11 最新：用户确认不再依赖完整人工评分，已落地行为测试 + 换位成对比较，真实跑完一轮。
下方七组三席位收件安排仅为保留历史/备用方案；不再要求组员完整填表才能继续开发，不改旧包/回执。
packages/agent/dialogue_pairwise.py：固定source_context，隐藏来源/旧分数/预期答案，两个顺序各评一次，
五项约束与语言偏好分别保留；输入/量表/引文/全行覆盖严格验证，无总分/自动应用或发布。
scripts/check_dialogue_pairwise.py默认0调用0写入，可--verify-dir零凭证重建完整或部分保存结果。
默认separate要求LLM_JUDGE_API_KEY、LLM_JUDGE_BASE_URL、LLM_JUDGE_MODEL，无自动fallback。
当前只有DeepSeek，显式existing+allow-same-model完成9对/18调用：18/20请求、81730报告token，
0repair/截断/网络重试，剩余额度不续用。3旧控制/2新自编控制的指定错误均双方向FAIL，正常版无误报。
但seal_condition非目标约束换位不稳；真实workshop_instruction删除今日重复铺垫的硬约束FAIL/PASS分歧；
quoted_reminder与历史锚点偏好不一致。rain_retry偏好改稿两次一致，不等于采用授权或真人认可。
Agent内容审查：转告稿可能漏“母亲委托转告”；历史锚点实际增“的”和逗号，模型两次漏看“的”。
原报告不回写；偏好字段仍可能混用保真与语言因素，不能仅凭统计一致性称裁判可靠。
冻结设计A_DIALOGUE_PAIRWISE_PLAN_2026-11-11.json；完整结果A_DIALOGUE_PAIRWISE_RESULT_2026-11-11.json。
私有data/real_acceptance/dialogue-pairwise-20261111-01共39文件，hash/权限/只读重建通过。
抽查队列3风险组+1随机清晰组，仅三问（改意/自然/具体依据），未分发，本轮真人0；旧216证据文件未变。
新28测试；Python1846/16skip、重点157、Web457/36文件、Ruff/lint/diffcheck通过；未commit/push/merge。
Windows、远端CI、应用E2E/build本轮未重跑。KEEP_ORIGINAL、未校准、未证明质量改善。
接下来做可复查字面diff与委托/重复语义最小对照，另立版本/冻结计划；本次新控制已使用不能再称盲留出。
另一裁判要明确配置后有界执行，不私自申请账号/追加调用/改本轮原始证据，不再把人工完整回执当开发阻塞。

2026-11-11 最新：新版v0.2人工校准材料已出包，工程验证通过，尚无本轮真人答卷。
固定方案A_DIALOGUE_V2_HUMAN_PLAN_2026-11-11.json，结果A_DIALOGUE_V2_HUMAN_MATERIALS_RESULT_2026-11-11.json。
三席位各评七组两版：三组自编真实模型措辞提案、一组历史锚点、三组合成对照；不筛高分。
prepare_dialogue_v2_review.py默认dry-run，源manifest/result/报告/量表/旧study的hash与绑定、
真实提案重建及评分验证均须通过才允许出包；无需模型、数据库或网络，不覆盖原证据。
私有出包目录data/human_review/dialogue-v02-seven-pairs-20261111-01，study73e1fc1ed19dbbdb63bb69b4df40081a7bce638d12c9dd790e0ad29d7be7cf1b。
只分发三份各自reviewer-N.zip及公开TEAM_DIALOGUE_V2_REVIEW_GUIDE_2026-11-11.md，包内也附指南。
不把此交接/组织者方案/报告/README对应细节、模型意见或SYNTHETIC测试答卷发给评审。
新页面标明量表0.2/三人版/七组，表单空白无默认答案；支持离线草稿恢复，关闭前手动保存。
新旧离线浏览器共6席位通过；新包三份合成回执往返/旧三份真人拒收/错席位与非法分数和引用拒绝通过。
合成汇总120维度比较行（108可比/12null）只是四组成对模型评分的测试，不是120独立样本或真人评分。
三对照只有改动版模型报告，校验保留但不造原版分数；后续可单列讨论，勿混算配对差值。
旧三份真实回执和3ZIP、177生成/导出证据文件不变；旧2号排除仅沿用旧轮决定，不能自动排除新轮。
收回原始回执后用新organizer-private.json汇总，少一人仍AWAITING_REVIEW；三人齐也需内容讨论，
不自动采纳/发布，不改原PASS或理由。新版量表仍DRAFT_NOT_CALIBRATED、KEEP_ORIGINAL。
Python1818/16skip，focused100，Web457/36文件，Ruff/lint/node/diffcheck通过；未重跑应用E2E/build。
本轮模型调用0、未提交推送；Windows Word/远端CI仍待。下一步以真人回执逐项解释分歧，而非重复刷模型分数。

2026-11-11 当前：真实在线生成文件的独立只读入口/Word/JSON已完成，见A_NARRATIVE_V0111_READBACK_RESULT_2026-11-11.json。
scripts/serve_generation_readback.py默认无副作用预检；显式execute才开127.0.0.1:8001，强临时token，无Provider。
/chapter-generation仍需VITE_CHAPTER_EXPERIMENT=true，复用阅读组件但严格区分ONLINE_GENERATION_FILE与旧离线重放。
服务校验父/门槛/本体文件哈希、原始响应→canonical场景一致，以及完整保存场景重建结果/角色本/VERIFY一致。
无模型/写SQLite/发布；只读展示revision1不得视作checkpoint，API/UI/Word/JSON明确来源与未真人签收。
Chromium新候选6场/3角色本/4Word/JSON精确读回通过，刷新清令牌，原5PARTIAL+6SCOPE提示保留。
旧7场离线重放3Word/JSON也回归通过；新证据独立目录不覆盖前轮。旧164冻结文件不变。
输出目录narrative-v0111-readback-20261111-01；兼容性回归目录chapter-v019-readback-regression-20261111-02。
Python1797/16skip、Web457/36文件、Ruff/lint/diffcheck、默认/实验build通过；浏览器明细见结果报告。
Windows Word实际分页/真人评分校准/远端CI仍未验；本轮0模型调用、未commit/push/merge，保留前序修改。
下一步准备新量表真人校准材料：不是替成员评分、复用旧回执冒充v0.2或自动采用模型提案。
注意新reader仅支持每场一捕获响应的完整生成，不支持的修正/部分输出应拒绝，不修改报告标签绕过。

2026-11-11 当前：v0.1.11单场+完整6场真实复验通过，详见A_NARRATIVE_V0111_GENERATION_RESULT_2026-11-11.json。
单场scene4-v0111-validation-20261111-01：1/2请求13630token，5受话提示/22正文段/5台词通过。
整篇narrative-v0111-generation-20261111-01：6/10请求48253token，6场/3角色本，0修正/截断/重试。
59正文段只去对白外引号后逐字一致，15对白人物/文字/引用/顺序及11保护提示通过；中性标题正确。
Agent对冻结oracle核对事件及未解决疑问，非真人签收；同一自编样本，非盲测/艺术评分泛化。
复用v03 revision8已接受原文/结构，不重分析、不复用旧生成；保存新run独立JSON/6场文件。
零联网Provider从6场重建完整candidate、rolebooks、plan、VERIFY精确相等；5PARTIAL+6SCOPE保留。
合计7请求61883token，剩余额度不续；旧142冻结文件未变，新单场5文件/整篇17文件已绑定哈希。
没有为此新候选制造SQLite检查点；页面/Word/Windows验收未做，旧成功读回不能转移到新稿。
下一步只读文件候选展示/导出，要新增真实在线生成文件来源，不能冒充OFFLINE_REPLAY或旧revision8。
然后准备新量表真人校准；本轮未commit/push/merge。下方各失败及“尚未真实验证”均为保留历史。

2026-11-11 最新续推：中性标题v0.1.10已真实验证（单场+新生成6场全部中性）；不能再称未实测。
单场目录foyer-v0110-validation-20261111-01因工具hash错误0请求停止，保留4文件；不是模型失败。
修正profile hash不追加尾斜杠后02目录1/2请求10193token，16正文/5对白通过，冻结5文件。
整篇narrative-v0110-generation-20261111-01复用已接受结构而非新分析，新run无旧生成前缀，
6场/3角色本READY_CANDIDATE，7/10请求52374token含第三场1结构修正，0截断/网络重试。
15对白全部匹配、54/59正文段精确一致，但第四场漏5受话提示（源29/31/36/41/45）；内容FAIL，
STOP保留原result/receipt/6结构响应，不改旧状态、不发布。结构修正前无效文本没捕获，原因不明。
本轮合计8请求62567token；两个阶段都不继续剩余额度。5PARTIAL+6SCOPE_LIMITED提示仍在。
离线v0.1.11新增required_recipient_cues（prompt输入内部键，非Domain/API），有限整段明确句式
从原文取提示；匹配时必须同源原文ACTION紧前对应对白，缺失/移位/错源/改写不猜等价且不自动补文。
normalizer在QUOTE修正前报VS1B_RECIPIENT_CUE_REQUIRED；CONTENT_CONTRACT=v3-recipient-cue隔离缓存。
不认证复杂句式/代词/别名/混合动作，空列表不代表允许删。原6真实响应重验只第4场被新检查拒绝，
0模型调用。v0.1.11尚未真实测试，旧失败候选不因新代码变更改判；单场门槛历史报告保持原样。
本轮未为新候选造chapter检查点/浏览器来源，只有文件持久化读回；不复用前轮Word验收结论。
冻结与测试详见A_NARRATIVE_V0110_GENERATION_RESULT_2026-11-11.json（旧115文件不变，新整篇18文件）。
最终Python1777/16skip、focused242、Web445/36文件、常规E2E11、跨章E2E7，Ruff/lint/diffcheck/
默认构建通过。跨章首轮报告目录与并行常规套件冲突导致trace ENOENT（6过1失败），独立输出目录
重跑7通过，未修改产品代码/断言；无模型的浏览器测试不算真实候选验收，临时服务已全部停止。
下一步另冻第4场v0.1.11小预算真实验证，通过再完整生成；不能复用本轮旧prompt gate/计划，
新prompt使旧绑定按设计失配。真人评分校准/Windows/远端CI未验。未提交/推送/合并。

2026-11-11 最新续推：chapter-context@v0.3-units在固定《借来的灯》两个接续点真实验证通过。
新run=context-v03从原文重新分析，不复用上轮结构/前缀；3单元全accept，6场/3角色本完整生成，
revision8 READY_CANDIDATE。15/26请求91724token，0repair/截断/重试，全部15份原始响应私有留存。
60源段及15对白的覆盖/字面/人物/引用/顺序通过，59正文段仅拆对白外层引号后逐字保留；
第三单元局部角色ID反向显式映射，不能按相同数字合并。非外部小说盲测，不推断整体质量改善。
首场却写“外景 - 旧剧院前厅 - 黄昏”，同地点下一场内景；正文前厅是室内。Scene无已确认
内外景字段、旧prompt强制选前缀，现有validator只核地点/时间。因此内容验收FAIL并写STOP；
Runtime原READY_CANDIDATE与完整候选保留，不回写FAILED、不发布、不伪造真人签收。
离线prompt升v0.1.10统一“场景 - 地点 - 时间”；normalizer支持中性与历史前缀，不猜室内外，
严格地点/时间/UNKNOWN/证据不变，CONTENT_CONTRACT=v2-neutral-heading绑定续场缓存。
新prompt尚无真实调用，当前错误候选/旧响应不改；兼容旧前缀不是新增内外景语义validator。
只读真实浏览器刷新重绑及Word×4/JSON通过，Word段落/次序/重复与页面及候选精确相同，
JSON候选/run/source/revision一致，5PARTIAL+6SCOPE_LIMITED原提示保留。401/403/外网0/模型0。
诊断导出仍含错误标题，不能交作验收通过稿；两个临时服务器已停止。Windows排版/远端CI未验。
Python1715通过/16skip，focused226通过，Ruff/lint/diffcheck/node语法通过；本轮Web全量单测/
build/常规E2E未重跑。前81冻结文件不变，新34文件hash记录于A_NARRATIVE_V03_RECHECK_RESULT_2026-11-11.json。
证据narrative-context-v03-20261111-01停止且冻结；源/oracle不变，离线代码变化使旧manifest拒续。
下一步另冻小预算中性标题真实验证，再决定新完整验收。不重开STOP、不编辑原失败报告/响应，
不把READY_CANDIDATE或导出一致性当语义签收。新量表真人校准仍待推进。本轮未提交/推送/合并。
下方v0.3尚未实测/未生成候选是前轮历史，执行以本段及新结果文件为准。

2026-11-11 最新续推：新自编连续叙事6305字符/60段/15对白/3角色，1章拆3单元，真实运行
在第2单元结构语义复核停止。第一单元接受；前2单元49段12对白字面/人物/引用/顺序通过，
但boundary_reason称紧邻前场是前厅，实际已在放映间（前场21..25、当前从26开始）。
location/time正确，错误在转场解释。7/18请求35058token，0repair/截断/网络重试，原始7响应600权限。
STOP.json明确Agent工程停止，不冒充Runtime自动语义检测；Runtime仍revision4 WAITING_REVIEW，
第二单元未接受、第三未分析、生成未执行、candidate=null，未发布或真人签收。旧剩余预算不用。
新的check_narrative_chapter.py默认dry-run；独立oracle保留两次先别动的不同来源事件，完整
源段顺序/字面对白严格核对，失败/未完成回执、STOP、改输入/代码/模型配置均阻止继续。
随后离线补chapter-context@v0.3-units：源坐标标识已接受末场，摘录带paragraph_index，明确
计算切片不是换场、不能误选更早场景；相邻不证明同场，不自动继承元数据或复制历史证据。
新背景真实输入离线3928字符，范围21..25；4000上限不变，旧v0.2显式policy及v0.1兼容。
只读恢复旧revision4与原快照完全一致。新policy未真实调用复验，不得声称该模型错误已解决。
全量Python1706通过/16skip，新增32测试，Ruff/diffcheck通过；本轮Web/E2E/build未重跑，
Windows/远端CI未验，未提交/推送/合并。计划及结果A_NARRATIVE_CHAPTER_{PLAN,RESULT}_2026-11-11.json。
私有目录narrative-borrowed-light-20261111-01已停止且冻结；代码变更后manifest按设计拒绝续用。
下一步另冻少量v0.3接续验证，再完整生成；预算需计每单元结构+每场台词归属+每场生成。
保留旧66个冻结文件及本轮停止证据；台词评分量表仍待真人校准，不用字面通过替代语义签收。

2026-11-11 最新续推：离线重放真实候选的页面/JSON/Word验收已完成，0新增模型调用。
scripts/serve_replay_readback.py --report ... 默认无副作用核对，--execute才监听127.0.0.1:8001；
只读文件，不改历史库或制造成功检查点。验证冻结文件/父失败报告/原始响应/新run/inputs绑定，
完整canonical场景重跑normalization/derive/VERIFY且candidate精确相等；无可联网Provider。
强token头部认证、写请求全拒绝、响应no-store、数据是启动已验证内存快照。hash不是身份签名。
VITE_CHAPTER_EXPERIMENT=true开放/chapter-replay；独立入口无写操作，清令牌/刷新移除旧候选。
shared candidate reader/export支持严格replay_source字段，状态OFFLINE_REPLAY不能丢来源；
页面/Word/JSON都写原在线FAILED/新重放来源/绑定hash。reading_view_version不是checkpoint_revision。
真实浏览器读回7场/2角色本，下载Word×3及完整JSON，Word段落/重复/顺序与页面精确一致，
JSON原候选和provenance精确一致；14条范围提示保留。未授权读401、写403、外网0；旧60文件hash不变。
测试报告A_CHAPTER_REPLAY_READBACK_RESULT_2026-11-11.json，导出在chapter-v019-readback-20261111-01。
Python1674通过/16skip、Web445/36文件、E2E常规11/跨章7/合成决定1/真实重放通过，双构建及
Ruff/lint/diffcheck通过。测试服务已停止；Windows Word排版/远端CI/新自然文本在线复验未验。
本轮未commit/push/merge，无真实人工签收/自动改稿/发布；原报告与FAILED记录全部保留。
下一步另冻独立自然叙事输入及完整端到端预算，不再以此重复编号样例的读回一致性推断泛化质量；
不要继续旧停止预算、修改旧验收报告或把只读展示格式版本作为数据库恢复revision使用。

2026-11-11 最新续推：完成v0.1.9单场真实验证及7场真实响应的离线完整回归。
单场1请求8688token，标题/内容固定工程核对通过。独立7场在线生成7/10请求56958token，
第7场第4块DIALOGUE重复引用src:segmented_acceptance_txt_da4dda67:0:114，原严格normalizer拒绝。
原运行FAILED/candidate=null，6场私有前缀；所有原始响应保留，无截断/repair/重试，已停止。
实现normalize_duplicate_evidence，只在detached副本中稳定合并单块内完全相同来源字符串；
不裁剪/模糊匹配/删未知ID，不改其他字段，不合并重复文本或台词事件。严格normalizer未放宽。
QUOTE修正先validate_repair_scope再清理；VS1B记录计数/块序号、state策略v1，续场复用键v3。
scripts/check_saved_chapter_generation.py默认dry-run，真实路径要求冻结计划/独立预算；
--replay走无网络Provider，只使用捕获的原始响应，不供额外QUOTE修正，不补造模型输出。
新目录chapter-v019-offline-replay-20261111-01生成完整7场/2角色本/16台词，0模型调用。
原始7份响应字节不变，派生/聚合VERIFY/文件读回通过；92项动作编号和16句对白逐项顺序核对，
保留PARTIAL×7/SCOPE_LIMITED×7。新候选是重放派生，不得冒充新在线成功或真人内容签收。
原receipt仍NEEDS_CONTENT_REVIEW，AGENT固定样本工程核对写在独立结果文件，不回填修改历史。
本轮8次真实HTTP、65646报告token后停止，未对真实提案做人类确认或发布。
全量Python1658通过/16skip、Web433/35文件、Ruff/diffcheck通过；既有环境警告保留；
E2E/build本轮未重跑，该候选UI/API/Word及Windows/远端CI未验。五组41个旧冻结文件哈希不变。
完整记录notes/reviews/A_CHAPTER_V019_REPLAY_RESULT_2026-11-11.json；当前分支及前序修改未提交推送。
下一步以独立绑定的重放候选做零调用页面/导出验收，再另冻独立样本端到端验证；不要继续旧停止预算、
修改旧FAILED目录、绕过现有review门控或将已接受结构复用称作重新分析成功。

2026-11-11 最新续推：已执行一次第3场真实诊断（1/2 HTTP，10412token，无repair/截断），
捕获首块SCENE_HEADING为PARAPHRASE却空source_span_ids。既有规则正确拒绝；旧失败原响应
缺失，不能说已确定旧失败同因。原始25块响应在私有scene3-diagnostic-20261111-01，停止。
prompt升v0.1.9：标题有当前直接原文依据时PARAPHRASE+合法引用；仅格式化已接受元数据而
无当前直接依据时有理由ADDITION，不能伪造/挂靠引用、跨单元ID或猜地点时间。校验不放宽。
BlockEvidenceRequiredError→VS1B_BLOCK_EVIDENCE_REQUIRED，单场错误带块序号，多场带安全码；
不自动修标签、不自动补源、不额外修复。diagnose_saved_scene.py有固定计划/私有留存/离线重放。
真实原响应离线重放仍失败；内存中只改标题标签/理由可VERIFY通过，但仅是定位用反事实副本，
没有保存候选或回写旧库，不能称新模型生成成功或完整长章通过。新prompt真实验收待另冻计划。
两次旧长章证据哈希均不变；完整结果A_SCENE3_DIAGNOSTIC_RESULT_2026-11-11.json。
全量Python1632通过/16skip、Web433/35文件、Ruff/diffcheck通过；浏览器E2E/构建未重跑，
Windows/远端CI未验。未commit/push/merge。下方1611测试等是前轮历史，优先看最新结果文件。

2026-11-11 本轮续推最新（覆盖下方“旧长章未复验”的历史说法）：已完成独立复核门控，以及
人工确认/拒绝→新候选版本→规范化/角色本/VERIFY→Word/JSON最小实验闭环，默认关闭、不接正式发布。
模型原报告不改；FAIL及显式BLOCK不得确认，UNCERTAIN/缺依据/2或4分需逐项复核，全PASS也不自动采用。
AGENT发现必须绑定report SHA和目标理由摘录；不能用关键字判定自由文本真伪或称语义已认证。
真实workshop的理由/PASS矛盾独立记录A_QUALITY_REVIEW_FINDINGS_2026-11-11.json，原PASS不改。
新增proposal_decision/proposal_decisions及ChapterProposalDecision，API显式enable_proposal_decisions；
serve_proposal_review.py默认dry-run，显式执行先复制私有SQLite，启动无Provider回环服务。README有命令。
决定绑定revision/source/proposal/assessment/findings；确认需清单/每风险说明，拒绝无候选。新稿只改指定
对白并标PARAPHRASE，派生角色本再VERIFY；原检查点、评分和提案不变，独立reviewed:<hash>版本。
存储事务核版本/源/原稿hash/占用，幂等及终局冲突，读回重建校验；UI刷新读取保存决定，不自动重试。
真实提案尚未确认，所有测试声明SYNTHETIC；提交者身份自述，不作人工签收/身份认证证据。
长章新复验segmented-recheck-20261111-01按冻结计划执行，4单元结构、16句对白、117段范围确认通过，
单位2/3/4人物局部ID反向映射；首场时间显式引用前段src30/59/88核对。用了14/22请求90908token，
第3/7场VS1B_NORMALIZATION_FAILED，rev13/candidate=null/0发布，私有前缀2场不对外充当完整稿。
无截断/repair/重试，未保留失败响应，具体规范化规则未知。停止真实调用，不可追加预算/改目录刷通过。
新增验收脚本v2规范化前留存私有结构响应，600权限、不存请求消息/headers/key；仅假模型测试，
不补造本次缺失输出；旧目录manifest不能用于新代码继续。下次先另冻诊断计划定位，不称token问题已解决。
旧失败6文件hash不变，新失败只读API重验无候选/写403。最终Python1611/16skip、Web433/35文件通过，
浏览器正常11/跨章7/决定1通过，Ruff/lint/双构建通过；完整结果在
A_REVIEW_GATE_AND_DECISION_RESULT_2026-11-11.json。Windows/远端CI未验。
当前分支codex/a-chapter-import-entry-20261107，未commit/push/merge；前序未提交工作保留。
后续切忌覆盖失败回执、将代理决定标真人、拿程序门控/导出一致性当台词质量有效性结论。

2026-11-11 最新：已按用户要求完善评分标准/提示词并补真实模型样例，未自动改稿或发布。
当前rubric=dialogue-quality-0.2、judge prompt=0.2.0；旧rubric0.1、prompt0.1.2/0.1.3和旧证据保持可读。
三份真人回执均收到；用户要求略过2号，只用1/3主要解读，但原回执与原三人协议不改，不称完成校准。
新量表澄清五维边界、null、必要语义/发言事件、转述归属与理由，反对“短/有逗号即更好”。
新脚本check_dialogue_quality_v2.py默认dry-run；3新自编场景+1历史真实提案+3合成风险对照已真实调用。
第一目录dialogue-quality-v2-20261111-01因结构输出错误失败（2请求含1repair）；02目录为显式一次
格式诊断续验，保持输入/模型/量表/提示词，增加私有原始输出保存并共享01预算。14请求完成，
两次累计16/18、71897报告token。不可重置额度、再尝试本轮，或把首次失败隐藏；根因未定位到具体字段。
11有效报告+3真实提案逐项保留；固定目标风险3/3命中，但不等于整份内容正确。仍有说话人FAIL而
事实PASS、理由承认删重复风险却给PASS、4分未解释扣分等问题。旧标点样例此次改稿反而降分，
不跨版本凑对照或据此宣称新提示词效果。新3场来自自编套话，不是自然文学代表样本。
全部KEEP_ORIGINAL，未应用/发布，新量表无真人评分；同模型分别调用不等于独立评审。
API/UI兼容0.1/0.2并拒绝混版、错hash和旧prompt配新量表；读取不调用模型。保存候选CLI可加
--rubric-version 0.2，默认0.1兼容；专用新验证脚本固定0.2，不把其平衡顺序结果装成原稿先评协议。
离线评审页展示新边界；SYNTHETIC-v2包只是三席位浏览器工程测试，不能交作真人答卷。
Python1575通过/16skip、Web416/33文件、Ruff/lint、默认/实验构建通过，离线页PASS/外网0；
跨章e2e7项通过；首轮旧prompt硬编码导致1失败，迁移新夹具/断言后整组通过，不是模型付费重试。
Windows/远端CI、常规非跨章e2e本轮未验证。原7份证据（含3回执）hash不变，旧长章FAILED未复验。
本轮后加API/UI及续验独占声明只有离线测试，真实版本以各manifest代码hash为准。
报告A_DIALOGUE_QUALITY_V2_RESULT_2026-11-11.json及README已更新；本轮及前序改动均未提交推送。
后续先处理判断自洽与语义边界，不用更多同样例调用刷分；新人工轮次须另冻结，不伪造签收。
以下2026-11-07的回执0/等待交付描述仅为历史记录。

2026-11-07 最新：用户有三名组员，现已准备三人版独立试评包，不是把4组场景拆分。
data/human_review/dialogue-pilot-three-reviewers-20261107-01含reviewer-1.zip/2.zip/3.zip，
每包有review.html、packet.json和操作指南.md；页面顶部“三人版”，每人独立完成全部4组A/B。
protocol=human-dialogue-pilot-v2-three-reviewers，CLI --reviewers 3；默认2及旧v1数据/回执兼容。
旧双人包字节与材料/绑定hash不变，不改名复用；已填旧稿保留历史，新版重填并声明事前接触。
首两席位AB反转/场景逆序，第三席位循环移位+来源标签均分；每场2:1，4场整体6:6，非完全平衡。
摘要按预期三席位计算完成度；任意两份可读分歧但仍AWAITING_REVIEW，第三人少数意见/null保留，
不取多数票或平均自动采用。新旧protocol/packet混用、重复席位/代号均拒绝；非真人身份认证。
新增23测试，模块65；全量Python1551通过/16skip，Web410/33文件，三席位离线浏览器+模拟JSON
汇总通过，Ruff/lint/diffcheck通过。既有环境警告保留；Windows、远端CI、全应用e2e/build未重验。
没有模型调用/提交/推送，旧八份质量证据sha不变。真正人工回执仍0；three-browser-test目录所有
SYNTHETIC答案/汇总只作工程验证，绝不导入正式收集。README/组员指南已同步三人流程，方法出处沿用。
报告A_THREE_REVIEWER_PACKAGES_2026-11-07.json。后续等三份独立回执再讨论，不能称质量提升已证实。

2026-11-07 最新：台词人工试评离线链路已完成，尚无真人回执，不要写成“校准完成”。
分支codex/a-chapter-import-entry-20261107、基线e556017/PR #52；本轮及前序改动未提交推送。
新增packages/agent/human_dialogue_review.py、scripts/dialogue_human_review.py及templates离线页。
固定3组复杂风险对照和medium第1场保存改稿1组；只读验证proposal+0.1.3成对报告，不混0.1.2。
种子20261107；两席位逐场AB/BA、场景逆序；公开ZIP不含来源标签/模型分数/私有映射，保留
原文/人物/规则/台词ID。原文措辞仍可能暴露身份；先前接触需声明，不声称完全盲评。
两名真人独立填无默认答案的离线页，5分项/5约束/理由、定位引用、偏好及代号；不可让模型代填。
下载草稿再导入，未下载不自动保存；完整回执交组织者。CLI校验绑定/重复席位或代号/引用/严格
分数/缺失等；哈希不是身份签名。汇总保留全部分歧/null，无法把维度/版本/评审当独立场景数。
两份回执仍仅PILOT_COMPLETE_NEEDS_DISCUSSION，KEEP_ORIGINAL、rubric_calibrated=false不改变。
首批data/human_review/dialogue-pilot-20261107-01（ignored）有reviewer-1.zip/2.zip，请分别发送；
organizer-private.json与整目录不能发评审。真实状态AWAITING_REVIEW、实际回执0。
data/human_review/dialogue-pilot-browser-test-20261107-01内的答案/汇总均SYNTHETIC测试，不可混用。
新增42 Python，全量1528通过/16skip，Web410/33文件，离线浏览器两席位草稿/回执往返、错引用/
旧版本/布尔分数拒绝通过，0外网请求；Ruff/lint/diffcheck通过。既有警告仍在；build/常规11+实验7
e2e本轮未重跑；远端CI/Windows未验证。0真实模型调用，不改旧量表/评分/提案/库与长章失败证据。
README有CLI/组员操作/边界及实验设计技能出处；报告A_HUMAN_DIALOGUE_REVIEW_2026-11-07.json。
下一步收回两份独立人工回执后逐项讨论分歧、再定量表/提示词新版本；可并行准备另行冻结的新真实
综合验收。不得把测试答卷当真人、自动采用高分提案、覆盖旧FAILED证据或先宣布新模型内容通过。

2026-11-07 最新：已完成显式场景地点/时间复核入口及恢复验证；仍是隔离实验流程。
分支codex/a-chapter-import-entry-20261107，e556017/PR #52基线，本轮及此前改动未提交/推送。
新增scene_metadata_review.py与review_scene_metadata命令；只允许完成结构/台词复核的当前候选，
接受后不原地修改。确定值需源段逐字摘录与理由；未知可明确保留，操作不调用Provider，不自动推进。
引用前段限定当前首场、同原章、相邻段、上一已接受场景；必须明确选择前段已确认值并引用前段证据，
时间沿用要求地点一致。不跨章、不跳场，不把前文证据变成当前台词/场景来源，不重写原模型core。
修改产生v5检查点，保留旧版本兼容；pending和accepted都重放元数据记录，校验旧值/证据/最终状态，
拒绝删除记录降版本；checksum不是身份签名。新字段只在实际有修订时加入，原历史指纹保持可读。
工作台新增字段/证据/理由/确认框及记录，局部ID与全局ID标明；新revision清空草稿，旧请求409。
只读实验API所有写路由返回403，读回不调用模型。正式API入口/Schema/发布行为不变。
新增40项Python、15项Web和1个真HTTP/SQLite+假模型浏览器场景。全量1486通过/16skip、Web410/
33文件、常规浏览器11/实验7通过；Ruff/lint/双构建/diffcheck通过，已知警告仍在。
旧真实样本的续场UNKNOWN→DAY只在内存复验：依据src:segmented_acceptance_txt_da4dda67:0:30，
台词和source IDs不变；6份运行证据及冻结计划哈希不变，旧rev10/FAILED/坏稿仍原样。
0真实模型调用；未验证远端CI/Windows。README更新，报告A_SCENE_METADATA_REVIEW_2026-11-07.json。
下一步台词质量人工校准流程；后续真实综合再验另冻结目录/预算/停止条件，不复用已停止的实验。
不要把人工引用存在性检查称为语义/连续性认证；不宣称旧坏稿已修复，也不把功能验收当作质量提升。

2026-11-07 最新：真实失败案例对应的生成入口防护已完成离线回归；不再只是待办。
分支codex/a-chapter-import-entry-20261107、基线e556017/PR #52不变，前序及本轮改动未提交推送。
packages/agent/screenplay_content.py新增固定安全错误码；先检查全部块再允许既有QUOTE修复。
拒绝新增U+FFFD/非法控制字符/孤立代理项，只有明确引用源段的完整逐字QUOTE允许原文U+FFFD；
标题地点/时间匹配accepted Scene，UNKNOWN保持未知，额外标题拒绝。不凭rationale或光线猜时间。
screenplay_generate更新v0.1.8，文档和运行时逐字同步；chapter续跑键v2绑定screenplay-content-v1，
新策略不复用旧前缀，同策略缓存也在任何新调用前重验。旧完整产物可读但不追改、不重新认证。
cue只清理紧邻精确对白、同一源段起始可唯一确认且cue_before相等的外层开引号；不改台词，
不全局去引号。正式HTTP回归证明错误→FAILED、1调用、不保存剧本/角色本/校验报告。
离线重放上轮7场，精确挡住第1场乱码及第3场擅自夜景；第4场两处cue在内存清理。原候选仍坏，
step-content-review.json仍FAILED，6份运行文件和冻结方案哈希不变，不把旧Word标成已修复。
Python1446通过/16skip（新增71项），Web395/31文件，常规浏览器11、跨章6，Ruff/lint/build通过。
已有环境/组件/构建提醒保留，无远端CI、Windows验收；0真实模型调用、0额外付费请求。
报告notes/reviews/A_SCREENPLAY_CONTENT_GUARDS_2026-11-07.json；README已补当前行为与复验命令。
下一步显式续场元数据复核、台词质量人工校准。任何真实再测须新目录/新冻结计划，不复写失败
实验或凭代码防护宣称模型内容质量通过；内外景、accepted元数据本身及完整语义不在本次认证范围。
下方长章失败结果保留为历史证据，其中“当前未校验标题/乱码”仅描述修复前版本。

2026-11-07 最新：真实长章分批工程链路完成，但内容验收失败，不能宣称已全通过。
仍在codex/a-chapter-import-entry-20261107，基线e556017/PR #52，未提交推送。
新增scripts/check_segmented_chapter.py及27项离线测试，冻结样例/实现/预算后执行：自编8632字符
单章117源段→4单元（2597/2579/2594/856），18/22请求119828报告token，无repair/截断/重试。
4次显式接受、16句对白文字/说话人/来源/顺序全匹配，原段落完整；局部人物ID在单元2–4反转，
逐次按原文身份映射回全局ID。7个场景片段、2角色本、每本8句，rev10保存/只读读回及真实浏览器
Word/JSON导出通过。4个原房间没有自动拼回4场；角色映射不是自动按同名/同ID合并。
内容复核发现：第1场ACTION含3个U+FFFD乱码；第3场在accepted time UNKNOWN下新增“夜”，
理由称短剧惯例但无来源，原第2室进入时为白天；第4场两处cue残留开引号。现有自动validation
passed不校验场景标题/乱码，7条SOURCE_ORDER_PARTIAL及7条SCOPE_LIMITED原样保留。
已经停止全部真实调用，step-content-review.json=FAILED使验收脚本拒绝后续新request ID；
无密钥负向探测确认STOP gate，原始候选/回执不修改，不得包装成内容签收。browser PASS仅指
读回/导出忠实性，包括原坏字；刷新令牌清空/写403/数据库哈希不变，临时8001/15174服务已停。
输入/实现/原始产物指纹冻结在data/real_acceptance/segmented-long-chapter-20261107-01（ignored），
方案与结果见notes/reviews/A_SEGMENTED_REAL_ACCEPTANCE_PLAN_2026-11-07.json及同名前缀RESULT。
Python全量1375通过/16skip（1391 collected）、Web395通过/31文件、Ruff/lint/JS语法/diffcheck通过；
既有Starlette/jsdom/Node警告仍在，本轮未重跑常规模拟
浏览器11+6，不将前轮结果写成本轮。没有远端CI或Windows验收，没有正式发布。
下一步先离线修P1乱码阻挡、UNKNOWN不得自行变夜及场景标题绑定，再处理cue与显式续场元数据。
不要直接改历史证据或在这套失败实验里改prompt后重跑；任何再测另冻结有界计划。质量人工校准
仍未完成。下方“下一步真实验收”是历史阶段；当前不是token上限卡住，而是实际输出内容校验缺口。

2026-11-07 最新：长章完整段落分批已实现并本地验收，仍在未提交分支
codex/a-chapter-import-entry-20261107，基线e556017/PR #52；此前入口/逐场续跑改动保留。
ChapterAnalysisSession与Initialize/ImportText新增默认false的split_long_chapters。纯planner
paragraph-boundaries-v1不改SourceSpan，按段落及支持识别的跨段引语组分批；单段或引语组
超预算、长章引号不明拒绝。非语义切块，不承诺支持全部引号习惯；原20万字符/2000段总限额不变。
内部part ID区分单元，原章节计数不增加，新增analysis_units记录固定计划/进度；v4保存并重建
计划，generation可以为null，旧v1/v2/v3仍兼容。仅实验开启，不自动重解释旧运行或正式发布。
同章前段背景走chapter-context@v0.2-units，只纳入已接受且坐标在当前单元之前的段落；
不能作为当前证据，不自动合并同名人物。每单元必须显式分析、复核、映射及接受。
网页新增选择、当前章/段、进度、范围及当前单元原文；选项改变重建import request ID，
关闭/重开保留选项但不保留令牌，刷新后读服务端计划。异常计划/重复漏段/进度不符拒绝操作。
模拟全链路33328字符单章→7单元、97968→20单元，最大单元5048字符；全部源段有序保存、
逐单元SQLite重开、生成整本成功。不是真实模型长文保真或质量实证。新浏览器覆盖长章默认拒绝、
显式切分、复核阻挡、复用人物、刷新、生成与Word下载/OOXML内容。分段后失败续跑回归通过。
Python1348通过/16skip、Web395通过/31文件、常规浏览器11、跨章6；Ruff/lint/双构建/diffcheck
通过。修复v4 generation=null的场景进度读回，以及context无version旧fixture兼容后全量重跑。
本轮0真实模型调用，无提交推送、无远端CI/Windows验证；历史实际模型证据没有更新。
README已补步骤/界限，记录A_CHAPTER_SEGMENTATION_2026-11-07.json。下一步做有固定输入、
预算和停止条件的真实长章分段验收，再推进台词质量人工校准。单段超长/特殊引号/语义跨段
连续性仍需处理或人工核对；不可宣称无限容量、正式多章发布、模型解释可靠或高分稿可自动应用。

2026-11-07 后续：已完成实验 Runtime 逐场私有保存与显式失败续跑，本地验收通过。
仍在codex/a-chapter-import-entry-20261107（基线e556017/PR #52），连同此前入口改动均未提交推送。
每场验证后以同一命令token/revision保存内部检查点；新调用前重建并验证全部缓存前缀。
复用键绑定原文/已接受结构/格式/提示词/模型配置，配置变化或未知Provider不复用；不退旧请求额度。
10场第8场失败后重开只调用8–10场；真实子进程硬退出后第一场仍在，但RUNNING保持阻挡，
必须操作员确认旧worker停止及未知费用再恢复；旧token不能写入。失败不返回半套完整候选，
最终统一派生/校验/提交成功才导出，不自动发布。页面新增内部场数和限制说明，仍须费用及重试确认。
serve_chapter_experiment.py新增--resume-existing：只重开原启动器目录及原三个预算值，
只读预检缺库/坏计数/改预算即拒绝；不重置账本、不自动解锁或调用。分档多账本仍走原CLI。
Python1320通过/16skip、Web378通过/30文件、常规浏览器11、跨章浏览器5通过；
Ruff/lint/默认及实验开关构建/diffcheck通过。所有新增恢复测试均模拟模型，HTTP/SQLite为真实。
没有真实模型调用，没有新容量/质量实证，没有远端CI/Windows验证。既有jsdom/AntD/Node/
构建大包及Starlette弃用提醒仍在。文档README更新旧“总是全部重做”描述和操作路径；
验收记录notes/reviews/A_CHAPTER_SCENE_RESUME_2026-11-07.json。旧snapshot字段
durable_recovery_supported=false保留兼容，实验进度另用generation_progress，不代表正式自动恢复。
下一项：超长单章安全切分及更大输入验收，再做台词质量人工校准；不要无限付费刷分，
不要将未校准的模型解释当作事实，提案仍KEEP_ORIGINAL。下方“下一项逐场保存”是此前历史状态。

2026-11-07 最新：已确认用户合并PR #52，基线main为e556017，包含a655cb4/3be384f。
在新本地分支codex/a-chapter-import-entry-20261107完成常规导入页→跨章隔离工作区入口。
仍需VITE_CHAPTER_EXPERIMENT=true及独立8001实验服务；默认不显示，正式单章API/产物不变。
首次打开复制TXT/粘贴草稿，绑定当前项目并创建实验run，不上传、不调用模型。关闭保留原页
草稿及仅内存实验恢复记录，但销毁令牌；重开须重输令牌。导入请求ID随记录保留，重输令牌
不换ID。项目切换清空旧草稿/会话；TXT读取期间阻挡入口，取消后的晚响应不会覆盖手动草稿。
本地Python1289通过/16skip、Web368通过/29文件、常规浏览器11、跨章浏览器4通过；
Ruff/lint/build/diffcheck通过。跨章E2E经真实HTTP/SQLite，模型模拟，正式项目元数据使用
浏览器响应fixture；验证两章复核/人物复用/候选生成和下载、503不回退、关闭重开、令牌隔离。
没有真实模型调用、提交、推送或新PR；远端CI/Windows本轮未验证。README已写启用和恢复步骤，
验收记录notes/reviews/A_CHAPTER_IMPORT_ENTRY_2026-11-07.json。下一项是逐场持久化与失败续跑，
尚未实现；不要将入口整合说成正式多章发布、无限容量或台词质量问题全部解决。

最新发布补记：用户授权先提交并自行创建PR。实现提交a655cb4已正常推送到
origin/codex/a-mainline-real-acceptance-20261104，包含完整122文件增量；没有强推或合并main。
368份代码/配置/fixture指纹与已验收版本相同，8份冻结证据不变；本轮不重新调用模型或
重跑全套测试，不上传本地运行数据/密钥。PR尚未由本任务创建，远端CI未验证。
验收JSON的git_actions:false描述提交前状态，不要据此误判实现仍未提交；发布以本条
及git远端为准。用户下一步创建PR，之后必须针对最新提交检查Python/Web状态。

最新：容量/质量集成回归通过并形成PR材料，本轮没有运行时代码变化或真实模型调用。
本地Python1289/16skip、Web361/28文件、浏览器11+3、Ruff/compileall/pip check/lint/build/
OpenAPI无漂移/diffcheck通过。源码隔离快照排除.git/.env/data/旧node_modules，fresh npm ci后
Python1289/16skip、Web361/lint/build/实验浏览器3再次通过；Python复用已安装依赖。
本机Node25.9，远端Node24及Windows本轮未验收。npm audit high通过但有8项开发依赖moderate；
omit-dev报告0项。不要写成零漏洞或远端CI全绿，没有执行强制依赖升级。
容量三档离线读回重跑PASS，medium评分输入/已保存计划与配对dry-run通过，冻结8文件不变。
新的A_CAPACITY_QUALITY_PR_READY_2026-11-07.md汇总事实边界、复验命令与提交步骤；报告
A_CAPACITY_QUALITY_INTEGRATION_2026-11-07.json记录指纹。历史真实证据在ignored data目录，
组员拉取代码可跑模拟链路，不会自动得到真实数据库；不要上传密钥/原始运行目录。
未暂存、提交、推送或创建PR，未核对远端合并条件。下一步完整提交须用户授权，随后检查
实际CI；开发优先正式操作入口接入跨章流程，不把1.3万固定合成样例外推成长篇质量认证。
大档生成、超长拆章、逐场持久化续跑、人工质量校准仍未完成。提案继续KEEP_ORIGINAL。

最新：程序字面对照已离线接入评分/提案只读页，完成真实保存数据浏览器验收。
纯函数dialogueLiteralComparison.ts以当前结构化原文的scene_id+台词ID精确比较，不按文本猜ID；
逐字相同/变化/缺失ID/未知与说话人变化分列。来源不全或重复ID不作确定匹配；同文不同ID保留，
局部节选不推断整场遗漏。ChapterLine仅增加可选scene_id类型说明，未改传输协议或后端。
各面板仍先验证绑定报告/提案，版本或连接变化、重读失败均清掉旧结果。原文抽取准确性、
顺序、因果/语义、质量不在比较范围内，不能自动判断自由文本解释正确或把相同认作签收。
真实medium rev15：原稿4相同、提案3相同1变化，均无缺失/未知/归属变化；保留原始错误理由。
证据literal-dialogue-readback-20261107-01含逐行校验/两张字面对照截图，状态不变/写403/令牌清空PASS。
8份冻结文件SHA未变，本轮0真实模型调用，KEEP_ORIGINAL。未提交推送，临时服务已停。
Web361/28文件（新增35）、定向84、隔离浏览器3（模拟模型）、Python读回专项50通过；
lint/build/JS语法/diffcheck通过，未重跑Python全量；构建和jsdom既有提醒仍在。
详见notes/reviews/A_LITERAL_DIALOGUE_COMPARISON_2026-11-07.json。下一步汇总当前容量/质量
集成验收和待提交改动，不能把本轮功能验收写成模型解释可靠性已解决或台词质量已提升。
禁止为了原稿评分而追加刷调用、改历史报告或自动应用提案。

最新：0.1.3已做真实已知问题复测，同一原稿/保存提案两份新评审，2/4请求19305token、
无repair，已停止。预先冻结设计见A_QUALITY_013_REAL_DESIGN_2026-11-07.json；不是随机
prompt A/B、独立裁判或质量认证。数据saved-wording-assessment-013-20261107-01含浏览器证据。
旧的“提案未改写”错误本次未复现，但原稿理由又捏造“个别措辞略有差异”：4句与结构化
原文及绑定原文引号内对白完全一致。解释问题NOT_CLEARED；不将新提案五维5分视为采纳依据。
原稿四维4/人物5，双方约束PASS；原始错误/建议保留，不扩写新对白，不自动应用，KEEP_ORIGINAL。
新pair版本/引用/报告API与文件相等、网页读回/写403/令牌清空/状态不变均PASS；冻结6文件
SHA相同，临时服务已关闭。新增全5分仍待复核无应用的回归；Python专项76，Web326/26文件，
Ruff/lint/build/JS语法/diffcheck通过，本轮无Python全量重跑、无提交推送。
完整复核及方法来源见notes/reviews/A_QUALITY_013_REAL_RESULT_2026-11-07.json。
下一步做离线字面比较（原文对白→原稿/提案）作为单独事实面板，明确同句/变化/缺失/未知，
绑定实际输入并处理重复ID/缺失原文；不能用字符串一致声称语义保真，不修饰历史模型理由，
不要继续调提示词并反复付费直到取得高分。

最新：评分prompt0.1.3已区分评审器操作与候选规则，仅解释完整历史模板的操作前缀；
不能忽略其他逐字保留约束。保存输入/hash/计划不变，避免旧提案失效。报告读回使用
build_quality_report纯校验（无provider），明确支持0.1.2/0.1.3，pair须同prompt/rubric；
前端同步版本检查/显示和旧版歧义提示。理由与建议原样保留，引用正确不认证解释正确。
真实历史medium revision15的质量/提案/配对API与文件相等，浏览器读回PASS，DB及四份
输入/报告文件SHA未变；证据data/real_acceptance/quality-prompt-013-readback-20261106-01。
旧计划/提案CLI dry-run均通过。上一轮真实错误理由未改，原提案仍KEEP_ORIGINAL。
11月6日完整回归Python1289/16skip、专项117；Web325/26文件、专项48；隔离浏览器3，
Ruff/lint/build/JS语法/diffcheck均通过。11月7日补齐中断交接并复核文件SHA/服务已关闭。
0真实模型调用，未提交推送；新提示词实际遵循程度、质量提升及人工签收均未验证。
详见notes/reviews/A_QUALITY_RULE_SEPARATION_2026-11-07.json。下一步先冻结限额验证计划，
再对不变的原稿/保存提案用0.1.3做两个新评审；新目录、固定停止条件，检查已知解释错误，
不得混合新旧prompt分数配对、不反复调用争取提分、不覆盖旧记录或自动应用提案。

最新：真实medium保存候选的wording0.2提案/两份新评审/实际网页读回均完成，功能PASS，
质量提升未建立，KEEP_ORIGINAL。第1场第3句仅增加“的”和逗号，其他三句/保护片段不变。
原稿自然度/表演/节奏4，提案3；情境5→4、人物4→4，同模型单例不是通用质量结论。
提案评审错误声称“未发生改写”，理由间有矛盾，原始报告保留、提案不应用/不发布。
实际3/6HTTP、26363报告token、无repair；停止追加调用。DB仍revision15且逐字节不变。
真实浏览器验证proposal与pair全文/绑定/分项/约束优先/写403/令牌不持久化，临时服务已停。
证据data/real_acceptance/saved-wording-assessment-20261106-01/browser-readback；设计及总结
notes/reviews/A_SAVED_WORDING_REAL_DESIGN_2026-11-06.json、A_SAVED_WORDING_REAL_RESULT_2026-11-06.json。
新增Web回归：模型约束全PASS且review=false、质量分下降时仍无自动应用，不代表人工签收。
Python专项65、Web320/26文件，Ruff/lint/build/JS语法/diffcheck通过；本轮未重跑全量Python。
未提交推送。下一步离线澄清评分器操作限制与候选改写规则，补回归；注意当前质量prompt
0.1.2及chapter_quality.RULES绑定输入hash，前端也检查版本，不能简单升级导致历史包不可读。
保留版本化历史报告，不改旧证据、不立即付费重评或试改到高分。

最新：propose_saved_wording.py已接保存候选，默认dry查看binding/input hash/台词。
execute需显式SavedWordingPlan（完整binding、评分包hash、场景、精确before、wording0.2计划），
最多2HTTP/1逻辑提案，每次4096输出token，不自动评分/应用；输出前重查DB/计划/评分文件。
25专项通过，覆盖失败/并发修改/不覆盖/完整CLI→pair CLI→鉴权读回；NO_CHANGE下游0评分。
浏览器当前wording0.2夹具3通过（真HTTP/SQLite、模拟输出），最终Python1278/16skip、
Ruff/Web lint/compileall/diffcheck通过，无生产前端变更/提交推送。临时服务已关闭。
真实medium第1场第3句保守计划已离线验证：notes/fixtures/wording_plan_medium_scene1_line3_v0.2.json。
本轮0真实调用，不能声称真实改写成功。报告A_SAVED_WORDING_ENTRY_2026-11-06.json。
下一步该计划限额真实提案，NO_CHANGE停止；有修改再单独评分并浏览器读回，不扩大自动采纳。

最新：原稿/提案分别评审已接入proposal_assessment、GET /proposal、只读对照面板。
评分输入只有待评台词变化，其余原文/人物/规则/范围一致；报告绑定candidate+proposal
hash并分别验证输入/引用/rubric，拒绝交换报告或复用原稿报告。不是独立裁判或盲评，
高分不能抵消硬约束失败；不自动采纳。score_saved_proposal默认dry，显式execute上限
4HTTP/2逻辑评审，每次4096输出token；NO_CHANGE无调用，失败/并发变化不保存完整包。
本轮0真实调用，medium真实提案仍NO_CHANGE。PROPOSED与评分完整浏览器链路目前由模拟
输出验证，不声称真实改写已验收。最终Python1253/16skip、专项28、Web319、浏览器11+3，
Ruff/lint/build/diffcheck通过；新增npm e2e:chapter并接CI，Web job安装dev依赖供测试夹具。
临时服务已停，无提交推送/远端CI结果。报告A_PROPOSAL_ASSESSMENT_2026-11-06.json。
下一步为保存候选接当前wording0.2限额提案CLI，再做有明确表达缺陷的真实单句验收；
不复用合成wording0.1旧结果，不强求NO_CHANGE稿产生修改。

最新：隔离提案GET /proposal与ChapterProposalView只读对照已接入。服务重建当前候选
输入并验证整个proposal；前端复核逐行before/after/归属/运行/revision并隔离过期响应。
无提案与不建议修改分开显示；无应用按钮，修改后评审NOT_PROVIDED，原稿评分不能代用。
serve_chapter_readback支持显式--proposal-bundle。真实保存pause NO_CHANGE浏览器读回PASS，
状态不变/写403/令牌不持久化；证据dialogue-pause-proposal-20261106-01/browser-readback。
真实有修改PROPOSED尚未浏览器验收，仅单测覆盖。Python全量1224/16skip（最后1测试前），
最终专项12通过；Web306/26文件、lint/build/Ruff通过。0模型调用，临时服务已停，未提交推送。
下一步绑定修改后文本的独立评审，再验证实际有修改提案读回；禁止自动采纳或发布。

最新：wording0.2默认保持指定保护片段出现次数，显式occurrence_overrides才可减少，
严格检查次数/片段/顺序。冗余fixture现在明确许可2→1；旧0.1证据不覆盖、不重新生成。
真实anchors诊断两组原稿/否定或顺序反转稿共4例，实际4/6请求9704token、无repair，
预设PASS/FAIL全命中。顺序错稿自然度/节奏/表演仍4分，必须保留硬约束优先。
数据dialogue-anchor-diagnostic-20261106-01含可读review.txt；总结A_WORDING_GUARDRAILS_2026-11-06.json。
全量1213/16skip、专项26通过、Ruff/diffcheck通过，无前端变更/提交推送/正式产物变化。
下一步优先提案对照与约束复核的只读功能集成，不无限追加简单评分样例；无自动接受。

最新：dialogue_wording隔离措辞提案 + check_wording_trial固定合成冗余样例已跑真模型。
单行/精确before/input绑定/保护片段按顺序/其他行冻结；不应用、不产canonical。
保护片段仅机械条件，反例测试证明不等于语义正确；不能自动接受高分。pause-only未放宽。
wording-trial-20261106-01实际3/4请求5537token，隐藏版本标签、seed20261106先提案后
原稿同期评分。套话重复句缩为“先核对，再登记。不要拆文件袋。”；模型自然度/节奏
2→5，其余可评维度3→5，人物null、约束PASS。但同模型单合成样例，不是普遍提升。
报告reason有“未标人物不可评”误述（实际已标）原样留存。A_WORDING_TRIAL_2026-11-06.json。
全量1205通过/16跳过，最终专项11通过，Ruff/diffcheck通过，未提交推送/无前端变更。
下一步有意义重复/否定/顺序反例验证，不把旧真实medium报告或此样例当成广泛改写许可。

最新：5维真实建议已逐条复核，拒绝删除“核对完再登记”；只试验第1场第3句停顿。
dialogue_proposal.py + propose_saved_dialogue.py提供隔离标点提案（非通用措辞改写）：
绑定当前评分包/DB/input hash，只能单目标一条edit，词语/数字/归属/顺序冻结，
原稿不变/提案不可自动应用。空edits是有效NO_CHANGE，禁止刷调用强求修改。
真实dialogue-pause-proposal-20261106-01用1/2请求7041token，返回NO_CHANGE。版本15/
候选hash不变；无质量提升结论。全量1192/16skip（最后2测试前），最终专项16通过。
复核/预定设计/技能来源/实际结果见A_DIALOGUE_SUGGESTION_REVIEW_2026-11-06.json。
下一步固定有明确表达缺陷的样例后再扩措辞提案与同期盲评；旧评分不是同期对照，
不要对同一正常原稿反复改写争取加分。未提交推送、无人工签收、无前端变更。

最新真实读回：saved-quality-20261106-01中有实际medium第1场评分包（rev15绑定），
本轮独立2请求用1，总9486token无repair。其余5场未评分；不重用旧诊断报告冒充。
score_saved_chapter.py默认dry-run，只读DB、单场、显式--execute与新隔离输出目录。
check-chapter-quality-readback.mjs已用真实包验证网页部分覆盖、理由建议一致、状态不变、
写403、令牌不持久化，截图/result在该目录browser-readback。临时服务已停。
模型硬约束全PASS、4–5分，但建议精简“核对完再登记”有丢顺序信息风险，不自动采用。
下一步做真实建议保真复核，再设计受控改写，不急于批量评分。全量1177/16skip（最后
dry-run测试前），Ruff/Web lint通过，未提交推送。详见A_SAVED_QUALITY_READBACK_2026-11-06.json。

最新：ChapterQualityView只读面板已挂到实验候选下方，点击读取才发/quality GET。
运行/原文/revision/产物/场景/引用/版本及安全标记在浏览器再验证；哈希重建靠后端。
硬约束先展示，不合成总分，不自动应用建议；未读/未评分/部分评分分开。state或连接
变更/卸载取消请求，旧响应隔离；重新读取失败不保留旧评分。Web295通过/25文件，
lint/build通过，实验Playwright2通过，后端专项31通过。本轮0真实模型请求。
浏览器E2E真实HTTP/SQLite（FakeProvider）验证未评分读取不改状态/不多调用模型；
有报告展示和过期响应由单测覆盖。下一步真实候选限预算评分并浏览器读回。
medium六场仍未评分，不可把固定diagnostic样例当作真实candidate的评分。未提交推送。

最新：chapter_quality实现保存候选报告只读绑定校验，实验API新增GET /quality，
工厂quality_bundle深拷贝；serve_chapter_readback --quality-bundle显式读取JSON。
无报告NOT_ASSESSED、部分PARTIALLY_ASSESSED；严格比对当前存储revision/source/candidate
及每场输入、rubric、prompt、引用、派生标记。无网络模型调用/无写入/无自动应用。
真实medium仍revision15，6场无评分（正确返回未评分），数据库逐字节未变。
全量1172通过/16跳过，随后新增2用例，最终专项16通过。未改前端、未提交推送。
下一步实现实验页面只读评分面板（约束优先、旧响应隔离），再真实候选限预算评分。
当前没有实际候选评分包，不能把diagnostic样例套用到medium候选。

最新：重复遗漏唯一未完成样例已单独补验（2请求新额度用1，2616token），原输入ID/
预期不变，FAIL命中；旧预算不重置。complex累计9请求跨轮得到6样例有效报告，不是
一次全通过。该样例仍有高分/保持现状建议与遗漏FAIL矛盾，禁止自动建议应用。
新增read_dialogue_diagnostic可读文本，绑定/引用检查后显示硬约束优先、原文与人物
依据、无依据评分及未审建议；两份review-with-context.txt见汇总
A_DIALOGUE_REPEAT_SUPPLEMENT_2026-11-06.json。未接生产页面/未校准审美/未改剧本。
下一步只读评分展示接入保存候选及复核。未提交推送。

最新complex诊断：3独立场景×2版本，累计8/8请求19794token。前两请求无效（第二次
明确缺character_consistency键），0.1.2补“不省略、填null”后5报告有效；第6样例需
JSON修复却预算耗尽，修复未发HTTP，不能声称6/6通过。数据dialogue-complex-20261106-
01/02/03；汇总A_DIALOGUE_COMPLEX_DIAGNOSTIC_2026-11-06.json。5份有效报告预设项匹配，
人物一致性均null，有意义重复建议保留，但虚构号码表演建议仍不安全，不自动应用。
新增拒绝报告留存/静态错误码、同输入rubric预期共享预算（仅允许prompt版本变化）。
全量1155/16skip后补安全错误码helper，专项46通过。未提交推送。下一步补剩余样例
需明确新预算，不自动循环；可读评分和建议保真审阅优先于自动改写。

最新scope复测：dialogue-diagnostic-20261106-02，prompt0.1.1，4请求/9148token；
原4样例预设检查均匹配，遗漏由UNCERTAIN变FAIL。但审阅发现2份缺人物依据仍给3分，
错误意图样例建议可能传播错误，规则项有不一致。不要报“评分校准完成”。报告
A_DIALOGUE_SCOPE_RETEST_2026-11-06.json。新report记录prompt/scope，显式
unassessable_dimensions产生unsupported_score_dimensions并强制复核，原分保留；
suggestions_actionable=false，未自动改写。新字段离线专项42通过，未真实重测。
下一步多独立复杂场景/建议保真检查，暂不把模型分数作为改写自动门禁。未提交推送。

最新台词评分：新增check_dialogue_calibration默认dry-run，4预设变体、隐藏标签，
8请求上限实际4次/8908token。意图反转和说话人互换FAIL正确，遗漏关键句UNCERTAIN
与预期FAIL不符；模型怀疑局部节选。原结果在dialogue-diagnostic-20261106-01保留。
已增加evaluation_scope FULL_SCENE/EXCERPT及prompt0.1.1澄清，专项39通过，尚未真实
复测新prompt。此前全量1148/16skip。A_DIALOGUE_DIAGNOSTIC_2026-11-06.json。
下一步固定预算复测范围澄清，再多独立场景/人工偏好；不宣称评分校准已完成，不自动
改写/发布。现有保存候选及容量预算未动，新增诊断单独预算。未提交推送。

最新：medium真实候选浏览器读回和导出已验收（6场景/2角色本，revision15），3份
DOCX内容/来源/警告及完整JSON核验通过，刷新令牌重新输入、写请求403、版本不变。
零新模型调用；服务已关。A_CAPACITY_MEDIUM_READBACK_2026-11-06.json，下载在
capacity-ladder-20261106-01/medium-browser-readback。新增inspect_capacity_quality
只读绑定真实6场24句评分输入；尚未模型评分/校准/改写。Web277、Python专项39通过，
Windows Word排版仍未验证。下一步复杂文本与评分校准；不重跑已成功容量样例。

最新：medium显式8192输出额度重试成功，revision15保存6场景/2角色本、24句台词匹配。
7新请求含第4场QUOTE纠正，全部stop，76020报告token；累计22/24。第一场4169输出
token。原失败未覆盖，见A_CAPACITY_MEDIUM_RETRY_2026-11-06.json。分析仍4096，新增
生成8请求子预算并受原24请求约束，不重置旧账本。5个压缩块各引用23段，字面oracle
仍REVIEW_REQUIRED（23/138标记），agent认为重复动作压缩可接受但不是人工签收。
1141测试通过/16跳过，Ruff/diffcheck通过。未正式发布或提交。下一步中档阅读导出
验收、复杂文本及评分校准；勿重跑已成功候选或把历史失败当最新状态。

最新medium：13006字符6章分析/显式接受完成，24句台词匹配；第5章局部人物ID颠倒，
已显式交叉映射。生成第3场输出4096 token、finish_reason=length失败；前2场成功但
无部分候选保存发布，revision14读回NO_COMPLETE_CANDIDATE。累计15/24请求，未提高
预算或重试。新增VS1B_OUTPUT_TRUNCATED用于未来调用，原始证据保留旧通用错误码。
报告A_CAPACITY_MEDIUM_GENERATION_2026-11-06.json。下一步解决分阶段输出预算，不能
宣称中档完整生成通过，也不要取消生产限制；当前重试重新生成所有场景。下方为历史。

最新small整篇生成：3278字符两章→2场景/2角色本，revision6读回；总6请求/42127
报告token，本轮新增4。ADAPT输出1259/3452<4096，均stop无repair。8句台词全部正确。
第一章将17登记压缩为1至17项，17段证据齐全、关键动作保留；第二章逐条保留。
字面oracle仍REVIEW_REQUIRED（17/34标记），agent按允许压缩规则复核可接受，不伪装
自动通过或用户签收。报告A_CAPACITY_SMALL_GENERATION_2026-11-06.json。下一步中档
受限验证，勿重跑small刷结果；生产限制未变，未提交推送。

最新容量阶段：check_capacity_ladder构造3278/13006/32353字符的2/6/12章压力样例，
实验参数验证/SQLite全量读回通过。最小档仅第一章1638字符真实分析通过，2请求/
9172token，四句台词oracle通过；还未签收、未生成。中/大档仅离线验证，不能宣称
3万字生成已通过。正式12000汉字/单章限制未变，超长单章仍不拆分。报告见
A_CAPACITY_LADDER_2026-11-06.json，数据capacity-ladder-20261106-01。
下一步先完成small第二章及整篇生成的输出预算验收，再扩大；不要自动重跑首章。

最新：两章真实模型端到端工程验收通过，原run:real-smoke续跑至revision6，真实
deepseek-chat累计6请求/18250报告token（本轮新4），无repair。agent检查后显式映射，
2场景/2角色本保存读回；2warning+2info原样保留。只读浏览器导出剧本及两个角色本
Word和完整JSON通过，临时服务已关。报告A_TWO_CHAPTER_REAL_ACCEPTANCE_2026-11-06.json。
原文仅157字符，不代表长文容量；无用户内容签收/Windows排版/正式发布。专项23测试
通过，未提交推送。下一步阶梯式容量验收，然后评分校准；不要重复调用短样例刷结果。

最新：候选可读剧本/角色本/报告和原生Word、完整JSON下载已接。候选专用导出不
借用生产COMPLETED状态，所有导出保留未发布声明和来源/警告。真实浏览器固定
Provider链路覆盖刷新读回、两种Word范围和JSON实际下载，调用数保持6。10项新增
工具测试覆盖无效结果拒绝及OOXML内容。默认/实验build、lint通过。未调用付费模型，
未提交推送；Windows Word排版未验收。下一步按原顺序做两章真实模型端到端验收。
最终本轮Web277通过、浏览器2通过；默认/实验build、lint、diffcheck通过。

最新2026-11-06：generate已接命令/HTTP/页面，全部章节接受才可生成；成功候选以
checkpoint v3和命令回执原子保存，GET generation_result读回，恢复时重验场景/来源/
角色本/报告。失败无部分候选，取消保存，重试须显式，成功不重复生成。提交失败
回滚候选保留claim，测试已覆盖；兼容旧checkpoint。实验页面仍JSON展示，未发布。
验证Python全量1114/16 skipped，后增回滚用例生成专项10通过；Web267、浏览器2
（包含两章生成及刷新读回）、build/Ruff/diffcheck通过。无新增付费调用，未提交推送。
下一步：可读剧本/角色本/报告与导出，之后真实两章闭环；不要直接跳到长文或评分。

2026-11-06：已通过实验HTTP契约调用真实deepseek-chat分析自编两章样例的第一章，
2请求/4609服务报告token，无repair；保存后新store读回及幂等重放零追加调用通过。
证据data/real_acceptance/chapter-real-model-20261106-01。WAITING_REVIEW但无待审ID，
仍待人物映射/签收，不自动批准。新增bounded_llm持久请求预算、真实服务启动器及
独立真实检查CLI；默认dry-run，服务loopback且需独立令牌，密钥不打印不提交。
后续：生成候选的持久化/读取及命令API/UI，然后两章真实闭环和评分校准；尚未完成。
不把下方fake测试历史误读为当前仍未接真实模型，也不把这次短样例当容量验收。
本轮Python全量1105 passed /16 skipped，新增11测试；Ruff/diffcheck通过。
前端未改，未重跑Web和浏览器；全部工作仍在本地未提交。

2026-11-05 可写实验工作台已接：显式模型费用确认、失败retry、结构/别名/台词复核、
说话人改派、逐人物映射；无默认同名合并、无自动下一章、未审项阻挡接受。并行读取
状态/诊断要求同版本无占用；不确定响应清掉快照要求重读。GET附原文供核对。
真实HTTP/SQLite浏览器两章验收已跑通，模型为fake、无真实付费调用；新增独立
playwright.chapter.config.ts/test-only后端。仍未接生成发布，未提交推送。
验收：Python1094/16 skipped、Web266、真实HTTP/SQLite浏览器2、默认关闭回归11，
Ruff/lint/build/compileall/diffcheck通过；模型fixture，非真实容量/质量验证。

2026-11-05 按新顺序收敛：统一回归/文档纠错后，开始多章可操作流程。新增严格预算/
候选源产物绑定检查及6项边界测试（非法原文 ID 原本已由领域模型拒绝）。新增实验
source-text 导入与页面粘贴导入，复用 parse_text，无模型调用；显式保存、摘要回填、
超限拒绝、不覆盖已有运行。同页网络不确定重试保留请求 ID，刷新后需核对。
尚无分析复核生成的操作 UI，未完成真实容量/评分校准。全批未提交推送，PR未创建。
Python1094 passed /16 skipped；下一步接分析/人物映射/复核交互，再接结果保存读取。
本轮Web257、实验开启浏览器11通过；默认/实验构建、lint/Ruff/compileall/pipcheck/
diffcheck通过。浏览器实验接口为模拟响应；验收报告latest_consolidation已追加证据。

2026-11-05 实验前端只读诊断页已补，VITE_CHAPTER_EXPERIMENT=true 进程环境启用，
/chapter-experiment，开发代理到127.0.0.1:8001，默认隐藏。令牌仅内存，手动读取/
清除，不重试/轮询；响应绑定项目/运行/原文，明确分析完成不是生成成功。
目前没有初始化/分析/复核写操作 UI，下一步可写实验工作台；不要称前端已完整闭环。
无真实模型调用，未启动服务，未提交推送。
验收：Web254通过，原有E2E10通过，lint及默认/实验开启构建通过。实验页仅组件
与模拟fetch测试，尚无真实实验后端浏览器联调；Python本轮未重跑。

2026-11-05 独立实验 HTTP 工厂已补：apps/api/chapter_experiment.py，默认关闭、不挂
生产 main，需显式 store/token/provider。初始化/读取/诊断/分析复核命令可用，严格
校验参数，200 也需检查 status；没有生成/发布/人工恢复 HTTP，未接前端/后台任务。
共享令牌仅用于可信本机实验，不是多租户鉴权；生产 OpenAPI/上传限制不改。
无真实模型调用或服务启动，全批未提交。全量Python1084/16 skipped后，追加两章
逐步重建 app/store 测试，接口12项通过；不是实际进程重启，模型为 fake。Ruff/
compileall/diff check通过；Web未重跑。下一步实验前端适配，真实容量/评分仍未校准。

2026-11-05 新增占用只读诊断与受约束恢复。CLI 使用 SQLite mode=ro，不创建数据库/
修改表，不输出原文/token。recover_interrupted 需最新诊断指纹、操作员与原因及两项
严格人工确认；不验证 worker 是否已停，不可直接开 HTTP。恢复只保留最后检查点并
递增版本、原请求 INTERRUPTED、旧 token 失效；无模型调用或自动重试。
测试覆盖迟到 worker、旧诊断、幂等重放、事务失败回滚、只读 CLI。未动真实运行，
未提交推送。下一步评估实验 API 隔离和错误契约，不解除生产多章限制。
验收：新增13项，Python 1073 passed / 16 skipped（49.07s），Ruff/compileall/diff
check 通过。1条既有弃用警告，未重跑 Web，无真实模型调用。

2026-11-05 ChapterRuntime 命令互斥/自动保存已接实验 store。命令执行前 durable claim，
完成事务原子写检查点+结果；同请求同参数重放历史结果，不重调模型。执行中其他
命令及直接 save 拒绝；取消保存，硬退出/未知异常/提交失败保留占用，绝不自动抢占。
尚无人工解除入口，下一步先做只读诊断及受约束恢复，不要直接开生产 HTTP。
没有模型恰好一次承诺；未改生产流程，未提交推送、无真实调用。
验收：新增9项，Python 1060 passed / 16 skipped（40.89s），Ruff/compileall/diff
check 通过；未重跑 Web。事务故障注入验证检查点/结果共同回滚，不隐式重调。

2026-11-05 待复核恢复已补：checkpoint v2 保存复核前候选与决定回执，恢复重放现有
结构/台词复核函数并逐项比对，未确认内容仍阻挡接受。归属失败保持显式 retry，
恢复不调用模型，重试不重新抽取；兼容 v1 章节边界。运行中和生成仍不支持保存。
接 API 前先补运行互斥/自动保存事务边界，不能用保存 CAS 代替执行锁。未接生产
数据库/API/页面，无真实模型调用，全批未提交推送。
验收：新增11项，保存恢复共20项；Python 1051 passed / 16 skipped（42.01s），
Ruff/compileall/diff check 通过；未重跑 Web。并发 CAS 与数据库损坏拒绝均有测试。

2026-11-05 新增可选章节边界 checkpoint + 独立 SQLite ChapterCheckpointStore。
重建已接受身份映射、保存复核/失败/上下文回执，CAS 防过期写入、请求 ID 对保存去重。
仅初始/已确认边界/无候选分析失败可恢复；运行中、未完成复核及生成阶段拒绝保存。
下一步优先扩展待复核状态安全恢复，再接 API；不要把保存去重当作模型恰好一次执行。
未接生产数据库/页面，未发布产物，无真实模型调用，全批仍未提交推送。
本轮 Python 1040 passed / 16 skipped（新增9项保存恢复测试），Ruff/diff check 通过；
未重跑 Web。已有 Starlette/AnyIO 弃用警告不影响测试通过。

2026-11-05 新增有界前章原文背景：chapter_context.py 已接实验 ChapterAnalysisSession
的后章抽取/归属及复核继续；<=4000 JSON 字符、整段省略计数、前章引用不得充当
本章证据、拒绝未来章节。11 项新测试通过，无真实模型调用。复合 prompt 版本及
context hash 在 context_receipts，基础 VS1A trace 不单独代表实际上下文版本。
最终 Python 1031 passed / 16 skipped，Ruff/compileall/pip check 通过，未重跑 Web。
原有阶段验收报告保留历史；生产 API/持久化/页面未接，新增代码全批仍本地未提交。

2026-11-05 独立验收通过（仅实验性基础范围）：重新跑 Python 1020/16 skipped、
Web 246、e2e 10（35.1s）及其他 CI 本地检查；无新增阻断问题、未改实现。
阶段报告 acceptance_recheck 已记录 SHA256。可准备基础能力 PR，不代表生产
多章/真实质量提升已完成。全批仍未提交推送、未检查最新远端 CI。

2026-11-05 连续阶段已贯通：章节分析/结构及台词复核 → 项目人物显式映射 → 全局
场景/台词 ID → 多场生成/角色本/校验候选 → 实际输出的只读评分输入。新增
chapter_analysis.py（实验性内存协调器）及 25 项测试。评分适配器绑定当前场景
原文和实际生成文本，不改写、不发布。全量 Python 1020/16 skipped、Web 246、
e2e 10，其他 CI 对应本地检查通过。当前全批未提交，未调用真实模型。
下一步跨章剧情上下文、持久化/API；不要把内存失败重试当作重启恢复，也不要
把两章 fake Provider 测试当真实大容量或质量提升。README 与阶段 JSON 已同步。

2026-11-05 只读评分核心：新增 packages/agent/dialogue_quality.py，17 项离线测试
验证评分结构、精确引用、输入/rubric 绑定、缺证据 null、保真阻挡和失败传播。
无 API/UI/持久化集成，无真实评分调用，无自动改写。rubric 仍未人工校准。
容量下一步不能直接逐章循环 VS1A：人物 ID 每次从 1 编号，需要项目级人物登记
及显式跨章映射；同名不等于同人。全量 Python 995 passed / 16 skipped，Ruff
通过。仍在当前分支本地，未提交新增两批修改，未重跑 Web。

2026-11-05 用户已批准容量/台词质量新阶段，由 A/Codex 开发，组员做独立评测。
已新增离线 inspect_source_capacity.py 和 dialogue_quality_rubric_v0.1.json；容量
定向 5 tests passed。预检保留段落 ID、不截断，评分规则仅草案，均未接生产链路。
默认上传 12000 汉字且 runtime 单章；不能仅提高上限。下一步跨章身份与顺序编排，
再接只读评分器；默认不改写台词，未启用真实模型批量试验。详见 project_state 顶部。

2026-11-04 CI 修复：用户日志的 Python 7 fail（CLI scripts 导入依赖 PYTHONPATH）
及 Web 2 fail（旧 .doc 选项/旧空态文案）均已定位并修复。现在入口自行定位仓库根，
子进程测试清除 PYTHONPATH；浏览器检查真实剧本/角色本 DOCX 正文及元数据。
最终无 PYTHONPATH 的 Python 全量 973/16 skipped、Web 单测 246、CI 模式 e2e 10
全部通过；OpenAPI 无差异、lint/build/Ruff/compileall/pip check/audit high 门槛通过。
18 moderate 依赖告警仍在，不为此次失败根因。远端 CI 未确认，不据本地结果自动合并。

最新发布状态（2026-11-04）：693c0c9 已提交并通过 SSH 推送至
origin/codex/a-mainline-real-acceptance-20261104，未合并。下方未提交描述为历史。
gh 未登录，GitHub 连接器返回 authurlord，正式仓库读取 404，自动创建 PR/检查 CI
受阻。创建链接及下一步在 project_state.md 顶部；不要误报 PR 已创建或 CI 已通过。
本轮只发布已验收修改，未增加模型调用。

提交前复审完成（2026-11-04）：评测器已拒绝同运行旧状态快照和复核后场景/角色
变更。新增 5 个反例，最新全量 973 passed / 16 skipped，定向 68 passed；
Ruff、Web lint/build、历史 11/11、四场/别名真实保存结果均通过。
本轮无模型调用，历史证据不改。详见 reviews/A_PRECOMMIT_REVIEW_2026-11-04.json，
内含按仓库 PR 模板整理的草案。本地修改尚未提交/推送，下一步发布分支并验证 CI，
不要把本地回归写成远端检查通过；无需继续重复抽样凑低置信度触发。

结构复核最新验收（2026-11-04，优先于下文）：shared_shopkeeper 真实模型别名
冲突 → 固定作者归属选择 → continue 台词分析 → resume 生成 → 浏览器读回/Word
已通过。保存决定零模型调用、原文及置信度保留，未重新 EXTRACT。首次连接失败
保留；恢复后只重试一次。uncertain_hour 时段 UNKNOWN、scene confidence=0.9，
未触发低置信度确认，明确保留覆盖缺口，不应继续随机重跑以凑低分样本。
新增结构验收 CLI 和分阶段离线评测；968 Python passed / 16 skipped，lint/build/
Ruff 及历史基线通过。证据 reviews/A_STRUCTURE_REVIEW_REAL_ACCEPTANCE_2026-11-04.json。
当前两批变更均在 codex/a-mainline-real-acceptance-20261104 本地，尚未提交推送。
下一步是审阅本批差异并按用户指示提交；低置信度真实触发可作为后续覆盖，不自动
扩张未知实体合并、局部重写或演示包装。不要把模型未触发当成确认接口失败。

最新批次（2026-11-04）：分支 codex/a-mainline-real-acceptance-20261104 已完成
新鲜双场真实生成、UNKNOWN 台词复核及 3029 汉字四场真实生成/浏览器验收。
结构提示词升至 v0.1.4：区分说话人歧义与实体歧义，明确同地连续动作及离场收尾
不拆场。保留 v0.1.1 的歧义前置阻挡、长章 v0.1.2 的 9 场和 v0.1.3 的 5 场失败。
最终四场的对白、两本角色本、关键情节和原文顺序检查通过，4 WARNING/4 INFO 保留。
未改 schema、门禁或自动合并场景；新增样例单独登记，不扩大历史 11 样本基线分母。
真实结构级别名/低置信度确认尚未覆盖，不能用本次台词复核替代其验收。
Python 961/16 skipped，最后定向 161 passed；Ruff/lint/build 和历史基线通过。
此批尚未提交推送。下一步审阅该批变更，再补真实结构复核覆盖；不重复抽样选优。
完整记录：reviews/A_MAINLINE_REAL_ACCEPTANCE_2026-11-04.json。

### 主线同步及新阶段（2026-11-04，优先于下文历史 next action）

PR #50 已合并到 main（5874800），包含 0cbef18。结构复核、项目重入、原生 Word
及固定样本评测均在主线；此前“未合并”描述为历史状态。用户已查看优化版 Word
截图，基础显示正常；打印分页未实测。独立人工内容签收不作为 PR 硬门槛。
按用户批准顺序推进：最新主线真实上传链路验收 → 约 3000–5000 汉字、4–6 场
单章节原创样例 → 依据真实失败决定补缺。演示包装仍延期，不默认开发多章节、
局部重写或自动恢复。新分支 codex/a-mainline-real-acceptance-20261104。
固定输入与 oracle 先于模型调用，保留所有失败；未触发歧义不得计为真实复核通过。

### 当前执行顺序调整（用户决定，2026-11-03，覆盖下文旧 next action）

期末尚早，先补功能，演示与素材包装延期。顺序：项目状态与结果重入 → 最小角色/别名
复核闭环 → 失败提示与导出范围 → 固定样本质量评测；演示彩排不作为近期任务。
仍不扩展多章节记忆、生产级自动恢复。当前本地已实现项目列表从最新自有 checkpoint
投影状态并返回 latest_run_id；前端恢复精确运行 URL，成功进入剧本、其他运行进入结构，
失败打开状态抽屉，并增加返回项目首页入口。损坏或跨项目 checkpoint 不回退旧成功。
不变更数据库，不调用模型；OpenAPI 类型同步生成。项目重入已通过 Linux Chromium
真实已保存双场结果只读验收（首页无 run URL → 剧本 → 刷新 → 首页重新进入，角色本与
导出回归）；0 Provider、仅 GET，服务已关闭。证据目录 browser-readback-0DQHGT。
角色/别名复核已开始底层实现：structure_review.py 保留原始候选/证据、版本和内容指纹；
显式别名归属决定重新规范化场景 cast，保持 ID/置信度，保留其他待审原因。VS1A 新增
可选 pause_structure_review，在结构待审时停止于首个模型调用并返回独立快照。
后续增量已接入生产 analysis_runner：暂停后将私有快照与规范结构、checkpoint 一起发布。
新 structure-review GET/accept/continue 接口支持版本检查、幂等回执、CAS 和显式继续台词分析。
前端已支持别名候选选择、低置信度确认、原文、刷新恢复与继续操作；两条真实 API/存储加
fake Provider 的 Chromium 流程已通过到最终剧本/角色本/报告。未调用真实模型。
未知实体、新增角色、规范名合并仍阻挡。阶段顺序不可绕过；继续台词分析不重新 EXTRACT。
原生 DOCX 已接入剧本/角色本下载，按需加载；保留门禁及强制来源说明，异步期间
切换运行不下载旧文件。固定样本离线入口 scripts/evaluate_fixed_samples.py 已实现，
显式指定历史目录，验证原文/oracle 哈希，保留失败和缺失项，不自动选优。
固定样本评测现为分析 + 生成复评：初始分析通过但生成失败不再计作完整 PASS，
同一运行的复制目录拒绝重复计数；输入文件 SHA 和评测后未改动检查始终记录。
30 次历史尝试已全部复评并保留失败；明确选定的 11 个样本基线全部通过，其中浏览器
旧格式使用独立新只读快照，原始库和文件未改动；这不构成当前代码的新模型验收。
A Agent 的逐项内容阅读已保存；人工语义质量签收、Windows Office 排版尚未验收。
详见 reviews/A_FIXED_SAMPLE_{EVALUATION,BASELINE,CONTENT_REVIEW}_2026-11-03.json，
以及 notes/fixtures/fixed_sample_{runs,baseline}_20261103.json 的明确选择清单。
完整历史清单返回退出码 1 是保留历史失败的预期，不能改成只挑成功或回写旧记录。
本批 Python 960 passed / 16 skipped，评测专项 23 项；Ruff/diff check 通过。
所有复评输入及浏览器原始库/文件在测试后再次核对哈希一致；无 Web 改动，不重复前批浏览器测试。
演示包装继续延期。
本批 Web 244 项通过；完整 Python、Ruff、lint/build 通过。开发版与生产构建各 2 条
Chromium 流程通过，均实际下载并解包剧本/角色本 DOCX。详情见
reviews/A_NATIVE_DOCX_FIXED_EVALUATION_2026-11-03.json；0 真实模型调用。
当前修改尚未合并 main；底层批次见 reviews/A_PROJECT_REENTRY_STRUCTURE_REVIEW_FOUNDATION_2026-11-03.json，
当前完整闭环见 reviews/A_STRUCTURE_REVIEW_RUNTIME_2026-11-03.json（937 Python / 239 Web，
2 Chromium 测试；真实 API/存储 + fake Provider，零真实模型调用）。

### 当前目标调整：期末课程展示优先（用户决定，2026-11-03）

目标不是生产级产品。暂停私有候选 journal、断点续跑、自动恢复等深化工作；此前设计
保留为历史/后续拓展，不能继续作为默认 next action。保留已有复核与安全发布门禁。
当前推进展示闭环、明确可用功能、演示样例、前端包装、导出与组员操作材料。

第一轮：新增首页流程介绍、全局展示指南、导入页双场原创样例；移除主操作区未实现的
局部重写/合并拆分/真实模式删除入口，能力缺口在指南明示。修复前端残留 300 字拦截，
短样例可以提交，后端大小限制不变。样例仅填文本，不调用模型或伪造输出；前端资源
与已冻结原文有一致性测试。README 已补主备演示流程、PPT 要点和三种数据来源说明。
浏览器发现项目列表状态仍可能显示草稿，且已有产物的再次进入依赖保存的 run 链接；
这是下一轮应优先补的展示可用性问题，不要把它当作已解决。
下一步：完善“从首页找回已生成结果”的入口，再整理可转交组员的预生成结果/素材包，
最后在 Windows 答辩电脑整体验收；不要回到生产级持久化开发。
本轮 Python 905 passed / 16 skipped，Web 226 passed / 17 files，lint/build/Ruff/diff
check 通过。Linux Chromium 只读预演通过（零模型/业务写调用），稳定截图已检查，临时
服务器已停。记录见 reviews/A_COURSE_PRESENTATION_PACKAGING_2026-11-03.json。

### 最新：12 场长输入边界与断点方案（2026-11-03）

新增 tests/integration/test_long_multi_scene_chain.py：10512 汉字、24 段、12 场、
24 条重复台词、2 个全局角色；真实上传/HTTP/SQLite/文件，fake Provider。
8 场景覆盖成功、中/末场失败、末场归属失败/复核/取消、聚合失败和最终文件发布失败。
逐场输入不泄漏、不截断，源序不受 raw 数组逆序/房间10字符串排序影响，失败无半套产物。
所有测试通过，未发现需改动生产逻辑的问题；不能充当长文本真实模型质量或性能验收。
细节见 reviews/A_LONG_MULTI_SCENE_BOUNDARY_2026-11-03.json。
已选定后续方向：私有已验证候选 journal，未来显式创建带来源的新运行；保留旧失败运行。
方案见 contracts/durable_scene_resume_design_v0.1.json，**尚未实现**。下一实现批次仅做
私有候选持久化/崩溃边界，暂不开放续跑 API，不自动重试，不合并 main。
本轮全量 Python 904 passed / 16 skipped，Ruff/diff check 通过；仅既有 Starlette
弃用警告。Web 未改未重跑，无真实模型调用，远端 CI 未核验。

### 最新：逐场进度与孤立运行显式收尾（2026-11-03）

每场 VERIFY 后 CAS 推进 checkpoint 的 progress，再推进任务自有 claim；两场示例
首场 65%、全场 95%、统一发布才 100%。失败/取消保留已完成进度，没有中间产物指针。
新增 scripts/close_interrupted_run.py：默认只读，写入需确认所有拥有者进程已停止，
以及精确 checkpoint SHA256；只将合格 ADAPT/RUNNING 终止为 FAILED，不调用模型、
不清文件、不重试。旧工作进程晚返回也不能覆盖操作者收尾或发布旧候选。
操作步骤和边界见 contracts/interrupted_run_operations_v0.1.json。仅测试库模拟恢复，
没有对历史/真实运行执行恢复写入。它不是自动检测死进程，也不是从下一场断点续跑；
场景候选仍只在内存中。无共享 schema/OpenAPI 变化，不合并 main。
最终 Python 896 passed / 16 skipped，Ruff/compileall/diff check 通过；仅既有 Starlette
弃用警告。本轮 Web 未改未重跑，远端 CI 未核验。下一步扩充多场长输入与失败边界，
再评估中间候选持久化方案，不能以 percentage 当作可续跑 checkpoint。

### 最新：首个双场真实模型与浏览器只读验收（2026-11-03）

冻结提交 d9c4683，原创 archive_courtyard（档案室 DAY→庭院 NIGHT）；一次 analyze
三次逻辑调用、一次 resume 两次逻辑调用，零 repair，合计记录 15078 tokens。
4 条台词、18 个剧本块、2 本各覆盖两场的全局角色本、1 份 passing 报告。
重复“我记住了。”分别归苏晚/林澈，ID 独立；保留 2 WARNING + 2 INFO，未淡化覆盖边界。
新增逐场 oracle 和 Linux Chromium 只读测试：双场切换/刷新/完整 JSON 导出/角色本
通过，GET only、零 Provider；临时服务器已停。细节与本地证据 SHA 见
reviews/A_MULTI_SCENE_REAL_ACCEPTANCE_2026-11-03.json。
这不是自然长篇泛化或 Windows 多场验收；纯说话提示仍有冗余 ACTION。下一步优先
明确长运行的逐场进度与孤立 RUNNING 恢复策略，再扩充长章/多场失败边界。
不重跑选优，不合并 main，不把本地通过写成远端 CI 通过。
最终 Python 883 passed / 16 skipped；Web 224 passed / 16 files；Ruff、Web lint、
TypeScript/Vite build、compileall、diff check 均通过。现有 Starlette/AntD 与大包警告保留。

### 最新：多场景真实上传入口接通（2026-11-03）

analysis_runner 不再限制单场景，仍限制单章节；独立的 reject_structure_review
在逐场归属前拒绝结构级复核。原 normalization 继续要求段落完整覆盖且不重叠。
真实 HTTP/SQLite/文件 + fake Provider 覆盖双场成功、跨场重复台词独立 ID、
共享角色、后场复核阻挡整批、后场归属失败不发布结构、后场改编失败不发布结果。
上传链路揭示并修复发布器的源文件路径错误：保留 v001_ 前缀，不能固定 spans.json。
真实模型和多场景浏览器验收尚未执行；下一步先冻结双场样例/预期再做有界调用。
无共享 schema/OpenAPI 变更，不合并 main。
最终 Python 876 passed / 16 skipped；Ruff、compileall、diff check 通过，只有既有
Starlette 弃用警告。Web 未改未重跑，远端 CI 未核验。

### 最新：多场景 resume 后台接线（2026-11-03）

严格多场景预检→逐场执行→统一发布已接生产 resume。每场前核对 claim，失效则
不再调用后场；首/后场失败不发布，取消安全收尾，失败只存受控 ID/代码/调用数。
7 项真实 HTTP/SQLite/文件 + fake Provider 测试；无真实模型调用。
仅整批 claim 和粗粒度进度，无逐场持久 checkpoint。孤立 RUNNING 禁止重复 resume，
但没有强杀恢复功能。analysis_runner 仍 single_scene_only=True，上传整章未打通。
下一步审计/接通多场景分析，再做浏览器与有界真实模型验收；不能把 seeded 结构
HTTP 测试当成真实上传链路。单场景行为仍保留，不合并 main。
最终 Python 869/16 skipped，Ruff/compileall/diff check 通过；仅既有 Starlette
弃用警告，Web 未改未重跑、远端 CI 未核验。

### 最新：严格多场景原子发布边界（2026-11-03）

新增存储入口重读精确结构/源文、校验 claim/项目/格式/全场覆盖，逐场重做
normalization，重新派生全局角色本并核对完整报告。内存候选不再直接可信。
复用原单场景原子写入器：测试覆盖新 Session 读回、篡改拒绝、文件/commit/CAS
失败回滚及已有版本文件保护。旧单场景入口保留原契约校验，生产 HTTP 未切多场景。
下一步是 claim/progress/中断策略与后台入口，而不是现在宣称全章可运行；
强杀可能遗留未引用文件，未承诺跨 DB/文件系统分布式事务。
本轮新增 15 项存储测试；Python 862/16 skipped、Ruff/compileall/diff check 通过；
无真实模型调用、Web 未重跑、远端 CI 未核验，不合并 main。

### 最新：多场景离线编排（2026-11-03）

execute_multi_scene 已复用单场景执行器顺序生成，全部通过才聚合剧本并重新派生
跨场景角色本，再做全局校验。失败只留 ID/代码/调用数，不暴露部分候选；
后场 pending 阻挡零调用，输入在 await 前快照化，取消传播，每场修复预算独立。
新增 10 项 fake Provider 测试；没有真实模型调用，没有持久化/HTTP 切换。
下一步 progress/claim 适配与严格聚合发布契约，离线 dataclass 不可直接作为入库请求；
生产仍拒绝多场景。当前分支 codex/a-multi-scene-plan-20261103，不合并 main。
本轮 Python 847 passed / 16 skipped；Ruff/compileall/diff check 通过，Web 未改
未重跑，远端 CI 未核验。真实多场景模型质量尚未验收。

### 最新：PR #49 已合并，多场景离线预检（2026-11-03）

main@280281b 包含 56d331f，祖先关系和文件树已核验；下方“待用户提交 PR”已过时。
当前新分支 codex/a-multi-scene-plan-20261103 基于该 main，原工作区不动。
新增 multi_scene_plan：固定版本、源文顺序、引用检查、全批复核门禁，纯离线零调用。
同段跨场景/范围重叠暂拒绝；生产 resume 仍只支持单场景，不改 Domain/API/DB。
设计 contracts/multi_scene_execution_v0.1.json 提议顺序执行、全成功才原子发布，
后场失败不能发布半份成果。下一批先做离线编排失败矩阵，再接持久化和 HTTP。
本轮 Python 837 passed / 16 skipped，新增 18 项；Ruff/diff check 通过，零模型，
Web 未改未重跑。远端 CI 未核验。

### 最新：两项真实覆盖完成，可提交 PR（2026-11-03）

在 f3abf4a 干净工作树各跑一次 repeated_reply / written_quote 分析与生成，
均完成；6 条真实模型记录，21,277 tokens，无 repair/挑选重试。
重复回复的 ID/角色/角色本未混淆，书面引号未误认对白，关键动作与事实不确定性
保留；PARTIAL/scope 警告不删。样本明确消歧，非自然语料泛化认证。
Python 819/16 skipped、Ruff/diff check 通过。无生产修复需求；报告
reviews/A_REPEAT_QUOTE_REAL_ACCEPTANCE_2026-11-03.json。
用户准备自行提交 main <- codex/a-real-input-acceptance-20261029，不替用户创建或
合并 PR；提交后检查远端 CI。既有文体冗余非阻断，多场景仍属于后续范围。

### 最新：单场景候选收敛（2026-11-03）

HTTP 长提示倒置发布门禁四组合通过：正确可发布、倒置失败无新结果，有/无一次
QUOTE 修复均不额外重试。引号边界新增 5 项离线测试，真实泛化不冒称覆盖。
sound_booth 真实旧结果的只读 Chromium（browser-readback-L9uKGU）通过刷新、
证据、警告和剧本/两角色本导出；零模型/仅 GET，不是重做 UI 复核生成。
最终 Python 817/16 skipped、Web 224、模拟 Chromium 10、真实只读 Chromium 1；
Ruff/lint/build/独立 TS/compileall/diff check 通过，专用服务已停止。
远端 CI 仍未知：gh 未认证，连接器调用未取得状态；main 不合并。报告
reviews/A_SINGLE_SCENE_CANDIDATE_2026-11-03.json。下一步补真实复杂引用/重复覆盖、
解决远端 CI 核验，再进入多场景设计。旧产物和校验报告均不改。

### 最新：歧义代词与安全顺序覆盖（2026-11-03）

sound_booth 首次真实分析正确等待 UNKNOWN 复核，未猜“他”；按预固定合成作者
选择改派后，3 条模型记录共 10,935 tokens、无 repair，完成 12 块剧本/2 角色本。
原文身份不确定、低声、否定及纸张未核实均保留。复核 helper 新增全结构不变检查，
只允许目标行三项决策字段变化。不是自动替真人确认。
随后顺序校验新增保守的长冒号前缀锚定：唯一精确引用、句边界、紧接同场景唯一
canonical 台词开引号才接纳，短/重复/错引仍警告。保存的录音室/打印室只读重放各
新增一个锚点，无模型、原产物/报告不改，WARNING/INFO 仍保留。
详见 reviews/A_AMBIGUOUS_CUE_ACCEPTANCE_2026-11-03.json。下一步继续复杂输入
和发布阻挡回归；不要求用户逐步确认、不合并 main、不循环抽样挑成功。
最终 Python 808 passed / 16 skipped；Ruff/compileall/diff check 通过；Web 未改未
重跑，远端 CI 未核验，已有 Starlette 弃用警告保留。

### 最新：独立打印室真实验收（2026-11-03）

在干净 c0808d1 上运行预先固定的 print_room 原文/oracle，一次分析加一次 resume，
3 条真实 Provider 记录、11,622 tokens、无 repair；完成 14 块剧本、3 角色本及报告。
受话人、声调、否定与动作先后经 agent 逐块核对保留；块 9“陆衡说：”仍在，故为
样本保真通过/文体部分完成，不是整体质量认证。顺序 WARNING/INFO 不删。
证据 data/real_acceptance/single-scene-tir43zm4；结构化报告见
reviews/A_PRINT_ROOM_REAL_ACCEPTANCE_2026-11-03.json。旧输出完全不动。
后续优先独立未知身份/歧义输入覆盖；不盲目加强删除规则或循环抽样，main 不合并。

### 最新增量：提示语保真边界（2026-11-03）

生成提示词 v0.1.7 收紧省略条件，文档与 runtime 同步；不做确定性文本删除。
只有明确归属相邻 CHARACTER 台词、与已确认 speaker_id 一致的裸归属提示才可
省略；受话人/环境/未知身份/否定/动作/声调等保留，人工分配身份不抹掉源文的不确定性。
更正历史描述：dark_archive_browser 块 3/7 不是纯归属提示，不能以整块删除作为
质量目标。旧模型输出、数据库、导出与证据不改。新增 17 项离线回归，不代表模型
已经遵从新规则；下一步是独立输入、有界真实生成与逐项内容核查，禁止合并 main。
本轮全量 Python 785 passed / 16 skipped；Ruff、compileall、diff check 通过；
零模型调用，Web 未改未重跑，远端 CI 未核验。

PR #48 已合并到 `main@c7698c4`，Git 祖先关系和文件树已验证；用户提供的截图显示
PR Python/Web 均通过，无冲突。以下 10 月 28 日 PR 未创建的状态已过时，保留作历史。

### 最新：本地导出入口接通，真实产物下载验收通过（2026-11-03）

代码 `c7869a5` 已推送原功能分支；main 仍 `c7698c4`，不合并。剧本页和角色本页的
空按钮已接入既有 ExportPanel，对照页也使用同一导出门禁；不是从零新增后端导出
任务。角色本页默认当前角色，切换角色/运行重置面板，显示名从结构角色名解析。
适配器保留 validation.passed；项目不匹配、未完成、仍需复核、报告缺失/false/ERROR
均不能预览或下载。空角色本不能偷偷换成剧本，已有页面内容可继续查看。

Markdown/HTML 转义原文和元数据；转场不再大写或追加箭头。文件名带版本/运行并做
Windows 非法字符清理，Blob 延迟释放；文档头开关不影响运行 ID、结果产物 ID 和
校验警告的保留。去掉重复“全部”选项，禁用不适用开关，“已发起下载”不冒称已保存。
JSON 是页面 VM（非 canonical/项目备份），Word 是 HTML .doc（非原生 DOCX）；
Windows Office 未验收，不能宣称完整跨平台办公文档交付。证据 ID 不是原文归档。

复用上一批真实产物 `browser-upload-kw52b2ex`，不重新生成。只读浏览器实际下载
三种剧本文件、陈砚和另一角色的角色本 JSON；检查正文、行 ID、角色、运行与校验
提示，刷新结果不变。3 次成功（最后 `browser-readback-COaSbd`），3 次真实数据
开发失败记录保留：图标名、Markdown 转义断言、隐藏 radio 定位；修复后点击可见
label，不强制点击。模拟测试失败目录亦保留。全部只读、零 Provider，DB 哈希仍为
`b1336458118b3293a91e14ae49808ef90ee610838309fa06ebbe1e0947584d5d`。
新增 `--read-only --readback-label <new-label>`，只读重复启动可另存日志，不覆盖旧证据。

Python **768 passed / 16 skipped**；Web **224 passed**；mocked Chromium **10 passed**；
lint/build/单独 TS/Ruff/compileall/diff check 通过，OpenAPI 零漂移。既有警告保留，
无新 Windows 或远端 CI 核验。专用服务均已停止，原 Demo 服务未动。
运行基于 898818c + 本地修改，最终浏览器保存受影响文件哈希，不伪称干净提交实跑。
README 已更新操作与范围；报告：
[本地导出验收](reviews/A_LOCAL_EXPORT_ACCEPTANCE_2026-11-03.json)。

下一步优先生成文体与独立复杂输入：先明确纯归属提示语的省略边界，不能删除其中
真实动作/语气/受话人/不确定性，也不能在导出时删正文伪造生成质量提升。
原生 DOCX、canonical/原文归档、多场景和持久队列仍是独立后续项。不合并 main。

### 历史：完整浏览器上传→真实分析→复核→生成与重启读回通过（2026-11-03）

代码 `8ab234a` 已推送现有功能分支；`main@c7698c4` 未变，仍不合并。新增
`serve_real_acceptance.py --execute --fresh-upload` 与 Playwright `upload` 模式，
从空隔离数据库开始，真实 UI 创建项目/选 TXT/开始解析，不预插项目或分析结果。
使用独立扩展文件 `dark_archive_browser_20261103`，满足前端最低 300 汉字，旧样本
与 expected 不变；它是同情节扩展，不计为独立剧情覆盖。固定源文/oracle 哈希在
调用前记录，实际上传哈希一致。新写入守卫限制一个项目/源文/运行、串行写入、
标准答案不过则停止后续写入；这是验收辅助器，不是生产鉴权/通用语义验证器。

真实得到 UNKNOWN/E4/null/0.35/PENDING，未复核 resume 409、UI 禁止直接确认。
按预先固定测试作者设定改派陈砚，保持行 ID/正文/证据/置信度；非模型推断、非真人
复核。确认后仍需显式 resume，最终 1 剧本/3 角色本/1 报告，1 条复核回执。
本批只有一次真实生成，共 3 条调用记录/11,117 tokens，无 QUOTE/JSON 修正，
账单未核验。停止后端后只读重启，2 次浏览器读回通过，后一次补点击台词查看原文
证据的核对；零写/零模型，DB 哈希不变，结果与原结果/索引/文件一致。

保留 2 次脚本开发失败：创建按钮实际名称含空格（尚无写入/模型），原文证据断言
误用 VM text 而非 SourceSpan.normalized_text（只读，无模型）。修复后没有重新生成。
当前最终测试脚本包含原文证据断言；完整上传通过时尚未加入该断言，它由随后只读
验收覆盖，不要声称最终干净提交重新跑过所有付费环节。逐次代码哈希都有记录。

Python **765 passed / 16 skipped**；Web **208 passed**；mocked Chromium **7 passed**；
Ruff/lint/build/单独 TS/compileall/pip check/diff check 通过，OpenAPI 零漂移。
既有警告保留，无新 Windows 或远端 CI 核验。本批生产 UI/API/契约/Prompt 未修改。
13 块输出逐段对照未见已比较事件遗漏/倒序，但纯提示语块 3/7、混合动作提示块 11
仍在；顺序 PARTIAL WARNING 与范围 INFO 保留，不能称完整润色或任意输入稳定。
“导出剧本”按钮当前没有 onClick，未完成导出验收，不应以页面按钮存在宣称功能完成。

专用服务已停止，原 Demo 未动。README 已写空项目流程与重启命令，完整记录见
[全链路浏览器验收](reviews/A_FULL_BROWSER_UPLOAD_ACCEPTANCE_2026-11-03.json)。
下一批：先冻结可省略纯归属提示语与必须保留动作/语气/受话人的边界，再改进文体；
扩充独立复杂输入，补产品导出闭环。不改旧产物、不自动确认真实用户台词、不合并 main。

### 历史：真实模型浏览器与重启读回通过，两项 UI 修复（2026-11-03）

新增隔离 `serve_real_acceptance.py`（18000）与独立 Playwright 配置/Vite（15173），
不用测试 Provider、route mock 或 release 门；显式 opt-in、单运行写权限、最多一个
Provider 实例，每次浏览器尝试新建证据目录并保存代码哈希，自动重试为 0。

新鲜 dark_archive 的分析仍由 TestClient 脚本完成；UNKNOWN/confidence 0.3/PENDING
真实触发后，浏览器完成阻挡检查、改派陈砚、显式继续、显示剧本/3 角色本/报告和
刷新一致性。改派是调用前固定的测试作者选择，不是模型推断或真人复核。
后端停止后以只读模式重启，同一结果的两次浏览器读回通过；后一次覆盖最终布局修复。
零写请求/零 Provider，DB SHA256 不变，API/保存结果/产物索引/文件一致。

修复：评审页真实数据误标 Mock（按 USE_MOCK_API 显示，并测试真假两种模式）；
场次目录默认高度裁切两行文字（自适应高度/换行，真实及模拟浏览器断言无垂直裁切）。
保留三个开发期浏览器失败尝试：配置重复加载、图标按钮名称、选择框命中遮挡。
这些都在业务写入/生成之前；成功后只做读回，没有多次生成刷成功。
截图作视口辅助证据，宿主机 full-page 存在视口外绘制缺失，不宣称全页像素验收。

Python **742 passed / 16 skipped**；Web **208 passed**；mocked Chromium **7 passed**；
真实浏览器 **1 个完整场景 + 同一结果 2 次只读检查**；build/lint/类型/Ruff/compileall/
diff check 通过。保留既有 React/Ant Design/包体警告，无新 Windows 验收或远端 CI 核验。
本批 3 条真实模型记录/10,391 tokens，1 次 ADAPT，无 QUOTE/JSON 修正，费用未核验。
代码 **5b3c0c1**；执行时是 15ce3a5 + 记录的本地修改，不能伪称最终干净提交实跑。
专用后端和 Vite 已停止，原 Demo 服务未动。发布状态见 project_state。
README 有启动/复核/重启只读的完整步骤；报告：
[真实模型浏览器验收](reviews/A_REAL_MODEL_BROWSER_ACCEPTANCE_2026-11-03.json)。

仍有纯“某人说”块/附带归属语，顺序报告保留 PARTIAL WARNING 与范围 INFO；不代表
完整润色或任意小说稳定性。下一批完整上传→分析的浏览器接入、独立复杂材料、文体
约束与生成质量；先定义可省略的纯提示语边界，不自动删旧产物、不合并 main。

### 历史：新鲜 UNKNOWN 复核闭环与失败隔离通过，保持不合并（2026-11-03）

新增原创暗灯档案室样本，调用前固定源文、expected 与测试作者选择。真实模型输出
UNKNOWN/null/confidence 0.4/PENDING；复核前 resume 409，UNKNOWN 直接确认 422。
探测和确认过程零 Provider。显式脚本按作者设定改派陈砚后，重复请求重放一致，
决定 ID 内容冲突/旧结构版本均拒绝；只有一条回执。**这不是原文推断或真人复核**，
不要将此测试辅助器接入生产自动确认真实用户台词。

确认保持 ADAPT/PENDING，随后显式 resume 调用一次真实模型，生成 1 剧本、
3 角色本、1 校验报告；line ID/正文/证据/原置信度与其他台词不变，改派台词进入
对应角色本。11 块关键事件顺序逐段对照未发现错误，但纯归属提示语仍残留；
机器报告仍有 SOURCE_ORDER_PARTIAL WARNING 与范围 INFO，不代表完整保真。

另起库房样本真实分析后，明确注入本地 ADAPT 故障：失败后无剧本/角色本/报告
索引或文件，重复 resume 409，原始异常标记不出现在 API 结果。零 ADAPT 网络调用，
不能说成服务商真实故障。两份独立进程只读 SQLite + API 读回与保存内容一致，
全部文件/DB 哈希不变、零 Provider 实例化。

本批 5 条真实模型记录/15,642 tokens，无 QUOTE/JSON 修正，实际费用未核验。
Python **733 passed / 16 skipped**；Ruff/compileall/diff check 通过。前端未改未重跑，
没有本批 Windows/真实模型浏览器人工验收，远端 CI 仍未核验。
代码 **22a4970**，真实调用在 d77a01b + 本地修改下进行，逐步保存 provenance；
发布状态见 project_state。README 有 dry-run、分析、探测、显式测试确认、继续和
隔离故障命令；已有步骤证据禁止覆盖重跑。详细报告：
[复核与失败隔离](reviews/A_REVIEW_FAILURE_ACCEPTANCE_2026-11-03.json)。
下一批优先真实模型结果的浏览器复核/刷新读回、独立复杂文本及文体质量；继续单场景，
保留人工语义核对，不扩大成整本，不合并 main。

### 历史：顺序辅助分块 + 四份新鲜真实验收完成，保持不合并（2026-11-03）

新增 `packages/prompts/source_order_plan.py`，只围绕唯一精确且不重叠的 canonical
台词位置切分原文；每段切片能逐字拼回原 normalized_text。重复/缺失/重叠的台词
明确留在 unanchored_lines，不猜位置、不改 ID/说话人/源文。Prompt 内部输入增一键，
签名、raw/Domain/HTTP/DB schema 与现有发布门禁、QUOTE 修正预算均不变。

v0.1.5 三份各一次生成完成：原档案室动作提前消失，但修表店出现纯“某人说”块
提前。v0.1.6 针对此问题明确纯归属提示不单独生成 ACTION、不能删掉混在其中的
真实动作；新跑原三份 + 新原创库房样本，各一次生成完成、无 QUOTE/JSON 修正。
库房两条“知道了”保持不同 line_id、各自段落证据和正确事件顺序，辅助定位主动弃权。
逐段人工核对四份关键事件/顺序未发现错误，但温室 block 10 等纯提示语仍残留，
不是完整润色通过，更不是任意小说稳定性证明。所有报告保留 PARTIAL WARNING / scope INFO。

7 次新运行全部有 1 剧本/2 角色本/1 报告；独立进程 GET results 与文件/只读 SQLite
匹配，零 Provider 实例化，读取前后文件/DB 哈希不变。本轮共 21 条模型记录、
83,845 tokens，账单未核验；没有新鲜人工复核触发或真实模型浏览器/Windows 验收。
Python **711 passed / 16 skipped**；Web **206 passed**、Linux Chromium 模拟路由
**7 passed**、lint/build/Ruff/compileall/diff check/OpenAPI 零漂移通过。
保留既有大包体/Ant Design 提示警告，未扩大到依赖升级或 UI 重构。

代码 **f6bf97f** 已推送至原功能分支。真实调用时为 a717d40 + 已记录本地修改，
最终四份的 Prompt/辅助切片/顺序守卫哈希已核对匹配当前实现，不能伪称干净 SHA 运行。
完整逐样本结论与证据：[源文辅助分块真实验收](reviews/A_SOURCE_ORDER_PLAN_ACCEPTANCE_2026-11-03.json)。
下一批优先扩展独立复杂样本、真实复核/失败闭环验收，继续保留人工语义核对；
文体清理仍是后续质量项，不靠自动删文或放宽守卫解决。按用户要求不合并 main。

### 历史：源文顺序 VERIFY 门禁已实现；按用户要求不合并（2026-11-03）

在原功能分支新增 `validate_source_order`，只比较同一源文内可唯一定位的精确锚点。
绑定行使用 canonical 台词身份；未绑定 ACTION 拆句，保守拒绝短片段、重复引用和
无法定位片段。明确倒序产生 SOURCE_ORDER_INVERSION，VERIFY 失败且无 candidate。
未对齐正文保留 SOURCE_ORDER_PARTIAL WARNING；每个场景都有范围限制 INFO，
不能把 passed 当成完整保真或因果正确。没有自动重排、扩充修正预算或新增共享 schema。

5 份历史真实输出零模型回放：旧修表店/旧档案室/最新档案室三份均发现明确倒序；
温室和最新修表店未发现可证明倒序（仍有覆盖限制）。最新档案室明确命中块 3→4
“响声先于对白”的残留问题。历史输入 JSON 哈希不变、不读取/写回旧 DB，不修改旧产物。
HTTP + test-only Provider 验证顺序失败无新剧本/角色本/报告，QUOTE 先修正后仍失败时
也没有第三次调用；成功结果能读回范围提示/未对齐警告。

Python **693 passed / 16 skipped**；Ruff/compileall/diff check 通过。无新真实模型、
Windows/浏览器验收，远端 CI 未核验。代码 e873ae2 已通过 SSH 推送至原功能分支，
没有合并 main；本次没有创建 PR。当前发布状态见 project_state。
契约修订为 v0.1.2，文件路径不变。报告和复跑命令：
[顺序门禁回放](reviews/A_SOURCE_ORDER_GUARD_2026-11-03.json)。
下一步：新门禁下定向真实生成验收，保留失败证据并人工核对未知改写；必要时改善
生成分块，不放宽门禁、不增加通用重写修正。用户明确“先不合并”。

### 历史：真实链路通过，但叙事顺序验收仍未全面通过（2026-11-03）

在 `1e11d93` 上新跑修表店、温室、雨夜档案室三份样本，全部分析完整且
VERIFY/COMPLETED；各有 1 剧本/2 角色本/1 报告，新进程零模型读回、DB/文件一致。
没有实际触发 PENDING，不能据此宣称新真实复核验收通过。
人工对照发现修表店/雨夜档案室存在对白后动作提前；现有校验报告 issues=[]
只说明已实现规则通过，不证明完整语义/因果保真。

已修订 screenplay_generate v0.1.4，明确改标 PARAPHRASE 不能替代顺序保真，
并移除拆分示例歧义。仅对两个问题样本各进行一次新鲜定向复测：修表店顺序通过，
雨夜档案室主要命令/反应顺序恢复，但钥匙响声仍提前到“钥匙在这里”之前，故不记
完整保真通过。没有继续重试到通过；没有改源文本、答案或历史输出。
该修订仍是提示约束，不是生产时序硬门禁；QUOTE 修正范围/预算保持不变。

本轮共 5 次新运行、17 条调用记录、69,016 tokens，金额未核验；Python 671 passed /
16 skipped，Ruff/compileall/diff check 通过。无新 Windows/浏览器验收。
详细版本、每轮结果和剩余顺序缺陷：[11 月 3 日真实验收](reviews/A_FRESH_REAL_ACCEPTANCE_2026-11-03.json)。
下一开发重点：先定义源文顺序锚点及不可对齐改写的处理契约，再实现时序检查；
不要扩大 QUOTE 修正为自动剧情重写。PR 尚未创建，插件仍 404、gh 未登录；SSH 可用，
main 未合并。当前发布状态见 project_state。
v0.1.4 及本轮验收报告已随 `2b77164` 推送至原功能分支；PR/远端 CI 仍未核验。

### 历史：明确原文说话人冲突已接入生产复核门禁（2026-11-02）

在 dialogue normalization 中新增受限原文线索检查：唯一顶层引文 + 紧邻明确姓名
言说线索与 speaker_id 冲突时，保留 ID/正文/type/confidence，标为 PENDING。
不依赖模型 reasoning、不猜人、不降低置信度，不增加模型调用或修改共享 schema。
UNKNOWN/低置信度的既有复核规则保持；代词、重复/嵌套引文和复杂句式不作归属判断。

此前真实失败 `single-scene-ovesxfkh` 零模型回放：仅第 4 句进入复核，置信度仍 0.95；
温室 5 句、雨夜档案室 7 句历史回放未新增复核。历史文件哈希不变，不是新鲜模型实测。
真实 HTTP + fake Provider 测试验证 REVIEW/WAITING_REVIEW、resume 409、零 ADAPT，
人工 REASSIGN 后才继续并 COMPLETED。不能把集成测试说成真实模型/浏览器验收。

Python **670 passed / 16 skipped**，Ruff/compileall/diff check 通过。
详情：[说话人线索守卫](reviews/A_SPEAKER_EVIDENCE_GUARD_2026-11-02.json)。
局限：只覆盖明确直接话语句式，不是通用语义核验；旧持久化结构不自动扫描/迁移；
专用复核原因仅在内部 payload，现有 HTTP/UI 使用 PENDING 与原文证据。
后续：基于新版本做新鲜真实样本验收，补复杂归属/内心话/非对白召回；PR/CI 仍需核验，
不直接合并。此节发布状态以 project_state 当前记录为准。
代码提交 `886293a` 已推送至原功能分支；PR 未创建、远端 CI 未核验，main 未改。

### 历史：扩样回归完成；存在高置信度说话人错配，不能宣称全面通过（2026-11-02）

分支 `codex/a-real-input-acceptance-20261029`，本日 fetch 后 main 仍为 `c7698c4`。
新增原创修表店/温室文本及调用前固定的 expected；验收脚本支持 sample 选择、保存
source/oracle 哈希、resume 绑定原样本，拒绝改答案后续跑。

温室在 structure v0.1 + dialogue v0.1.1 下首次完整通过：4 句对白 + 1 内心话，
一次 ADAPT、无 QUOTE 修正；1 剧本/2 角色本/1 报告，新进程零模型读回一致。
修表店发现标题被单独分场，修订 structure v0.1.1 后不再出现；随后招牌被当成旁白，
修订 dialogue v0.1.2 后该误判不再出现，但末句的 speaker_id 指向错误的合法角色，
与原文和模型 reasoning 矛盾，置信度 0.95。**该样本仍不通过**，停止付费重试。
本轮 4 个新证据目录、8 条调用记录、22,311 tokens，真实账单未核验。

验收脚本在后两次分析后拒绝 resume，零 ADAPT；生产状态仍是 ADAPT/PENDING。
不得把“本地有标准答案的验收拦截”说成“生产已具备通用语义门禁”。
下一开发重点：说话人证据/ID 一致性和冲突复核，不做自动改人、不放宽守卫、不改答案。
新 prompt 下尚无全部样本完整通过的证据，不能建议直接合并或声称任意文本稳定。

Web 206 tests / Linux Chromium mocked smoke 7、lint/build、OpenAPI 无漂移通过；
依赖检查无 high/critical 阻挡，开发依赖图有 18 moderate，生产依赖审计为 0。
无新 Windows 或真实模型浏览器验收。Python 最终计数和发布状态见 project_state。
SSH 正常；GitHub 插件仓库 404，gh 未登录，远端 PR/CI 尚不可核验。
详细证据：[独立样本回归](reviews/A_INDEPENDENT_SAMPLES_2026-11-02.json)。
代码提交 `76e3f00` 已通过 SSH 推送至上述功能分支，upstream 正确绑定，未修改 main。
PR 尚未创建；CI 只监听 PR/main push，本次功能分支 push 不触发 CI，不声称远端全绿。
下方“未提交/单样本通过”为各阶段历史记录。

### 历史：有界 QUOTE 修正已实现，真实单样本完整链路通过（2026-11-02）

用户在确认方案后要求继续，已实现“首次生成 + 至多一次 QUOTE 专项修正”，
单场景候选内部契约升为 v0.1.1。非 QUOTE 首错不重试；无 line_id 的错误块只许
模型改为 PARAPHRASE/COMPRESS，绑定台词只许恢复原句。逐字段拒绝超范围修改，
重新跑全部 normalizer/DERIVE/VERIFY，保留复核、stale claim、CAS、原子发布保护。
代码不自动改标签，禁止第三次逻辑调用；Provider schema repair/网络重试是不同层。
修正独立版本 `screenplay_quote_repair@v0.1`，成功 checkpoint 可追踪。

全量 Python **638 passed / 16 skipped**，Ruff 和 diff check 通过。
覆盖修正成功/仍错/越权改动/Provider 失败/取消/第三次调用拒绝，以及真实 HTTP
路径的发布成功和修正期间新增复核时不发布。

真实证据 `data/real_acceptance/single-scene-1vumunt7/`：
1 场景、2 人物、6 句对白 + 1 内心话完整；首次生成第 6/11/14 块 QUOTE 误标，
一次模型修正只改这三个块的标签，其他字段未变；随后 VERIFY/COMPLETED。
发布 1 剧本、2 角色本、1 校验报告，issues=[]。7 条引用恰好覆盖，角色本仅 6 句
人物对白。新应用进程零模型读回、文件内容和数据库一致。
本轮共 4 次调用（分析 2 + 生成 1 + 专项修正 1），**20,904 tokens**；
没有 Provider JSON schema repair 记录，实际金额未核验。

报告：[有界修正验收](reviews/A_QUOTE_REPAIR_2026-11-02.json)。
边界仍是单一原创短场景，不声称普遍稳定、低置信度真实复核、任意长篇或新 UI/Windows
验收通过。下一步提交并通过 PR/CI，再扩充独立样本及修正率/成本验收。
本轮全部工作仍本地未提交、未推送；旧失败目录和旧报告保留。

### 历史：抽取样本通过，生成仍失败；待明确有界修正策略（2026-11-02）

本地已将 dialogue_attribute 升至 v0.1.1（全段扫描、明确未加引号内心话正例/
思考动作反例），screenplay_generate 升至 v0.1.3（动作/对白拆分对比、引用与改写
区分、顺序及心理原句标签）。文档与运行时同步；严格校验不放宽。
验收脚本新增仅供原创样本的本地完整性核对，分析缺项时退出 3；resume 前重检，
不合格不请求 ADAPT，不补行、不把标准答案发给模型。此功能不是通用生产召回校验。

新证据 `data/real_acceptance/single-scene-ow861jiz/`：分析 1 场景/2 人物/
6 句对白 + 1 句内心话正确，本地检查通过。真实生成仍在第 3 块因拼接动作误标 QUOTE
失败；另有第 7 块改代词仍标 QUOTE。结果 ADAPT/FAILED，只有 structure，
无剧本/角色本/报告；新进程零模型调用读回及数据库核验一致。
本轮 3 次调用 / **11,764 tokens**，未查实金额。没有重试直到通过。

Python **622 passed / 16 skipped**；最终措辞调整后提示词/脚本聚焦 **96 passed**，
Ruff、diff check 通过。样本一次抽取通过不代表普遍召回已解决。
报告：[11 月 2 日真实验收](reviews/A_REAL_INPUT_2026-11-02.json)。

下一步建议一次结构化反馈修正，并保持全部硬校验；但现有 VS1B、单场景调用预算和
候选契约均明确只允许一次逻辑调用，因此本轮未擅自增加自动修正。
需用户确认是否将预算改为“首次生成 + 至多一次修正”；获准后同步契约、计数、
失败安全与 stale/review 测试，再真实验收。当前全部改动仍未提交、未推送。

### 历史：IV-Q-01 守卫完成，真实生成仍未通过（2026-10-29）

后续已为无 line_id 的 QUOTE 增加“所引某一段原文的非空连续片段”校验，
仅忽略空白；段内删句后拼接、跨段拼接、改字/标点不得标 QUOTE。同步 Prompt
v0.1.2，覆盖所有非对白块类型，有 line_id 的全文等值规则不变；不自动改标签。
Python **615 passed / 16 skipped**、Ruff 通过；HTTP 回归确认拒绝后无新产物。
上一轮 v0.1.1 真实 raw 离线重放会被第 3 块拒绝，旧产物不回写、不追认合格。

新的真实链路在 `data/real_acceptance/single-scene-xyv8h7t7/`：
分析 1 场景/2 人物/6 句对白正确，但 **漏抽了明确的内心话**；在 resume 前已识别，
未人工补入，继续执行仅用于检查 QUOTE 守卫，不计完整内容验收。
生成仍有第 3 块删去中间对白后拼接动作却标 QUOTE，实际到 ADAPT/FAILED，
错误 VS1B_NORMALIZATION_FAILED。新进程读回与数据库均确认只有 structure，
没有 screenplay/rolebook/validation；没有重试或重置失败状态。
本轮 3 次 Provider 调用 / **11,372 tokens**，实际金额未核验。

**当前结论：错误不再被放行，但新规则下真实完整生成未通过。** 下文 v0.1.1
成功仅是旧守卫下的历史结果。下一步分别修复拼接动作的生成遵从性与上游内心话
抽取召回，再完整复测。VISUALIZE 标签也仍需语义验收，不能只凭标签宣称视觉化成功。
所有修改仍为本地未提交/未推送，保留三份真实运行目录。详见当日验收 JSON。

### 前一轮内心话修复与复测（历史，2026-10-29）

`codex/a-real-input-acceptance-20261029` 已本地修订生成提示词为
`screenplay_generate@v0.1.1`，文档与运行时同步；强调内心话 ACTION 必须带原 line_id、
QUOTE 正文不得拼入 cue_before，并要求输出前逐条核对。没有放宽 normalizer、复核门禁
或失败不发布规则。新增真实诊断输出的最小回归，覆盖漏 ID、只补 ID 仍引文不一致和正确输出。
Python **599 passed / 16 skipped**，Ruff 通过。

同一原创文本建立新运行，真实上传→分析→显式 resume→ADAPT→DERIVE→VERIFY→持久化
已通过（`VERIFY/COMPLETED`）。7 条台词恰好覆盖，6 句对白及说话人正确；
内心话为正确引用的 ACTION，不进入角色本对白。发布 1 剧本、2 角色本、1 校验报告，
报告 issues=[]。新应用进程零 Provider 调用读回结果，与文件/先前结果一致。
证据：`data/real_acceptance/single-scene-h2i88t98/`，本轮 3 次调用 / **11,037 tokens**；
实际金额未核验。旧失败证据保留。

边界：仅单样本后端真实 Provider 链路，不代表多场景、低置信度复核或浏览器/Windows 新验收。
另发现 **5 个没有 line_id 的 ACTION 块经过删改/拼接仍标 QUOTE**，不在现有绑定台词的
逐字校验范围；因此只能说当前链路和本次内心话修复通过，不能说所有引用标签完全正确。
下一步明确普通动作引用语义/校验，扩充独立样本；当前所有修复与材料仍未提交、未推送。
详细初测及复测记录见 [真实样本验收记录](reviews/A_REAL_INPUT_2026-10-29.json)。

### 修复前初测（历史记录）

用户授权不限本轮预算、由 A 准备原创文本。A 在
`codex/a-real-input-acceptance-20261029` 执行了真实 Provider 验收，**分析通过、完整链路未通过**。
样本《雨夜档案室》645 字符 / 549 汉字，1 场景、2 角色、6 句对白及 1 处内心话。
分析中 6 句对白的文字与说话人均正确，无待复核项；不能声称验证了真实低置信度复核路径。
首次 resume 为 `VS1B_NORMALIZATION_FAILED`，没有发布剧本/角色本/报告，仅保留结构。
一次独立、仅内存的真实改编诊断复现规范化失败：内心话 ACTION 缺少 line_id；离线只补
ID 仍触发 QUOTE 不逐字相等，因为模型额外加了“陈砚心想，”。首次失败未保存原始响应，
不能把诊断重放的具体输出说成首次输出。没有重置失败运行或修改模型结果后发布。

共记录 4 次 Provider 调用，15,541 tokens；无 repair 记录，不据内置价表声称实际扣费。
原始证据在 gitignored `data/real_acceptance/single-scene-2y30sawy/`，不要清理该目录。
结构化报告：[真实样本验收记录](reviews/A_REAL_INPUT_2026-10-29.json)。
初测阶段仅新增验收脚本/原创样本/记录，未推送；当时未修改生产 Prompt、规范化或发布规则。

### 2026年10月28日历史记录

答辩准备已由用户确认完成，不再以等待 Windows 演练或 C/D 答辩交付为下一步。
当前开发基线为 `origin/main@082074b`；工作分支
`codex/a-analyze-integration-20261028`；实现提交 `df045ee` 已通过 SSH 推送到同名远端分支。
本轮复审及 Python/前端测试、lint/build/OpenAPI 一致性检查已通过。没有合并 main。
GitHub 连接器读取仓库仍返回 404，服务器 `gh auth status` 显示未登录，故 PR 尚未创建、
远端 CI 未验证。用户可从 GitHub 的 Compare & pull request 入口建立 PR（base=main）。

本轮补齐真实上传入口：`POST sources → POST runs/analyze → run_vs1a → 结构落盘`，
有台词复核项进入 REVIEW/WAITING_REVIEW，无复核项进入 ADAPT/PENDING，二者都不自动
调用 ADAPT；人工处理复核后显式 resume，复用已有单场景执行和原子结果发布链。
测试 Provider 只在测试中注入，生产仍使用配置的 DeepSeek Provider，没有假成功兜底。

- 单章、单场景边界；多章、多场景及角色/场景结构复核项不支持，明确 FAILED、无新结构。
- 分析快照与 checkpoint 在同一个数据库事务发布；版本文件不覆盖，失败回滚自建文件；
  旧 checkpoint 通过条件更新保护，不覆盖更新后的状态。
- `source_id` 是源文件存储身份，`document_id` 是解析段落身份。上传响应新增前者；
  结构快照新增可选 `source_id`，前端从快照恢复证据绑定，兼容旧 fixture。
  RunStatus / Domain 不变；OpenAPI 与生成的 TypeScript 同步更新。
- 前端等待 ANALYZE 完成才取结构，展示失败；ADAPT/PENDING 停止轮询，等待显式继续。
- 新增 HTTP 集成测试不预置结构或剧本，只替换 Provider，覆盖上传、复核阻挡、成功产物、
  错误脱敏、发布回滚/冲突、旧任务失效和停机取消。另有前端生命周期/证据恢复回归。
- 限制：进程内调度、单服务进程；不是持久队列。强制杀进程可能遗留 RUNNING 或孤儿文件，
  尚无自动恢复；不要宣称支持多 worker、任意长篇或完整 P0。
- 本轮未调用真实付费模型；真实素材质量、耗时与成本验收仍待安排。

本地验证（2026-10-28）：Python **592 passed / 16 skipped**（含新增上传链路 15 项）；
前端 **206 passed**；Chromium route 模拟回归 **7 passed**；Ruff、ESLint、TypeScript/
Vite build、compileall、pip check 通过。OpenAPI 导出与 TypeScript 类型已重生成。
浏览器 7 项是 route 模拟，不是本轮真实模型端到端验收。仍有既有构建大包提示与测试
弃用/组件警告，不作为失败；本轮未重新执行 Windows 演练、未查询新 CI。
发布复查：`npm audit --audit-level=high` 退出 0，但报告 Vitest / @vitest/mocker
测试工具链的 **2 项 moderate**，不是零漏洞；本次未升级依赖，后续单独更新并回归。

建议 PR 标题：`feat: connect uploaded source analysis to single-scene runtime`。
PR 摘要：真实上传至单场景分析落盘，复核/显式 resume 复用现有发布链；补齐源文件身份与
刷新后的证据读取；无 Domain 或数据库迁移；生产仅支持单进程、单章、单场景。
验证数值与非真实模型边界见上文，需等待 PR 的 Python/Web CI，不直接合并。

### 2026年10月21日历史记录

PR #44 已合并，Git 确认 main 为 `cf4619b`。C 的固定样例验收环境和 A 的启动/退出修复
已集成，不再等待 C/D 新交付。A 当前工作分支为 `codex/a-midterm-rehearsal-20261021`，
修复前端首次加载竞争并准备 Windows 本机答辩包；本轮变更仍为本地分支，未推送或合并。
最新操作入口为 [Windows Demo 指南](handoffs/MIDTERM_DEMO_WINDOWS_2026-10-21.md)，
动态结论以 [project_state](project_state.md) 的当前行动为准。
实际答辩电脑三轮验收仍待执行；Linux 自动录像只证明固定样例与测试 Provider 的工程链路。
最终代码 `20ad94d` 的 Linux 三轮验收均为 7 passed / 0 skipped、正常停机，
详见 [A 彩排验收记录](reviews/A_MIDTERM_REHEARSAL_2026-10-21.md)。

### 2026年10月16日历史记录

最新执行入口：[D PR42 修复交接](handoffs/D_PR42_FIX_RECEIPT_2026-10-16.md)。
main@785034e 已包含 PR #40/#41 及 C 的 A 代修结果。D PR #42@f3d3296 的
run URL 覆盖、迟到响应、验收弱断言、流量记录四项问题本轮由 A 代修：
前端 195 单测、6 条 route 模拟浏览器回归通过，lint/build/OpenAPI 零漂移通过。
真实 D01–D06 仍 BLOCKED，等待 C 的独立验收环境与种子；远端 CI 另行核对。
以下候选阶段记录保留作历史，不代表当前生产接线仍未实现。

PR #34 和 PR #38 已合入 main@62192b3，通过提交祖先关系核实。
A 候选编排已通过 PR #39 合入 main@4a1d6f2。
C 的生产调度、原子发布和报告绑定在该 main 基线上仍待接入。
合并后异常边界修复位于 `codex/a-scene-input-boundary-fix`：损坏结构/span
返回零调用 FAILED；无效 checkpoint 抛出安全 SingleSceneInputError，C 须条件化收尾。

新增接口为 `execute_single_scene()`、`SingleSceneCandidate` 和
`SingleSceneExecutionResult`。校验通过的 outcome 为 `READY_TO_PUBLISH`，
状态仍 VERIFY/RUNNING；不发布结果、不标记完成、不新增共享字段或 HTTP 类型。

## 已验证的内容

- A 候选含异常边界回归 48 项、主线 HTTP/SQLite 接缝 5 项，共 53 项 focused 通过。
- 修复后全量 Python：535 passed / 16 skipped；PR #39 基线为 532 passed / 16 skipped。
- PR #39 基线前端 186、Chromium 4、lint/build/OpenAPI/compileall/pip check 通过，audit 0；
  本轮仅修改 Agent 和文档，重新执行 Python 全量、Ruff 和 diff check 通过。
- C/D production、Domain、Prompt、DB schema 和 CI 相对 main 基线无变化。
- 接缝测试手动调用 A，证明输入兼容和无发布副作用，不证明生产 HTTP 自动调度。
- 浏览器仍是合成 route 测试，没有真实模型调用。

## 交接入口

- [最新状态](project_state.md)
- [候选契约](contracts/single_scene_execution_candidate_v0.1.md)
- [本轮主线同步与 C 四项回执模板](handoffs/A_SCENE_CANDIDATE_MAINLINE_2026-10-09.md)
- [可复制 PR 正文](handoffs/A_SCENE_CANDIDATE_PR_BODY_2026-10-09.md)

原 D 审计历史保留在 reviews/A_D_FRONTEND_AUDIT_2026-10-01.md，不继续把已关闭
的依赖漏洞或 PR #38 未合并当作当前阻挡。

## 唯一 Next Action

解决已实测的 INNER_VOICE ACTION 引用缺失和 QUOTE 文字边界问题：先补真实输出回归，
再同步修订 B 的文档 Prompt / runtime asset；可评估安全结构化错误诊断与一次有界 repair。
不放宽 exactly-once / QUOTE，不自动根据文本猜 ID。修复后重新跑独立真实 HTTP 链路，
以三类产物持久化和内容核查作为成功标准，再决定多场景扩展。
已有答辩 Demo 保留为回归基线；原工作树未提交文件不动。不要因本地测试通过声称远端
CI 已通过，也不要把 fake Provider 验收写成真实模型质量验证。

## 历史下一轮 A 任务

> 核对最新 main 和 PR #40。PR #39/#41 已合并，检查代修提交和远端 CI；
> 审计实际 HTTP resume 是否只调用一次、复核和版本变化是否阻止
> 发布、失败是否没有新半套结果、新 Session 是否读取同 run 三类产物。不扩大到
> 全章、ANALYZE 自动接线、v0.2 或通用队列；不改用户未提交文件或直接合并 main。

## 2026-10-14（D 侧追加）— run 定位修复与真实后端验收脚本已交付，矩阵 BLOCKED

执行入口：[D 侧验收报告](notes/acceptance/single-scene-2026-10-14/D_REPORT.md)，
分支 `codex/d-single-scene-acceptance-20261014`（基线 785034e，PR 待审核）。

- D1 前端门禁全过：lint 0/0、vitest 14 files / 190 passed、build PASS、npm audit 0、
  OpenAPI 零漂移（LF 归一后复核）、Node v22.22.3 / npm 10.9.8 / Python 3.13.13。
  既有 route 模拟 e2e 4 passed 单独标注，不充当真实后端凭证。
- D2 修复已实锤缺口（URL 无 run_id、currentRun 无持久化、刷新后 runId 为空）并交付
  最小方案：MainLayout 把 `?run=<runId>` 写入 URL，刷新后经真实 GET
  `/api/runs/{id}` 恢复并校验项目归属；无效/跨项目/404/网络失败均有明确提示并清
  URL，不盲回放。新增 4 条组件测试；无 shared contract change，OpenAPI 零漂移。
- 新增真实后端验收工具 `npm run e2e:acceptance`（6 用例 D01-D06，env 驱动、
  BLOCKED 语义）；修复 vitest 配置排除 `tests/e2e-acceptance/**`（否则误收集
  Playwright spec，修复后全量 190 passed）。
- 矩阵 D01-D06 全部 **BLOCKED**：C 的 `tests/acceptance/` 启动器/种子/fake Provider
  服务在 origin/main、远端分支、本地均未交付，本机 8000 无监听。解除条件=C 环境
  就绪回执（代码 SHA、启动命令、seed 清单、服务地址、成功/失败运行方式）；环境
  就绪后按 D_REPORT 第 8 节命令原样复跑补真实证据。
- 本轮无新增共享 API/字段；不直接合并 main，等待 A 复审。
