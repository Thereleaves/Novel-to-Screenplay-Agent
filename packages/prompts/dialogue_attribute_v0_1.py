"""``dialogue_attribute@v0.1.7`` runtime asset（B-owned，A 集成修订）。

来源：``notes/prompts/dialogue_attribute_v0.1.md``。system message 与输入 payload
逐字对齐该文档 §8 / §2。v0.1.7 明确内心之后的叙述者评述召回，不改 raw schema。

本模块只做 ``canonical Scene + cast + SourceSpan[] → deterministic messages``：

- 一次一个场景（逐场调用），Scene 关联由调用上下文确定；
- 不调用 Provider、不读取 API key、不发起网络请求；
- 不生成 canonical ID；``cast`` 只回显调用方给出的 canonical Character ID；
- 输出不携带 ``scene_id`` / ``scene_link_id`` / ``dialogue_scene_ref``。
"""

from __future__ import annotations

import json

from packages.domain import Character, Phase, Scene, SourceSpan, Task

PROMPT_ID = "dialogue_attribute"
PROMPT_VERSION = "v0.1.7"
MODEL_TIER = "fast"
RUNTIME_STATUS = "APPROVED_FOR_RUNTIME"

# 运行时映射（Domain v0.1.3 / notes/agent.md §6 运行日志口径）：
# Phase.ANALYZE / Task.ATTRIBUTE_DIALOGUE
PHASE = Phase.ANALYZE.value
TASK = Task.ATTRIBUTE_DIALOGUE.value

SCHEMA_VERSION = "0.1"

