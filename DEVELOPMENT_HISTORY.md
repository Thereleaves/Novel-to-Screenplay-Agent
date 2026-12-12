# Novel-to-Screenplay-Agent

> 当前版本入口（2026-11-26，已合并基线 PR61 / `8e74d6c`）：[功能与边界](notes/FINAL_VERSION_STATUS.md) · [启动与验收](notes/FINAL_RUNBOOK.md) · [冻结清单](notes/FINAL_RELEASE_CHECKLIST.md)。下文保留历史实验过程；旧“下一步”、预算及“未提交”描述不代表当前状态。预算仅以当前状态文档所指最新账本为准。

面向小说 IP 改编的结构化、可追溯、可修正剧本生产工作台。

### 实验候选的阅读稿／表演稿导出

在“候选阅读与导出”中选择稿件模式和阅读范围，再下载 Word。默认阅读稿保留原候选；表演稿需要与当前 project/run/source/revision 和原块文本匹配的显式改编复核记录。

该入口位于实验候选页面，启动/构建前需设置 `VITE_CHAPTER_EXPERIMENT=true`；不是普通完整剧本页面的导出菜单。沿用现有实验服务和访问令牌，不新增对外访问权限。

若当前状态没有该记录，使用“导入表演稿复核 JSON”选择独立 `performance_review` 对象，或包含该字段的状态文件（不超过 2 MB，例如本地验收材料中的 `performance-state-v1.json`）。页面只抽取复核记录，不用文件中的候选或来源覆盖当前数据。缺失、过期、原文引用不匹配或改写决定不完整时，不可导出表演稿，仍可切回阅读稿。

导入仅在浏览器内存生效；刷新、切换运行或点击清除即失效。不上传、不调用模型、不修改服务器产物，也不认证文件真实性或改编质量。JSON 下载始终为原始完整候选，不包含本地导入改编。网页预览不等于 Word 分页。未提供复核记录的其他样例不会自动套用《孔乙己》的改写。

A contract-first agent that converts one novel chapter into a traceable story structure, a canonical screenplay, and derived rolebooks (P0 milestone).

> 课程项目「人工智能应用实践（2026 秋）」。成员 C 负责运行期地基：文件解析、DeepSeek ProviderAdapter、SQLite、FastAPI、任务运行与部署。

## 最新工程状态（2026-11-25）

正式入口支持单章、多场景的分析、复核、生成和发布；多章及长章分段位于独立实验工作区。
实验导入上限为 20 万字符。已有一份 20 万字符重复性合成样本完成分段分析及 41 场真实生成，
容量结论详见[容量验收记录](notes/reviews/A_CAPACITY_200K_HEADING_RESULT_2026-11-15.json)。

最新 v0.1.15 在一份 6353 字符原创三章故事上，从已完成的真实分析检查点继续，完成浏览器要点复核、
5 场真实生成、3 份角色本、刷新读取及 JSON／4 份 Word 下载检查。
已修复“许宁对老陈说”和“老陈对两人说”等已登记别名提示语被丢弃的问题；
说话人别名必须属于当前台词的既有说话人，存在身份冲突时不推断。
15 条台词、57 段正文精确保留；另 2 段仅省略既有规则允许的“许宁回答：”。
一条原文章名被保留为动作行，已记作课程项目的非阻塞呈现项；自动报告仍为 `REVIEW_REQUIRED`。
完整边界与证据见[最新浏览器验收](notes/reviews/A_V015_BROWSER_ACCEPTANCE_2026-11-17.json)。

新原创文本已完成从零连续验收：正常浏览器 TXT 导入 → 3 章真实分析及明确复核 →
4 场剧本、15 条台词、3 份角色本 → 服务进程重启读回 → JSON 和 4 份 Word 实际下载。
分析中途及生成后分别重启，保存状态一致，均未增加模型调用。没有复用旧分析或用假接口替代浏览器流程。
首轮暴露了“把先前安排的叙事转述误作不在场人物的新台词”的问题；
已更新台词归属提示词至 v0.1.3，并增加基于原文的窄范围拒绝规则，原失败记录保留。
真实试验结束后又收紧了时间词边界：“上午”本身不能证明在转述先前安排；
此后续小修完成离线反例及原始失败回放，没有额外付费重跑，索引明确区分试验版本与当前版本。
修复后的新运行保留全部 15 个台词事件、10 个事件锚点及其 9 条顺序关系。
39 段正文中 32 段精确保留，6 段仅省略既有规则允许的规范姓名提示语，
另 1 段“老梁说：”根据明确别名、说话人和原文事件作单独工程复核，不改写自动 `REVIEW_REQUIRED`。
这不是完整语义认证、独立人工签收或 Windows Word 分页验收。
详见[新文本连续验收及证据索引](notes/reviews/A_FRESH_WORKFLOW_RESULT_2026-11-25.json)。

同一候选的第 1 场已完成 2 次受累计货币预算约束的真实诊断，并通过零调用读回与浏览器绑定检查。
本次仅检查受托传话与叙事性重复，不是五维质量评分或原改稿比较。
诊断暴露了范围错配：原文要求覆盖叙事，候选观察却只看台词；被标记“缺少”的转述实际逐字保存在 ACTION 中。
另附原文/动作对照页，保留原始 `BLOCKED`、`UNCERTAIN` 和原稿，不据此虚构台词，也不放宽发布检查。
见[同候选真实诊断记录](notes/reviews/A_FRESH_CANDIDATE_DIAGNOSTIC_RESULT_2026-11-25.json)。
下一步明确“应保留什么、允许以何种形式保留”，再连接五维评分和有依据的修订对比；不以本次技术连接通过冒充质量提升。
后续新版呈现范围诊断已尝试 1 次真实原文请求，但引用偏移无效，被拒绝并停止，未调用候选观察器。
同时暴露了把叙述转告强制判为台词要求的风险；原始响应未获接受，不能修正偏移后声称通过。
见[新版真实失败记录](notes/reviews/A_PRESENTATION_DIAGNOSTIC_FAILURE_2026-11-25.json)。
证据编号版随后完成 2 次真实请求和零调用重放，16 个候选块的完整回执均绑定成功。
但原文模型没有引用说话事件却要求“必须对白”，候选模型把动作与对白理解成重复发言，语义分歧仍待复核。
保持原稿，不自动采用这些意见；详见[编号版真实诊断记录](notes/reviews/A_PRESENTATION_REFERENCE_LIVE_RESULT_2026-11-25.json)。
真实调用继续使用累计 10 元的原预算；截至最新记录已记账 5.256498 元，余额约 4.743502 元，185 次尝试均已结算。
后续必须继承 `data/real_acceptance/fresh-quality-20261125/budget.sqlite`，不能回退到旧账本。
运行数据库、原始模型响应和导出文件保存在本地 `data/real_acceptance`，公开仓库只包含代码及验收索引。

同一候选的五维评分输入已离线准备：3 场、15 条台词，另 1 场无台词标为不适用。
`python -m scripts.prepare_fresh_quality` 只捕获现有评分器的实际请求并重新绑定检查点，
不连接模型、不伪造分数，也不向评分消息注入之前的诊断意见。
首次加 `--export` 可生成私有输入文件；已有目录拒绝覆盖。
随后已完成固定 3 次真实评分与零调用重放。原始模型分数总体偏高，但理由有可定位错误；
`python -m scripts.review_fresh_quality` 可只读核验绑定异议，不改写原始分数。
当前保留原稿：没有据此进行改稿或认证质量提升，亦未完成主工作台评分接线。
详见[同候选评分输入与验收边界](notes/reviews/A_FRESH_QUALITY_INPUTS_2026-11-25.json)。
最新[真实评分与复核结果](notes/reviews/A_FRESH_QUALITY_LIVE_RESULT_2026-11-25.json)明确区分模型意见与工程异议。
历史冻结版本可通过 `python -m scripts.export_fresh_quality --export` 首次导出评分复核独立只读页，
已有导出目录拒绝覆盖；不加参数仅零调用重验。页面并列保留模型分数/理由与工程异议，
显示4场、15句、3条异议及1个无台词场，不计算总分、不提供采用按钮。
桌面/窄屏验收见[只读展示记录](notes/reviews/A_FRESH_QUALITY_VIEW_2026-11-25.json)。
该 HTML 仍不是主工作台接口或可导入格式；不要把页面验收误称为主应用集成完成。
上述 prepare/review/export 命令依赖历史严格重放，当前实现可能因冻结指纹不符停止；
当前展示请使用下方显式 `serve_fresh_quality --saved-readback`，不以改写旧摘要恢复旧命令。

后续已将这组评分接入现有 `/chapter-experiment` 实验工作台及鉴权 `/quality` API：
通过新的应用层适配器区分无台词/未评分，校验报告与复核异议绑定，保留模型原始意见。
真实候选浏览器验收见[工作台接线记录](notes/reviews/A_FRESH_QUALITY_WORKBENCH_2026-11-25.json)。
这不是普通项目剧本路由的产品化部署，也不提供自动调用模型或采用建议功能。

本机持有私有证据时可运行 `python -m scripts.serve_fresh_quality --saved-readback` 零调用预检。
此模式核对冻结评分文件及当前候选绑定，不代表历史执行完整重放；默认严格重放仍保留旧实现指纹检查。
若要启动，只在当前终端设置 `CHAPTER_ACCESS_TOKEN`（至少32位ASCII，不要提交到仓库），然后：

```bash
python -m scripts.serve_fresh_quality --saved-readback --execute --port 8001
# 另开终端，在 apps/web 中启动前端：
VITE_CHAPTER_EXPERIMENT=true npm run dev -- --host 127.0.0.1 --port 15174 --strictPort
```

打开 `http://127.0.0.1:15174/chapter-experiment`，填写项目 `fresh-archive`、
运行 `run:fresh-archive:20261117`、原文 SHA256
`89eb2e2e5c3e94df41aeec100fad189f043af23146b05cb8169cafbdd9eebc19` 和该令牌，
先“读取操作状态”，再“读取已保存评分”。后端仅监听回环、拒绝所有写方法，不配置模型。
两个终端使用 Ctrl+C 停止；这不是给缺少私有证据的组员直接使用的发布包。

预检/启动失败时：`PRIVATE_EVIDENCE_MISSING` 表示缺少未入库的真实验收证据，
仅拉取 GitHub 仓库无法重放本次评分；请联系证据持有人，不要付费重跑来补文件。
`EVIDENCE_VERIFICATION_FAILED` 表示证据或运行代码绑定校验未通过，应核对冻结版本，
不要删除校验或覆盖旧证据。`EVIDENCE_READ_FAILED` 表示本地文件权限/存储读取问题。
上述错误均以非零退出码终止，不启动服务、不触发模型调用；无需提供模型 API Key。

本轮由 A 本人验收并负责期末展示，不要求组员分发或异机验收。本人操作清单：

最新阅读版导出仅合并同源、紧邻台词且说话人匹配的纯引语提示，例如
“江岚对沈禾说：”合并到“江岚（对沈禾）”；不删除语气、动作或转述。
附录先显示中文校验摘要，再完整保留原始报告及技术标识。候选 JSON、评分与角色本提示保持不变，
旧 Word 是历史导出件，不会自动更新；验收请使用新导出的阅读版。

- 按上述步骤打开实验工作台，读取 `fresh-archive` 的 revision 8，确认4场剧本、15句台词与3份角色本。
- 读取已保存评分，确认3场评分和1场无台词；无台词不能显示为零分或满分。
- 展开复核记录，确认3条工程异议与模型原理由分别保留，页面不宣称评分已获人工认可。
- 切换运行 ID，确认旧候选和旧评分消失；改回后重新读取，确认内容一致。
- 检查已有剧本及角色本 Word 导出件：Windows Word 打开无报错，中文、场景标题、台词和分页可读。
- 对照原文核查重复台词所属人物、转述与直接对白、关键事件顺序；如有问题，记录场景和原文位置。

该只读服务不支持生成、复核提交或发布；不要在此服务中验收写操作。
成功生成与失败阻挡另由自动化关键链路测试覆盖，历史真实生成证据见下方索引。
本人操作完成后记录日期、代码提交号及每项结果；未实际检查的项目保留“待验收”，
自动测试通过不代替内容确认或 Windows Word 实际排版确认。

本轮文本为 `notes/fixtures/original/fresh_archive_20261117.txt`，核对标准位于同名 `.expected.json`。
运行 `python -m scripts.check_fresh_workflow_fixture` 可离线核对 3 章、15 条台词、重复台词及事件锚点；
该脚本的 `--with-budget` 固定核对本轮开始前的历史账本，不代表当前余额。
本地保留私有证据时，运行 `python -m scripts.verify_fresh_workflow_result` 可零调用、零私有写入重验
该次生成验收的账本、候选、原始内容报告、显式复核依据、导出件哈希和同源诊断输入；它不是后续诊断的最新余额。
无私有证据时不能重验真实调用结果。
`serve_fresh_workflow` 和浏览器驱动是固定协议的 Linux 验收工具，不是任意故事的通用启动器；
不应重新使用旧目录付费重跑或把历史账本副本作为新预算。已生成或失败的运行仅允许读取。
当前代码相对试验冻结版本有上述守卫小修，旧服务启动器会拒绝版本漂移；读取已保存证据使用只读核验器，
它仅认可索引列出的这一对守卫哈希，不修改原计划，也不开放旧运行重新调用模型。

## 期末展示：展示什么，怎么操作

### 当前真实候选：先看诊断范围（2026-11-25）

本地有冻结证据时，运行 `python -m scripts.export_fresh_diagnostic_scope` 可只读核对真实诊断、
当前候选及原文动作段；不调用模型、不修改原稿。已经生成的私有页面位于
`data/real_acceptance/fresh-candidate-scope-view-20261125/review.html`。
页面先展示原文与 ACTION 的逐字对应，再展示未经改判的模型报告。
同目录 `review.json` 是原始单候选诊断，可导入现有工作台；额外 `scope.json` 是独立范围说明，
**不会随 review.json 自动显示在工作台中，也不是可以解除阻挡的批准记录**。

固定真实调用脚本 `scripts/diagnose_fresh_candidate.py` 的本轮额度已使用完毕，不能重新执行、
换目录或从旧账本启动。`--execute` 以外默认仅预检原协议；默认输出中的起始余额不是当前余额。
下次调用须另冻协议并继承上方最新账本。旧诊断脚本、原始响应、评分及导出器未改写。

只读浏览器检查：在 `apps/web` 执行
`PYTHON=/absolute/path/to/python node scripts/check-fresh-diagnostic.mjs`。
真实候选与诊断来自实际 SQLite/HTTP；仅项目导航列表使用空列表桩，不替代候选响应。
检查报告匹配、说话人错配拒绝、运行切换清空、零写请求、1280/390 宽度范围说明页及证据哈希不变。
这些是自动 Chromium 技术检查，不是 Windows Word 或人工语义签收。

### 离线台词诊断复核（2026-11-14）

`python scripts/export_dialogue_review.py` 只验证已保存的最新诊断证据，不写文件、不调用模型。
需要查看报告时运行：

```bash
python scripts/export_dialogue_review.py --export-dir data/real_acceptance/dialogue-review-local
```

输出目录必须尚不存在，且直接位于 `data/real_acceptance`。用浏览器打开其中的
`review.html`，可查看原文要求、原稿/改稿、模型理由与精确引文；`review.json` 和
`receipt.json` 保存结构化内容和来源/输出哈希。包含原文与台词，只在授权范围内共享。
证据缺失、被修改或校验器版本变化时拒绝导出；不完整运行不会显示为通过。
这只是本地只读报告，没有批准、应用或发布入口。
仅覆盖受托传话与叙事性重复，不能替代完整语义、人物塑造或台词质量验收。

实验候选工作台的“候选阅读与导出”区域现提供“离线台词诊断（本地只读）”入口：
选择上述 `review.json`（最大 2 MB），浏览器只在内存中读取，不上传、不保存到运行。
页面核对运行 ID、剧本产物 ID、场景 ID 以及该场按顺序匿名编号的完整台词。
不匹配的测试案例不能作为当前候选结论；匹配也只表示这些字段一致，**不是证据真实性、
原文/改编规则或人物身份的验证**。浏览器不读取私有证据目录，应先运行导出脚本完成本地核验。
现有独立测试案例与普通工作台运行通常不匹配，这是正常隔离行为。
展开的内容属于文件自述，不影响原有评分、复核、发布逻辑；更换候选或运行后清空已读取报告。

#### 从已保存候选准备同源诊断输入（离线）

`scripts/prepare_chapter_obligations.py` 使用只读数据库连接，从完整已保存候选重建输入。
必填参数为 `--database`、`--project-id`、`--run-id`、`--source-sha256`；默认仅检查、不导出。
加 `--export-dir data/real_acceptance/<新的目录名>` 可输出私有 `inputs.json`；
随后用相同数据库参数和 `--verify <inputs.json路径>` 重新核对当前保存状态。
两个选项互斥，输出目录不可复用。文件含原文与台词，请勿放入公开静态资源目录。

绑定内容包括数据库版本、完整候选、结构、原文片段、人物上下文、规则和完整台词。
每场分别记录原文结构场景 ID 与生成剧本场景 ID，不能混用。无台词场景标记
`NOT_APPLICABLE_NO_DIALOGUE`，不生成虚假评分；其余场景也仅是“输入已准备，尚未评审”。
校验会从数据库重新构造内容，修改文件后重新计算哈希仍不能冒充原输入。
这是同源输入准备工具，不调用模型、不产生诊断、不认证数据库来源真实性、不修改发布门禁。
`inputs.json` 不是 `review.json`，不能导入上述浏览器诊断入口；后续按下方单场诊断 CLI 和只读导出步骤生成可导入报告。

