# Novel-to-Screenplay-Agent

面向小说 IP 改编的结构化、可追溯、可修正剧本生产工作台。

A contract-first agent that converts one novel chapter into a traceable story structure, a canonical screenplay, and derived rolebooks (P0 milestone).

> 课程项目「人工智能应用实践（2026 秋）」。成员 C 负责运行期地基：文件解析、DeepSeek ProviderAdapter、SQLite、FastAPI、任务运行与部署。

## 期末展示：展示什么，怎么操作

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
5. 范围与不足：当前单章节；局部重写、场景合并/拆分、自动断点续跑未实现。当前优先展示包装，
   暂停生产级恢复和私有候选持久化开发。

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
已有运维工具可显式终止孤立运行，但自动恢复、持久候选断点续跑与持久队列未实现。

项目首页根据最新运行显示状态并恢复对应结果，不需要手工保存 run 链接。
本地结构复核浏览器回归：在 `apps/web` 执行
`PYTHON=/path/to/venv/bin/python npx playwright test --config playwright.structure-review.config.ts`。
它使用独立临时库、真实 API/存储及 **test-only fake Provider**，不会调用真实模型；
使用回环端口 18000/15173，已被占用时会拒绝复用。证据保存在 `data/structure-review-acceptance/`。

## 隔离真实模型验收（开发分支）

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
新评分使用`dialogue-quality-0.1.3`：评分器只输出评审、不改写，并不要求候选逐字不变；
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
这一开关不修改生产服务配置，也不提供逐场持久恢复；显式重试会重新生成全部场景。

当前网页上传默认限制为 12000 汉字，生产分析仍只支持单章。以下是隔离的开发
接口，不代表已经开放多章上传，也不代表已验证真实模型质量或任意长度容量。

无模型调用的容量检查：

```bash
python scripts/inspect_source_capacity.py notes/fixtures/original/tide_ledger_20261104.txt
```

`--batch-chars` 是含段落分隔符的字符预算，不是 token 上限；`--upload-hanzi`
应与部署的 `MAX_SOURCE_HANZI` 对齐。超长段落会标记而不会截断。规划批次不是场景，
尚未实现章内语义切块，章节超过实验预算时协调器直接拒绝。

实验命令入口：`packages.agent.chapter_runtime.ChapterRuntime(store).execute(...)`。
实验前端支持原文导入、章节分析/复核、人物映射和只读诊断：在启动 Vite 的进程环境设置 `VITE_CHAPTER_EXPERIMENT=true`，
访问 `/chapter-experiment`。开发代理固定指向本机 `127.0.0.1:8001` 的独立实验服务；
默认不注册此页面、不启用实验代理，不在正式菜单添加入口。不要把访问令牌放入 VITE
环境变量；在页面密码框输入，仅页面内存保存，可手动清除。浏览器刷新后需重新输入。
读取已有运行时填写项目 ID、运行 ID、初始化返回的 source_sha256，显式点击读取。
新建时填写项目、新运行 ID 和令牌，粘贴带章节标题的原文，点击“保存原文（不调用模型）”；
服务端复用 parse_text 分章并保存，页面回填源文本摘要，最多20万字符、默认每章6000。
超限或空文本拒绝，不截断；已有运行不覆盖。响应不确定时同页同输入手动重试保留请求 ID，
刷新后请求 ID 会丢失，应先用已知运行信息核对；不要随意换运行 ID 重复导入。
本页不自动启动分析、不自动轮询或重试，原文和令牌均不写浏览器 storage。
页面区分待确认、失败、分析完成和执行占用，不把任何状态视为剧本已生成；不能判断
占用 worker 是否存活。支持显式生成实验候选，不支持正式发布或解除占用。
工作台流程：点击“读取操作状态”同时检查最新版本和占用；每次模型命令须勾选费用
确认，失败后另须显式勾选重试。分析一章后逐项确认结构/解决别名冲突，再显式继续
台词归属。台词可确认现有归属或显式改派人物（服务端仍校验本场人物范围）；未知
归属不能直接确认。核对原文和候选后，为每个本章人物选择新建/复用，再接受本章。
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
PUT 初始化（request_id/source_artifact_id/spans/可选 max_chapter_chars）；PUT `/source-text`
接收 request_id/text/可选 max_chapter_chars，从原文解析并初始化（无 Provider 调用）；GET 读取，
GET `/diagnostic` 诊断（两者用 source_sha256 查询参数）；POST `/commands` 接收下述
命令字段。generate支持保存实验候选，没有正式发布或解除占用 HTTP 接口；没有后台任务，模型命令等待结果。
401 表示未授权，404 表示未启用/不存在，409 表示版本、占用或请求冲突，422 表示
参数/状态不合法，503 表示未配置 Provider 或数据库不可用。HTTP 200 的命令回执仍
必须检查 status：FAILED/CANCELLED/INTERRUPTED 不是生成成功，不应自动重试。
初始化重放也可能返回历史快照，判断最新状态请另行 GET。输入实验预算每章默认
6000、最多12000字符，最多2000段，原始与规范化文本合计最多400000字符；这不是
模型 token 容量或真实长文质量验证。诊断/原文导入/分析复核/生成候选已有实验页面，正式发布尚未接入。

