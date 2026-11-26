# 呈现范围诊断：结构化响应契约 v0.1

日期：2026-11-25。实现：`scripts/presentation_scope_protocol.py`。
状态：离线机械验证通过；未调用真实模型，未接入工作台或发布门禁。
本契约在 `prepare_presentation_scope.py` 的双流输入上增加结构化响应校验，
不修改已有输入版本、历史提示词、原始诊断或已保存剧本。

## 原文响应

`SourceResponse` 要求回显准确的输入摘要，包含两个且各不重复的 check：
`delegated_message` 和 `narrative_repetition`。每项包含：

- `requirement`：REQUIRED / NOT_REQUIRED / UNCERTAIN。
- `presentation_scope`：DIALOGUE_REQUIRED / ACTION_REQUIRED / EITHER_ALLOWED / UNCERTAIN。
- 非空 `claim` 和 `reason`。
- 至少一段实际原文引用：source_span_id、start、end、quote。

引用只在当前场景的 source_spans 中解析；精确匹配 normalized_text，不替模型修正引用。
拒绝未知来源、重复引用、越界、假引文、布尔值/字符串偏移以及额外字段。
NOT_REQUIRED 或 UNCERTAIN 义务的呈现范围必须为 UNCERTAIN，不能通过指定呈现方式
把尚未成立的义务变成必须改稿的理由。REQUIRED 的呈现范围仍可为 UNCERTAIN。

这只能验证引用存在，不证明引用支持模型的解释，也不证明全部原文义务均已提取。

## 候选响应

`CandidateResponse` 回显候选输入摘要，包含 `coverage` 和 `observations`。

`coverage` 必须按输入顺序逐块给出完整文本回执，不能只声明“看过 ACTION 和 DIALOGUE”：

- block_id 必须逐一对应输入的全部块；不得遗漏、合并、重排或重复。
- block_type 必须与输入相同；不得把动作、标题或括注改称台词。
- 每个回执必须覆盖完整文本：start=0，end=Unicode 代码点长度，quote 精确一致。
- checked_for 必须包含两个检查项且不重复。
- 相同文字的两次发言仍是两个不同块；无台词场景也要回显动作和标题。

`observations` 同样包含两个且各不重复的 check。观察值为 OBSERVED / NOT_OBSERVED / UNCERTAIN，
带非空 claim/reason 和候选引文列表。OBSERVED 至少提供一段实际引用；其他值允许空引用，
但不能省略完整块回执。所有提供的引用均按块 ID、类型、精确偏移和原文逐项校验。

完整回执只是**机械文本覆盖**，不能证明模型实际阅读、理解或正确判断。
NOT_OBSERVED 不会被自动转换成“原文内容缺失”；OBSERVED 也不是保真通过。
本版本不根据属性观察自动计算重复次数、义务满足关系或改稿优劣。

## 隔离、版本与绑定

`messages(row, stream)` 分别生成带 JSON Schema 的提示词：

- source 只收到原文、原始台词事件和规则。
- candidate 只收到匿名候选块，不收到原文、原文要求、旧意见、源引用映射或另一候选。
- 原文与候选各自计算摘要；结构化回执必须匹配所属流的摘要。
- `build_report` 校验两条流，任意一条失败就抛出异常，不返回部分已接受报告。
- `verify_saved_responses` 从调用方提供的当前检查点重建 manifest，要求与准备时完全一致。
  篡改外部 manifest 后重新计算其摘要不能绕过检查。
- 调用方仍须在模型返回后、持久化前重新加载数据库；此纯验证函数不认证旧 session 是最新状态。

成功状态为 `STRUCTURE_AND_QUOTES_VALIDATED_NOT_SEMANTICALLY_ASSESSED`。
报告始终记录语义覆盖、模型理解、原文义务穷尽性均未认证；自动改稿/发布均不允许。
它不是旧 `review.json` 的替代品，不应直接送入旧工作台诊断导入口。

## 本轮验证与后续

离线测试覆盖引用伪造、错通道、漏块/乱序/重复块、重复发言混淆、输入漂移和伪造新版本。
在当前真实数据库的四场候选上，使用**测试程序构造的 UNCERTAIN 回执**验证完整绑定与机械校验。
这些回执不是模型输出，不构成新诊断效果或台词质量证据；真实数据库及既有证据保持不变。

下一步建立独立、限额、可重放的新版执行入口和冻结试验计划，再做真实模型诊断。
应计入完整块回执增加的输出长度，并先检查输入/输出预算；不可为节省 token 静默删块。
继续继承 179 次、5.127130 元累计账本，10 元总预算不变。
新响应只能保存在新版本记录中；不改写历史 BLOCKED、不降低发布检查、不为消除警告强行改稿。