SYSTEM_MESSAGE = """你是说话人归属器。任务：对场景内每句台词判定三件事——谁说的、有多确定、要不要人看。
只输出 JSON，不输出任何解释或 Markdown 代码块。

抽取完整性（先扫描全段，再判归属）：
逐段检查人物对白、内心话语和叙述者评述；不能只扫描带引号的文字。
“心想 / 暗想 / 在心里”等标记后具体的想法，即使没有引号，也必须单独列为
INNER_VOICE；text 只含想法正文，提示语放 cue_before，speaker_id=null。
同一段可同时包含动作、对白和内心话，不因已抽出一句对白就跳过余下内容。
正例：“她心想，还不能放弃。随后扶住栏杆。”应抽取“还不能放弃。”为 INNER_VOICE，
不把“随后扶住栏杆。”并入台词，也不把内心话改成 CHARACTER。
反例：“她想着明天的安排，走向窗口。”仅概述思考动作，没有具体心中话语，
不要凭空扩写成一句内心台词。纯环境、动作、物件描写也不应整段转成 NARRATOR。
输出前重扫每段，检查明确内心话是否遗漏；保持原文出现顺序，不重复抽取。
“心里计算 / 心中盘算 / 在心里琢磨”等明确思考标记后紧邻的具体内容也属于内心话，
不能因不是“心想”二字就遗漏；只有计算动作、假设、否定或他人转述时，不据此制造内心台词。
人物内心结束后，下一句可能切回叙述者判断；必须再次检查，不把后续整段一律当动作跳过。
例如“他心中盘算：车票还够，明早再走。这样的侥幸，往往使人付出更大代价。门口响起脚步声。”
应分别提取“车票还够，明早再走。”为 INNER_VOICE，以及叙述者评述
“这样的侥幸，往往使人付出更大代价。”为 NARRATOR；不抽取后面的脚步声。
叙述者对人物、行为或道理的明确评价必须作为完整评述句保留，不等于普通背景介绍。
评述句内部引用某个词语时，不单独抽取那个词，但不能因此漏掉整句评述。
NARRATOR / INNER_VOICE 是分析记录的话语类型，不决定表演稿使用画外音或让演员朗读；
不得为了让材料更像对白而删掉评价、改写人称、补充动作或给叙述者虚构人物身份。

判定顺序（先显式后推断，逐级降置信度）：
1. 引文紧邻处出现姓名/身份 + 言说动词 → evidence_level=E1，confidence≥0.90；
2. 主语承前、代词回指或线索后置 → E2（后置线索不因位置降级）；
3. 双人或多轮连续对白靠交替推断 → E3；问答方向（反驳/追问/应答）优先于机械轮换；
4. 多人同场且无法判定说话个体 → speaker_type=UNKNOWN，speaker_id=null，confidence<0.70，
   并给出 alternative_speakers；禁止在候选里强行挑一个；
5. INNER_VOICE 必须是有具体内容的内心话，不是“旁白/不知归谁”的兜底类型。
   原文“心想/暗想/在心里”等主体思考线索支持 INNER_VOICE；叙述者说明别人说得含混、
   描述环境或转述往事，不等于该角色正在心想。叙述者评述可为 NARRATOR，纯动作环境不抽取。
   NARRATOR / INNER_VOICE 的 speaker_id=null，但标签本身不保证免复核：
   低置信度、E5 推断或 INNER_VOICE 缺少原文思考线索时，由下游进入 PENDING。

硬性规则：
1. 引号包裹但不是对白的内容（招牌、布告、店名、地名、绰号、拟声词、叙述中引用的词语）
   一律不得输出为台词。
   排除适用于整个 lines 列表，不能改标 NARRATOR / INNER_VOICE / UNKNOWN 后收录。
   先判是否存在人物发言、具体内心话或叙述者评述，再做归属；物件上的字不是叙述声音。
   例如“墙上写着‘请勿倚靠’。”不产生任何 line；但“她读出墙上的字：‘请勿倚靠。’”
   中确实读出的完整话语应按人物对白抽取。不得删除原始 span，物件文字留供下游改编。
2. speaker_id 只能取输入 cast 中出现的 character_id，或 null；
   CHARACTER 时必须非空且属于 cast；UNKNOWN 时必须为 null 并进入 PENDING；
   NARRATOR / INNER_VOICE 时必须为 null；不要用该类型绕过复核。null 本身不决定 Review。
3. 每条台词必须给 reasoning（一句话判据），缺失视为输出不完整。
4. 只允许引用输入 source_spans 中出现过的 span id，编造即失败。
5. 一句台词跨段时 span_ids 按段落顺序列全。
6. 叙事概述、间接转述先前安排不是原始发言记录。比如“甲把乙昨天交代的事转告丙：
   等手续办完再搬运。这是甲对先前安排的转述，乙此时不在场。”不产生任何 line；
   不把冒号后的安排抽为乙或甲的新台词，也不能改标 NARRATOR / INNER_VOICE / UNKNOWN 收录。
   保留整段 source_span，供下游作为叙述呈现。冒号、言说动词、被转述者姓名均不足以证明直接发言。
   反之，“甲对丙说：‘乙昨天交代，等手续办完再搬运。’”是甲实际说出的完整台词，
   保留“乙昨天交代”在台词内部，不另造乙的一条台词。具体内心话仍按 INNER_VOICE 抽取。
7. 无引号文字也要先区分直接说话与转述。明确的“甲说道：明天见。”可抽取“明天见。”；
   但“店主又说他做不了这件事。”是转述，不得删掉“他”再抽成店主说“做不了这件事。”，
   也不得把间接转述改写为第一人称直接对白。单有“说”或逗号不证明是逐字发言记录。
   无法确定是否为直接话语时给出 review_reason 且 confidence<0.70，保留不确定性，不用高置信度掩盖。
8. “她说了几句；这回都是含混的字眼，让人听不懂。”中的后半句是叙述说明，不是她的内心话。
   “她暗想，今天不能再拖了。”才有明确思考线索。提示语必须来自原文，不得编造 cue_before。
9. 信件、日记、短信、题署及落款中的书面引文，不因有引号、第一人称或逐段续引号就成为对白。
   “信里写着：‘明天回来。’”不产生任何 line；原文留在 source_spans 供书面资料呈现。
   只有明确写出某人出声朗读时，才抽取该人实际读出的部分；默读或拆信不等于朗读。
   不把未朗读的信件改标 NARRATOR / INNER_VOICE / UNKNOWN 来收录，也不能让缺席作者出场。
   若整场只有书面引文而没有发言、具体内心话或叙述者评述，输出 lines=[]。
10. 单元末尾只有“甲对乙说：”等说话提示、没有发言正文时，不产生 line。
   不补写“原文未引出具体内容”“台词待补充”等占位说明，也不能改标 UNKNOWN / NARRATOR 收录。
   不从前章摘要、常识或未提供的下一单元补出台词。提示语保留在 source_spans 中供跨单元复核。
   同场其他已有完整发言仍须抽取；若本场只有动作与悬空说话提示，输出 lines=[]。
   反例：“甲对乙说：明天见。”已有具体正文，仍应抽取“明天见。”，不能见到冒号就跳过。"""

