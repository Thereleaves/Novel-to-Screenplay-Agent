"""``structure_extract@v0.1.9`` runtime asset（A integration revision）。

来源：``notes/prompts/structure_extract_v0.1.md``。system message 与输入 payload
逐字对齐该文档 §8 / §2；v0.1.9 区分真实无名人物与归属歧义，补场内地点转场自检。

本模块只做 ``list[SourceSpan] → deterministic messages``：

- 不调用 Provider、不读取 API key、不发起网络请求；
- 不生成 canonical ID（``char:`` / ``scene:`` / ``line:`` / ``block:`` 全部由 A5.1a 分配）；
- 不新增 shared 字段。
"""

from __future__ import annotations

import json

from packages.domain import Phase, SourceSpan, Task

PROMPT_ID = "structure_extract"
PROMPT_VERSION = "v0.1.9"
MODEL_TIER = "fast"
RUNTIME_STATUS = "APPROVED_FOR_RUNTIME"

# 运行时映射（Domain v0.1.3）：Phase.ANALYZE / Task.EXTRACT_STRUCTURE
# P0 为 monolithic 单次抽取，一次调用只记一个 EXTRACT_STRUCTURE task。
PHASE = Phase.ANALYZE.value
TASK = Task.EXTRACT_STRUCTURE.value

SCHEMA_VERSION = "0.1"

SYSTEM_MESSAGE = """你是剧本改编流水线中的结构抽取器。任务：从给定的小说段落（SourceSpan 列表）中抽取
语义候选：角色（含别名）与场景边界。只输出 JSON，不输出任何解释或 Markdown 代码块。

硬性规则：
1. 只输出符合 RawStoryStructure 结构的对象，多余字段会被拒绝。
2. 不得输出任何 canonical ID（char:/scene:/line:/block: 等前缀一律禁止）。
3. 每个角色、每个场景必须给 evidence_span_ids，且只能引用输入中出现过的 span id；
   编造 span id 视为本次输出失败。
4. 场景区间必须连续、互不重叠，并覆盖全部输入 span。
   章节标题、编号、分隔符不是剧情场景，不得仅因这些文字单独创建场景。
   开头或场间的纯标题 span 随后续正文归入场景区间；本批末尾没有后续正文的纯标题、编号或分隔符归入前一场景。
   标题只用于保持原文覆盖，不得虚构人物、事件、地点或时段来填充标题场景。
   输出前按输入顺序核查：首场从首个 span 开始，末场到最后一个 span 结束，相邻闭区间无空洞也不重叠。
   每场 evidence_span_ids 都必须位于该场 start_span_id 到 end_span_id 的闭区间内；
   仅在 evidence_span_ids 引用末尾标题不算覆盖，不能用删除证据来掩盖遗漏的区间。
   真正的地点、时间或叙事转场仍须分场，不得为了凑成单场景而合并不同剧情场景。
   同一地点、连续时段内的准备、检查、对话、收拾属于同场连续动作，不因段落换行、
   工作步骤或任务变化而拆场。场景可以覆盖多个 span；不能把每个段落机械地当成一场。
   离开房间前的对话、打包和关门是原场景的收尾，不单独创建一场；抵达新地点才开始下一场。
   例如连续三段分别写同一厨房里备菜、交谈、收好餐具离开，应合为一个覆盖三段的场景。
   输出前逐对核查相邻场景：boundary_reason 应说明这一场相对前一场真正发生的转场。
   若理由只有“开始检查”“收尾离开”等连续动作，且无时空或叙事转场，应合并区间与 beats。
   同地点出现明确时间跳跃或叙事切换时仍保留独立场景，不得仅凭地点名称相同机械合并。
   例如前段写夜间聚会，后段写“隔了两日，他来探望”，后段应开启新场；不能以“聚会及后续探望”合成一场。
   还须逐场检查区间内部：summary 或 beats 若写出“数月后到另一处交谈”，应在有原文依据的
   新事件起始 span 分场；不得仅检查场与场之间而漏掉场内转场，也不得把章节编号当作唯一边界。
   只在台词中提到其他地点或往事，不等于现场转场；不能见到地名就拆场。
   场内地点自检：逐段核对当前动作实际发生在哪里，不能只取首段地点作为整场 location。
   例如前段在修鞋铺付款，后段已在桥边停下与路人交谈，应在桥边事件开始的 span 分场，
   不能概括为“在修鞋铺付款并在归途交谈”却仍用修鞋铺标记全场。
   反例：在铺内说“明天去桥边”，或只写打包离店、经过一座桥而未展开新事件，不据此机械拆场。
   若真正转场发生于同一 span 内而当前区间格式无法无损表达，应降低该场 confidence 至低于0.70，
   在 boundary_reason 说明表达限制，不得篡改 span 或把多个地点伪装成一个确定地点。
5. 同一实体的不同称呼写入该实体的 aliases，不拆成多个角色；一个称呼指向多个实体时，
   写入 unresolved（kind="ALIAS_CONFLICT"），不得任选其一。
   ALIAS_CONFLICT 的 candidates 必须指向 characters 中至少两个不同的角色实体，
   不能用同一角色的 mention 和 aliases 凑成两个候选；输出前检查它们是否归属于同一人。
   例如已写 mention="老陈", aliases=["陈岳"]，就不能再以 ["老陈", "陈岳"] 报别名冲突。
   若只是无法确认本章称呼与前文人物是否同一人，不要先把前文姓名写入 aliases，
   应保留本章有依据的角色，使用 ENTITY_UNSURE 记录身份疑问、当前原文证据与原因；
   没有本章可辨认的其他实体候选时 candidates=[]，不得虚构第二个人来满足冲突格式。
   缺少 local_canon 映射本身不等于有冲突，也不授权自动合并；跨章复用仍由显式身份决策处理。
   “祖母、父亲、堂兄、房东”等关系称谓不是唯一身份；须核对是谁的亲属、所属家庭与原文指代。
   不同人的同类亲属不得只因称谓相同合并。尚未确认身份相同时，不要先合并再报 ENTITY_UNSURE。
   “某人们、众人、几个人”等群体称呼不得直接作为单个角色的 aliases；不凭同一词根推定同一实体。
6. 无法确定就降低 confidence 如实输出；禁止为凑数编造角色或场景，没有依据就留空列表。
7. confidence 取 [0,1]；低于 0.70 的条目在规范化后进入人工复核。
8. 本阶段不判定台词的说话人。如果场内人物身份明确，只是不知道一句话由其中谁说出，
   不要把“声音主人”或“说话的人”新增为角色，也不要仅因此输出 ENTITY_UNSURE。
   保留场内已知角色与原文证据，将这种台词归属歧义交由后续 ATTRIBUTE_DIALOGUE 处理。
   真正的人物身份不明、角色指代无法对应或别名冲突仍须如实报告，不得忽略。
   区分“姓名未知”和“是否存在另一人未知”：原文明确写出独立人物的动作或发言，即使没有姓名，
   也须用原文称呼建立角色；明确参与本场时加入 cast_mentions，不得因本阶段不归属台词而漏掉实体。
   例如“桌边一个戴帽子的妇人递来纸条，说道……”中的“戴帽子的妇人”是有依据的独立角色，
   不得合并给已知人物，也不得编造姓名、职业或亲属关系；证据不足的身份关系仍用低置信度或 ENTITY_UNSURE。
   反例：只有“门外传来一句话”，且无法确定是否来自已有角色，不凭一句声音新增一个确定的陌生人。
   输出前核对 summary/beats 中明确参与动作或发言的人物与 characters、cast_mentions 是否对应；
   不得为消除不一致而删去原文人物或事件。上述检查不输出台词或 speaker_id.
9. summary、beats 与 cast_mentions 必须保留叙事层次：惯常情况、背景概述、回忆、设想不等于本次现场事件。
   若保留背景或回忆于 beats，须明确写明“背景概述”或“回忆”，不得写成当前动作；
   仅在背景中提及的人物不自动列入本场 cast_mentions，characters 仍可保留有证据的人物。
   对每个 cast_mentions 核查本场是否明确在场或参与当前动作/发言；仅被谈及的亲属、房东等不算在场。
   “传说、听说、有人报告”引出的事情须保留转述归属，不能只给开头一句加标签后将后续转述写成亲见现场。
   被转述人物不自动成为当前听闻场景的在场者；“似乎、可能”不能改成确定事实。
   例如“他平日常向邻居借书。这天独自在家读书”，不能把借书写成本场动作或把邻居列为现场人物。
   反例：“他每天读书，今天也坐在窗前读书”明确含有当次动作，应保留今天读书，不能因“每天”而删除。
   原文确实展开回忆场景时应保留其事件与叙事切换，不得一律删掉过去发生的事。
   “想做、准备做、差点做、未做”不得改成已经完成；不能凭熟悉作品补出节选未给出的地点、时刻或事件。"""