新增的 `python -m scripts.prepare_presentation_scope` 是呈现范围的离线输入准备器，
使用同样的四个数据库/来源参数，但纳入所有场景及全部候选块（包括无台词场景），
将原文与候选动作/台词分成两条独立输入流。当前只准备输入和校验引用，不调用模型或生成评分，
不替换下面的历史诊断链路。详见[呈现范围契约与复验命令](notes/prompts/presentation_scope_v0.1.md)。
“台词未观察到”不能自动升级为“整场遗漏”；动作覆盖也不能自动替代明确的说话事件。
新版离线响应校验位于 `scripts/presentation_scope_protocol.py`：校验原文精确引用、
候选逐块完整回执及当前检查点绑定，两条流任一失败不返回完整报告。
回执齐全只是机械覆盖，不认证模型理解或语义正确；该旧协议的真实失败记录保留不变。
详见[结构化响应契约](notes/prompts/presentation_scope_response_v0.1.md)。
限额执行器为 `scripts/run_presentation_diagnostic.py`，默认只预检；固定目录禁止复用，
执行须匹配预检计划摘要，最多 2 次 HTTP（含格式修复），继承累计账本。
这一固定试验已因原文引用错误关闭，不能把尚余一次额度用于续跑或重开目录。
`--replay` 只接受完整且可重建的成功记录，因此对当前失败记录会按预期拒绝。
失败只读回放用 `LIVE_BROWSER_EVIDENCE=1 python -m pytest tests/test_presentation_live_failure.py`，
不调用模型、不改写原始响应。旧试验没有完整报告。
后续已新增[原文证据编号协议 v0.2](notes/prompts/presentation_source_references_v0.2.md)：
模型只选程序分配的原文/说话事件编号，不手算引用位置；无已绑定说话事件的“必须对白”主张保留为待复核。
独立执行器 `scripts/run_presentation_reference_diagnostic.py` 已完成固定的 2 次真实请求，
`--replay` 可零调用重建报告；本轮额度已用尽，不允许续跑或换目录重试。
`python -m scripts.export_reference_diagnostic --export` 可首次生成只读对照页，已有目录不覆盖。
该页是独立 HTML，并非主工作台可导入报告；1280/390 宽度已验收，不代表 Windows Word 或真人内容签收。
报告始终待复核、保留原稿；未进行本候选五维评分、改稿比较或质量提升认证。

单场隔离执行内核现位于 `packages/agent/chapter_obligation_diagnostic.py`：
`diagnose_saved_scene` 接收限额 Provider、重新读取当前存储的 loader、已准备 manifest 和
**生成剧本场景 ID**。最多发起两个逻辑请求，分别只发送原文要求输入和匿名候选台词；不拼接聊天历史。
无台词场景拒绝调用。引用无效、Provider 失败、版本变化或取消均停止，不重试、不返回部分成功报告。
可选 `persist` 回调保存校验前的结构化响应；这些原始响应不等于已接受诊断。
调用方负责限制实际 HTTP 请求/修复次数与费用、保存失败记录，内核不构造在线 Provider、不写数据库。
`verify_saved_diagnostic` 在不调用模型的情况下重新绑定当前候选并重建引用和阻挡结果。
这里只检查一个已保存候选，不虚构“原稿与改稿比较”，也不产生整体质量通过结论。
调用入口为 `scripts/diagnose_chapter_obligations.py`，必填参数为 `--database`、`--inputs`、
`--project-id`、`--run-id`、`--source-sha256`、`--scene-id`（生成剧本场景 ID）。默认只预检，
不需要模型密钥、不创建目录；超出输入上限或保存状态已变化则拒绝。
只有显式加入 `--execute --workdir data/real_acceptance/<新目录>` 才会调用模型，使用环境中的
`DEEPSEEK_API_KEY`。固定最多 2 次 HTTP 尝试（格式修复也计入）、每次 40000 输入字符及
4096 输出 token、无传输重试。这不是货币费用保证。
执行前保存 manifest；结构化原始响应单独留存，最终 `result.json` 包含预算、文件哈希及结果。
失败或取消时不保留已接受报告，不自动重试，也不允许复用输出目录；不要用新目录反复刷结果。
成功状态 `DIAGNOSTIC_SAVED_NOT_ACCEPTED` 仅表示诊断已保存，不是人工验收或发布许可。
运行结果不能直接当作 `review.json` 导入浏览器。单候选报告需通过以下独立导出器：

```bash
python scripts/export_chapter_diagnostic.py \
  --report notes/reviews/A_CHAPTER_OBLIGATION_CLI_SMOKE_RESULT_2026-11-14.json \
  --database data/real_acceptance/narrative-context-v03-20261111-01/chapters.sqlite \
  --export-dir data/real_acceptance/my-single-diagnostic-view
```

省略 `--export-dir` 只验证，不写文件。导出器核对冻结证据/代码哈希、原始响应与最终报告、
当前数据库绑定，拒绝不完整、失效或被修改的记录。新目录内 `review.html` 可直接打开；
`review.json` 可在工作台本地导入，明确显示“单候选诊断”，不会伪造原稿/改稿比较。
工作台还会核对原文场景 ID、实际台词 ID 和说话人 ID；浏览器自身仍不验证数据库或文件真实性。
报告只说明导出时绑定有效，不能保证以后版本不变；不会改变复核/发布状态。
既有样本的历史场景设定问题仍然保留，诊断待复核不能写成整场质量通过。

维护者可对冻结的 2026-11-14 私有样本进行零模型调用的真实页面联合验收：
`PYTHON=/absolute/path/to/venv/bin/python node apps/web/scripts/check-saved-diagnostic.mjs`。
需要本地保留原始数据库、诊断证据与最终导出文件，以及已安装 Web 依赖和 Playwright Chromium；
这不是公开仓库克隆后即可运行的通用测试，不得用合成数据替代缺失证据。
脚本要求回环端口 8001/15174 空闲，临时启动只读后端与前端，退出时关闭自己启动的服务。
检查真实六场候选的修订号、报告匹配、说话人不符、运行切换清理、导入零请求及证据哈希不变；
私有截图和回执保存在新的 `data/real_acceptance/chapter-browser-joint-*` 目录，不包含访问令牌。
仅是自动 Chromium 技术验收，不代替人工内容签收或 Windows Word 排版验收。

### 主流程展示

当前目标是完整、稳定、可解释的课程项目展示，不是生产级长篇改编平台。
重点讲清楚：**模型负责提取与改编，人负责有歧义的判断，程序负责结构约束、来源追踪与发布检查。**

| 顺序 | 现场操作 | 对应讲解 |
|---|---|---|
| 1 | 首页创建独立演示项目，进入导入页，点击“填入双场样例” | 这里只填入原创原文，没有预置生成结果；单章可有多个场景。 |
| 2 | 点击“开始解析”，查看场景、角色、台词及原文证据 | 将非结构化小说转为可检查的结构，保留台词归属和来源。 |
| 3 | 如有待复核项，确认或改派后再继续 | 不确定的说话人不能直接当作确定结果；没有待复核项则说明本次不需要人工处理。 |
| 4 | 点击“继续生成”，完成后切换两场 | 逐场改编，统一校验与发布；运行中或失败时不展示半套新结果。 |
| 5 | 点击剧本块查看证据，打开角色本和对照视图 | 同一角色跨场使用同一身份；重复台词也有独立 ID，不靠文本去重。 |
| 6 | 导出剧本或角色本，查看校验报告 | 展示可交付成果；报告中的警告仍保留，不能宣称完整语义质量已被自动认证。 |

建议将主流程控制在 5–7 分钟，模型等待时间单独预留。右上角“展示指南”随时可查。
双场样例已有一次真实模型验收，但新一次调用不保证复现同样的分场和措辞；不要为演示
直接跳过复核或修改校验规则。需要专门展示复核阻挡时，使用已准备的复核案例，说明来源。

### 三种展示方式必须区分

- **现场生成**：运行真实后端并配置 Provider；需要网络，可能产生费用，输出存在不确定性。
- **预生成结果**：提前保存的真实结果，通过原运行链接查看。应说明“这是先前生成并保存的结果”，
  保留链接中的 `?run=...`；不要只复制页面路径或冒充现场生成。
- **测试样例**：现有 Windows Demo 启动脚本使用固定样例和 fake Provider，展示真实 API、
  复核、运行与持久化流程，但不是模型现场生成。操作见
  [Windows 演示指南](notes/handoffs/MIDTERM_DEMO_WINDOWS_2026-10-21.md)。

推荐现场生成 + 预生成结果作为主备方案，固定测试流程用于补充演示失败保护。真实后端连接
不代表真实模型调用；不要只凭前端没有 Mock 标志就判断数据来源。

### PPT 与素材准备要点

1. 问题与目标：小说台词归属、改编可追溯、人工复核，避免泛泛介绍“接入大模型”。
2. 流程与架构：前端 → FastAPI → 分析/复核/逐场改编/角色本派生/校验 → SQLite 与版本化文件。
3. 功能展示：沿上表操作，准备结构、双场剧本、角色本、原文证据、报告各一张截图。
4. 验证结果：分别介绍真实双场模型验收与 12 场模拟模型工程测试，不混成“长篇模型质量已通过”。
5. 范围与不足：正式分析仍单章；隔离实验支持多章及显式逐场续跑，但不自动发布。
   局部重写、场景合并/拆分、自动断点续跑未实现；容量和台词质量结论须限定到已验收样例。

正式彩排前，在答辩电脑跑通启动与导出；准备一段完整操作录屏、预生成结果链接和导出文件。
截图和录屏不要包含 API key、环境变量或个人账户信息。原中期三轮演示可作备用流程，
但新的多场景版本仍需在 Windows 答辩电脑上单独验收。

## 目录结构

```text
apps/
  api/                 # FastAPI 入口与路由（成员 C）
packages/
  domain/              # Domain Schema v0.1（成员 A，共享契约）
  infra/               # 解析 + LLM ProviderAdapter（成员 C）
  storage/             # SQLite 模型与会话（成员 C）
tests/                 # pytest 单测
data/                  # 运行期产物（已 gitignore）
```

`packages/agent/`（A）、`packages/prompts/`（B）、`apps/web/`（D）均已有实现。
当前开发状态与范围见 [工程交接](notes/AI_HANDOFF.md)。

## Development

Python 3.11 or newer is required.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
.venv/bin/python -m pytest
.venv/bin/python -m ruff check .
```

Windows: `.venv\Scripts\activate`

### 本地运行

```bash
cp .env.example .env          # 填 DEEPSEEK_API_KEY
uvicorn apps.api.main:app --reload
# 文档: http://localhost:8000/docs
```

Docker 方式：

```bash
# 可选：如需真实模型调用，先 cp .env.example .env 并填 DEEPSEEK_API_KEY
docker compose up --build
```

Domain Schema v0.1 is exported from `packages.domain`. It is the shared Python contract for prompts/fixtures, API payloads, and frontend-generated types. See `packages/domain/README.md` for examples.

## 当前可用的 API

| 方法 | 路径 | 说明 |
|------|------|------|
| GET  | `/health` | 健康检查 |
| POST | `/api/projects` | 创建项目 |
| GET  | `/api/projects` | 项目列表 |
| POST | `/api/projects/{id}/sources` | 上传 txt/docx 并解析为 SourceSpan |
| POST | `/api/projects/{id}/runs/analyze` | 分析单章上传文本，异步生成并持久化多场景结构 |
| GET | `/api/runs/{id}` | 查询阶段、复核状态与安全错误 |
| GET | `/api/runs/{id}/structure` | 当前结构快照与源文件绑定 |
| GET | `/api/projects/{id}/sources/{source_id}/spans` | 读取原文证据 |
| POST | `/api/runs/{id}/reviews/{review_id}/accept` | 接受或改派台词复核 |
| GET | `/api/runs/{id}/structure-review` | 读取版本绑定的角色／别名复核快照 |
| POST | `/api/runs/{id}/structure-review/accept` | 保存别名归属或确认低置信度结构项；不调用模型 |
| POST | `/api/runs/{id}/structure-review/continue` | 全部结构待审项解决后，显式继续台词分析 |
| POST | `/api/runs/{id}/resume` | 显式启动逐场改编、派生、校验与统一发布 |
| GET | `/api/runs/{id}/results` | 读取当前有效剧本、角色本和校验报告 |

分析入口目前限定单章，支持多场景。角色／别名冲突和低置信度结构先暂停并保存快照；
在结构确认页处理后，点击“继续台词分析”，不重新抽取结构，不直接跳到改编。
支持冲突别名在已有候选角色间定归属，以及低置信度角色／场景确认；未知实体、新增角色、
规范名冲突与实体合并暂不支持，页面明确阻挡，不能以“确认”绕过。
有待复核台词时必须先复核；没有待复核项也需显式 `resume` 才生成剧本。
生产启动需配置真实 Provider；缺少配置返回失败，不替换成演示输出。前端导出在客户端完成，
没有通用服务端 `generate` / `exports` 接口。已有固定双场样例的真实模型验收，
以及 12 场模拟 Provider 工程测试，不代表任意小说质量验收通过。保持单服务进程运行；
已有运维工具可显式终止孤立运行，但正式 API 的自动恢复、持久候选断点续跑与持久队列未实现。
下文跨章实验的私有场景保存与显式续跑不改变此正式 API 边界。

项目首页根据最新运行显示状态并恢复对应结果，不需要手工保存 run 链接。
本地结构复核浏览器回归：在 `apps/web` 执行
`PYTHON=/path/to/venv/bin/python npx playwright test --config playwright.structure-review.config.ts`。
它使用独立临时库、真实 API/存储及 **test-only fake Provider**，不会调用真实模型；
使用回环端口 18000/15173，已被占用时会拒绝复用。证据保存在 `data/structure-review-acceptance/`。

## 隔离真实模型验收（开发分支）

### 系统复核状态与人工决定版本（2026-11-11）

原始模型评分与系统复核状态分开保留：约束FAIL阻挡采用，UNCERTAIN、缺依据和2/4分锚点
进入待复核；即使全PASS/5分也不自动采用。2/4分待复核不意味着分数一定错误。
自由文本理由矛盾不靠关键词“判定正确”；允许记录绑定报告SHA与原文摘录的HUMAN/AGENT
发现，单独增加阻挡，不改写原始分数。已记录真实workshop理由/PASS矛盾，保留原始PASS。

新增实验流程：**明确确认/拒绝 → 独立候选版本 → 重新规范化/派生角色本/VERIFY → 本地导出**。
确认须逐项勾选事实、说话人、否定与顺序、关键发言/重复、评分理由及非发布边界，并填写每个
待复核项的依据；存在FAIL或显式BLOCK不能绕过。拒绝只存决定，不生成版本。
保存绑定原稿revision、源SHA、提案和评审证据；旧上下文、并发生成、重复冲突拒绝。同请求可幂等
读回，网络结果不明时先“读取复核记录”，不要重新提交。每份提案一份终局决定，修订须新提案。
新候选只改指定对白，改写不冒充QUOTE，角色本与验证报告重新派生；原稿、原始评分及原检查点
不变。版本使用独立`reviewed:<hash>`标识，仍非正式canonical发布产物。读回重新构建并核验，
拒绝篡改或过期结果。Word/JSON带版本/父检查点/决定来源，不自动重新评分。

默认关闭；现有只读回放服务仍无写权限。需要试用时，在私有数据库**副本**启动无Provider服务：

```bash
# 默认仅说明，不写文件/调用模型/开启服务。
python scripts/serve_proposal_review.py

# 先在本地设置CHAPTER_EXPERIMENT_TOKEN（ASCII、至少32字符，不贴入聊天/仓库）。
# DATABASE/PROPOSAL/ASSESSMENT须属于同一已完成候选；NEW_REVIEW必须不存在。
python scripts/serve_proposal_review.py --execute \
  --database /absolute/path/chapters.sqlite \
  --workdir data/proposal_reviews/NEW_REVIEW \
  --proposal-bundle /absolute/path/proposal.json \
  --assessment-bundle /absolute/path/proposal-assessment.json

# 退出后重开同一复核副本：保持相同证据，不重新复制或清空决定。
python scripts/serve_proposal_review.py --execute --resume-existing \
  --workdir data/proposal_reviews/NEW_REVIEW \
  --proposal-bundle /absolute/path/proposal.json \
  --assessment-bundle /absolute/path/proposal-assessment.json
