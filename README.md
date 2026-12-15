# 小说转剧本 Agent

把中文小说变成可以分角色围读的剧本。操作者在浏览器中导入全文，生成分场初稿，对照原段核实说话人和剧情，再把当前显示的版本导出为 Word。

## 工作台能做什么

- **万字全文生成**：按完整段落和可识别的跨段引语拆分处理单元。快速模式先生成全文、再集中调整；严格模式支持逐单元确认。已完成的单元保存在 SQLite 中，刷新后可以恢复，失败后可以继续。
- **对白与舞台动作**：程序提取原文引语，模型结合上下文判断是现场发言、转述、心声还是其他用法。确定属于角色的对白按原文回填，保留短答、长对白及识别到的唱词。模型另行编写必要的舞台动作和改编台词。
- **原文对照与导出**：可按角色查看，核对来源段落，调整台词、说话人和动作。Word 按当前阅读范围导出，角色名加粗，动作使用缩进和独立标记。
- **台词质量检查**：围绕自然度、人物一致性、情境适配、可表演性、简洁与节奏五项指标审读场景。模型评分用于辅助复核，人物归属、事实和接话顺序仍需对照原文。[评分与匿名评价样例](apps/web/public/files/答辩证据.pdf)

## 在快速初稿里评分和优化

1. 打开已有的完整初稿，或先生成一份新初稿。在「AI 台词评分与优化」中选一场或全部待评场次。评分以整场对白为单位，不受角色筛选影响。
2. 确认使用现有模型额度，点「开始评分与优化」。系统读取对应单元原文、角色、动作和台词，按 v0.2 量表评估五项质量并检查五项内容约束。只有存在 3 分及以下的维度或明确违规时，才尝试一轮改写。空分不当作低分。
3. 每场至多执行原稿评分、改写、复评三步，每步结构化输出异常时可能有一次格式修复请求，均计入原账本。原文直引和已复核台词受到保护。每场最多改六句，不能修改说话人、顺序或增删行。没有合适的改法时保留原稿。
4. 展开场次，对照原句、原段、建议和分项得分。复评沿用同一量表，不传入原稿评分。模型判断可能有误，硬性检查有失败或不确定项时无法采用。其余候选也须人工核对后选择「采用本场优化稿」或「保留原稿」。采用后同步更新剧本、角色本及后续 Word 导出，原句保留在修改记录中。

刷新页面只读取进度。中断或失败后可重新确认评估，未完成的场次会从评分开始，已完成的场次跳过。手动修改某场会使该场旧报告失效，可按新内容重新评估。

## 本地启动

需要 Python 3.11 或更高版本，以及 Node.js 22.12+ 和 npm。以下命令从仓库根目录执行。

~~~bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
npm --prefix apps/web ci
npm --prefix apps/web run build
python -m scripts.serve_main_demo --init-budget --prompt-key
~~~

Windows PowerShell 中用 `.\.venv\Scripts\Activate.ps1` 激活虚拟环境。打开 <http://127.0.0.1:8002/projects>。模型密钥可在启动窗口隐藏输入，也可以通过服务端环境变量 `DEEPSEEK_API_KEY` 提供。查看《伤逝》只读存档和下载已保存的剧本无需调用模型。

首次启动会在空的 `data/live/` 中初始化本地 1.50 元调用额度。后续启动沿用原账本，模型费用按调用量估算。该额度仅用于本地程序的费用控制，模型账户需自行配置。

**第一次生成**：新建项目 → 进入全文导入 → 粘贴文本或选择 UTF‑8 TXT → 保存全文并建立分段 → 勾选费用确认 → 一键生成全文初稿 → 导出当前剧本 Word。

## 代码结构

| 路径 | 职责 |
| --- | --- |
| [apps/web/src](apps/web/src) | React、TypeScript 与 Vite 前端。[全文页面](apps/web/src/pages/FullTextPage.tsx)负责导入与模式选择，[初稿组件](apps/web/src/components/FullTextDraft.tsx)负责进度、对照、编辑与导出。 |
| [apps/api](apps/api) | FastAPI 接口。[全文项目桥接](apps/api/fulltext_bridge.py)绑定项目与分段运行，[初稿任务](apps/api/fulltext_draft.py)负责逐单元生成、保存与恢复。 |
| [stage_script.py](apps/api/stage_script.py) · [stage_quotes.py](apps/api/stage_quotes.py) | 生成舞台动作与改编台词，识别引语和唱词，为角色分配原话并按原段顺序合入场景。 |
| [packages/agent](packages/agent) · [packages/prompts](packages/prompts) | 分段、人物与结构分析、复核、生成编排及提示词。 |
| [packages/domain](packages/domain) · [packages/infra](packages/infra) · [packages/storage](packages/storage) | 共享数据结构、文件解析、模型适配器、SQLite 模型和检查点。 |
| [scripts/serve_main_demo.py](scripts/serve_main_demo.py) | 本地答辩入口；在同一地址提供网页、API 和保存的展示样例。 |
| [tests](tests) · [apps/web/src](apps/web/src) · [apps/web/tests](apps/web/tests) | Python 测试、前端单元测试和浏览器流程测试。 |

## 已验证的规模与边界

《伤逝》一次快速生成处理了 **10,715 个非空白字符（含 9,420 个汉字）**，5 个单元全部完成，后台耗时 26 秒，账本估算约 0.067 元。《铸剑》的独立运行生成 107 条台词，其中 98 条逐字取自原文（含 29 行唱词）；导出的 Word 与网页正文核对一致。以上是具体运行结果，耗时、费用和对白数量会随输入与模型输出变化。

多人接话、回忆中的转述和未加引号的发言仍值得人工复核。前端内置的《伤逝》只读展示使用较早的严格模式验收存档，其场次数量与快速模式样例不同。

开发检查可运行 `python -m pytest` 和 `npm --prefix apps/web test`。详细的阶段记录和实验入口见[开发历史](DEVELOPMENT_HISTORY.md)。
