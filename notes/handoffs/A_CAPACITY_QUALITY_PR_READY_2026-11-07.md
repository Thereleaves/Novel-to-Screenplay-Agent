# 容量与台词质量实验集成 PR 说明及验收指南

日期：2026-11-07。负责人：A。当前分支：`codex/a-mainline-real-acceptance-20261104`。

本轮把老师提出的“输入容量”和“台词质量指标”两项问题推进到了可复验的实验闭环。本地集成检查已通过，实现提交 `a655cb4` 已推送到上述分支；PR 由用户创建，远端 CI 和可合并性尚未验证。

发布补记：本次提交包含完整 122 个文件增量，没有上传运行数据库或密钥。下方验收 JSON 中的 Git 状态是提交前快照，不表示当前实现仍未提交。

建议 PR 标题：`feat: add bounded chapter workflow and read-only dialogue quality review`

## 1 本次提交的定位

这是一份**默认关闭的实验增量**，不替换已有正式上传流程，不放宽正式输入限制，不自动采用改写稿或发布产物。

容量方面，已经完成分章导入、跨章人物映射、人工复核、保存恢复、整本候选生成及下载；真实模型已跑通一个 13,006 字符、6 章、6 场的固定样例。台词方面，已经定义五项评分指标和五项硬约束，接通保存候选评分、受控单句提案、原稿与提案分别评审、只读展示及程序字面对照。

目前不能说“任意长篇均可处理”或“模型已能可靠地自动优化台词”。长输入、生成完成、内容保真和台词质量是不同的验收项，下面分别说明。

## 2 主要改动

1. **跨章运行与保存**：`chapter_analysis`、`chapter_context`、`chapter_runtime` 和 `chapter_checkpoints` 管理章节状态、人物复用、显式复核、版本冲突及占用恢复。失败不发布完整新候选。
2. **预算与失败分类**：`bounded_llm` 记录请求及输入输出预算；`vs1b` 区分输出截断，不把截断当成可任意扩额重试的错误。
3. **台词质量与受控提案**：`dialogue_quality`、`dialogue_wording`、`chapter_quality`、`chapter_proposal`、`proposal_assessment` 负责输入绑定、证据引用、保护片段及两份报告校验。高分不触发自动采纳。
4. **隔离接口及网页**：实验 API 与 `/chapter-experiment` 页面提供导入、复核、生成候选、下载和只读质量复核。网页需显式设置 `VITE_CHAPTER_EXPERIMENT=true`；正式 API 不自动挂载实验服务。
5. **可复验工具**：容量阶梯、保存候选评分/提案 CLI、只读服务、浏览器读回脚本及离线测试。CI 增加了实验浏览器回归，模型输出为明确的测试夹具。

建议按上述顺序审查。当前改动相互依赖，不要只提交字面对照组件而遗漏后端、工具、测试和 rubric 文件。

## 3 容量验收到了哪一步

| 固定样例 | 规模 | 导入与 SQLite 保存读回 | 真实模型生成 | 内容结论 |
| --- | --- | --- | --- | --- |
| small | 3,278 字符，2,564 汉字，2 章 | 通过，本轮重新验证 | 已有 2 场、2 份角色本候选 | 8 句对白匹配；重复动作有压缩，不是逐段复刻 |
| medium | 13,006 字符，10,140 汉字，6 章 | 通过，本轮重新验证 | 已有 6 场、2 份角色本候选，revision 15 | 24 句对白文本、顺序及说话人匹配；仍有压缩与校验提示 |
| large | 32,353 字符，24,972 汉字，12 章 | 通过，本轮重新验证 | **未做真实模型生成验收** | 不能把导入成功写成剧本生成成功 |

样例为可重复生成的编号档案场景，含大量模板化重复，不代表真实长篇小说的全部难度。字符、汉字和 token 不是同一个单位。

medium 首次生成曾在 4,096 输出 token 限额下截断，未发布新候选；之后使用显式的 8,192 生成阶段输出预算完成重试。旧失败记录保留，没有悄悄覆盖。本次仅离线核对保存结果，没有再次调用模型。

仍有这些明确边界：

