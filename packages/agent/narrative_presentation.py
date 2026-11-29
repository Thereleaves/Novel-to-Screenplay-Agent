"""Opt-in prose rendering for fully annotated scenes without attributed lines.

Labels are a readable compatibility format, not a new domain block type.
Validation checks format and binding only, never semantic equivalence.
"""
from packages.agent.screenplay_content import ScreenplayContentError

LABELS = {"BACKGROUND": "背景说明·非口播", "REPORTED_EVENT": "转述事件·非口播",
          "MEMORY": "回忆说明·非口播", "INTENTION": "人物意图·非口播", "CURRENT_EVENT": "本场动作"}
POLICY = """本次启用 narrative_presentation（仅用于无已归属台词的完整标注场景）：
首块仍为规定场景标题；随后严格按计划顺序，每个条目生成且仅生成一个 ACTION 块。
每块 text 以条目 prefix 原样开头，后接非空正文；使用 PARAPHRASE，不能使用 QUOTE，
因为标签和人称转换改变了正文。source_span_ids 仅含该条目 span_id；line_id/speaker_id 为 null。
不要增加计划外块，也不要把背景并入本场动作。标签编号用于核对来源，不是场次。
非口播说明供阅读、排练理解，不是台词、画外音或要求演员执行的动作。
说明中完整保留来源的事件、时间、否定、传闻和不确定性，不用空泛摘要替代原意。
本场动作保留已有可见动作与场景事实，不新增皱眉、叹气、眼神、停顿或情绪。
非引语中的第一人称指向叙述者时，改为“叙述者”；“我们”须根据上下文明确同行者，
不能机械替换，也不能将嵌套引文里的“我”改成叙述者。不得改动原有引语。
只改变叙述视角与呈现方式，不创造对话、不把推测写成事实，不擅自选择画外音。
"""


def presentation_plan(annotation: dict) -> list[dict]:
    result = []
    for paragraph in annotation["review"]["paragraphs"]:
        for fragment in paragraph["fragments"]:
            layer = fragment["layer"]
            if layer not in LABELS:
                raise ValueError("UNRESOLVED_NARRATIVE_LAYER")
            result.append({"prefix": f"【{LABELS[layer]}｜N{len(result) + 1:03d}】",
                "span_id": paragraph["span_id"], **fragment})
    return result


def validate_presentation(output, annotation):
    plan = presentation_plan(annotation)
    blocks = output.blocks[1:]
    if len(blocks) != len(plan):
        raise ScreenplayContentError("NARRATIVE_PRESENTATION_BLOCK_COUNT")
    for block, item in zip(blocks, plan, strict=True):
        if (block.block_type.value != "ACTION" or block.transformation_type.value != "PARAPHRASE"
                or block.line_id is not None or block.speaker_id is not None
                or block.source_span_ids != [item["span_id"]]
                or not block.text.startswith(item["prefix"])
                or not block.text[len(item["prefix"]):].strip()
                or any(other["prefix"] in block.text[len(item["prefix"]):] for other in plan)):
            raise ScreenplayContentError("NARRATIVE_PRESENTATION_BINDING_MISMATCH")
