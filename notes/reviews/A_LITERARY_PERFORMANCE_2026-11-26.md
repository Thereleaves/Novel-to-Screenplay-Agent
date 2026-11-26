# 独立表演稿导出

后续用户验收：2026-11-26 用户表示“当前版本我验收后感觉很完美了”，该样例内容与呈现签收通过。具体文件摘要见 A_LITERARY_USER_ACCEPTANCE_2026-11-26.json。下方自动检查段落保留当时状态；未明确提供操作系统与 Word 版本，不据此宣称特定 Windows 渲染验证。

2026-11-26：依据用户确认，新增 chapterPerformance.ts 与 chapterCandidateDocx 的显式 performance 模式。默认 reading 模式不变；无网页切换按钮，不改变模型提示词或原始候选。

复核计划绑定 project/run/source/revision；每个非对白、非场景标题块必须显式保留、改写或省略，并提供原文引用与理由。拒绝过期绑定、未知角色、重复或遗漏决定及对白改写。此验证仅保证计划绑定及引用存在，不证明改写语义正确。

样例以 reading-state-v2.json 为固定父本，prepare_literary_performance.py 离线生成独立 performance-state-v1.json，export-literary-performance.mjs 导出三个 Word。第一人称动作改为“小伙计”；五句对白不改，两处内心不作为对白；未完整传达的信息列入附录。

自动检查：68 项针对性测试通过；全量 Web 测试 550 通过、1 跳过（68.39 秒）；TypeScript/构建、ESLint、脚本 Ruff 通过；实际 Word OOXML 文本检查通过。原候选、来源、budget.sqlite 和 chapters.sqlite 未修改。没有付费调用。Word 真实渲染与用户内容签收仍未完成。

旧 fresh-workflow 重放的 OTHER_FROZEN_TRIAL_FIELDS_CHANGED 阻碍不属于本次修复；不声称旧实验重放通过。本次新增导出不覆盖既有验收材料。