```

可加`--review-findings /absolute/path/findings-array.json`加载明确绑定的审计发现（JSON数组）。
不可将本轮试验的`result.json`直接当成绑定评审包；输入协议不同，不得改标签冒充。
服务仅监听127.0.0.1:8001；前端按下方跨章实验启动方式开启`VITE_CHAPTER_EXPERIMENT=true`，
打开`/chapter-experiment`，填写proposal.binding中的project/run/source和本机令牌→读取操作状态
→读取已保存提案→读取复核记录→真实阅读后决定。页面里原稿和新版本各有独立导出区域。
令牌只保存在页面内存，刷新后重新填写。无自动确认、模型调用或正式发布；不要把服务暴露到公网。
姓名及人工确认是操作者声明，不是身份认证或语义正确性证明；代理不能代填真人签收。
自动测试全标SYNTHETIC，目前没有对真实提案执行人工确认。

复验：`python -m pytest tests/test_quality_review_gate.py tests/test_proposal_decision.py tests/test_proposal_review_server.py`；
在`apps/web`执行`PYTHON=/path/to/python npx playwright test --config playwright.decision.config.ts`。
浏览器使用真实HTTP/SQLite、假模型和模拟人工声明，验证确认、角色本、Word/JSON和刷新读回，不是真人评分。

### 独立连续叙事验收（2026-11-11）：v0.1.11完整生成与固定样本内容核对通过

最新v0.1.11：第四场先用1次真实请求通过5处受话提示/22正文段/5句台词核对，再从已接受
结构全新生成6场/3角色本。整篇6请求、48,253报告token，无修正/截断/重试；59个正文段
（仅拆对白外层引号）逐字对应，15句对白的人物/文字/引用/顺序及11处受保护提示均通过。
6个中性标题与已接受地点/时间一致；Agent按冻结oracle阅读核对关键事件及未解决疑问。
已保存结果文件，并用6个私有场景零模型调用重建角色本与VERIFY，完整候选逐字段一致。
本轮两个阶段合计7请求、61,883报告token，未继续剩余预算；旧142个冻结文件未变。

这是**同一自编故事的生成回归通过**，不是外部小说盲测、台词艺术质量或真人内容签收。
复用已接受结构，不是新一轮从导入到分析的全流程；只存独立JSON，未制造新的SQLite检查点。
后续已完成这份新候选的真实浏览器读取与Word×4/JSON导出核对；全部文字、顺序、来源精确一致，
5条SOURCE_ORDER_PARTIAL和6条SOURCE_ORDER_SCOPE_LIMITED仍保留。读取0模型调用，不修改旧失败
或冒充旧检查点；Windows Word实际分页仍未验。新入口及启动方式见下方“在线生成保存文件”。
详见[生成结果](notes/reviews/A_NARRATIVE_V0111_GENERATION_RESULT_2026-11-11.json)和
[读取与导出验收](notes/reviews/A_NARRATIVE_V0111_READBACK_RESULT_2026-11-11.json)。

以下v0.1.10失败和离线修订为历史过程（原证据不追改）：

此前v0.1.10复验：前厅单场1请求/10,193报告token通过；另从已接受结构重新生成6场/3角色本，
7/10请求（含1次结构修正）/52,374报告token，6场中性标题、15句对白及文件读回通过。
但第四场省略了5处“对谁说”的提示语，只有54/59正文段逐字保留，整体内容复核失败，已停止。
本轮复用结构而非重做分析，不复用旧生成内容；原READY_CANDIDATE、提示缺失及修正记录均保留。
首个单场目录因工具端点hash的尾斜杠错误在0请求时停止；修正后另冻同额度计划，没有隐去失败。

后续离线新增v0.1.11 `required_recipient_cues`：对可精确定位的整段“甲对乙说：完整引语”，
要求同源ACTION提示紧接对白之前；缺失/移位/错引用等返回`VS1B_RECIPIENT_CUE_REQUIRED`，
不自动补文或额外修正。真实旧响应离线重验可拦住第四场遗漏。仅保护有限明确句式，不能认证
全部复杂受话语义，也不能因此宣布旧候选已修好；当时新prompt尚待真实验证。历史记录见
[本轮结果](notes/reviews/A_NARRATIVE_V0110_GENERATION_RESULT_2026-11-11.json)。

以下是前轮过程与来源（历史候选不追改）：

另备自编《借来的灯》6,305字符（含空白/标点）、60源段、15句对白、1章/3单元。
前轮第2单元误把放映间续段解释成“从前厅转到放映间”，在7/18请求后停止；该失败记录保留。
随后新增`chapter-context@v0.3-units`，标明已接受末场源坐标、计算切片不等于换场。
新冻结运行从原文重做分析，两个接续点均通过复核；15/26请求、91,724报告token，
无repair/截断/重试，生成6场剧本及3角色本，持久化至revision8 `READY_CANDIDATE`。
60源段覆盖、15句对白的人物/文字/引用/顺序通过；拆除对白外层引号后，59个正文段逐字保留。

但首场标题把室内前厅写成“外景”。Scene没有已确认内外景字段，旧提示却强制二选一；
自动VERIFY只核标题地点/时间，不认证内外景。因此**完整内容验收仍失败**，新目录写STOP，
候选保留诊断，未发布/真人签收。页面刷新、4份Word及JSON读回一致性通过，不改变内容失败结论。
随后离线修订`screenplay_generate@v0.1.10`为统一“场景 - 地点 - 时间”，不猜选内外景；
normalizer兼容新中性及历史前缀、保持地点/时间/引用严格，续场缓存绑定新内容契约。
当时新提示尚未真实调用复验；本轮v0.1.10标题结果及新增受话问题见上文。Windows Word实际排版未验。

`python scripts/check_narrative_chapter.py`默认只打印计划、不写文件或调用模型；显式执行才
初始化新私有目录并逐步分析/复核/生成。失败/内容不符即停止，不能续用旧停止目录、改oracle
或补预算刷通过。当前历史目录的manifest在代码变化后会按设计拒绝继续；读历史结果请看
[前轮停止记录](notes/reviews/A_NARRATIVE_CHAPTER_RESULT_2026-11-11.json)、
[新冻结计划](notes/reviews/A_NARRATIVE_V03_RECHECK_PLAN_2026-11-11.json)及
[本轮结果](notes/reviews/A_NARRATIVE_V03_RECHECK_RESULT_2026-11-11.json)。
这是1篇自编工程样本，不是外部小说盲测或真人签收；不替代台词评分校准。

### 较早长章再验结果（2026-11-11）：仍未通过完整生成

同一8632字符自编长章已完成117源段/4单元结构确认及16句对白核对，显式修正续场UNKNOWN时间，
但生成在第3/7场规范化失败，状态为`VS1B_NORMALIZATION_FAILED`，完整candidate=null。
14/22次请求、90908提供商报告token，无repair或截断；按冻结停止条件结束，未发布、未追加重试。
前两场仅为内部私有前缀，不是可导出的完整剧本。原2026-11-07失败证据保持不变。
现有记录不足以定位第3场具体规则；不能简单归因于token上限。验收脚本v2已为未来新冻结运行
增加规范化前结构输出的私有留存（600权限，不含请求消息/headers/key），只作诊断，不能当候选。
这不会补回本次丢失的响应，旧目录也不能用新版继续。下一步另定受控诊断并定位具体规则。
详见[此次失败记录](notes/reviews/A_LONG_CHAPTER_RECHECK_RESULT_2026-11-11.json)。

### 台词评分 v0.2：规则完善与真实调用（2026-11-11）

新增 [v0.2量表](notes/fixtures/dialogue_quality_rubric_v0.2.json)，评分提示词为
`dialogue-quality-0.2.0`。五个维度分别说明评价边界；事实/知情范围、实际说话人、关键语义与
发言事件另作硬约束。缺人物依据填null，不因台词没复述全部叙述动作而扣分，不把增逗号必然
当成改进，也不把有意义的重复当作赘述。理由须具体，2/4分须说明与相邻锚点的差别。
v0.2报告拒绝“无”等纯占位理由，但引用、格式通过不保证自由文本理由或PASS判断正确。

已完成 **3组自编场景的真实模型措辞提案与前后评分**，并复评1组旧提案、运行3个固定风险对照。
这不是外部小说抽样，也不是新增人工验收。固定目标风险3/3识别；仍发现说话人FAIL而事实PASS、
理由承认风险却标PASS，以及4分理由未解释扣分等矛盾。保留所有分数、降分、null和失败证据，
结论仍为 `KEEP_ORIGINAL / DRAFT_NOT_CALIBRATED`，不自动应用、不宣称质量提升已证实。
完整样例、逐项分数、问题和预算见 [本轮验收记录](notes/reviews/A_DIALOGUE_QUALITY_V2_RESULT_2026-11-11.json)。

第一尝试在2次请求后因结构输出无效停止；另有显式诊断续验，仅加原始输出留存且复用原预算。
两次合计16/18次请求、71,897个提供商报告token；没有重置额度或隐藏第一次失败。
生成与评分使用同一模型，未建立独立裁判；这些小样例不能证明总体准确性或新旧提示词因果效果。

```bash
# 仅检查固定新样例/控制与预算；不写文件、不调用模型。
python scripts/check_dialogue_quality_v2.py

# 可加历史锚点；须有本机保存的原始study，干净克隆不含data/。
python scripts/check_dialogue_quality_v2.py \
  --saved-study data/human_review/dialogue-pilot-three-reviewers-20261107-01/organizer-private.json

python -m pytest tests/test_dialogue_quality_v2.py tests/test_chapter_quality.py tests/test_proposal_assessment.py
```

真实新运行须显式 `--execute --workdir data/real_acceptance/NEW_TRIAL`，默认三组最多12次逻辑
调用/16次HTTP，加入旧锚点为14/18；含JSON修复，单次4096输出token，失败即停。
`--budget-from`仅用于预先说明的单次格式诊断续验：相同输入/量表/模型、共享原额度且独占声明，
不是日常重试入口；本轮已停止调用，不再续验。原始文本留存在ignored私有目录，不发布密钥或凭证。

已有候选的 `score_saved_chapter.py`、`score_saved_proposal.py` 可显式加 `--rubric-version 0.2`；
默认量表仍0.1以兼容原操作，提示词新调用使用0.2.0。实验API/UI可读两版但拒绝混版、伪造哈希
及旧prompt冒充新量表；只读不重评。历史0.1.2/0.1.3报告与v0.1量表不追改。
本轮固定顺序的试验结果使用独立格式，不能冒充“原稿先评”的保存提案协议导入API。
新版离线人工页显示边界说明；浏览器验证答卷均为SYNTHETIC，不是新回执。

### 当前台词验收：行为测试 + 换位比较 + 少量抽查（2026-11-11）

按用户确认，**完整三人评分表不再是继续开发的前提**。旧包和回执保留，下面的完整人工流程
作为备用工具，不必继续催收。新流程不宣称完全替代人的内容判断，也不把模型偏好当作采用授权。

`scripts/check_dialogue_pairwise.py` 对同一原文的两版台词各作一次 A/B、B/A 比较：
五项保真约束与语言偏好分别输出，不打新的数字总分；检查真实台词引用和版本绑定，
程序另查行 ID、说话人及顺序变化。相同模型的两次调用是相关诊断，不是两名独立评委。

固定材料分组解释：三组旧风险对照用于回归，两组新自编条件/顺序对照用于首次诊断，
另可加载三组已保存真实模型提案及一组历史锚点。正常原版也必须检查，防止只会报错；
分别列出检出、正常稿误报、不确定和换位分歧。不能把对照命中率当成自然台词质量提升率。

```bash
# 干净克隆也能预检五组控制；默认零调用、零写入，不需要密钥。
python scripts/check_dialogue_pairwise.py

# 有本机冻结证据时纳入四组真实提案；仍是预检，不会联网。
python scripts/check_dialogue_pairwise.py --include-saved --judge-source existing

# 只读验证已保存结果，不读取凭证、不重新调用模型。
python scripts/check_dialogue_pairwise.py --verify-dir \
  data/real_acceptance/dialogue-pairwise-20261111-01

python -m pytest tests/test_dialogue_pairwise.py
```

`separate` 是默认裁判配置，必须显式配置 `LLM_JUDGE_API_KEY`、`LLM_JUDGE_BASE_URL`
和 `LLM_JUDGE_MODEL` 三项，不会偷偷改用生成模型；接口要求 OpenAI-compatible JSON 能力及 HTTPS。
不要把密钥写进命令历史、文档或 Git。不同供应商/型号也不自动证明判断独立。
本机当前只有 DeepSeek，使用 `existing` 只能算同模型诊断，必须额外显式 `--allow-same-model`。

真正调用须同时给 `--execute --workdir data/real_acceptance/NEW_DIRECTORY`，拒绝覆盖旧目录。
五组最多 10 次逻辑调用 / 12 次 HTTP；加保存提案为 18 / 20，含格式修正，无传输重试，
单次最多 4096 输出 token。固定调用顺序与输入、代码 hash 在请求前落盘，失败立即停，
不按结果追加投票或改提示词重刷。不传 `--execute` 不产生这些费用。

后续抽查队列包含真实提案中有分歧或非 PASS 的组，另从表面清晰组固定种子抽一组，
只问“是否改意、哪版自然、哪句话是依据”。队列不是答卷，当前不会自动发送或代人填写。
两次偏好一致也不代表理由正确；始终 `KEEP_ORIGINAL`，不修改正式产物或发布。
冻结方案见 [A_DIALOGUE_PAIRWISE_PLAN](notes/reviews/A_DIALOGUE_PAIRWISE_PLAN_2026-11-11.json)。

本轮已完成 9 对 / 18 次真实调用，0 格式修正或截断。旧控制指定错误 3/3、新自编控制 2/2
在两个方向都检出，正常版无误报；这是有限固定样例，不是总体准确率。四组真实提案中，
一组稳定偏好改稿、一组偏好原稿但约束判断不稳、两组偏好随换位改变。
Agent读理由又发现“受托转告”可能丢失、实际加了“的”和逗号却被说成只改标点，
说明模型判定与理由仍需核对。完整记录见
[A_DIALOGUE_PAIRWISE_RESULT](notes/reviews/A_DIALOGUE_PAIRWISE_RESULT_2026-11-11.json)。
抽查队列为三组风险案例加一组随机清晰案例，未发送/未代答；原稿与历史证据不变。

### 独立提取：原文要求什么、候选实际表达什么（2026-11-14，离线验收）

新增 `dialogue_obligations.py`，将原文义务提取与两版候选观察拆成三个独立请求。
候选请求只含本版台词和范围，人物/行号改为局部编号；不发送原文、人物背景、规则、
另一版本、原文义务或旧评分，减少拿原文替候选补足含义的机会。

受托关系区分“明确受托 / 仅转述 / 否定受托 / 未观察到 / 不确定”。重复发言必须
引用两个不重叠的真实位置。原文要求与候选观察不符时单独标记阻挡，保留原判；
节选中没出现不能推断整场遗漏。即使观察到支持，也只允许继续复核，不认证人物、
传话内容对应或语义保真，更不会自动采用改稿。

```bash
# 两个命令均不调用模型、不写证据或正式数据库。
python scripts/inspect_dialogue_obligations.py
python scripts/inspect_dialogue_obligations.py --include-saved
python -m pytest tests/test_dialogue_obligations.py
```

默认检查7个公开开发版本的输入隔离与模式大小；`--include-saved`需要本机既有私有证据，
只读核验前轮21份响应（20有效、1矛盾），不将它们重标为新协议结果。脚本没有`--execute`。
`observe_pair`的三请求编排已通过合成Provider测试；实际模型执行需另冻方案和预算。

新增50测试、相关226通过；全Python2044通过/16跳过，Ruff/diffcheck通过。
旧317证据文件/17冻结实现/14前序报告未变。本轮新增模型调用为0，不能据此宣称语义准确性改善。
详情见[离线验收记录](notes/reviews/A_DIALOGUE_OBLIGATIONS_OFFLINE_RESULT_2026-11-14.json)。

### 隔离观察真实验证后续（2026-11-14）

上述离线版本随后进行了冻结预算的真实验证：计划5案例、15次逻辑请求，最多17次HTTP；
实际第2次请求因引文位置不正确停止，累计2495报告token，并非输出上限。
原文提取1份有效，候选观察0份有效、完整案例0个。模型还把直接操作指令误认成代为传话；
这项语义异议单独记录，不修改模型原判。失败记录和未执行任务均保留，不继续刷剩余额度。

新独立0.1.1适配器改用“精确引文＋出现序号”，由程序定位位置，并明确直接指令不等于受托传话。
此修正仅通过离线测试，尚未真实模型验证，不把旧失败响应重标为新通过；仍不自动采用改稿。

```bash
# 只读核验本机私有记录，不调用模型。
python scripts/check_dialogue_obligations.py --verify-dir data/real_acceptance/dialogue-obligations-20261114-01
python -m pytest tests/test_dialogue_obligations_quotes.py tests/test_check_dialogue_obligations.py
```

详见[真实验证及后续修正记录](notes/reviews/A_DIALOGUE_OBLIGATIONS_LIVE_RESULT_2026-11-14.json)。

### 引文定位0.1.1实测：工程完成，语义未验收（2026-11-14）

后续固定3案例、9次逻辑请求（最多11次HTTP），实际9请求、11030报告token，全部引用绑定通过。
忠实转告改写被识别为明确受托，委托省略被识别为仅转述并阻挡；但直接指令案例的原文提取仍误判
必须保留受托关系，原稿观察还漏掉前后重复铺垫，导致原稿误阻挡。因此不宣称语义裁判验收通过。

新0.1.2仅为离线提示词：两侧共享传话定义，并区分主要指令、开头铺垫和结尾收束；尚未真实验证。
旧报告不修改，继续保留原稿。实验设计技能用于预先固定案例、预期与预算，方法来源见记录，不构成质量背书。

```bash
# 默认预检0调用0写入；私有记录仅在已有证据的机器可核验。
python scripts/check_dialogue_quotes.py
python scripts/check_dialogue_quotes.py --verify-dir data/real_acceptance/dialogue-quotes-20261114-01
python -m pytest tests/test_check_dialogue_quotes.py tests/test_dialogue_obligation_definitions.py
```

详见[本轮实测记录](notes/reviews/A_DIALOGUE_QUOTES_LIVE_RESULT_2026-11-14.json)。

### 统一定义0.1.2：目标开发案例本轮吻合（2026-11-14）

同组3案例完成9次真实请求，13409报告token，全部引用绑定通过，12项预声明字段预期全部吻合。
直接操作指令不再误判为受托传话；原稿前后重复铺垫被识别，删除铺垫的改稿被阻挡。
忠实转告改写与委托省略对照仍符合预期。所有原稿保持待复核，未自动批准改稿或发布。

这些是已用于开发的案例，且共享原文：不能将12个字段当独立样本，不能由一次成功声称稳定泛化。
下一步检查否定范围和重复删除边界，再补少量新文本；旧失败记录不覆盖。

```bash
# 两种模式均不调用模型；第二条需要本机已有私有证据。
python scripts/check_dialogue_definitions.py
python scripts/check_dialogue_definitions.py --verify-dir data/real_acceptance/dialogue-definitions-20261114-01
```

详见[统一定义实测记录](notes/reviews/A_DIALOGUE_DEFINITIONS_LIVE_RESULT_2026-11-14.json)。

### 0.1.2边界检查：阻挡符合预期，保留一项标签差异（2026-11-14）

否定受托和重复删除两组开发对照完成6次真实请求，8830报告token，引用绑定全通过。
两个破坏性改稿均被阻挡，两个原稿仍待复核而未误阻挡；结果状态预期4/4吻合。
但精确字段预期仅5/6吻合：删除重复后的观察为NOT_OBSERVED而非预设SINGLE_UTTERANCE。
保留这项差异，不追改预期，不把结果状态一致写成字段全部通过。

已准备两组不同措辞的新文本，共6个版本，目前仅离线检查通过、真实调用0。
它们仍是Agent编写的开发材料，不是独立留出集。下一轮先冻结预期，沿用提示词验证，不自动采用改稿。

```bash
# 默认0调用0写入；读回需要本机已保存的私有证据。
python scripts/check_dialogue_boundaries.py
python scripts/check_dialogue_boundaries.py --verify-dir data/real_acceptance/dialogue-boundaries-20261114-01
```

详见[边界实测记录](notes/reviews/A_DIALOGUE_BOUNDARIES_LIVE_RESULT_2026-11-14.json)。

### 0.1.2新增措辞实测：本轮预期吻合（2026-11-14）

资料室传话、站台重复两个源家族的保意/破坏性改稿共4对，完成12次真实请求、17980报告token。
12项精确字段和8项结果状态预期全部吻合：保意换词不误阻挡，仅转述或删除必要重复被阻挡。
原稿与未阻挡改稿仍是待复核，不是自动批准。旧边界案例的标签差异原样保留。

新增材料仍由Agent编写，不能视为独立留出集；字段和版本共享原文，不报告独立准确率。
下一步接入只读候选复核报告，保留证据绑定与未认证边界，暂不改变正式发布流程。

```bash
# 默认0调用0写入；只读回放需要已保存的本机私有证据。
python scripts/check_dialogue_newtext.py
python scripts/check_dialogue_newtext.py --verify-dir data/real_acceptance/dialogue-newtext-20261114-01
```

详见[新增措辞实测记录](notes/reviews/A_DIALOGUE_NEWTEXT_LIVE_RESULT_2026-11-14.json)。

### 原文编号裁判0.2.2：来源绑定通过，语义仍需复核（2026-11-13）

新增 `dialogue_pairwise_source.py`：程序完整分段原文、生成S编号与精确位置；
模型选择原文编号，候选台词仍使用A/B引文，两个来源不可混用。JSON包装、空白和
重复文本都保留，不自动补引文或修改结论；编号有效不等于语义判断正确。

```bash
# 默认0调用0写入；只使用公开开发对照。
python scripts/check_dialogue_pairwise_source.py
# 本机有历史证据时预检11对；仍不调用模型。
python scripts/check_dialogue_pairwise_source.py --include-saved --judge-source existing
# 零调用只读核验，不续跑本轮。
python scripts/check_dialogue_pairwise_source.py --verify-dir \
  data/real_acceptance/dialogue-pairwise-source-20261113-01