真实 HTTP/SQLite 浏览器验收（模型输出固定测试数据，不调用真实模型）：在 apps/web
运行 `PYTHON=/path/to/python npx playwright test --config playwright.chapter.config.ts`。
测试自动创建临时数据库，启动127.0.0.1:8001测试后端和15174前端，结束时关闭；端口
占用时拒绝复用服务。覆盖两章导入/结构及台词复核/页面刷新/身份复用和第二客户端
版本冲突；不是实际模型质量验证，也不是操作系统进程重启恢复测试。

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
不传 `--execute` 不启动、不建文件、不调用。启动器要求全新目录，拒绝覆盖已有证据；
已有运行恢复需通过store/factory显式接回原目录，不应新建运行绕过预算或占用。
2026-11-06更新：生成候选持久化及HTTP/UI入口已接入。全部章节接受后，可显式执行
`generate`命令（arguments含target_format，失败重试需retry=true）；页面当前选短剧。
成功保存剧本/角色本/校验报告的实验候选，GET的generation_result读取同一版本结果；
界面提供可读剧本、按角色选择的角色本及校验报告，并保留JSON核对。支持下载当前
阅读范围的原生Word和完整候选JSON；所有文件保留运行/原文摘要/检查点版本/警告及
未正式发布声明。不伪造生产COMPLETED状态，不改变生产产物或正式页面。
失败不保存部分剧本；显式重试重新生成全部场景。成功后拒绝重复生成，同请求重放
不重新调用。检查点v3恢复时重建场景计划并重验人物/来源/角色本/报告；v1/v2兼容。
保存与命令完成同事务，提交失败保留旧版本并维持占用，不自动再调用。尚无逐场断点恢复。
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
`continue`、`review_structure`、`review_dialogue`、`accept`；前两者须显式注入 provider。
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
恢复后未确认内容仍阻挡接受，结构确认后仍需显式继续归属；失败仍要求显式 retry。
恢复不调用模型，归属重试不重新抽取。运行中和已尝试生成不支持保存；崩溃后未保存
部分必须重做。直接调用 session 时应在每次分析/复核状态变更后保存；保存器自身不提供
HTTP 路由，实验命令端点通过 ChapterRuntime 自动保存。
版本比较防止过期写入，请求 ID 仅对保存去重，不保证模型调用恰好一次。
校验和只防意外损坏，不是防篡改签名；文件含原文，需保存在私有目录。
此能力不代表生产恢复已接通，snapshot 的 durable_recovery_supported 仍为 false。

`packages.agent.chapter_analysis.ChapterAnalysisSession` 接收单文档的有序 SourceSpan
与全新的 AgentState。默认每章最多 6000 字符，通过显式注入的 Provider 执行：

1. `analyze_next(provider)` 仅分析下一章，保留候选，停止等待确认。
2. 有结构待审时使用 `review_structure` 作显式确认/别名归属决定，然后
   `continue_current` 只继续台词分析，不重复结构抽取。未知实体等不支持的复核仍阻挡。
3. 台词待审使用 `review_dialogue`，沿用原有确认/说话人改派规则，不修改原文和置信度。
4. `accept_current(decisions, expected_fingerprint=...)` 必须覆盖全部章节人物；
   映射值 `None` 表示明确新建，已有全局人物 ID 表示明确复用。不能凭同名自动合并，
   多个本章人物映射到同一全局人物会拒绝。复用时保留已有角色资料，不自动吸收新特征。
5. 全章确认后 `generate_candidate` 复用逐场 ADAPT/DERIVE/VERIFY，返回未持久化候选；
   任一场失败不返回部分剧本。失败重试需 `retry=True`；生成重试目前重跑全部场景。

每次操作前取 `snapshot()` 的当前 fingerprint，防止陈旧决定覆盖新状态。
直接操作 session 时进度仅在内存；须使用上述显式 checkpoint 保存或 ChapterRuntime
自动保存才可恢复分析/复核进度。生成阶段仍不可恢复，不代表生产级断点续跑。
协调器不开放自动发布或后台循环生成。

自第二章起，实验协调器通过 `chapter_context.py` 为结构抽取/台词归属注入已接受
前章的完整原文段落，默认序列化上下文最多 4000 字符。优先最近段落，超长项整段
省略，报告 omitted 数量；不把模型摘要或角色特征当作已证实事件。只有随附原文
引用的人物 ID/规范名进入背景。背景不是本章证据，现有规范化仍只允许本章引用，
跨章同名映射仍须显式决定。这是有界原文背景，不是完整剧情状态/因果记忆。
底层模型调用版本带 `+chapter-context@v0.1`；VS1A trace 保留基础 prompt 版本，
应同时保存 session 的 context_receipts（上下文哈希、字符数、实际调用版本及状态）。
RETURNED 仅表示 Provider 返回，不表示随后的规范化或校验通过。首章不添加背景。

`packages.agent.dialogue_quality.prepare_scene_quality_input` 从实际候选剧本构造
单场评分输入，包含原文、原台词和角色资料；运行/产物归属仍须未来存储适配器验证。
`assess_dialogue(provider, request, rubric=...)` 使用版本化规则
`notes/fixtures/dialogue_quality_rubric_v0.1.json`，输出五维评分及五条保真约束意见，
校验引用、全台词引用覆盖和评分结构。无对白场景不能用空输入伪造评分。
评分不足可为 null；报告始终禁止自动发布，不会改写剧本。引用存在不代表判断正确，
评分规则仍待人工校准。当前端到端测试仅用 fake Provider，不能报告真实质量提升。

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
