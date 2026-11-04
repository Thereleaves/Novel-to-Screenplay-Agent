# AI 交接 A 候选编排主线同步

更新时间：2026-11-03；Owner：A。

## 当前结论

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