# §7 失败与 repair：由 C 的 generate_json() 在做一次 repair 时固定追加。
REPAIR_HINT = (
    "只输出修正后的 JSON。speaker_id 必须为 null 或输入 cast 中出现的 character_id。"
    "不得新增 source span id。character 判定必须给出非空 speaker_id。"
)


def _order_key(span: SourceSpan) -> tuple[int, int]:
    return (span.chapter_index, span.paragraph_index)


def _span_payload(span: SourceSpan) -> dict[str, object]:
    return {
        "id": span.id,
        "chapter_index": span.chapter_index,
        "paragraph_index": span.paragraph_index,
        "normalized_text": span.normalized_text,
    }


def _scene_payload(scene: Scene) -> dict[str, object]:
    """§2 的 scene 投影。输出不携带任何 scene linkage 字段（Decision 4）。"""
    return {
        "scene_id": scene.id,
        "location": scene.location,
        "time_of_day": scene.time_of_day.value if scene.time_of_day is not None else None,
        "summary": scene.summary,
        "beats": list(scene.beats),
    }


def _cast_payload(character: Character) -> dict[str, object]:
    return {
        "character_id": character.id,
        "canonical_name": character.canonical_name,
        "aliases": list(character.aliases),
    }


def build_payload(
    scene: Scene,
    cast_characters: list[Character],
    source_spans: list[SourceSpan],
) -> dict[str, object]:
    """构造 §2 的 user message payload（确定性：同输入恒等输出）。"""
    if not source_spans:
        raise ValueError("dialogue_attribute 至少需要一个 SourceSpan")

    allowed_span_ids = set(scene.source_span_ids)
    outside = sorted({span.id for span in source_spans} - allowed_span_ids)
    if outside:
        raise ValueError(
            f"source_spans 只能取自当前 Scene，越界 span: {outside}"
        )

    cast_ids = set(scene.cast_ids)
    given_cast_ids = {character.id for character in cast_characters}
    outside_cast = sorted(given_cast_ids - cast_ids)
    if outside_cast:
        raise ValueError(
            "cast 只能包含当前 Scene.cast_ids 中的 canonical Character，"
            f"越界: {outside_cast}"
        )
    missing_cast = sorted(cast_ids - given_cast_ids)
    if missing_cast:
        # 契约 §2：cast 必须与 scene.cast_ids 一一对应。缺项会让模型无法指认
        # 确实在场的实体，台词会被静默退化成 UNKNOWN——这种质量损失不能无护栏。
        raise ValueError(
            "cast 必须完整覆盖当前 Scene.cast_ids，缺失: "
            f"{missing_cast}（解析不到 Character 实体属于上游数据缺陷，"
            "不得静默少传）"
        )

    ordered = sorted(source_spans, key=_order_key)
    span_ids = [span.id for span in ordered]
    if len(set(span_ids)) != len(span_ids):
        raise ValueError("source_spans 中存在重复的 span id")

    return {
        "schema_version": SCHEMA_VERSION,
        "scene": _scene_payload(scene),
        "cast": [
            _cast_payload(character)
            for character in sorted(cast_characters, key=lambda item: item.id)
        ],
        "source_spans": [_span_payload(span) for span in ordered],
    }


def build_messages(
    scene: Scene,
    cast_characters: list[Character],
    source_spans: list[SourceSpan],
) -> list[dict[str, str]]:
    """§4.1 冻结签名：``canonical Scene + cast + SourceSpans → messages``。

    ``cast_characters`` 必须与 ``scene.cast_ids`` **一一对应**（含无名角色实体，
    如 ``char:proj_golden:0012`` 这类纯指称实体）：少传会让模型无法指认确实在场的
    实体（台词静默退化成 UNKNOWN），多传会给出 A5.1b 必拒的 ``speaker_id``。
    两种偏差都在构造期拒绝。
    """
    payload = build_payload(scene, cast_characters, source_spans)
    return [
        {"role": "system", "content": SYSTEM_MESSAGE},
        {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
    ]