python -m pytest tests/test_dialogue_pairwise_source.py
```

固定22方向，本轮21次HTTP：21份JSON/来源绑定有效，20份通过全部程序校验，10个完整镜像对。
第21项模型判“叙事性重复丢失”，却把“关键对白不遗漏”判PASS，触发
`SEMANTIC_CONSTRAINT_CONTRADICTION` 后停止；第22项未执行。0repair/截断/传输重试，未用余额追加。

7开发版本均已完成双向判断：4个保意版本无误报；3个破坏版中2个目标双向FAIL，
“删掉受托关系但保留我妈说”的版本仍有PASS/FAIL分歧。真实转告提案也存在把
“引用母亲的话”当成“受母亲委托”的内容异议。历史锚点本轮已识别“的”和逗号，
但语言偏好仍随顺序改变。不得称整轮验收、通用准确率或台词质量已认证。

Python1994通过/16跳过，新34项；Ruff/diffcheck和45文件读回通过。旧272证据及14报告不变。
保持原稿、无自动采用发布；未提交推送。下一步细化“原文要求什么关系、候选实际表达什么关系”，
不把原文已知事实自动补进候选判定，不重启全员整表评分。
实验设计技能用于固定对照与停止条件，方法引用及完整分歧见
[本轮结果](notes/reviews/A_DIALOGUE_PAIRWISE_SOURCE_RESULT_2026-11-13.json)和
[冻结方案](notes/reviews/A_DIALOGUE_PAIRWISE_SOURCE_PLAN_2026-11-13.json)。

### 浅层裁判0.2.1：格式有效不等于评审有效（2026-11-12，部分实测）

新 `dialogue_pairwise_flat.py` 将响应改成14行检查列表、2行语言意见和共享引文表，
降低JSON嵌套及重复引文。无损转换后仍通过原0.2的引用、覆盖范围与语义自洽检查，
不修改旧提示词/输出，不自动补括号或替换错误引文。

```bash
# 默认离线：0调用、0写入；不需要真实凭证或私有历史证据。
python scripts/check_dialogue_pairwise_flat.py
# 本机有冻结历史证据时可预检完整11对，仍不调用模型。
python scripts/check_dialogue_pairwise_flat.py --include-saved --judge-source existing
# 核对包括失败输出在内的保存文件，不续跑或重试。
python scripts/check_dialogue_pairwise_flat.py --verify-dir \
  data/real_acceptance/dialogue-pairwise-flat-20261112-01
python -m pytest tests/test_dialogue_pairwise_flat.py
```

本轮固定22项，实际只调用1次：JSON和响应模式有效，但模型把候选台词当成原文引证，
被 `SEMANTIC_SOURCE_CITATION_MISMATCH` 拒绝后停止。没有有效最终报告或完整镜像对，
**不能宣称语义或整轮格式稳定性已经通过**。无repair/截断/自动发布，旧267证据不变。
下一步为原文建立与候选分离的编号引用，先做离线测试，再另冻新轮；不催组员重做全量评分。
完整[结果](notes/reviews/A_DIALOGUE_PAIRWISE_FLAT_RESULT_2026-11-12.json)与
[冻结方案](notes/reviews/A_DIALOGUE_PAIRWISE_FLAT_PLAN_2026-11-12.json)记录了技能方法出处和范围。

### 新版裁判：逐字差异 + 语义义务（2026-11-11，前轮部分实测，未验收）

`dialogue_pairwise_v2.py` 使用新提示词 `dialogue-pairwise-0.2.0`，原0.1实现和证据不改。
发送程序计算的本次A→B精确diff；另列“受托转告关系”和“叙事性重复”的原文依据、
当前台词引文及PASS/FAIL/UNCERTAIN/NOT_APPLICABLE。明确判丢失却给对应硬约束PASS会被拒绝，
但引文与字段自洽仍不等于语义判断正确。语言偏好不授权自动采用。

```bash
# 零写入预检；默认独立裁判缺配置时不会悄悄改用既有模型。
python scripts/check_dialogue_pairwise_v2.py
# 有旧私有证据的本机可预检固定11对，不调用模型。
python scripts/check_dialogue_pairwise_v2.py --include-saved --judge-source existing
# 只读验证本轮部分结果，不续跑、不修补原始JSON。
python scripts/check_dialogue_pairwise_v2.py --verify-dir \
  data/real_acceptance/dialogue-pairwise-v2-20261111-01
python -m pytest tests/test_dialogue_pairwise_v2.py
```

本轮同模型诊断计划22项，实际3次HTTP（含1次格式修复），只有1份有效报告、0个完整镜像对。
第2项返回JSON错层级/缺闭合，格式修复原样返回错误内容；不是token截断，按冻结规则停止。
首个方向认为忠实换词保留委托关系，语言偏好原稿；不能由单方向推断完整语义验收通过。
下一步先改善输出格式稳定性，另冻新协议后再验证，不能补括号并冒充有效评审、覆盖旧结果或刷分。
目前不需要组员重填整套人工评分表。详见[本轮结果](notes/reviews/A_DIALOGUE_PAIRWISE_V2_RESULT_2026-11-11.json)
和[冻结方案](notes/reviews/A_DIALOGUE_PAIRWISE_V2_PLAN_2026-11-11.json)。

### 台词逐字差异与语义观察点：零调用复查（2026-11-11，前轮记录）

新增 `scripts/inspect_dialogue_changes.py`，默认只验证开发对照，不调用模型、不写文件。
按相同台词 ID 列出逐字增删、说话人变化和顺序；保留所有 Unicode、空白和标点，不先清洗文本。
偏移是 **Unicode 代码点的左闭右开区间**，不是 JavaScript UTF-16 索引；重复片段的对齐不是语义证明。

```bash
# 干净克隆可检查两组来源、七个开发版本；作者预期不等于模型实测。
python scripts/inspect_dialogue_changes.py

# 当前工作区有冻结证据时，零调用读回上一轮九组比较。
python scripts/inspect_dialogue_changes.py --include-saved

# 显式导出新私有JSON及可直接打开的静态HTML；需已有data/real_acceptance父目录。
python scripts/inspect_dialogue_changes.py --include-saved --execute \
  --workdir data/real_acceptance/NEW_CHANGE_INSPECTION

# 重新计算并核对保存的JSON/HTML，不重新评分。
python scripts/inspect_dialogue_changes.py --verify-dir \
  data/real_acceptance/dialogue-change-audit-20261111-01
```

本机已生成 `data/real_acceptance/dialogue-change-audit-20261111-01/inspection.html`。
页面用红色/删除线标出删除、绿色/下划线标出新增，不含脚本、表单、外部资源或自动应用入口。
它是**组织者审计页，不是盲评材料**：包含已保存模型偏好、Agent标注和开发预期，请勿冒充独立人工回执。

此次程序可明确展示历史候选新增“的”和逗号，并反驳两个被Agent显式定位的“只加逗号”说明。
模型原报告不改写；这不意味着程序能自动理解所有自由文本理由。
“受托转告”和“今日重复”的观察点绑定原文引文、台词 ID 与输入 hash；锚点变化只要求复查，
不直接判为语义失败。保意换词可能使锚点消失；“不是我妈让我转告你”也能保留原关键词却反转含义。

新开发对照含两个来源、七个版本（四个作者预期保意、三个预期破坏），包括上述反例；
它们依据已知问题编写，不是独立留出集。本轮语义模型验证为 `NOT_RUN`，不能把工程测试通过
写成“七个版本已被模型正确识别”。既有九组模型意见和全部旧证据保持不变。

离线测试：`python -m pytest tests/test_dialogue_change_audit.py tests/test_dialogue_pairwise.py`。
设计见 [A_DIALOGUE_CHANGE_AUDIT_PLAN](notes/reviews/A_DIALOGUE_CHANGE_AUDIT_PLAN_2026-11-11.json)。
本轮记录见 [A_DIALOGUE_CHANGE_AUDIT_RESULT](notes/reviews/A_DIALOGUE_CHANGE_AUDIT_RESULT_2026-11-11.json)：
Python1890通过/16跳过；真实Chromium核对16案例、36行对及增删标记、桌面/窄屏，无外网请求。
实验设计技能指导了正反对照与样本范围，方法出处已写入记录；不是量表获得质量认证的证据。

### 备用 v0.2 人工材料：七组、三席位（2026-11-11，已非推进前提）

已将上述保存的真实调用材料整理成新评审包，**尚未收到本轮真人回执**。
给组员只发[新版操作指南](notes/handoffs/TEAM_DIALOGUE_V2_REVIEW_GUIDE_2026-11-11.md)及其自己的ZIP；
本节、冻结方案和验收报告供组织者使用，不要作为评审前阅读材料发出。

固定纳入三组新措辞提案、一组历史锚点、三组合成对照，全部七组都评，不挑高分案例。
四组真实提案使用原样保存的成对v0.2模型评分；三组对照只有改动版有本轮模型报告，
验证其绑定但不补造原版分数，因此不进入成对模型差值。人工回执收齐后再分组讨论。
原始PASS/理由矛盾、降分、null和先前失败都保留，本次不重跑模型或替人打分。

```bash
# 无模型、无写入预检；需要本机保存的私有真实材料，干净克隆不可凭空生成。
python scripts/prepare_dialogue_v2_review.py

# 仅显式执行才创建全新目录；已有目录拒绝覆盖。
python scripts/prepare_dialogue_v2_review.py --execute \
  --output data/human_review/NEW_V02_PILOT
```

当前可分发包在 `data/human_review/dialogue-v02-seven-pairs-20261111-01/`，三份分别是
`reviewer-1.zip`、`reviewer-2.zip`、`reviewer-3.zip`。每包仅有离线HTML、公开packet及操作指南，
不含模型评分、对照预期、答案映射、旧回执、密钥或数据库；不要发送整个目录。
每人完成七组两版，页面明确量表 `dialogue-quality-0.2`，可下载草稿后分段完成。
代码/指南可入Git，私有证据和ZIP在ignored `data/`，不会随代码自动推送。

新轮沿用三席位协议，但study/packet哈希独立；不能把协议名称里的v2误解成量表版本。
旧四组v0.1包与原始回执字节不变，不能改名导入新包。旧2号仍按用户要求不纳入旧轮主要解释；
新轮三个席位从零收集，不沿用旧答案或擅自排除某位新回执。已看过相关材料须声明暴露。
种子20261111固定顺序及A/B分配；全21次呈现中来源标签为A/B各10或11次，各场只能2:1，
不宣称完全位置平衡、完全盲评、三个评审等于三份独立故事样本或量表已通过统计验证。

收到回执后原样保留，使用新study收件，输出一个新文件：

```bash
python scripts/dialogue_human_review.py summarize \
  data/human_review/dialogue-v02-seven-pairs-20261111-01/organizer-private.json \
  /path/to/reviewer-1-response.json /path/to/reviewer-2-response.json /path/to/reviewer-3-response.json \
  --output data/human_review/dialogue-v02-seven-pairs-20261111-01/summary-human-01.json
```

可以只传已有回执提前检查，缺人仍为AWAITING_REVIEW；收齐仅进入NEEDS_DISCUSSION。
保持null、少数意见及每项理由，不自动选优、发布或宣布评分可靠。校验只证明结构/引用/版本匹配，
理由是否充分、PASS与理由是否矛盾仍需内容复核。先看三组新材料，再单列历史锚点和对照，
不将旧v0.1与新v0.2结果混成“提升率”。

复验：`python -m pytest tests/test_prepare_dialogue_v2_review.py tests/test_human_dialogue_review.py`。
在 `apps/web` 执行 `node scripts/check-human-review.mjs /absolute/PILOT /absolute/NEW_SYNTHETIC_DIR 3 7`。
浏览器测试答卷全部为SYNTHETIC，只能放独立测试目录，不能发给组员或当作正式回执。

冻结方案：[A_DIALOGUE_V2_HUMAN_PLAN](notes/reviews/A_DIALOGUE_V2_HUMAN_PLAN_2026-11-11.json)；
工程验收：[A_DIALOGUE_V2_HUMAN_MATERIALS_RESULT](notes/reviews/A_DIALOGUE_V2_HUMAN_MATERIALS_RESULT_2026-11-11.json)。
实验设计技能用于事前固定样本/分配与避免伪重复；方法出处为下节的Scientific Agent Skills，
已核对当前arXiv记录并写入冻结方案，不作为本项目量表已获验证的证据。

### 台词人工试评：离线收集与对照（2026-11-07，历史版本）

发给组员的独立操作说明见 [台词质量人工评审操作指南](notes/handoffs/TEAM_DIALOGUE_HUMAN_REVIEW_GUIDE_2026-11-07.md)。
仅发送该指南及分配给该人的ZIP；下方组织者设计细节不作为评审前阅读材料。

工具已完成，不代表量表已校准。2026-11-11已收到3份原始回执；按用户决定，当前主要参考1号和3号，
2号完整保留但不用于本轮主要解读，不修改原三人协议或把两份评审包装成三人校准完成。保持 `DRAFT_NOT_CALIBRATED`
和 `KEEP_ORIGINAL`，不自动改稿/发布。独立工具不接正式 API，不需模型密钥，不产生模型调用。

本轮固定设计：3组自编风险对照（知情范围、转述归属、有意义重复），加1组已保存真实模型
停顿改稿（自编medium样例第1场）。当前按三名组员准备，每人独立完成4组，不将场景拆分给不同人。
这些是4组场景，不能将两版本、五维度或三名评审展开成
更多独立样本，也不代表自然小说总体。原文/人物/规则在每对中完全相同，台词才是待比较对象。
只用同一prompt版本的原稿/改稿评分，不混用旧0.1.2与0.1.3；控制样例未加载模型分数，不补造。
种子20261107固定场景顺序及A/B标签；第二席位反转第一席位场景顺序、逐场交换A/B。
第三席位将第一席位顺序循环移一位，并用另一次固定洗牌将来源在A/B中均分；4组时整体12次
呈现中来源为A/B各6次，但每场三人只能做到2:1，不宣称每场完全平衡或完整拉丁方。
采用标准库实现，不新增numpy/pandas依赖。隐藏来源标签/模型意见/控制预期，但保留
原文和台词ID供引用，措辞或先前接触仍可能暴露来源，所以不宣称完全盲评或评审独立性已认证。

先由组织者检查并生成包（所有输出必须是新目录，不覆盖旧证据）：

```bash
# 只检查3组固定对照，不写文件；加下面三个输入参数可只读检查4组。
python scripts/dialogue_human_review.py plan --reviewers 3

# 本地已保存真实材料；干净Git克隆不含data/，不能凭空重建旧模型评分。
python scripts/dialogue_human_review.py prepare \
  --reviewers 3 \
  --database data/real_acceptance/capacity-ladder-20261106-01/medium.sqlite \
  --proposal data/real_acceptance/saved-wording-20261106-01/proposal.json \
  --assessment data/real_acceptance/saved-wording-assessment-013-20261107-01/proposal-assessment.json \
  --output data/human_review/NEW_PILOT
```

给三名组员分别发送 `reviewer-1.zip`、`reviewer-2.zip`、`reviewer-3.zip`，不要发送整个目录、其他席位、
`organizer-private.json` 或本节控制设计说明。每个三人版ZIP包含离线页面、对应公开材料和同一份
`操作指南.md`，不含密钥、
数据库、模型分数或答案映射；但包含必要的原文片段，只发给被授权评审的组员。

评审操作：解压→用Edge/Chrome打开 `review.html`→读量表→独立填写各版的5项分数和5项
约束及理由→选择当前台词、复制连续原文作定位→填写偏好和理由→下载完整回执JSON，发回A。
选择均无默认答案；缺依据选null/UNCERTAIN而非3分/PASS。有明确缺上下文标记的维度只能null。
填写匿名代号、如实标注是否先看过模型分数/标签/别人答案，不让模型代填，不提前讨论答案。
页面支持下载/导入草稿，不联网、不上传、不自动保存；关闭前下载草稿，否则填写会丢失。
定位引用仅检查存在，不能证明评分理由正确；偏好不是改稿采用授权。未完成草稿不能当回执。
本轮已在Linux Chromium验收文件打开、草稿恢复和下载；Windows手工运行未验证。

本轮新包在 `data/human_review/dialogue-pilot-three-reviewers-20261107-01`；页面顶部显示“三人版”。
三人版协议为 `human-dialogue-pilot-v2-three-reviewers`。旧两人版v1及其包/回执/哈希保持兼容和不变，
CLI不传 `--reviewers` 时仍按旧版2人生成；新旧包不能混收或改名转换。如已填写旧包，保留历史，
新包重新填写并声明已有接触。旧包的AWAITING_REVIEW/0回执是生成时快照，不追改历史文件；
当前收件情况以上方2026-11-11更新为准，v0.2尚未收集新真人评分。

组织者收到后先保留原始回执；可导入一份或两份，缺第三份时仍返回 `AWAITING_REVIEW`：

```bash
python scripts/dialogue_human_review.py summarize \
  data/human_review/NEW_PILOT/organizer-private.json \
  /path/to/reviewer-1-response.json /path/to/reviewer-2-response.json /path/to/reviewer-3-response.json \
  --output data/human_review/NEW_PILOT/summary-v1.json
