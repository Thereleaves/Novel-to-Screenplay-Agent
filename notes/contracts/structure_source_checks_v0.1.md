# 通用结构来源检查与有界重做 v0.1

这是可复用的实验Python入口，位于scripts/structure_source_checks.py，接受任意小说的
ChapterAnalysisSession / StructureReviewSnapshot，不含作品名、人物名、段号或预期分场表。
不修改正式Domain、HTTP、默认生成Prompt、历史执行器和检查点编码。

检查器读取本单元完整来源区间，标出以下风险，不把命中当成语义错误的确定证明：

- LOCATION_LITERAL_ANCHOR_MISSING：地点字符串在本场原文中没有逐字锚点。正确的同义概括也可能触发。
- TIME_EXPLICIT_ANCHOR_MISSING：指定日夜缺少所支持中英文时段词的非引语锚点；不是通用时间推理。
- CAST_ONLY_IN_QUOTES / CAST_LITERAL_ANCHOR_MISSING：人物全部称呼只在引语中出现或没有逐字出现。
  称呼在台词中可能是现场呼语，代词也可能指向在场者，因此只送复核，绝不自动删cast。
- MODALITY_POSSIBLY_DROPPED：原文非引语分句有似乎/可能/听说等限定词，摘要或beat重复其短语却无相应限定。
  限定作用域、同义改写和重复短语仍可能误报/漏报；它是窄范围的文字风险提示。

引号范围复用既有解析器；不平衡、跨段无法独立判定或英文缩写等歧义时停止相应词法推断，
输出QUOTE_SCOPE_UNRESOLVED，不把引号内外猜成确定身份。时间词和人称不用于自动决定分场。
每个风险保留场景索引、字段、候选值及来源引用/位置；报告绑定完整结构与SourceSpan。
输出固定为REVIEW_REQUIRED或NO_CONFIGURED_RISKS_DETECTED；后者不等于内容签收或完整语义通过。
人物traits统一披露为未在此阶段审核，不自动认可或删除。

checked_analyze要求输入Session已设置require_structure_review=True、无失败/候选且未完成全部分析。
在独立内存克隆上调用真实Session.analyze_next，仅EXTRACT_STRUCTURE；每轮立即检查。
默认最多1个逻辑结构请求；显式max_structure_calls=2时，首轮命中可只重做一次。
第二轮使用同一原始检查点/来源/已接受前文，user数据中加入原响应和风险反馈，
追加版本structure-source-recheck@v0.1；不得注入人工答案、改变来源或猜测人物与时空。
原始响应、消息摘要和两轮检查都保留；不把重做伪装成原响应的确定性修订。
技术错误/取消立即传播，不重试；第二轮仍有风险就暂停，不继续归属或生成。
反馈超过16000序列化字符时不截断、不发第二次请求，保留当前待复核结果。
即使第二轮词法风险消失，移除人物或减少原cast在场来源范围仍须显式复核；
不能让模型通过删掉被提示的人物来“消除告警”。这可能阻挡正确的cast修订，是当前明确的保守边界。

逻辑请求上限不等于HTTP或货币上限；调用方仍须提供限制SDK重试/JSON修复/费用的Provider。
本模块不构造在线Provider、不读API key、不新增付费许可，不从旧STOP继续。
本轮仅合成Provider验证有界流程和旧真实响应的只读扫描，不调用真实模型。

checked_continue在归属前重新检查当前候选，发现任何配置内风险即在Provider调用之前拒绝。
它是新的显式实验入口；既有Session/HTTP可调用路径尚未统一接入这一层，不能宣称默认产品流程已受其保护。
检查器不处理段内分场、同义关系、任意因果/否定推理或表演可用性，后续需独立语义复核和新样例验证。

CLI只读已保存SQLite与candidate，按完整运行/来源身份加载；默认仅打印摘要。
--output创建全新私有JSON（600），不覆盖文件、不改数据库、不接受或发布。
历史付费证据、旧检查点和旧实现锁保持原状。