- 正式上传仍有 12,000 汉字限制，正式分析入口仍是单章。
- 实验导入上限为 200,000 字符，默认每章最多 6,000 字符，可配置每章最大 12,000；这些是工程限额，不是已验收的模型容量。
- 超长单章目前拒绝，不自动拆章或截断原文。
- 生成阶段失败后显式重试会重新生成全部场景，目前不是逐场持久化续跑。
- medium 候选 DOCX 已做浏览器下载和 OOXML 检查，本轮没有新增 Windows Word 实际排版签收。

历史证据：[small 生成](../reviews/A_CAPACITY_SMALL_GENERATION_2026-11-06.json)、[medium 首次失败](../reviews/A_CAPACITY_MEDIUM_GENERATION_2026-11-06.json)、[medium 重试](../reviews/A_CAPACITY_MEDIUM_RETRY_2026-11-06.json)、[medium 浏览器下载](../reviews/A_CAPACITY_MEDIUM_READBACK_2026-11-06.json)。历史文件中的“下一步”仅代表各自记录当时的状态，当前结论以本说明和 `project_state.md` 最新条目为准。

## 4 台词质量验收到了哪一步

五项指标为自然度、人物一致性、情境适配、可表演性、简洁与节奏。每项给出 1–5 分、引用、理由和建议；依据不足时使用 `null`，不伪装成中等分，不计算自动采纳用的总分。

硬约束单独检查：事实与人物意图、说话人归属、无依据新增信息、关键对白遗漏、已确认改编规则。质量高分不能抵消约束问题。具体定义见 [rubric](../fixtures/dialogue_quality_rubric_v0.1.json)，当前状态仍是 `DRAFT_NOT_CALIBRATED`，不是经过人工偏好校准的行业标准。

已完成的真实验证范围是 medium 第 1 场的 4 句对白，其余 5 场没有真实质量评分。一次受控措辞提案仅把“第1号档案室登记核对完了。”改成“第1号档案室的登记，核对完了。”，其他对白保持不变。

- 旧版评审曾给提案更低分，并误称提案“未发生改写”。
- `0.1.3` 评审给提案更高分，却又在原稿理由中误称“个别措辞略有差异”。两次是不同版本的分别评审，不能拼接为质量提升证据，也不是独立裁判或盲评实验。
- 程序字面对照已确认：原稿 4 句相同；提案 3 句相同、1 句变化；说话人均未变。模型原始报告和错误理由不改写、不隐藏。
- 当前决定仍是 `KEEP_ORIGINAL`。没有自动采纳、正式发布或人工内容签收。

程序比较针对当前结构化原文，包含空格和标点；缺来源、重复 ID、跨场景匹配不猜测。字面一致不验证原文抽取是否准确，也不认证顺序、因果、语义或质量。

证据：[真实提案与旧评审](../reviews/A_SAVED_WORDING_REAL_RESULT_2026-11-06.json)、[新版评审复测](../reviews/A_QUALITY_013_REAL_RESULT_2026-11-07.json)、[程序字面对照](../reviews/A_LITERAL_DIALOGUE_COMPARISON_2026-11-07.json)。

## 5 本轮本地集成验证

| 检查 | 结果 |
| --- | --- |
| Python 全量 | 1,289 通过，16 跳过；跳过项不算验收通过 |
| Ruff、compileall、pip check | 通过 |
| Web 单测 | 361 通过，28 个文件 |
| Web lint、生产构建 | 通过 |
| 正式入口浏览器回归 | 11 通过 |
| 隔离跨章与提案浏览器回归 | 3 通过，真实 HTTP/SQLite，模拟模型输出 |
| OpenAPI 重新生成 | 与仓库生成文件一致，无漂移 |
| `npm audit --audit-level=high` | 退出码 0，但报告 8 项 moderate，不是零漏洞 |
| `npm audit --omit=dev --audit-level=high` | 本次报告 0 项漏洞；不代表完整安全认证 |
| 容量三档离线保存读回 | 全部通过，无模型调用 |
| 已保存措辞计划及配对评审 dry-run | 通过，无模型调用、无新报告 |

还使用只包含 Git 已跟踪文件和未忽略新文件的隔离源码副本复验：没有 `.env`、运行数据库、旧 `node_modules` 或 Git 元数据；重新 `npm ci` 后，Python 1,289 项、Web 361 项、lint/build 和隔离浏览器 3 项仍通过。Python 复用了本机已安装依赖，并非新建 Python 环境验收。