```

工具拒绝旧版本/串席位、重复席位或重复代号、漏项、非法分数、不匹配的台词引用；校验和不认证
真人身份。三份完整回执仅进入 `PILOT_COMPLETE_NEEDS_DISCUSSION`，列出逐项人工/模型差值、
人工分歧及模型PASS与人工FAIL/UNCERTAIN冲突。收到任意两席位（包括1+3或2+3）也能显示现有分歧，
但不标为完成。三人值始终按席位列明，不按多数票覆盖少数意见。null不填补，分母分别列出；保留所有原始理由、
偏好、先前接触声明，不择优删评审。不要对这些相关评分算“总体准确率”或擅自取平均定胜负。
先讨论分歧，再另立版本调整量表/提示词；新一轮需新场景和新包，不用试评样例调完再声称独立验证。
现有量表文件和真实报告不修改，汇总永不产生自动采用指令或质量提升结论。

复验：`python -m pytest tests/test_human_dialogue_review.py`；在 `apps/web` 执行
`node scripts/check-human-review.mjs /absolute/NEW_PILOT /absolute/NEW_BROWSER_TEST_DIR 3`（旧两人包省略末尾3）。
浏览器脚本生成的 `SYNTHETIC-TEST` 回执只用于工程测试，绝不能当真人结果或混进正式汇总。
代码及固定对照入Git；生成包/私有答案映射/回执均在ignored `data/`，不会自动上传GitHub。

本设计采用experimental-design技能的来源隐藏、顺序平衡和避免伪重复约束；软件方法参考：
Kassis, T., Agarwal, V., He, Y., Patel, D., & Brueckner, A. M. (2026).
[Scientific Agent Skills: A Library of Procedural Knowledge for Research Agents](https://arxiv.org/abs/2609.00065).
该参考不是本项目量表已获验证的证据。

### 容量与台词评分实验接口（2026-11-05，未接生产 API）

后续补验：重复遗漏样例已单独完成（新2请求额度用1，旧预算不重置），跨轮6样例
均有有效报告，但存在高分/建议与硬约束失败不协调，不能自动应用建议。
`check_dialogue_calibration.py --suite complex --case meaningful_repeat_changed`可只选
该固定样例，仍默认dry-run、最多2请求。`python scripts/read_dialogue_diagnostic.py DIRECTORY`
离线输出可读审阅文本；加 `--output NEW.txt`可保存且拒绝覆盖。报告核验输入/版本/
引用关联后显示原文依据、硬约束、分项意见及未审建议，不生成总分，不写回候选。

复杂评分诊断可用 `check_dialogue_calibration.py --suite complex`（默认dry-run），覆盖
知情范围、转述归属、有意义重复3场景各2版本。`--budget-from DIRECTORY`仅允许同一
输入/标准/预期在显式更新prompt后共用原预算，不能重置额度。当前取得5份有效报告，
最后1份需格式修复但8请求预算已满，未完成；见 `notes/reviews/A_DIALOGUE_COMPLEX_DIAGNOSTIC_2026-11-06.json`。
prompt0.1.2要求无法评估的维度保留并填null；被拒结构报告仅留作本地证据，不视为有效评分。

评分scope复测已完成：明确整场范围后，原遗漏样例判FAIL，固定检查项匹配。但仍发现
缺人物依据却给中间分、建议可能传播错误等问题，不能称为完整评分校准通过。
新报告记录prompt/scope；显式声明缺证据的维度会保留原分并标记unsupported，强制
人工复核。所有建议均不可自动应用。见 `notes/reviews/A_DIALOGUE_SCOPE_RETEST_2026-11-06.json`。

台词评分诊断：`python scripts/check_dialogue_calibration.py`默认dry-run；显式
`--execute --workdir data/real_acceptance/NEW_DIRECTORY`运行4个隐藏标签的固定对照，
最多8请求，每次4096输出token，拒绝覆盖旧目录，不改写剧本。首轮发现遗漏句子
被判UNCERTAIN：已新增整场/节选范围契约，待真实复测；不能将此小样本称为审美
校准完成。详见 `notes/reviews/A_DIALOGUE_DIAGNOSTIC_2026-11-06.json`。

medium保存候选已完成浏览器刷新读回、3份Word与完整JSON下载验收（revision15）；
详见 `notes/reviews/A_CAPACITY_MEDIUM_READBACK_2026-11-06.json`。这不是Windows Word
实际排版验收。`serve_chapter_readback.py --capacity-tier medium`提供只读访问；
可用`--quality-bundle PATH`显式加载已保存评分包，实验`GET /experimental/chapters/{project_id}/{run_id}/quality`
使用相同令牌及`source_sha256`参数读取。包包含project_id/run_id/source_sha256/revision/
candidate_sha256/reports；逐场报告必须与当前保存候选重建输入、当前rubric及受支持的prompt版本匹配。
未配置报告返回NOT_ASSESSED，部分场景有报告返回PARTIALLY_ASSESSED，读取不触发评分。
当前真实medium候选第1场已有独立评分包（`data/real_acceptance/saved-quality-20261106-01/quality-bundle.json`），
其余5场未评分。`scripts/score_saved_chapter.py`用`--database`、`--project-id`、`--run-id`、
`--source-sha256`、`--scene-id`绑定一个保存场景，默认仅离线检查；`--execute --workdir`才付费评分，
新隔离输出目录不允许覆盖，每次任务最多2请求（含修复）、每请求4096输出token，不自动改写。
`scripts/propose_saved_dialogue.py`可基于绑定有效的评分目录生成独立停顿提案：指定
`--database --quality-directory --scene-id --target-line-id`默认离线核验；显式
`--execute --workdir`才调用模型。当前仅支持单句逗号/顿号/分号，不允许词语改写，
原稿始终不变。空提案是有效NO_CHANGE，不能据此宣称优化成功。首次真实调用返回
NO_CHANGE（1请求），完整复核见`notes/reviews/A_DIALOGUE_SUGGESTION_REVIEW_2026-11-06.json`。
只读服务可另外传入`--proposal-bundle data/real_acceptance/dialogue-pause-proposal-20261106-01/proposal.json`。
实验网页点击“读取已保存提案”，通过同令牌的`GET /experimental/chapters/{project_id}/{run_id}/proposal`
及`source_sha256`参数读取；服务重建当前候选输入并校验绑定与完整提案。支持pause0.1和wording0.2，
旧wording0.1不接受。无包显示NO_PROPOSAL，空修改显示NO_CHANGE，存在修改显示PROPOSED及原稿/修改后/理由。
读取不会调用模型或写入剧本，没有自动应用入口；原稿评分不能代用为修改后评分。
真实保存的NO_CHANGE已完成浏览器读回。有修改提案及前后评审已通过真实HTTP/SQLite浏览器测试，
但该测试使用模拟评分，不能冒充真实模型改写验收。

有实际修改的当前绑定提案可用`python scripts/score_saved_proposal.py --database PATH --proposal-bundle PATH`
进行离线检查；默认0调用、不创建文件。NO_CHANGE直接跳过，连显式execute也不评分。
另加`--execute --workdir data/real_acceptance/NEW_DIRECTORY`才执行两个新评审调用：先原稿后提案，
不复用旧分数，不将修改理由或旧评分传给评审器。总上限4次HTTP请求（包含JSON修复），每请求4096输出token；
失败即停止，输出目录禁止覆盖。评分后重新检查保存候选和提案，变化则不保存完整报告包；原稿从不改动。
这是分别评分而非盲评试验，也未建立裁判独立性，不能只凭分差宣称质量提升。
读回服务同时提供`--proposal-bundle PATH --proposal-assessment-bundle PATH`可展示绑定的两份报告；
未配置为NOT_PROVIDED，验证通过为ASSESSED_MODEL_OPINION，不代表人工签收。
服务重建输入/当前rubric并核对哈希，前端再次核对逐句引用、版本和归属；缺失、交换或错配的报告拒绝展示。
该历史阶段使用`dialogue-quality-0.1.3`（当前新调用为0.2.0，见上方新版本小节）：评分器只输出评审、不改写，并不要求候选逐字不变；
候选仍须满足事实、意图、归属、否定范围、动作顺序、关键对白及有意义重复的约束。
历史固定输入模板保留原文以维持计划/提案/输入哈希，新提示词只对这个完整模板明确区分操作前缀；
其他规则中的“逐字保留/禁止措辞改写”不得被忽略。引用必须来自实际待评的`lines`，不能假称其等于原文。
已保存的`0.1.2`报告仍可只读校验与展示，不重评、不改分、不改原始理由；未知版本拒绝，
原稿/提案的两份报告必须使用相同prompt版本和rubric。网页显示报告版本及解释可靠性边界，
旧报告另有历史歧义提示。兼容校验使用纯函数，不调用模型；哈希不是真实性签名，理由正确性不在机械认证范围。
规则分离及旧报告兼容性记录见`notes/reviews/A_QUALITY_RULE_SEPARATION_2026-11-07.json`。
随后对同一原稿/保存提案完成`0.1.3`限额真实复测（2请求、19,305报告token、无repair），
提案报告未再声称“未发生改写”，但原稿报告又称“个别措辞略有差异”，实际四句与结构化
原文逐字一致，因此解释可靠性仍未解决。原稿四维4/人物5、提案五维5均只作模型意见，
不自动采纳，不能跨提示词版本拼接分数来证明提升。新报告和浏览器证据位于
`data/real_acceptance/saved-wording-assessment-013-20261107-01`，旧报告原样保留。
预先冻结设计与完整复核见`notes/reviews/A_QUALITY_013_REAL_DESIGN_2026-11-07.json`和
`notes/reviews/A_QUALITY_013_REAL_RESULT_2026-11-07.json`。

容量与质量链路的当前验收边界、无密钥复验命令及提交检查见
[集成 PR 说明及验收指南](notes/handoffs/A_CAPACITY_QUALITY_PR_READY_2026-11-07.md)。
本地回归通过不等于远端 CI 或可合并性已验证；3 万字符档目前只完成离线导入读回。

只读评分/提案页现已独立展示“程序字面对照（非模型意见）”：使用当前保存运行的结构化原文，
按同场景台词ID比较原稿及提案，列出逐字相同、文字变化、整场未包含的原文ID及无法确定项。
文字比较包含空格和标点，说话人ID变化单列；同文不同ID不合并，重复ID、缺少场景/来源或跨场景
匹配不猜测。对照继承报告的当前运行/版本校验及旧响应隔离，不改后端契约、评分输入、历史报告或原稿。
这不是原文抽取准确性、语义、顺序或质量认证，也不自动判断模型自由文本理由的真伪。
真实medium第1场已读回验证：原稿4句相同，提案3句相同/1句变化，归属未变；模型错误理由仍原样展示。
证据`data/real_acceptance/literal-dialogue-readback-20261107-01`；实现及边界记录见
`notes/reviews/A_LITERAL_DIALOGUE_COMPARISON_2026-11-07.json`。本轮0模型调用、原稿和新旧报告均未修改，
提案仍不采纳。不要把“逐字相同”或高分当成内容签收，也不要继续刷分代替事实复核。
硬约束失败先于高分展示，无自动应用入口。`cd apps/web && npm run e2e:chapter`运行隔离浏览器回归，
只使用模拟模型输出、不需要API密钥；已纳入CI配置，远端结果仍以提交后的实际检查为准。
人工提案确认的独立服务配置另用 `npm run e2e:decision` 验证，已单独加入 CI；
它检查合成复核声明、原稿不变、独立版本、Word/JSON 导出及刷新读回，不是真人内容签收。
开发依赖安全维护（2026-11-15）：Vitest 使用 4.1.12 补丁；仅对
`@typescript-eslint/typescript-estree` 的 `minimatch` 定向覆盖为 11.0.1，未全局替换旧版依赖。
这属于跨主版本覆盖，需保留 `npm run test:dependency-compat` 的 CommonJS、glob 边界及实际解析器
允许/拒绝测试；上游正式支持已修复版本后再评估移除此覆盖并调整检查。
CI 同时检查运行与开发依赖，`npm audit --audit-level=moderate` 阻挡中风险及以上告警。
当前审计零已知告警不代表没有未知漏洞；仍以每次锁文件安装及实时审计结果为准。
措辞提案另走`packages/agent/dialogue_wording.py`，不放宽原有标点模式。保护片段仅是
机械约束，不认证语义，提案始终不自动应用。
保存候选已接入`propose_saved_wording.py`。先离线查看当前场景的台词、绑定和输入摘要：

```bash
python scripts/propose_saved_wording.py \
  --database data/real_acceptance/capacity-ladder-20261106-01/medium.sqlite \
  --quality-bundle data/real_acceptance/saved-quality-20261106-01/quality-bundle.json \
  --scene-id scene:capacity-medium:0001
```

默认0模型调用，不创建输出目录；须有该场绑定有效的保存评分，但高分并不授权改写。
计划JSON包括`binding`、`scene_id`、`prompt_version`、`quality_bundle_sha256`、`expected_before`
和`plan`（input_sha256/target_line_id/objective/protected_in_order/occurrence_overrides）。
可参考`notes/fixtures/wording_plan_medium_scene1_line3_v0.2.json`：只改善第1场第3句连读，
保护“第1号档案室／登记／核对完了”的原顺序与次数，不触碰别句的操作顺序或否定。
该计划已完成一次真实提案与分别评审读回，但未采纳、未人工内容签收；其ID/hash仅适用于对应保存候选。
命令增加`--plan PATH`仍仅检查；另加`--execute --workdir data/real_acceptance/NEW_DIRECTORY`
才执行1次逻辑提案，最多2次HTTP请求（含JSON修复），每次4096输出token，不自动重试、评分或应用。
调用后重新读取候选、计划、评分文件；变化或提案违规则只保存失败诊断，不保存可读回提案。
成功保存`proposal.json`可交给前述`score_saved_proposal.py`显式评分（另有最多4次请求额度），
再用`serve_chapter_readback.py`同时配置提案和评审包读回；NO_CHANGE在下游直接跳过评分。
旧标点提案脚本仍仅允许标点，不能用新入口绕过单目标、精确before、保护片段或版本绑定。
真实验收记录：`saved-wording-20261106-01`生成“第1号档案室的登记，核对完了。”，
`saved-wording-assessment-20261106-01`保存原稿/提案两份新评审及浏览器截图。实际共3次请求，
26,363报告token、无repair。两版模型硬约束均PASS，但自然度/表演/节奏原稿4、提案3；
提案评审还在一条规则理由里误称“未发生改写”。功能读回通过不等于质量提升，原稿保持不变。
浏览器脚本参数依次是质量目录、提案目录、分别评审目录，以及可选的新证据输出目录：

```bash
cd apps/web
node scripts/check-chapter-quality-readback.mjs \
  ../../data/real_acceptance/saved-quality-20261106-01 \
  ../../data/real_acceptance/saved-wording-20261106-01 \
  ../../data/real_acceptance/saved-wording-assessment-20261106-01
