# 人物全局标签显式复核 v0.1

范围：ChapterAnalysisSession 与 ChapterRuntime 内部命令，不新增正式 Domain、HTTP、Prompt 或数据库列。
当前只允许删除缺乏全局依据的 traits，不新增、改写性格，不修改姓名、别名、身份、role_type、场景或对白。
删除标签不表示删除原文事件或评价。判断由明确标识的 AGENT/HUMAN 承担，确定性验证不等于语义认证。

## 命令与顺序

`review_character_profiles(expected_fingerprint, review)`；Runtime action 同名，arguments 仅含 review。
review 包含完整当前 StoryStructure 与本单元 SourceSpan 的 context_fingerprint，以及非空 decisions。
每条决定含 character_id、expected_trait、action=REMOVE_FROM_GLOBAL_PROFILE、reviewer、reason、citations。
引文必须是当前单元完整 normalized_text，并绑定 span_id；禁止重复引文、重复目标、未知人物或过期标签。
允许删除指定子集，未涉及标签保持原值与顺序；一次批量原子应用，不通过部分失败留下半改结果。

先完成结构、归属和台词待审，再完成场景元信息，最后执行人物标签复核，再显式接受单元。
每单元至多一批人物标签复核，之后不再修改该单元的场景元信息；新修订需独立候选，不改历史回执。
失败状态、处理中、已接受或已开始生成均不得执行；此命令不自动接受、生成、清待审或恢复 STOP。

## 保存与生成

原模型 core、raw capture、归属响应和 candidate_base 不改。只修订候选 story_structure，并保存
完整决定、来源上下文摘要、修订前后结构摘要。接受时从原 core 的人物重放并校验整份结构。
无回执的人物变更不能接受。跨单元 REUSE 继续保留此前已接受人物设定，不把新标签静默升级为全局事实。

存在人物复核时检查点使用版本11；无复核仍保持原版本与字节结构。旧版读取规则不放宽。
版本11带明确 require_structure_review 布尔值，恢复保留该策略。恢复顺序：台词复核、场景元信息、人物复核。
已接受单元先从 core 恢复原人物/场景，再重放修订，重新接受并核验映射；不可只信重算后的外层 checksum。
生成读取已接受的修订结果，其缓存键也随结构变化；原调用证据不变，不伪造新 Prompt 版本。

## 验收与旧实验

- 纯函数、候选、接受、SQLite 重开、Runtime 幂等以及生成请求均覆盖；非法输入失败原子化。
- 旧版本兼容、复核历史删除/篡改/重排、伪造人物、待审与失败阻挡均覆盖。
- 真实样例仅从已验收旧副本通过新版本公开方法重放，另存新目录，不直接改库或旧记录。
- 生产代码变化后，旧付费执行器的实现哈希锁应继续拒绝；不更新旧冻结清单、不增加旁路参数。
  新离线验证独立绑定旧报告/文件摘要，核验原始归属与检查点重放；不冒充旧执行器仍可续跑。
