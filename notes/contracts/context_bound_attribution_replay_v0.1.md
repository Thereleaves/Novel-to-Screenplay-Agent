# 前文绑定的离线台词归属导入 v0.1

只扩展实验 ChapterAnalysisSession / ChapterRuntime，不接正式HTTP，不调用Provider。
目标：复用已保存模型响应，不因后续容量单元而重新付费，也不把导入记录伪造成新调用。

## 兼容与输入

现有首单元 AttributionReplay 及 SavedSceneAttribution 字段/默认序列化保持。
新增可选 unit_context；缺省/None不写入旧检查点JSON。SavedSceneAttribution新增可选
request 与 request_sha256，缺省/None均不输出。原capture_json及其UTF-8摘要保持原字节。

首单元仍只允许无前文绑定的旧模式。后续单元必须具备以下完整绑定，不能降级旧模式：

- unit_context：version=1、project_id、run_id、source_artifact_id、source_sha256、
  unit_index（正整数）、accepted_structure_sha256、prior_chapter_context。
- 每份request：scene_id、prompt_version、两条system/user消息；request_sha256为该对象
  规范JSON的SHA256，覆盖完整system及user消息。不是注入响应Schema后的HTTP字节摘要。
- capture.prompt_version允许dialogue_attribute基础版本附加已知chapter-context版本；
  后续单元后缀必须等于绑定context版本，原Prompt版本保留，不改成当前默认版本。
- request的prompt_version与capture完全相同；scene_id和user payload中的场景、cast、
  当前原文、prior_chapter_context必须与被导入单元/绑定前文逐项一致。

## 运行时校验

在导入、人物标签复核、接受、检查点恢复时，由Session从当时已接受的前缀独立重建
unit_context：完整已接受StoryStructure摘要 + 实际有界原文context + 当前run/source/unit身份。
绑定不是只看姓名、同编号或裁剪后的context；即使4000字符context未变，前缀变化仍拒绝。
历史接受候选恢复时按先后次序核验，不能用最终全篇结构代替该单元之前的前缀。

原有逐场scene_context、精确场景顺序、原始响应摘要、原文/归属重新标准化校验继续生效。
所有验证通过后才设置候选；失败无局部结果落入Session，不清除已有失败或解除来源门禁。
错误/生成尝试/已归属边界不能导入。原结构调用日志不改，不新增ATTRIBUTE_DIALOGUE调用轨迹；
真实归属日志留在外部捕获证据，内部显式标记为离线replay，不能占用当前调用统计。

Runtime新增replay_saved_attribution，唯一参数replay，无Provider要求；CAS、claim、持久化及
历史请求幂等返回沿用现有实现。无接受、生成、发布副作用；首次错误写安全FAILED命令回执。
不增加SQLite表、不改变正式Domain/Prompt/OpenAPI。

## 验收

合成跨容量/跨章节用例覆盖：原文/前缀/身份/请求/提示版本错误原子拒绝，PENDING继续阻挡，
来源复核未完成不能绕过；恢复后重新验证全部绑定，改payload后仅重算外层checksum不能通过。
旧首单元非context导入及检查点序列化保持，重复Runtime命令不新写/不调用模型。
真实第二单元只在新私有副本导入25片段，不接受单元；原响应/STOP/账本/父库字节保持。

这些摘要和显式AGENT/HUMAN判断不构成身份认证、响应真伪或完整语义保真证明。
