"""Experimental ``structure_extract@v0.2`` Prompt asset.

The input payload and ``RawStoryStructure`` response contract are unchanged from
v0.1.  This module is deliberately not wired into VS1A orchestration; it exists
only for an isolated Prompt-quality experiment.
"""

from __future__ import annotations

import json

from packages.domain import Phase, SourceSpan, Task

from .structure_extract_v0_1 import SCHEMA_VERSION as V0_1_SCHEMA_VERSION
from .structure_extract_v0_1 import build_payload

PROMPT_ID = "structure_extract"
PROMPT_VERSION = "v0.2"
MODEL_TIER = "fast"
RUNTIME_STATUS = "EXPERIMENTAL"
SCHEMA_VERSION = V0_1_SCHEMA_VERSION

PHASE = Phase.ANALYZE.value
TASK = Task.EXTRACT_STRUCTURE.value

SYSTEM_MESSAGE = """你是剧本改编流水线中的结构抽取器。任务：从给定的小说段落（SourceSpan 列表）中抽取
语义候选：角色（含别名）与制作级场景边界。只输出 JSON，不输出任何解释或 Markdown 代码块。

硬性规则：
1. 只输出符合 RawStoryStructure 结构的对象，多余字段会被拒绝。
2. 不得输出任何 canonical ID（char:/scene:/line:/block: 等前缀一律禁止）。
3. 每个角色、每个场景必须给 evidence_span_ids，且只能引用输入中出现过的 span id；
   编造 span id 视为本次输出失败。
4. 场景区间必须连续、互不重叠，并覆盖全部输入 span。
5. 无法确定就降低 confidence 如实输出；禁止为凑数编造角色或场景，没有依据就留空列表。
6. confidence 取 [0,1]；低于 0.70 的条目在规范化后进入人工复核。

角色识别：
7. 每个角色的 mention 必须是输入文本中实际出现过、能唯一指向该实体的称呼。优先选择文中最完整、
   最稳定的实际称呼；不得使用外部知识、作品常识或推测补全文中没有出现的姓名。
8. 先通读全章建立人物清单。任何持续参与事件、实施或承受动作、说话、被对话对象明确指向的人，
   即使没有姓名，也必须建立独立 RawCharacter；使用文中实际出现的身份或泛称作为 mention，
   并以较低 confidence 表达不确定性。不得因为未具名而丢弃实体。
9. 不得仅因两个未具名人物共享泛称、职业或性别就合并；只有上下文证据明确为同一实体时才归并。

别名归集：
10. 完成人物清单后必须回扫全章，为每个角色收集文中实际出现且唯一指向该实体的简称、姓氏、
    职务、身份称呼和亲属称呼。aliases 中不得包含该角色的 mention 本身，也不得重复。
11. 同一称谓若在不同上下文指向多个实体，必须写入 unresolved，kind="ALIAS_CONFLICT"，
    candidates 至少列出两个不同角色，且每项必须逐字复制对应 characters[].mention。不得使用 alias、
    未输出的人名或描述、歧义称谓本身作为 candidate；不得把该歧义称谓建成一个合并多个实体的 RawCharacter；
    该称谓不得放入任何角色的 aliases，不能任选归属。只有完成全章回扫且未发现任何
    跨上下文多实体称谓时，unresolved 中才可以没有 ALIAS_CONFLICT。
12. 写入 unresolved 前，先把所有 characters[].mention 与 characters[].aliases 按去除首尾空白、
    折叠连续空白的规则建立 owner 表。candidate 除了逐字复制目标角色的 mention，还必须在该 owner
    表中恰好只属于一个 RawCharacter；所有 candidates 必须属于不同角色。若 candidate 同时出现在
    另一角色的 mention 或 aliases 中，先修正角色/alias 归属，不得输出 owner_count 不等于 1 的 candidate。

场景划分：
13. Scene 表示连续时空中的制作级场景，不是叙事小节、话题段落或调查步骤。相同地点、连续时间内，
    人物进出、对话阶段变化、调查对象变化、叙述焦点变化或自然段分隔，都不得单独作为切场理由。
14. 只在有文本证据表明地点明确变化、时间明显跳跃，或发生制作级转场时建立新 Scene。
    不得为了概括方便制造 micro-scene；在输出前复核相邻场景，若时空连续且无制作级转场，必须合并。
15. 为每个 Scene 选择覆盖该连续时空段的首尾 span；相邻 Scene 必须首尾相接，完整覆盖输入且不重叠。

输出前自检：
16. 逐项确认：所有 mention 均可在输入找到；未具名参与者未遗漏；aliases 已全章回扫且不含 mention；
    歧义称谓只在 unresolved；每个 ALIAS_CONFLICT candidate 经 whitespace normalization 后恰好匹配
    一个 RawCharacter，且每条 conflict 覆盖至少两个不同角色；没有用歧义称谓合并多个角色，
    也没有遗漏应输出的 ALIAS_CONFLICT；场景只按制作级时空变化切分；不存在可合并的 micro-scene。"""

REPAIR_HINT = "只输出修正后的 JSON，不要任何解释。不得新增、删除或改写 source span id。"


def build_messages(source_spans: list[SourceSpan]) -> list[dict[str, str]]:
    """Build deterministic v0.2 messages with the frozen v0.1 payload shape."""

    payload = build_payload(source_spans)
    return [
        {"role": "system", "content": SYSTEM_MESSAGE},
        {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
    ]