本地环境为 Linux、Python 3.13.5、Node 25.9.0；远端 CI 配置为 Python 3.13、Node 24。因此本地结果不能代替提交后实际 CI。已有 jsdom、Node、Ant Design 提醒及构建 buffer/大 chunk 提醒仍有输出，本轮没有隐瞒或为消除提醒放宽检查。

原稿数据库、质量包、提案、新旧配对报告、计划、评分模块、rubric 共 8 个文件的哈希未变。完整记录见 [集成验收 JSON](../reviews/A_CAPACITY_QUALITY_INTEGRATION_2026-11-07.json)。

## 6 组员如何无密钥复验

以下为 Linux/macOS shell 命令；准备 Python 3.13、Node 24 和 Chromium 所需系统依赖。新电脑不需要连接 A 的 SSH，也不需要真实模型 API key。先取得包含本次全部改动的代码；未提交前，单独拉取旧分支不会包含这些文件。

在仓库根目录执行：

```bash
python3.13 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[dev]'
python -m pytest
python -m ruff check .
python -m compileall -q apps packages scripts tests
python -m pip check
python scripts/check_capacity_ladder.py
```

最后一条默认只计算三档输入，不创建文件、不调用模型。若要验证落库与精确读回，可另加 `--output-dir data/real_acceptance/capacity-quality-local-check`；目标必须是全新目录，已有目录不能覆盖。

保持虚拟环境激活，然后执行：

```bash
cd apps/web
npm ci
npx playwright install chromium
npm run lint
npm test
npm run build
npm run openapi:generate
git diff --exit-code -- openapi.json src/api/generated-schema.d.ts
npm audit --audit-level=high
CI=true npm run e2e
npm run e2e:chapter
```

浏览器回归前确保 5173、8001、15174 端口空闲；不要覆盖其他人的服务。实验测试会临时启动自己的 API、SQLite 和前端，结束后关闭，不接真实模型。

`data/real_acceptance` 是本地忽略目录，不随普通 Git 拉取分发。组员可以从源码复验模拟链路和容量输入，不能据此声称自己已复现历史真实模型调用。真实产物回放需另行提供经过检查的专用材料，不上传 `.env`、API key、预算数据库或未获准的小说内容，也不要为了看页面重新执行付费脚本。

## 7 提交及合并检查

1. 确认在本说明指定的活动分支。检查 `git status --short`、`git diff --stat` 和 `git ls-files --others --exclude-standard`；测试时已有 12 个修改文件及 108 个新文件，本轮交接材料另计，不能只检查 tracked diff。
2. 按第 2 节逐组审阅并暂存属于本任务的代码、测试、rubric、CI 和说明。不要 `git add -f data`，不要混入密钥、依赖目录或临时截图；如果期间出现无关改动，保留但不要混进这次提交。
3. 提交前执行 `git diff --cached --check`，检查暂存文件清单；代码若变动，重跑受影响检查。本轮实现已经完成该步骤并提交推送，发布状态见文首。
4. 用户现在可创建以 `main` 为目标、以上述分支为来源的 PR，使用本说明第 1–5 节作为正文基础。创建时确认远端主分支状态与冲突情况，本轮没有判定远端可合并性。
5. 等待 PR 的 Python、Web 两项 CI 真正通过，确认实验浏览器步骤没有被跳过，再完成代码审查。8 项开发依赖 moderate 风险需保留记录、后续独立处理，不执行 `npm audit fix --force` 来强行消除提示。
6. 合并不代表扩大正式能力承诺。仍须保持实验开关默认关闭，不自动重评、改写或采纳高分提案。

## 8 合并后的开发顺序

先稳定这次实验增量，再推进正式入口与跨章流程的整合，让使用者能在正常操作路径进入已有能力，而不只是依靠实验页。随后优先处理生成失败后逐场保存续跑，减少整本重试成本。

台词质量暂不继续反复调整提示词刷分。保留程序事实与模型意见分离，后续用固定样例和人工偏好校准评审；在质量提升没有证据前，提案继续只读、默认保留原稿。3 万字符真实生成和超长单章拆分仍是独立的容量验收任务，不列为本次已完成项。