```

需提前启动只读回环服务（同时配置quality/proposal/proposal-assessment三个包）、实验前端和
`CHAPTER_EXPERIMENT_TOKEN`。该命令仅读回、拒绝覆盖已有browser-readback目录，不重新调用模型。
本次证据目录已存在，不应原样重跑覆盖；复验旧报告时可追加一个尚不存在的输出目录，
例如`../../data/real_acceptance/NEW_READBACK_DIRECTORY`，原报告目录不需要复制或修改。
详见`notes/reviews/A_SAVED_WORDING_REAL_RESULT_2026-11-06.json`，原始模型意见未被修饰或改成通过结论。
措辞prompt0.2默认保持每个保护片段的出现次数；只有计划明确填写`occurrence_overrides`
才允许减少，防止默认把有意义重复删掉。旧0.1试验记录保持原样，不作为0.2真实调用证据。
`python scripts/check_dialogue_calibration.py --suite anchors`默认离线检查两组否定/顺序
反例；显式execute最多6请求，首次4请求与预期均匹配，但不是通用语义准确率认证。
`python scripts/check_wording_trial.py`默认离线；`--execute --workdir`执行固定合成样例的一次提案及两份同期隐藏标签评分，
总上限4请求（含修复）。首次实际3请求，模型在单个冗余样例上给提案更高分，但不构成
普遍改进证明，详见`notes/reviews/A_WORDING_TRIAL_2026-11-06.json`。
实验网页候选下方点击“读取已保存评分”可读取报告，
未配置评分包明确显示未评分，不会触发模型。硬约束优先展示，分项分数和建议只供人工复核，
切换运行或版本会清空旧报告；没有自动应用建议按钮。哈希校验不等于来源真实性或语义认证。
`node apps/web/scripts/check-chapter-readback.mjs DIRECTORY medium`在已有回环服务上
验收且拒绝覆盖旧证据。`python scripts/inspect_capacity_quality.py DIRECTORY --tier medium`
仅核验已保存候选可绑定评分输入，不调用模型、不生成分数、不修改候选。

后续验收更新：medium使用显式8192生成额度后，6场景/2角色本候选已保存读回，24句
台词匹配；累计22/24请求（本轮7次，含一次台词纠正）。生成全部正常结束，第一场
4169输出token。重复段落被压缩，字面覆盖仍要求复核，不能宣称完整语义自动通过。
报告 `notes/reviews/A_CAPACITY_MEDIUM_RETRY_2026-11-06.json`；生产限制未变。

最新容量结论（2026-11-06）：small两章候选已生成；medium 13006字符/6章分析及
显式接受完成，但生成第3场触及4096输出token上限而失败。15/24请求已使用，未自动
重试、未发布部分结果。中档完整生成尚未通过；大档仅离线验证。下一步处理生成
输出预算，不据此扩大生产输入限制。详见
`notes/reviews/A_CAPACITY_MEDIUM_GENERATION_2026-11-06.json`。下面保留阶段过程说明。

2026-11-06容量阶梯进展：3278/13006/32353字符（2/6/12章）的压力样例已通过实验
入参验证和完整SQLite读回；这是模板化登记核对文本，不代表文学复杂度。最小档仅
第一章1638字符完成真实分析（2请求，四句台词oracle通过），尚未完成该档整篇生成；
中/大档未调用模型。不要据此宣称3万字生成可用或取消生产限制。
`python scripts/check_capacity_ladder.py` 默认只输出离线报告；显式传
`--output-dir data/real_acceptance/NEW_DIRECTORY` 才保存样例/检查点/报告，拒绝覆盖。
`python scripts/check_capacity_model.py` 默认dry-run；显式
`--execute --directory data/real_acceptance/NEW_DIRECTORY --tier small` 只分析该档第一章，
最多4请求（含repair）、每请求40000输入字符/4096输出token，不自动签收或生成。
详细阶段证据见 `notes/reviews/A_CAPACITY_LADDER_2026-11-06.json`。

后续更新：small两章完整生成/保存读回已完成，累计6请求，8句台词全匹配；两个场景
输出1259/3452 token，均未触及4096上限。第一章把17登记条目压缩为一个带17段来源
的摘要，第二章逐条保留。字面marker检查仍要求复核；agent按允许压缩规则检查后
认为本样例可接受，不是自动完整保真认证。报告A_CAPACITY_SMALL_GENERATION_2026-11-06.json。
`python scripts/evaluate_capacity_candidate.py DIRECTORY --tier small`只读检查完整候选，
列出台词差异、未逐字出现的登记标记和压缩段供审阅；REVIEW_REQUIRED不是已证实遗漏。
续跑CLI `continue_chapter_real_model.py --capacity-tier small`使用相应档的数据库和
独立8请求预算，仍需显式revision/request-id/action/arguments；不自动签收或推进。

中档截断后的受控重试：仅 `--capacity-tier medium --action generate` 且参数包含
`"retry":true` 时可显式加 `--generation-8192`。该实验配置将生成输出额度设为8192，
分析额度不变；新增独立8请求生成预算，同时仍扣原24请求累计额度，不重置旧账本。
repair/失败请求同样计数，SDK不自动重试；任一预算耗尽即阻止HTTP。预算预留不退款，
若累计预留成功而阶段预算拒绝，可能多计一次未发出的请求，但不会超额调用。
这一开关不修改生产服务配置。2026-11-07 起实验 Runtime 支持下述逐场保存与显式续跑；
但切换输出额度会改变生成配置身份，不复用旧额度的场景，因此这类重试仍重新生成全部场景。

当前网页上传默认限制为 12000 汉字，生产分析仍只支持单章。以下是隔离的开发
接口，不代表正式 API 已开放多章上传，也不代表已验证真实模型质量或任意长度容量。

无模型调用的容量检查：

```bash
python scripts/inspect_source_capacity.py notes/fixtures/original/tide_ledger_20261104.txt
```

`--batch-chars` 是含段落分隔符的字符预算，不是 token 上限；`--upload-hanzi`
应与部署的 `MAX_SOURCE_HANZI` 对齐。超长段落会标记而不会截断。规划批次不是场景，
尚未实现章内语义切块。默认仍拒绝超预算章节；实验入口现可显式启用下述完整段落分批，
这不改变正式上传限制，也不把预算批次当作语义场景。

实验命令入口：`packages.agent.chapter_runtime.ChapterRuntime(store).execute(...)`。
实验前端支持原文导入、章节分析/复核、人物映射和只读诊断：在启动 Vite 的进程环境设置 `VITE_CHAPTER_EXPERIMENT=true`，
可从项目列表进入“导入文本”，点击“打开跨章工作区”，也可直接访问 `/chapter-experiment`。
开发代理固定指向本机 `127.0.0.1:8001` 的独立实验服务；默认不注册实验页面、不启用实验代理，
也不显示导入页的多章入口。不要把访问令牌放入 VITE
环境变量；在页面密码框输入，仅页面内存保存，可手动清除。浏览器刷新后需重新输入。
读取已有运行时填写项目 ID、运行 ID、初始化返回的 source_sha256，显式点击读取。
新建时填写项目、新运行 ID 和令牌，粘贴带章节标题的原文，点击“保存原文（不调用模型）”；
服务端复用 parse_text 分章并保存，页面回填源文本摘要，最多20万字符、默认每章6000。
可选“按段落拆分长章”将长章分为每单元最多6000字符的处理单元；总量超限、空文本或
无法分段的原文拒绝，不截断；已有运行不覆盖。响应不确定时同页同输入/选项手动重试保留请求 ID，
刷新后请求 ID 会丢失，应先用已知运行信息核对；不要随意换运行 ID 重复导入。
本页不自动启动分析、不自动轮询或重试，原文和令牌均不写浏览器 storage。

**长章段落分批（实验，2026-11-07）**：

1. 导入前勾选“按段落拆分长章”，再显式保存原文。不开启时行为不变；修改选项会产生
   新的导入请求 ID，不会重新解释已有运行。遇到保存结果不确定，先读取核对，不要换运行绕过。
2. “读取操作状态”显示原始章节进度、处理单元进度、当前章/段以及完整来源范围；可展开
   “核对当前处理单元原文”。章节计数不因分段增加，全部单元接受后该原始章节才算接受。
3. 每单元依次显式分析、结构复核、台词归属/复核和人物映射，接受后再分析下一单元。
   同一原章中的人物也不自动合并；需明确选择复用或新建。全部原章完成前不能生成完整候选。
4. 已接受的同章前文可作为有界背景，不是本单元证据。来源、原文、段落顺序及原始章节
   编号不改写；内部分析章 ID 对分段加 `:part:0001` 等后缀，避免重复接受同一处理单元。
5. 保存恢复与上一节逐场失败续跑兼容；分段参数固定在新 v4 检查点中，恢复时重建并校验
   全部分段计划。旧 v1/v2/v3 检查点保留原行为，不静默重新分段。

规则是完整段落分组，不是语义切块：预算包含段落之间的两个换行。支持识别成对中文
弯引号、单双层直角引号、ASCII/全角双引号及反斜线转义；跨段未结束的支持类型引语不拆开。
ASCII 单引号/撇号、特殊排版和其他引号习惯不在可靠识别范围，仍需人工核对；不能保证边界
一定符合叙事语义。单段或连贯引语组超预算、长章引号未闭合/配对不明时明确拒绝，
不在句子/引语中硬切、不丢段落，也不自动整理用户原文。可先人工整理合理边界再新建导入。
分段只限定当前原文体积，不代表整个提示词的 token 上限；schema、背景和输出仍受独立模型预算约束。

离线模拟模型验收：33,328 字符单章→7单元，97,968 字符单章→20单元，最大单元5048字符；
均完成分析、显式映射、逐单元SQLite保存/重开和完整候选生成，逐项检查源段落完整有序。
模拟模型只验证编排、来源与保存流程，不认证对白抽取完整性、叙事语义或真实长文质量。
真实HTTP/SQLite浏览器另验长章拒绝→显式分段→复核阻挡→刷新恢复→候选Word下载。
复验：`python -m pytest tests/agent/test_chapter_units.py tests/test_chapter_split_api.py`；
浏览器复验沿用下方 `npm run e2e:chapter`。上述模拟验收不提供真实模型或无限容量结论。

受控真实长章验收使用 `python scripts/check_segmented_chapter.py`，默认只打印固定计划，
不建文件、不要求密钥、不调用模型。样例为自编8,632字符单章，117个源段、16句明确归属对白，
按2600字符预算分为4单元；不是自然小说质量样本。预算固定为累计22请求、每请求40000输入字符/
8192输出token，传输不重试；已有JSON结构修复也消耗同一本账，不退款或自动追加额度。
执行前阅读 `notes/reviews/A_SEGMENTED_REAL_ACCEPTANCE_PLAN_2026-11-07.json`。
只有显式 `--execute --workdir data/real_acceptance/NEW_DIRECTORY --action init` 才创建新私有
目录、输入/实现指纹与账本，不调用模型；已有目录拒绝覆盖。
`--action inspect` 只读回当前revision和完整候选/原文对照。模型动作analyze/continue/generate
另需进程环境中的DEEPSEEK_API_KEY、当前 `--revision` 与唯一 `--request-id`；每次只执行一个命令。
逐单元核对场景边界、对白和人物身份后，才显式accept，不能按局部ID相同自动复用人物。
只读检查不触发模型；失败、截断、对白不匹配或实现变更即停止，不用换request ID绕过失败回执。
生成结果仍是隔离候选，不能自动发布、改变原稿或把工程核对写成人工签收。

本次真实执行（2026-11-07）用了18/22请求、无截断/repair，四单元分析、16句对白对照、
7个场景片段/2个角色本保存及浏览器Word/JSON读回通过。但**内容验收未通过**：第一场压缩动作
出现3个U+FFFD替换字符，第三场把UNKNOWN擅自写为“夜”；另有两处引语提示残留开引号。
自动报告passed仅在已有检查范围内成立，原始7条顺序部分覆盖WARNING及7条范围INFO保留。
已写入失败内容复核回执并阻断后续命令，没有重试、补写原稿或追加额度；Word只证明如实导出，
不代表内容合格或Windows排版通过。历史失败记录详见
`notes/reviews/A_SEGMENTED_REAL_ACCEPTANCE_RESULT_2026-11-07.json`。不要用这份候选作为已签收演示稿。

后续离线修复（2026-11-07）：`screenplay_generate@v0.1.8` 与生成入口校验同步更新。
新生成的 U+FFFD、孤立代理项或不可导出的控制字符会被拒绝；U+FFFD 只有在所引源段中存在
完整逐字 QUOTE 时才允许，不从别处出现过该字符推断当前乱码合理。场景标题的地点、时间必须
匹配已接受结构，UNKNOWN/null 保持未知，不能凭 ADDITION 理由猜成夜晚；整场仅首块为标题。
这些错误返回固定安全错误码，不触发额外的 QUOTE 修复调用，不发布半套结果。
仅对紧邻精确对白、单一原文来源且与已抽取提示语完全一致的外层开引号做确定性清理；不改对白，
不全局删引号，不明确的嵌套/重复/多源情形保留供复核。此处没有完整语义、因果或内外景认证。
逐场续跑复用键升级并绑定内容契约，新调用前重验缓存；旧完整候选仍可只读打开，不追改历史
文件，也不因此变为新规则验收通过。只读离线重放准确拒绝上述两场错误、在内存中清理两处cue，
原数据库/候选/失败回执及冻结方案哈希不变，本轮没有新真实模型调用。
复验：`python -m pytest tests/agent/test_screenplay_content.py tests/integration/test_single_scene_runtime_chain.py`。
修复与验收范围见 `notes/reviews/A_SCREENPLAY_CONTENT_GUARDS_2026-11-07.json`。显式续场信息
复核入口已完成（操作见下）；台词质量人工试评工具已完成，真实人工回执仍待收集（见上节）。任何新真实生成另立冻结方案，
不在已停止的历史实验上覆盖重跑。

2026-11-11 第3场诊断补充：固定已接受输入进行一次真实生成，发现标题 `PARAPHRASE`
却无 `source_span_ids`，被证据规则正确拒绝；1请求/10412报告token、无截断或修复。旧失败
原响应未留存，不能据此断言历史失败一定同因。新提示词 `v0.1.9` 明确标题也需要可追溯来源：
有当前直接依据时引用原文；若只是展示已接受元数据且当前分段没有直接依据，应明确写为
有理由的 `ADDITION`，不能挂靠无关段落、跨段引用或猜时间。不会自动给坏响应补证据或改标签。
此类失败现在返回 `VS1B_BLOCK_EVIDENCE_REQUIRED`；单场错误详情仅增加安全的块序号。
诊断当时新提示词仅做离线回归，尚未完成真实单场复验（后续进展见下）。内存修正副本仅用于定位，
不能导出或当成新模型产物。原始响应/旧数据库/旧失败回执保持不变。
结果与预算见 `notes/reviews/A_SCENE3_DIAGNOSTIC_RESULT_2026-11-11.json`。

私有证据所在机器可只读重放原响应（不联网、不重试、不产生候选）：

```bash
python scripts/diagnose_saved_scene.py \
  --directory data/real_acceptance/scene3-diagnostic-20261111-01 --replay
```

新诊断脚本默认只输出计划；真实执行要求提前冻结输入、实现、profile和独立目录，最多一逻辑
调用/两次HTTP（含格式修复），任何结果都停止。上述已停止目录不能恢复或重置预算。
私有材料不入Git；首次生成时的代码哈希在plan中，后续离线修复与重放不冒充原始生成代码。

2026-11-11 后续验收：`v0.1.9` 第3场真实验证通过，1请求/8688报告token，标题仅格式化
已确认元数据并明确标注有理由的 ADDITION；原有对白、证据、编号动作与顺序完成固定样本工程核对。
随后另冻方案，复用已接受的8632字符/117源段结构、重新生成全部7场，不复用旧生成前缀。
在线运行用了7/10请求、56958报告token，无截断或修复；第7场单块重复引用同一来源 ID，
因此停止，原记录仍为 **FAILED / candidate=null**。这是引用元数据问题，不是本次触及 token 上限。

确定性修复只对单块内完全相同的引用 ID 去重，保留首次出现顺序；不改正文、角色或置信度，
不合并重复台词，不宽免未知/越界引用，不多调模型。QUOTE 修正范围检查先于去重。
运行时记录 `screenplay_evidence_normalization=v1`，续场复用键升至 v3 并绑定策略。
保存的7份原始模型响应在新目录零网络重放后得到完整 **7场 / 2角色本 / 16台词**；
规范化、派生、聚合校验及文件读回通过，92项编号动作逐项覆盖，所有台词身份/内容/顺序一致。
这是**真实响应的离线重放候选**，不是一次新的在线端到端成功，亦未作为正式产物发布。
保留7条 SOURCE_ORDER_PARTIAL 和7条 SOURCE_ORDER_SCOPE_LIMITED；AGENT内容核对不是真人签收。
本轮未为该候选验证页面/Word导出、Windows排版或远端CI。原始失败报告与数据均不改。

结果：`notes/reviews/A_SCENE3_V019_RESULT_2026-11-11.json`、
`A_CHAPTER_V019_GENERATION_RESULT_2026-11-11.json`、`A_CHAPTER_V019_REPLAY_RESULT_2026-11-11.json`。
私有证据机器可预览一份新的零网络重放计划（仅输出计划，不写文件）：

```bash
python scripts/check_saved_chapter_generation.py --replay \
  --report notes/reviews/A_CHAPTER_V019_GENERATION_RESULT_2026-11-11.json \
  --directory data/real_acceptance/chapter-v019-offline-replay-YYYYMMDD-02
```

审核并另存新计划后，才可显式追加 `--execute --plan <新计划路径>`；此时仍为零网络，
只写入全新的私有目录，不允许覆盖上述已完成目录。代码变化须重新冻结计划，不能复用旧计划。
未使用 `--replay` 的执行路径是另行预算的真实调用，不能把两者混淆或继续本次已停止的在线预算。

### 在线生成保存文件的只读页面与导出

`/chapter-generation`读取已通过固定样本工程核对的真实在线生成文件，与下方离线重放入口分开。
新增`scripts/serve_generation_readback.py`：核对报告、输入/计划/结果、父报告和单场门槛的冻结
哈希，并将每场原始响应规范化后与保存场景比较，再重派生角色本/聚合VERIFY，必须逐字段一致。
这里只支持每场一份捕获响应的完整生成记录；不支持的修正/局部结果格式会拒绝，不猜来源。
无在线Provider、数据库写入、生成/确认/发布路由；本地文件哈希是完整性绑定，不是第三方身份证明。

以下命令在包含私有证据的工作树根目录执行，先无副作用预检：

```bash
python scripts/serve_generation_readback.py \
  --report notes/reviews/A_NARRATIVE_V0111_GENERATION_RESULT_2026-11-11.json
```

在本机终端设置独立的`CHAPTER_EXPERIMENT_TOKEN`（至少32位可打印ASCII随机值；不是模型密钥，
不要放入URL、Git或截图）。加`--execute`才监听回环端口8001：

```bash
python scripts/serve_generation_readback.py \
  --report notes/reviews/A_NARRATIVE_V0111_GENERATION_RESULT_2026-11-11.json --execute
```

另开终端进入`apps/web`，运行`VITE_CHAPTER_EXPERIMENT=true npm run dev -- --host 127.0.0.1 --port 15174 --strictPort`。
打开`http://127.0.0.1:15174/chapter-generation`→填临时令牌→“读取生成候选”→切换阅读范围→下载。
以上为Bash语法；不要与其他实验后端同时抢占8001/15174。结束时在两个终端分别Ctrl+C停止。
未显式开启实验功能时入口关闭；刷新/清除连接丢弃令牌和候选，不自动重试或回落正式API。
私有`data/`不随Git分发，干净克隆不能仅靠此报告启动；不要伪造文件或旧SQLite成功记录补齐。

页面、Word、JSON都标注`ONLINE_GENERATION_FILE`对应语义、在线run及结构来源run、文件哈希、
原在线请求数和当前读取0调用。`reading_view_version=1`是展示格式版本，不是数据库revision。
新候选仍未发布/未真人签收，下载不改变状态。本次Chromium已核对完整6场、3角色本、4份Word、
完整JSON及刷新；Word段落与页面精确一致、JSON与原候选一致，未授权401、写403、外网0。
输出在`data/real_acceptance/narrative-v0111-readback-20261111-01/`，不是正式发布稿；未验Windows排版。

自动复验：`python -m pytest tests/test_generation_readback.py tests/test_replay_readback.py`。
在本轮只读后端及前端正确启动后，可从`apps/web`用独立新目录执行：

```bash
READBACK_KIND=generation node scripts/check-replay-readback.mjs \
  ../../notes/reviews/A_NARRATIVE_V0111_GENERATION_RESULT_2026-11-11.json \
  ../../data/real_acceptance/NEW_READBACK_DIRECTORY
```

该浏览器命令也需要同一`CHAPTER_EXPERIMENT_TOKEN`，不覆盖已有目录，不提供真实模型调用。

### 离线重放候选的只读页面与导出

`/chapter-replay` 是独立的只读验收入口，仍须显式开启 `VITE_CHAPTER_EXPERIMENT=true`。
它不恢复旧失败运行、不伪造数据库检查点，也不提供导入、生成、确认或发布操作。
服务启动时验证冻结文件与原在线失败的绑定，使用完整保存场景重新执行规范化、角色本派生和
聚合 VERIFY；不创建模型客户端、不需要模型密钥、不写数据库。不能仅靠报告里的 `passed`
跳过内容结构重验。文件哈希用于绑定与完整性检查，不认证作者或人工签名。

在包含私有证据的仓库根目录，先做无副作用校验：

```bash
python scripts/serve_replay_readback.py \
  --report notes/reviews/A_CHAPTER_V019_REPLAY_RESULT_2026-11-11.json
```

要启动页面，在本机终端设置独立的 `CHAPTER_EXPERIMENT_TOKEN`（至少32位可打印ASCII随机值，
不是模型API密钥，不写入Git或截图），然后显式启动只读服务：

```bash
python scripts/serve_replay_readback.py \
  --report notes/reviews/A_CHAPTER_V019_REPLAY_RESULT_2026-11-11.json --execute
```

服务仅监听 `127.0.0.1:8001`；不要与旧实验服务抢占同一端口。另一个终端启动前端：

```bash
cd apps/web
VITE_CHAPTER_EXPERIMENT=true npm run dev -- --host 127.0.0.1 --port 15174 --strictPort
```

打开 `http://127.0.0.1:15174/chapter-replay`，输入令牌并点击“读取重放候选”。以上为 Bash
命令，Windows PowerShell 需使用其环境变量语法；私有证据不随 Git 克隆分发，缺失时应停止，
不能把历史失败库改成成功来代替。刷新/清除连接会清空令牌和旧展示；不自动重试或回落到正式API。

页面可切换完整剧本/两份角色本。Word 导出当前范围，JSON 始终导出完整候选；两者都保留
“真实响应离线重放”、原在线 FAILED、原/新运行及输入/结果/报告哈希、范围警告和未发布说明。
JSON 使用 `reading_view_version`，不把它写成 `checkpoint_revision`；这不是新的在线成功。

2026-11-11 已在 Chromium 中实际刷新重读、下载3份Word和1份JSON：Word每段文字及顺序
与页面精确一致，JSON候选及来源与冻结证据一致，14条范围提示保留；未授权读取拒绝，所有写
请求拒绝，外网请求0、模型调用0。测试服务已停止，未留下常驻进程。
报告：`notes/reviews/A_CHAPTER_REPLAY_READBACK_RESULT_2026-11-11.json`。
导出文件在私有 `data/real_acceptance/chapter-v019-readback-20261111-01/`，不是正式发布产物；
本次不认证完整语义或 Windows Word 实际分页排版。独立自然文本的完整在线复验仍待另冻方案。

