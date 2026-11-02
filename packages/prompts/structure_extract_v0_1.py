"""``structure_extract@v0.1.1`` runtime asset（A integration revision）。

来源：``notes/prompts/structure_extract_v0.1.md``。system message 与输入 payload
逐字对齐该文档 §8 / §2；v0.1.1 明确标题不构成独立剧情场景。

本模块只做 ``list[SourceSpan] → deterministic messages``：

- 不调用 Provider、不读取 API key、不发起网络请求；
- 不生成 canonical ID（``char:`` / ``scene:`` / ``line:`` / ``block:`` 全部由 A5.1a 分配）；
- 不新增 shared 字段。
"""

from __future__ import annotations

import json

from packages.domain import Phase, SourceSpan, Task

PROMPT_ID = "structure_extract"
PROMPT_VERSION = "v0.1.1"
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
   开头或场间的纯标题 span 随后续正文归入场景区间；末尾纯分隔符归入前一场景。
   标题只用于保持原文覆盖，不得虚构人物、事件、地点或时段来填充标题场景。
   真正的地点、时间或叙事转场仍须分场，不得为了凑成单场景而合并不同剧情场景。
5. 同一实体的不同称呼写入该实体的 aliases，不拆成多个角色；一个称呼指向多个实体时，
   写入 unresolved（kind="ALIAS_CONFLICT"），不得任选其一。
6. 无法确定就降低 confidence 如实输出；禁止为凑数编造角色或场景，没有依据就留空列表。
7. confidence 取 [0,1]；低于 0.70 的条目在规范化后进入人工复核。"""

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