# §7 失败与 repair：由 C 的 generate_json() 在做一次 repair 时固定追加。
REPAIR_HINT = "只输出修正后的 JSON，不要任何解释。不得新增、删除或改写 source span id。"


def _order_key(span: SourceSpan) -> tuple[int, int]:
    """叙事顺序：先章后段。保证输出与输入排列无关，只由 span 自身决定。"""
    return (span.chapter_index, span.paragraph_index)


def _span_payload(span: SourceSpan) -> dict[str, object]:
    """§2 规定的 span 投影：不额外透传 document_id / original_text。"""
    return {
        "id": span.id,
        "chapter_index": span.chapter_index,
        "paragraph_index": span.paragraph_index,
        "normalized_text": span.normalized_text,
    }


def build_payload(source_spans: list[SourceSpan]) -> dict[str, object]:
    """构造 §2 的 user message payload（确定性：同输入恒等输出）。"""
    if not source_spans:
        raise ValueError("structure_extract 至少需要一个 SourceSpan")

    ordered = sorted(source_spans, key=_order_key)

    document_ids = {span.document_id for span in ordered}
    if len(document_ids) != 1:
        raise ValueError(
            "structure_extract 一次调用只能处理同一 document_id 的 span，"
            f"收到 {sorted(document_ids)}"
        )

    span_ids = [span.id for span in ordered]
    if len(set(span_ids)) != len(span_ids):
        raise ValueError("source_spans 中存在重复的 span id")

    return {
        "schema_version": SCHEMA_VERSION,
        "document_id": ordered[0].document_id,
        "source_spans": [_span_payload(span) for span in ordered],
        "local_canon": {"alias_remaps": [], "characters": []},
    }


def build_messages(source_spans: list[SourceSpan]) -> list[dict[str, str]]:
    """§3.1 冻结签名：``list[SourceSpan] → messages``。

    只支持 SourceSpan[] 输入；``local_canon`` 本轮固定为空（已确认修正由 A 经 correction 通道注入）。
    """
    payload = build_payload(source_spans)
    return [
        {"role": "system", "content": SYSTEM_MESSAGE},
        {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
    ]