常规导入页的多章入口是**隔离工作区入口，不是正式多章发布**：

- 保持正式 API 启动以加载项目元数据，并按下方说明另行启动实验服务；打开窗口本身不启动服务或模型。
- 首次打开时复制当前 TXT／粘贴文本、绑定当前项目 ID，并生成新的实验运行 ID；不提交正式源文档，
  不复用单章运行 ID，不修改正式剧本或角色本。TXT 未读完或单章操作进行中不能打开；DOCX 暂不支持此入口。
- 输入令牌后显式“保存原文”，再“读取操作状态”，按下方流程复核、映射人物和生成候选。
  输入限制和服务端预算不变，服务不可用不会回退到正式 API，也不会自动重试。
- 关闭窗口保留原页草稿；仅在当前导入页内存保留实验文本副本、分段选项、项目/运行/摘要及导入请求 ID，
  **不保留令牌**。再次打开恢复实验副本，不重新复制已经改动的单章草稿。重新输入令牌后可显式读取保存状态。
  响应不确定时，同样输入的手动重试保留原请求 ID；单纯重新输入令牌不改变请求 ID。
- 窗口内“清除连接信息”清除文本、摘要及令牌，并创建新的本项目运行 ID，不删除服务端记录。
  请求期间禁用关闭按钮；离开/刷新浏览器仍不能取消已到达服务端的任务，需核对版本和占用状态。
  切换项目会清空旧草稿和实验会话；刷新/离开前请记录项目 ID、运行 ID、SHA256，之后通过独立实验页恢复。

页面区分待确认、失败、分析完成和执行占用，不把任何状态视为剧本已生成；不能判断
占用 worker 是否存活。支持显式生成实验候选，不支持正式发布或解除占用。
工作台流程：点击“读取操作状态”同时检查最新版本和占用；每次模型命令须勾选费用
确认，失败后另须显式勾选重试。分析一章（开启分段时为一个单元）后逐项确认结构/解决别名冲突，再显式继续
台词归属。台词可确认现有归属或显式改派人物（服务端仍校验本场人物范围）；未知
归属不能直接确认。核对原文和候选后，为每个本章人物选择新建/复用，再接受本章。

场景地点、时间需修订时，在**完成结构/台词复核后、接受本单元之前**操作：

1. 在“场景地点与时间复核”选择当前场景及字段，明确填写地点或选择时间；未选择不自动填前场值。
2. 确定值必须选当前场景原文并填写逐字证据摘录和理由。也可明确保留时间未知、或将地点留空为未知，
   此时允许不提供证据，但仍须理由和核对确认；不要求为了接受单元而编造确定值。
3. 若本单元第一场确为同章紧邻前段的续场，可勾选续场选项，明确选择前段已接受值并引用前段原文。
   时间延续要求地点一致，且必须核对中间没有转换；不自动按同名地点合并/继承。跨章、不紧邻、
   当前单元后续场景、未来源段均不可走此入口。前段证据只记在复核记录，不加入当前场景或台词的来源列表。
4. 勾选“我已核对原文”后保存，不调用模型、不自动接受或生成。可查看“场景信息复核记录”中的
   单元、旧值/新值、摘录和理由；刷新/重启后记录保留，新页面版本会清空未提交草稿。之后仍需人物映射和接受。

原模型结构与修订决定分别保存；只有实际出现修订时使用v5检查点，合法旧v1–v4仍兼容。
恢复时逐条重放记录，缺失记录、错误源段/摘录、旧值不符、过期revision等不能静默通过；
已接受单元及已生成候选不开放原地改写。HTTP只读存储拒绝写操作（403），不会触发模型。
当前候选场景ID是局部ID，前段是已接受全局ID，编号可能相同，应结合单元与源段区分。
自动检查仅认证引用存在和范围/状态合法，不认证理由是否正确、是否真的连续，亦无多用户签名。
本轮只读内存复验了旧真实样本的UNKNOWN→DAY决定，原始FAILED回执和产物未修改，不算新的真实验收。
复验：`python -m pytest tests/agent/test_scene_metadata_review.py`、`npm run e2e:chapter`；
完整记录：`notes/reviews/A_SCENE_METADATA_REVIEW_2026-11-07.json`。
同名不自动匹配，多对一复用和未解决复核会阻挡接受；不自动继续下一章。
成功后显示新版本，HTTP 200 的 FAILED 等回执明确显示非成功；响应不确定或冲突时
清除可操作快照，要求重新读取，不能盲目重发模型请求。刷新页面会清除令牌和未提交
选择，已保存复核可重新读取。未知实体等当前不支持的结构问题仍阻挡，不能一键跳过。
此环境开关仅控制 UI，不替代服务端令牌校验。生产构建/preview 不自带开发代理；
若部署实验构建需自行配置同源路由，不可直接公开暴露。当前未启动真实实验服务。

另提供独立应用工厂 `apps.api.chapter_experiment.create_chapter_experiment_app`，默认
`enabled=False`，没有注册到生产 main，也不改变生产 OpenAPI 或上传限制。
启用需显式传 `enabled=True, store=独立实验存储, access_token=至少32字符ASCII令牌`；
模型命令另需显式注入 provider，不会自动使用生产密钥。仅用于可信本机/回环地址，
不要公开部署：共享令牌不是多用户项目权限系统，也没有互联网级限流和请求体限制。
所有接口需 `X-Chapter-Token`。前缀 `/experimental/chapters/{project_id}/{run_id}`：
PUT 初始化（request_id/source_artifact_id/spans/可选 max_chapter_chars、split_long_chapters）；PUT `/source-text`
接收 request_id/text/可选 max_chapter_chars、split_long_chapters，从原文解析并初始化（无 Provider 调用）；GET 读取，
GET `/diagnostic` 诊断（两者用 source_sha256 查询参数）；POST `/commands` 接收下述
命令字段。generate支持保存实验候选，没有正式发布或解除占用 HTTP 接口；没有后台任务，模型命令等待结果。
401 表示未授权，404 表示未启用/不存在，409 表示版本、占用或请求冲突，422 表示
参数/状态不合法，503 表示未配置 Provider 或数据库不可用。HTTP 200 的命令回执仍
必须检查 status：FAILED/CANCELLED/INTERRUPTED 不是生成成功，不应自动重试。
初始化重放也可能返回历史快照，判断最新状态请另行 GET。split_long_chapters必须为布尔值，
默认false。max_chapter_chars在启用分段时限定每单元，否则限定每章，默认6000、最多12000字符；
最多2000段、原始与规范化文本合计最多400000字符的总量保护不变；这不是
模型 token 容量或真实长文质量验证。诊断/原文导入/分析复核/生成候选已有实验页面，正式发布尚未接入。

真实 HTTP/SQLite 浏览器验收（模型输出固定测试数据，不调用真实模型）：在 apps/web
运行 `PYTHON=/path/to/python npx playwright test --config playwright.chapter.config.ts`。
测试自动创建临时数据库，启动127.0.0.1:8001测试后端和15174前端，结束时关闭；端口
占用时拒绝复用服务。覆盖两章导入/结构及台词复核/页面刷新/身份复用和第二客户端
版本冲突、失败后显式仅生成剩余场景，以及长章分段/原章计数/刷新恢复/下载；不是实际模型质量验证。操作系统硬退出/重开数据库
的场景保存验收另见 `tests/agent/test_chapter_scene_resume.py`，同样使用模拟模型。

真实模型接入（2026-11-06）：`python scripts/check_chapter_real_model.py` 默认只做 dry-run。
显式执行 `python scripts/check_chapter_real_model.py --execute --workdir data/real_acceptance/NEW_RUN`
会使用环境变量 `DEEPSEEK_API_KEY` 对自编两章样例的**第一章**做一次真实分析，不自动
签收或生成。目录必须不存在；实际调用最多4次，每次输入（含schema）最多40000字符、
输出最多4096 token。SDK重试关闭；JSON修复/超时/失败均预扣请求额度，SQLite持久化，
不退款、不因重新构造Provider而重置。它是请求预算，不是人民币费用上限。
可选 `DEEPSEEK_BASE_URL`、`LLM_FAST_MODEL`、`LLM_QUALITY_MODEL` 仅用于明确选择的兼容服务；
不得把密钥写入仓库或VITE变量。默认使用DeepSeek，未验证其它服务的行为。
本次真实验收2次调用成功，保存/新store读回/同请求重放不重复调用通过；合计4609个
服务报告token。WAITING_REVIEW在此表示本章待显式人物映射/签收，不代表存在低置信度项。
这不是两章端到端生成、长篇容量或台词评分校准通过。

浏览器使用真实后端时，在后端环境另配 `CHAPTER_EXPERIMENT_TOKEN`（至少32字符ASCII，
不要提交），运行 `python scripts/serve_chapter_experiment.py --execute --workdir data/real_acceptance/NEW_SERVER`。
仅监听127.0.0.1:8001；然后按上文开启Vite实验页面，在页面输入同一令牌。
可用 `--max-requests`、`--max-input-chars`、`--max-output-tokens` 显式设置本次规模；
不传 `--execute` 不启动、不建文件、不调用。默认要求全新目录，拒绝覆盖已有证据。
重开由此启动器创建的服务器目录时，显式加 `--resume-existing`，并使用原来的三个预算值：

```bash
# 只读预检：目录及两个数据库必须存在，预算必须与首次启动完全一致。
python scripts/serve_chapter_experiment.py --resume-existing --workdir data/real_acceptance/EXISTING_SERVER --max-requests 4 --max-input-chars 40000 --max-output-tokens 4096
# 预检通过后，使用同样参数再加 --execute 才启动；仍需在环境中配置密钥与访问令牌。
```

示例中的预算值仅对应首次使用默认值的目录，不能用它们覆盖自己的预算。
启动只接回原数据库，不重置已消耗额度、不解除 RUNNING 占用、不自动调用模型。
缺库、坏账本或预算不同会拒绝，不补建预算绕过计数；不要新建目录/运行绕过已耗额度或占用。
容量分档/扩额 CLI 有自己的多账本布局，继续使用其原有入口，不将其目录套入本启动器。
2026-11-06更新：生成候选持久化及HTTP/UI入口已接入。全部章节接受后，可显式执行
`generate`命令（arguments含target_format，失败重试需retry=true）；页面当前选短剧。
成功保存剧本/角色本/校验报告的实验候选，GET的generation_result读取同一版本结果；
界面提供可读剧本、按角色选择的角色本及校验报告，并保留JSON核对。支持下载当前
阅读范围的原生Word和完整候选JSON；所有文件保留运行/原文摘要/检查点版本/警告及
未正式发布声明。不伪造生产COMPLETED状态，不改变生产产物或正式页面。
失败不提供部分剧本作为完整结果；2026-11-07 起实验 Runtime 可内部保存已验证的单场候选，
显式重试按下述条件复用。成功后拒绝重复生成，同请求重放不重新调用。检查点v3恢复时
重建场景计划并重验人物/来源/角色本/报告；v1/v2兼容，v4另支持固定章内分段计划。完整候选保存与命令完成同事务，
提交失败保留旧版本并维持占用，不自动再调用。

**实验逐场保存与失败续跑（2026-11-07）**：

- 每场 ADAPT → DERIVE → VERIFY 通过后，先保存私有场景检查点，再执行下一场。中途失败
  时 `generation_result.candidate` 仍为空；页面只显示匹配配置的已存场数，不开放半套结果下载。
- 复用绑定项目、运行、原文、已接受结构、目标格式、生成/修复提示词和明确的模型配置身份。
  全部已存前缀在任何新模型调用前重新规范化并校验台词、来源、角色本及报告；损坏、错序或
  绑定不符会阻止执行。校验和不是防恶意篡改签名，数据库须保持私有。
- 输入/格式/模型/输出额度改变时不复用；未知 Provider 身份不复用；历史运行没有逐场记录
  时仍须重做。修改生成/规范化/校验语义时，维护者须同步提升 `generation_key` 的契约版本。
- 页面显式读取最新状态后，仍须费用确认；失败后另须“明确重试失败阶段”，再点击生成。
  普通失败且没有占用时，可重开服务后继续；硬退出、未知异常或提交失败留下的占用则必须
  按下文操作员步骤确认旧 worker 停止、接受未知计费结果并解除，不能直接删除占用行。
- 已复用场景不再次调用模型、不再扣请求额度；之前失败/取消/未知结果的预留额度不退还。
  本次 `logical_calls` 只计本次实际逻辑调用，HTTP/repair 请求仍由预算账本单独累计。
- 最终仍重建整本角色本并统一校验，完整保存成功才开放候选导出；不自动发布为正式产物。
  当前仅实验 `ChapterRuntime` 提供这条持久化链路，直接调用 session 不自动保存单场。

模拟验收覆盖：10 场任务第 8 场失败，重开后只生成第 8–10 场；硬退出后先阻挡，操作员确认
解除后复用第一场；场景写入失败、最终提交失败、旧 worker 写入、配置变化和缓存损坏均受阻。
浏览器经真实 HTTP/SQLite 验证两场任务只补第二场、刷新读回及失败无下载。不是新增真实
模型容量/质量实证；自动后台恢复、正式多章发布及 Windows Word 排版仍不在本次验收范围。
最新真实验收：自编157字符两章样例已通过真实deepseek-chat分析→显式人物映射→
两场景生成→保存→只读浏览器刷新读回及Word/JSON导出。累计6请求、18250服务报告
token，无repair；校验保留2warning/2info，不等于长文能力或完整语义认证。
报告见notes/reviews/A_TWO_CHAPTER_REAL_ACCEPTANCE_2026-11-06.json；本地下载在
data/real_acceptance/chapter-real-model-20261106-01/browser-readback（忽略目录，未推送）。
复现工具：continue_chapter_real_model.py每次仅执行显式命令，默认dry-run，续跑请求
额度8次持久累计；必须先检查候选再提供人物决定，不能自动批量签收。
serve_chapter_readback.py提供loopback只读服务，无Provider并拒绝所有写请求；同样
默认dry-run，执行需--execute --workdir和CHAPTER_EXPERIMENT_TOKEN。前端开发服务
开启实验开关后，可运行apps/web/scripts/check-chapter-readback.mjs WORKDIR验证真实
保存结果的下载，不会触发模型调用；已有证据目录拒绝覆盖。
阅读/导出会检查候选运行绑定、完整角色本和台词一致性；数据缺失或校验失败拒绝导出。
Word为实验候选阅读副本，JSON保留完整候选及来源；均不代表人工内容签收。
浏览器下载及OOXML内容已自动验证；Windows Word实际分页/字体排版尚未人工验收。

先使用下述 store 保存初始 session，随后传入 `project_id`、`run_id`、`source_sha256`、
`expected_revision`、唯一 `request_id`、`action` 和 JSON `arguments`。支持 `analyze`、
`continue`、`review_structure`、`review_dialogue`、`accept`、`generate`；分析、继续归属和生成须显式注入 provider。
成功及可处理的失败返回 `{status, revision, snapshot}`；失败不会自动重试。每个命令
在执行前持久占用该运行，完成后将检查点与请求结果放在同一 SQLite 事务提交。
取消会保存 CANCELLED 后传播取消异常。不同运行可独立推进，不持有跨模型调用的
数据库写事务。同一请求与参数重放返回历史结果（不是最新快照），不再次调用模型；
修改参数复用请求 ID、过期版本、同运行并发请求及执行期间直接 save 均拒绝。
自动保存仅适用于此命令入口，直接操作 session 仍须手动保存。
硬退出/未知异常/提交失败会留下 RUNNING 占用，重启后不会自动抢占或重调模型。
可用 `store.diagnose(...)` 只读检查占用，返回版本、检查点状态、请求 ID 和诊断指纹，
不返回原文或执行 token。CLAIMED 仅表示占用记录存在，不能判断 worker 是否存活。
只读 CLI（不会创建缺失数据库、修改表或解除占用）：
`python scripts/inspect_chapter_execution.py DATABASE --project-id PROJECT --run-id RUN --source-sha256 SHA`。
内部操作员入口 `store.recover_interrupted(...)` 需提供上述源文本绑定、最新诊断指纹
`expected_diagnostic_fingerprint`、独立 `recovery_request_id`、`operator`、`reason`，以及
严格为 true 的 `worker_stopped` 与 `accept_unknown_call_outcome`。必须先在外部确认
旧执行已停止；这两个参数是记录在案的人工声明，不是程序已经验证进程退出。
恢复事务保留最后检查点并增加版本，将原命令标记 INTERRUPTED、使旧执行 token
失效，记录外部调用结果 UNKNOWN；不会杀进程、取消外部调用、发布产物或自动重试。
重复恢复请求返回原回执；过期诊断或不同参数复用请求 ID 拒绝。后续如决定重试，
必须使用新命令 ID 和新版本，已有失败状态仍要求显式 retry。不要直接删占用行。
人工恢复接口没有身份认证，不可直接暴露到 HTTP；该恢复操作尚无 HTTP/前端入口。
此能力不承诺模型恰好执行一次；硬退出后的未保存工作仍可能丢失，外部调用仍可能已计费。

可选章节分析/复核保存：`packages.storage.chapter_checkpoints.ChapterCheckpointStore(Path(...))`
使用独立 SQLite 文件，不接生产数据库。`save(session, expected_revision=0, request_id="...")`
返回新版本；后续保存必须使用加载或保存所得版本。`load(project_id=..., run_id=...,
expected_source_sha256=...)` 返回 `(session, revision)`，不会调用模型。
源文本摘要取 `session.snapshot()["source_sha256"]`，调用端应与实际源文本绑定。
保存必须显式调用：支持初始状态、已确认章节边界、待结构/台词复核、复核后待继续、
分析/归属失败；保留复核/失败/上下文回执。v2 检查点保存复核前候选并重放当前复核
决定，校验本章源文本/归属/待复核列表一致性；兼容此前 v1 章节边界检查点。
启用段落分批使用v4：保存分段契约及预算、原始SourceSpan和单元计划，加载时重新计算，
不得用新预算重新解释旧检查点；未启用分批的运行仍用v2/v3。
恢复后未确认内容仍阻挡接受，结构确认后仍需显式继续归属；失败仍要求显式 retry。
恢复不调用模型，归属重试不重新抽取。v3 支持生成成功/失败的安全结束状态，运行中的
session 不能直接整体保存；Runtime 通过独立内部表保存已验证单场。崩溃时尚未保存的
本场仍须重做。直接调用 session 时应在每次分析/复核状态变更后保存；保存器自身不提供
HTTP 路由，实验命令端点通过 ChapterRuntime 自动保存。
版本比较防止过期写入，请求 ID 仅对保存去重，不保证模型调用恰好一次。
校验和只防意外损坏，不是防篡改签名；文件含原文，需保存在私有目录。
此能力不代表生产恢复或自动崩溃恢复已接通；为兼容保留 snapshot 的
`durable_recovery_supported=false`。实验 API 另以 `generation_progress` 返回匹配当前
配置的内部场数，始终声明 `publication_allowed=false`、`automatic_retry_allowed=false`。

