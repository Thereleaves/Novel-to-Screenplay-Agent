# 离线归属导入方案 v0.1

scripts.apply_attribution_import_plan是无Provider的本地工具；不含作品/人物名或固定段号。
默认只在内存预览，--output只写全新700目录/600文件，--verify-saved只读重建。
输入严格绑定parent_file_sha256、parent_checkpoint_sha256、project/run/source identity、
AttributionReplay以及可选profile_review（沿用既有来源绑定人物标签移除契约）。
不包含accept/generate/Provider/费用选项。

先以父检查点创建内存克隆，经公开Session导入方法重新归属标准化，再可选执行人物标签审阅。
原文、接受前缀、结构core/raw、原结构轨迹和历史上下文回执保持；不伪造新调用或接受收据。
可选profile_review只能走既有review_character_profiles，不直接改库或原始模型结构。
每一步检查点均重开验证，输入在首次await之前冻结，错误方案在创建目录前拒绝。

输出：plan.json、chapters.sqlite、result.json、receipt.json。
新库revision1导入父状态→2执行replay_saved_attribution→可选3执行review_character_profiles。
使用实际ChapterRuntime的CAS/命令持久化，每步立即重开并幂等重放；重复/错误目录拒绝覆盖。
verify-saved从同一父库及完整显式方案重推，不信缓存摘要；校验检查点和真实命令内容/digest/历史结果。
不调用旧冻结付费运行器的verify来假装新版实现仍满足旧代码锁；原始证据和旧STOP不改。
