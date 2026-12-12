"""Narrow lexical identity/location warnings, NOT a semantic boundary classifier.

No mutation, inference request, entity creation or splitting. Invoked only for
v0.4 reports so archived checks/receipts retain their original behavior.
"""
from __future__ import annotations

import re

NON_UNIQUE_ALIASES = frozenset({'我', '你', '您', '他', '她', '它', '我们', '你们', '他们',
                              '她们', '它们', '自己', '对方', '此人', '那人', '这人', '众人'})
_DESTINATION = re.compile(
    r'(?:来到|走到|回到|返回|走进|进入|坐在|站在)'
    r'(?P<place>[^，。！？；：,\n!?;:]{2,24})(?=[，。！？；：,\n!?;:]|$)')
_PLACE_END = re.compile(r'(?:店|铺|门槛|桥边|河岸|街边|车站|大厅|房间|书房|客厅|屋|院子|庭院|公园|门口|门前|路边|家)(?:里|内|外|旁|边|上)?$')
_EVENT = r'交谈|谈话|问|说|递|拿出|抱|休息|敲门'
_NON_CURRENT = re.compile(r'打算|计划|准备|想|回忆|梦见|假如|如果|要是|可能|也许|将会|明天|昨天|从前|曾经|每天|时常|并未|没有|不会|不曾|未曾|尚未')
_RELATIONAL_ROLE = re.compile(r'的|之|助手|助理|亲属|夫妻|兄弟|姐妹|父子|母子|邻居')


def additional_risks(review, *, add, notices, citation, outside):
    positions = {s.id: i for i, s in enumerate(review.source_spans)}
    intervals = [(positions[s.start_span_id], positions[s.end_span_id]) for s in review.raw.scenes]
    for char in review.raw.characters:
        evidence = [s for s in review.source_spans if s.id in char.evidence_span_ids]
        # Character-level findings are displayed beside the first intersecting
        # scene; the actual field and original character evidence remain bound.
        index = next((i for i, (a, b) in enumerate(intervals)
                      if any(a <= positions[s.id] <= b for s in evidence)), 0)
        cites = [citation(s) for s in evidence]
        for alias in char.aliases:
            if alias in NON_UNIQUE_ALIASES:
                add('CHARACTER_NON_UNIQUE_ALIAS_REVIEW', index, f'characters:{char.mention}:aliases',
                    alias, cites, f'角色“{char.mention}”将“{alias}”作为全局别名；该称呼不具唯一性，'
                    '须核对指代作用范围，不自动删除别名或认定人物身份。它不再作为本场人物出现的独立词法锚点。')
        if char.role_type and char.role_type.strip() and not any(
                char.role_type.strip() in s.normalized_text for s in evidence):
            if _RELATIONAL_ROLE.search(char.role_type):
                add('CHARACTER_ROLE_LITERAL_ANCHOR_MISSING', index, f'characters:{char.mention}:role_type',
                    char.role_type, cites, f'角色“{char.mention}”的身份关系标签“{char.role_type}”缺少所引原段的完整逐字依据；'
                    '同义概括也可能触发，需区分原文明示、行为概括与关系推断；不是确定的身份错误。')
            else:
                # Do not turn every reasonable occupation paraphrase into a
                # gate. Disclose the gap rather than silently certify it.
                notices.append({'code': 'ROLE_TYPE_NOT_ASSESSED', 'character': char.mention,
                                'role_type': char.role_type})

    for index, scene in enumerate(review.raw.scenes):
        if not scene.location:
            continue  # No supported starting-place anchor, no guessed boundary.
        a, b = intervals[index]
        source = review.source_spans[a:b + 1]
        # A compound title alone NEVER creates a risk. Need an earlier source
        # anchor AND a later non-quoted destination with supported new activity.
        places = [p.strip() for p in re.split(r'以及|及|→|->', scene.location) if len(p.strip()) >= 2]
        earlier = []
        for span in source:
            text = span.normalized_text
            candidates = outside(text, _DESTINATION.pattern)
            if candidates is None:
                earlier.append(span)
                continue
            for match in candidates:
                place = match.group('place').strip()
                origins = [p for p in places if not (place in p or p in place)]
                if not _PLACE_END.search(place) or not origins:
                    continue
                # Abstain on supported retrospective, habitual, modal or negative
                # cues anywhere in this paragraph; coverage is deliberately narrow.
                if outside(text, _NON_CURRENT.pattern) or not outside(text[match.end():], _EVENT):
                    continue
                anchors = [citation(s) for s in earlier
                           if any(outside(s.normalized_text, re.escape(p)) for p in origins)]
                prefix = text[:match.start()]
                if any(outside(prefix, re.escape(p)) for p in origins):
                    anchors.append(citation(span, 0, match.start()))
                if anchors:
                    add('SCENE_LOCATION_TRANSITION_REVIEW', index, 'source', place,
                        [*anchors[:1], citation(span)],
                        '同场原文先出现候选地点，后出现另一地点的到达/停留及活动词；'
                        '需核对是否为实际转场、背景或回忆。不自动判错、拆场或选择切分点；未提示也不代表边界正确。')
            earlier.append(span)