`packages.agent.chapter_analysis.ChapterAnalysisSession` 接收单文档的有序 SourceSpan
与全新的 AgentState。默认每章最多 6000 字符；构造时可选 `split_long_chapters=True`，
按上述段落规则处理，每次分析/接受对应一个单元。通过显式注入的 Provider 执行：

1. `analyze_next(provider)` 仅分析下一章，保留候选，停止等待确认。
2. 有结构待审时使用 `review_structure` 作显式确认/别名归属决定，然后
   `continue_current` 只继续台词分析，不重复结构抽取。未知实体等不支持的复核仍阻挡。
3. 台词待审使用 `review_dialogue`，沿用原有确认/说话人改派规则，不修改原文和置信度。
4. `accept_current(decisions, expected_fingerprint=...)` 必须覆盖全部章节人物；
   映射值 `None` 表示明确新建，已有全局人物 ID 表示明确复用。不能凭同名自动合并，
   多个本章人物映射到同一全局人物会拒绝。复用时保留已有角色资料，不自动吸收新特征。
5. 全章确认后 `generate_candidate` 复用逐场 ADAPT/DERIVE/VERIFY；任一场失败不返回部分剧本。
   失败重试需 `retry=True`。直接调用默认仅返回内存候选；通过 Runtime 调用才保存私有单场
   与完整结果，并在兼容配置下显式复用已验证前缀。

每次操作前取 `snapshot()` 的当前 fingerprint，防止陈旧决定覆盖新状态。
直接操作 session 时进度仅在内存；须使用上述显式 checkpoint 保存或 ChapterRuntime
自动保存才可恢复分析/复核进度。实验 Runtime 的逐场续跑如上，不代表生产级自动断点续跑。
协调器不开放自动发布或后台循环生成。

自第二章起，实验协调器通过 `chapter_context.py` 为结构抽取/台词归属注入已接受
前章的完整原文段落，默认序列化上下文最多 4000 字符。优先最近段落，超长项整段
省略，报告 omitted 数量；不把模型摘要或角色特征当作已证实事件。只有随附原文
引用的人物 ID/规范名进入背景。背景不是本章证据，现有规范化仍只允许本章引用，
跨章同名映射仍须显式决定。这是有界原文背景，不是完整剧情状态/因果记忆。
底层模型调用版本带 `+chapter-context@v0.1`；VS1A trace 保留基础 prompt 版本，
应同时保存 session 的 context_receipts（上下文哈希、字符数、实际调用版本及状态）。
RETURNED 仅表示 Provider 返回，不表示随后的规范化或校验通过。首章不添加背景。
启用章内分段时，自第二单元起使用 `+chapter-context@v0.3-units`，只允许已接受且坐标
严格早于当前首段的原文（包括同章前文）。背景预算与省略计数不变，不允许引用当前/未来
单元或把背景台词重复抽取到当前单元；首单元不添加背景。新版本提供末场原文起止坐标，
不是同场或换场判定；摘录含paragraph_index，便于区分紧邻末场和更早场景。不能自动继承
地点/时间或省略真实转场。显式旧v0.2上下文仍使用旧policy与版本，历史回执不改。

`packages.agent.dialogue_quality.prepare_scene_quality_input` 从实际候选剧本构造
单场评分输入，包含原文、原台词和角色资料；运行/产物归属仍须未来存储适配器验证。
`assess_dialogue(provider, request, rubric=...)` 使用版本化规则
`notes/fixtures/dialogue_quality_rubric_v0.1.json` 或新 `v0.2.json`，输出五维评分及五条保真约束意见，
校验引用、全台词引用覆盖和评分结构。无对白场景不能用空输入伪造评分。
评分不足可为 null；报告始终禁止自动发布，不会改写剧本。引用存在不代表判断正确，
评分规则仍待人工校准。工程端到端测试用fake Provider；另有上方记录的有限真实模型试验，
两者分开计数，均不能代替人工语义签收或总体质量提升证据。

### 原有真实模型验收入口

`scripts/run_real_upload_acceptance.py` 默认只 dry-run。
新增独立实验样本 `--sample tide_ledger`（3029 汉字、4 场、8 条对白），原文与预期
在 `notes/fixtures/original/tide_ledger_20261104.*`。它不改变既有 11 样本历史基线。
当前真实验收记录见 `notes/reviews/A_MAINLINE_REAL_ACCEPTANCE_2026-11-04.json`，
包含改进前的失败与最终通过，不能将选定样例的通过率当成泛化准确率。
以下命令在仓库根目录执行，假设已激活本仓库虚拟环境；设置 `PYTHONPATH=.`，避免共享虚拟环境的 editable install
误导入另一个 worktree。`analyze` 和普通 `resume` 使用真实 Provider，会产生费用。
证据写入独立的 `data/real_acceptance/single-scene-*`，不操作演示/用户项目。

结构复核独立样例：`--sample shared_shopkeeper`（别名冲突）、`--sample uncertain_hour`
（时段不确定，可能不触发低置信度复核）。仅在真实停于 `REVIEW/EXTRACT_STRUCTURE`
且与冻结预期相符时，执行下面两个独立步骤；第一个只应用预先声明的样例作者决定，
不调用模型，第二个会调用真实模型继续台词分析。分析通过后才允许普通 `resume`。
未触发时记录覆盖缺口，不改 confidence 或候选来模拟真实触发。

```bash
PYTHONPATH=. python scripts/run_real_upload_acceptance.py --execute --step structure-review --apply-synthetic-review --workdir <workdir>
PYTHONPATH=. python scripts/run_real_upload_acceptance.py --execute --step structure-continue --workdir <workdir>
```

原始 analyze 证据保留；后续证据另存为 `structure-review-*` / `structure-continue-*`。
离线复评验证回执、原文及运行归属后使用继续分析结果，未完成继续的记录为 INCOMPLETE。
实际覆盖与失败见 `notes/reviews/A_STRUCTURE_REVIEW_REAL_ACCEPTANCE_2026-11-04.json`。

```bash
PYTHONPATH=. python scripts/run_real_upload_acceptance.py --sample dark_archive
PYTHONPATH=. python scripts/run_real_upload_acceptance.py --execute --step analyze --sample dark_archive
```

记下命令输出的 `workdir`。核对 `analyze-quality.json`、结构与原文；若不是预期的
`REVIEW/WAITING_REVIEW`，停止并保留证据，不修改输出/标准答案或不断重试。
以下 `<workdir>` 必须替换为本次输出的路径，不能填生产目录：

```bash
# 只检查阻挡与 UNKNOWN 不可直接确认，不修改复核状态、不调用模型
PYTHONPATH=. python scripts/run_real_upload_acceptance.py --execute --step review-probe --workdir <workdir>
# 仅针对该原创测试文本，按调用前固定的作者设定改派；不代表原文推断或人工验收
PYTHONPATH=. python scripts/run_real_upload_acceptance.py --execute --step review --apply-synthetic-review --workdir <workdir>
# 确认仍不自动生成；显式 resume 后才调用真实模型
PYTHONPATH=. python scripts/run_real_upload_acceptance.py --execute --step resume --workdir <workdir>
```

确认脚本同时检查重复决定重放、不同内容复用决定 ID、过期结构版本。不要用它自动
确认真实用户台词。`resume-input-check.json` 必须通过，生成才会开始。

另起一次 `--sample packing_room --step analyze --execute`，核对分析通过后，在其
**新目录**执行失败隔离验收（不要对已成功或失败的目录重复 resume）：

```bash
PYTHONPATH=. python scripts/run_real_upload_acceptance.py --execute --step resume --inject-provider-failure --workdir <new-workdir>
```

这一步使用本地故障注入，零 ADAPT 网络调用；退出 0 表示“失败隔离检查通过”，
不是生成成功。应得到 `FAILED/VS1B_PROVIDER_FAILED` 和 `fault-check.json`，
剧本/角色本/报告为空且无对应数据库记录或文件。不要把它计为真实服务商故障。
每步保存调用/代码来源；步骤已留下状态证据时拒绝覆盖重跑。运行时产物被 Git 忽略；
可分享的结论和哈希见 [复核与失败验收报告](notes/reviews/A_REVIEW_FAILURE_ACCEPTANCE_2026-11-03.json)。
这些是 TestClient API 验收，不替代 Windows 或浏览器人工验收，也不证明任意小说质量。

### 真实模型浏览器复核与重启读回

这套测试与旧 `e2e:acceptance` 的测试 Provider 场景分开，默认不进入 `npm test` 或
`npm run e2e`。它使用 Linux Chromium、真实 API/存储和真实模型，但改派选择是原创
样本在调用前固定的测试作者设定，**不是真人复核或 Windows 验收**。

#### 从空项目开始的完整上传流程（推荐）

在仓库根目录、已配置真实 Provider 的虚拟环境里执行：

```bash
PYTHONPATH=. python scripts/serve_real_acceptance.py --execute --fresh-upload
```

服务器打印新的 `data/real_acceptance/browser-upload-*` 绝对路径。在另一个终端进入
`apps/web`，将下列占位路径替换为刚打印的路径：

```bash
REAL_ACCEPTANCE_EXECUTE=1 REAL_ACCEPTANCE_MODE=upload REAL_ACCEPTANCE_WORKDIR=<absolute-workdir> npx playwright test --config=playwright.real-model.config.ts
```

测试实际操作浏览器创建项目、选择 `.txt` 文件、点击开始解析，再做 UNKNOWN 阻挡、
改派、显式继续、剧本/角色本/报告与刷新检查；不预先插入项目、分析结果或产物。
使用独立的 `dark_archive_browser_20261103` 原创扩展样本，满足现有前端 300 汉字
最低要求；旧短样本和标准答案不变。这是同一情节的扩展，不算新的独立剧情覆盖。
源文与标准答案在调用前固定哈希，HTTP 上传后核对哈希；标准答案不发给模型。

专用后端仅允许一个项目、一份源文、一次分析及该运行的复核/继续；拒绝重复创建/
上传/分析、其他运行写入及源文哈希不符的分析。写入串行检查，分析/复核后按固定
样本标准核对再允许继续，最多两次 Provider 实例化（分析与改编各一次），不是两个
HTTP 模型请求的硬上限。实际分析包含 EXTRACT/ATTRIBUTE，改编仍遵守生产修正预算。
这层隔离是验收辅助器，**不是生产权限系统或通用语义验证器**。

通过后按下方第 4 步停服、以 `--read-only --workdir` 重启，并用 `readback` 检查；
只读检查还会点击改派后的台词，验证证据面板与本次上传文件的 SourceSpan 一致。
不要对已创建项目的目录重新执行 `upload`，也不要重置库或反复生成直到通过。
失败时先检查保存的报告、identity 与模型调用记录；`--fresh-upload` 不允许同时
指定 `--workdir` 或 `--read-only`，省略 `--execute` 不创建目录、不启动服务。

#### 仅复核既有新鲜分析，以及重启读回

1. 按上文另起一次 `dark_archive` 的真实 `analyze`，检查标准答案通过且状态为
   `REVIEW/WAITING_REVIEW`。不要先执行脚本 `review`/`resume`，让浏览器消费这个新运行。
2. 在仓库根目录启动专用后端（虚拟环境已激活）：

   ```bash
   PYTHONPATH=. python scripts/serve_real_acceptance.py --execute --workdir <workdir>
   ```

   仅监听 `127.0.0.1:18000`，只允许指定运行的复核/继续写入；其他写操作返回 403。
   使用生产 Provider，最多创建一个实例，不提供测试 release 接口或伪造结果。
   现有 Demo 的 8000 端口不受影响。命令省略 `--execute` 仅 dry-run。

3. 另一个终端进入 `apps/web`，执行（把路径替换为本次 workdir 的绝对路径）：

   ```bash
   REAL_ACCEPTANCE_EXECUTE=1 REAL_ACCEPTANCE_WORKDIR=<absolute-workdir> npx playwright test --config=playwright.real-model.config.ts
   ```

   测试自行启动 `127.0.0.1:15173` 的隔离 Vite，不复用已有服务。会实际点击改派、
   继续生成，并检查门禁、未生成时的空结果、剧本/角色本/报告和刷新一致性；普通
   resume 会产生真实模型费用。自动重试为 0，开始前必须仍为待复核状态。
4. 确认运行已结束后用 Ctrl+C 停止专用后端；以只读模式重新启动：

   ```bash
   PYTHONPATH=. python scripts/serve_real_acceptance.py --execute --read-only --workdir <workdir>
   ```

   然后在 `apps/web` 执行：

   ```bash
   REAL_ACCEPTANCE_EXECUTE=1 REAL_ACCEPTANCE_MODE=readback REAL_ACCEPTANCE_WORKDIR=<absolute-workdir> npx playwright test --config=playwright.real-model.config.ts
   ```

   此模式仅检查已完成运行的读回，所有写操作被禁止，Provider 不可实例化。
   结束后停止本次专用服务。不要在生成进行中关服务，也不要重置数据库重新刷通过。

每次浏览器尝试使用新 `browser-upload-*` / `browser-review-*` / `browser-readback-*` 子目录，保留失败记录、
截图、报告、最终结果与代码哈希；不覆盖旧报告。后端调用计数在 `browser-server-calls.json`，
只读服务器单独记录。浏览器流量记录仅含方法/路径/状态，不采集请求头或密钥，trace/video 关闭。
若脚本定位失败，先确认状态未被消费、没有新模型调用；已生成的运行只能用 readback，
不能重复 review。文体提示语与顺序检查覆盖限制仍需另行评估，页面成功不等于完整保真。

### 固定样本离线质量评测

```bash
# 每个样本一份明确选定的历史验收结果（本机保留对应证据时可运行）
PYTHONPATH=. python scripts/evaluate_fixed_samples.py --selection notes/fixtures/fixed_sample_baseline_20261103.json

# 完整保留 30 次历史尝试，包含失败、旧版本问题和不完整证据
PYTHONPATH=. python scripts/evaluate_fixed_samples.py --selection notes/fixtures/fixed_sample_runs_20261103.json

# 也可以明确指定一个或多个目录
PYTHONPATH=. python scripts/evaluate_fixed_samples.py --run-dir <历史验收目录>
```

JSON 报告输出到标准输出；读取原文、结构、生成结果、角色本及来源证据，不调用模型。
核验原文/oracle 哈希、运行归属、台词逐次身份、角色本齐全性与内容、报告状态和源顺序。
`status=PASS` 要求分析与生成均通过；单独分析通过、生成失败不会计作完整通过。
缺失或无效证据不计入覆盖。同一运行的拷贝不能重复计数。
全部指定结果通过且 11 个样本齐全时退出码为 0；缺失、失败或证据无效时为 1。
因此完整历史尝试清单返回 1 是预期的审计结果，不能据此把旧失败当作当前代码回归。

本机历史结果基线为 11/11 通过；其中 `dark_archive_browser` 是 `dark_archive` 的扩展文本。
原始运行目录保存在本机忽略的 `data/` 下，不随 Git 分发；其他电脑缺少文件时会明确
报告缺失。可提交的审计记录见 `notes/reviews/A_FIXED_SAMPLE_BASELINE_2026-11-03.json`，
全部尝试见 `A_FIXED_SAMPLE_EVALUATION_2026-11-03.json`，逐项内容阅读见
`A_FIXED_SAMPLE_CONTENT_REVIEW_2026-11-03.json`。这些记录对应各自的历史代码与输出；
剧情保真、可演性、内心话呈现和跨场连续性的人工签收仍待完成。

### 剧本与角色本的本地导出

在完成生成的运行中，打开“完整剧本 → 导出剧本”或“角色本 → 导出角色本”；
“对照视图 → 导出剧本/角色本”也使用同一面板。角色本页默认导出当前角色，切换
角色会重置面板，避免沿用上一个角色的预览。选择格式后可预览，再点击下载。

- Markdown `.md`：带格式的阅读副本；原文符号经过转义，渲染后显示原文字面内容。
- Word `.docx`：原生 OOXML 阅读副本，支持剧本和角色本；按需加载生成模块。
  页面预览仍为 HTML 文本，不代表 Word 排版。已测试文件包结构，Windows Office
  实际排版仍需另验；不要关闭 Office 安全保护。
- JSON `.json`：完整页面展示模型与导出上下文，**不是 canonical artifact，也不是
  可恢复项目的备份**。不要将它直接送回运行接口或当作数据库/原文归档。

下载要求当前项目匹配、运行 `COMPLETED`、不再需要复核、校验报告明确通过且没有
ERROR。报告未到达、失败或状态不一致时，仍可查看已有页面，但不能预览/下载。
WARNING 不被当作失败或隐藏：运行 ID、运行结果产物 ID 与校验提示始终写入文件，
即使关闭可选文档头元数据也保留；`passed` 不代表完整语义保真。
证据开关仅控制剧本阅读副本中的引用 ID，不是打包原文；JSON 保留全部展示字段。
文件名包含版本/运行标识并做 Windows 文件名清理，下载不修改后端状态或旧产物。
页面显示“已发起下载”只说明请求交给浏览器，请在下载目录确认文件。

导出自动测试包括单测、模拟 API 的浏览器实际下载，以及既有真实产物的只读下载。
若原验收目录已保存过只读服务日志，可显式指定一个新标签保留本次证据：

```bash
PYTHONPATH=. python scripts/serve_real_acceptance.py --execute --read-only --readback-label export-check --workdir <workdir>
```

再按上文 `REAL_ACCEPTANCE_MODE=readback` 命令运行浏览器测试。标签不能重复覆盖日志，
仅支持小写字母/数字/连字符且只允许在只读模式使用。测试会保存实际下载文件，
检查剧本正文、角色切换、运行信息和校验提示；不重新生成，不调用模型。

## Git workflow

`main` should be protected and remain runnable. Work on a focused feature branch, open a pull request, request at least one review, and merge only after relevant checks pass. Shared-contract changes must state their B/C/D impact and update dependent fixtures and generated types in the same integration cycle.

## 契约边界（成员 C）

- 只负责让系统可靠运行：解析、LLM Runtime、存储、API、部署。
- **不负责**「台词是谁说的」等语义判断（成员 B）。
- `SourceSpan` 字段与 ID 规则已对齐 `packages/domain`（A 的 v0.1）。
