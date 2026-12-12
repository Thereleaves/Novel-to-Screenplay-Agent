"""Deterministic lexical source risks; not semantic or human approval."""
from __future__ import annotations

import hashlib
import json
import re

from packages.agent.indirect_relay import _quoted_ranges
from packages.agent.structure_review import StructureReviewSnapshot
from packages.agent.structure_source_checks_v4 import NON_UNIQUE_ALIASES, additional_risks

VERSION = 'structure-source-checks@v0.4'
QUOTE_VERSION = 'structure-source-checks@v0.3'
PREVIOUS_VERSION = 'structure-source-checks@v0.2'
LEGACY_VERSION = 'structure-source-checks@v0.1'
SUPPORTED_VERSIONS = (VERSION, QUOTE_VERSION, PREVIOUS_VERSION, LEGACY_VERSION)


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                    separators=(',', ':')).encode()).hexdigest()


_TIME = {
    'DAY': r'白天|日间|上午|中午|下午|早晨|早上|正午|\b(?:daytime|morning|afternoon|noon)\b',
    'NIGHT': r'夜里|夜间|夜晚|深夜|半夜|午夜|晚上|\b(?:night|midnight)\b',
    'DAWN': r'黎明|拂晓|破晓|天刚亮|\b(?:dawn|daybreak)\b',
    'DUSK': r'黄昏|傍晚|日暮|暮色|\b(?:dusk|twilight)\b',
}
_QUALIFIER = re.compile(r'似乎|仿佛|也许|或许|可能|大概|大约|据说|传说|听说')
_CLAUSE = re.compile(r'[^。！？!?；;，,\n]+')
_DAY_TRANSITION = re.compile(r'^\s*(?:第[二三四五六七八九十\d]+天|第二日|次日|翌日|隔天|数日后|几天后)')


def _citation(span, start=0, end=None):
    end = len(span.normalized_text) if end is None else end
    return {'span_id': span.id, 'start': start, 'end': end,
            'quote': span.normalized_text[start:end]}


def _source_quoted_ranges(text, version):
    # Old report hashes and receipts must replay with their original parser.
    # Do not change the shared indirect-relay guard underneath frozen evidence.
    if version in (LEGACY_VERSION, PREVIOUS_VERSION):
        return _quoted_ranges(text)
    pairs = {'“': '”', '‘': '’', '「': '」', '『': '』', '"': '"', '＂': '＂'}
    stack, ranges = [], []
    escaped = False
    for index, char in enumerate(text):
        if escaped:
            escaped = False
            continue
        if char == '\\':
            escaped = True
        elif stack and char == stack[-1][0]:
            _, start = stack.pop()
            ranges.append((start, index))
        elif char in pairs:
            stack.append((pairs[char], index))
        elif char in pairs.values():
            return None
    return None if stack else ranges


def _outside(text, pattern, *, version):
    ranges = _source_quoted_ranges(text, version)
    if ranges is None:
        return None
    return [m for m in re.finditer(pattern, text, re.IGNORECASE)
            if not any(left < m.start() and m.end() <= right for left, right in ranges)]


def inspect_structure(value, *, version=VERSION):
    """Replay a known report version; new checks always default to the current policy."""
    if version not in SUPPORTED_VERSIONS:
        raise ValueError('UNSUPPORTED_SOURCE_CHECK_VERSION')
    review = StructureReviewSnapshot.model_validate(
        value.model_dump(mode='json') if isinstance(value, StructureReviewSnapshot) else value)
    review.normalized()  # Reject malformed source/ranges/aliases before lexical checks.
    positions = {s.id: i for i, s in enumerate(review.source_spans)}
    chars = {c.mention: c for c in review.raw.characters}
    risks, notices = [], []

    def add(code, index, field, candidate, citations, detail):
        row = {'code': code, 'scene_index': index, 'field': field, 'candidate_value': candidate,
               'citations': citations, 'detail': detail, 'semantic_error_certified': False}
        row['id'] = fingerprint(row)
        risks.append(row)

    for index, scene in enumerate(review.raw.scenes):
        source = review.source_spans[positions[scene.start_span_id]:positions[scene.end_span_id] + 1]
        full = [_citation(s) for s in source]
        balanced = all(_source_quoted_ranges(s.normalized_text, version) is not None for s in source)
        if not balanced:
            add('QUOTE_SCOPE_UNRESOLVED', index, 'source', None, full,
                '部分原段引号范围不能独立确定，相关身份/时间/语气词法检查暂不作结论。')
        if scene.location and not any(scene.location in s.normalized_text for s in source):
            add('LOCATION_LITERAL_ANCHOR_MISSING', index, 'location', scene.location, full,
                '地点缺少本场逐字锚点；同义地点也可能触发，须核对而不是自动判错。')
        if balanced and scene.time_of_day in _TIME and not any(
                _outside(s.normalized_text, _TIME[scene.time_of_day], version=version) for s in source):
            add('TIME_EXPLICIT_ANCHOR_MISSING', index, 'time_of_day', scene.time_of_day, full,
                '未找到所支持时段词的非引语锚点；不自动从季节或人物发言推断日夜。')
        if balanced:
            # Flag lexical transitions only when prior scene content exists.
            # A scene beginning '次日' is not itself evidence of merged days.
            # Citations retain the full clause; never choose split points or dates.
            transitions = []
            prior = False
            for span in source:
                ranges = _source_quoted_ranges(span.normalized_text, version)
                for clause in _CLAUSE.finditer(span.normalized_text):
                    marker = _DAY_TRANSITION.match(clause.group())
                    if (prior and marker and not any(left < clause.start() + marker.start()
                            < right for left, right in ranges)):
                        transitions.append(_citation(span, clause.start(), clause.end()))
                    if clause.group().strip():
                        prior = True
            if transitions and version != LEGACY_VERSION:
                add('SCENE_DAY_TRANSITION_REVIEW', index, 'source', None, transitions,
                    '同一场来源在已有叙述后出现跨日提示；可能为概述、回忆或连续多日，'
                    '需复核时间层次及是否分场，不自动判错或切场。')
            for name in scene.cast_mentions:
                char = chars.get(name) or next((c for c in review.raw.characters if name in c.aliases), None)
                if char is None:
                    continue  # Existing normalizer owns unresolved aliases/cast names.
                aliases = [a for a in char.aliases if version != VERSION or a not in NON_UNIQUE_ALIASES]
                names = [char.mention, *aliases]
                pattern = '|'.join(re.escape(n) for n in sorted(names, key=len, reverse=True))
                mentions = [(s, m) for s in source for m in re.finditer(pattern, s.normalized_text)]
                if not mentions:
                    add('CAST_LITERAL_ANCHOR_MISSING', index, f'cast_mentions:{name}', name, full,
                        '本场没有人物称呼的逐字出现；代词或前文指代仍可能成立，不能据此删cast。')
                elif not any(_outside(s.normalized_text, pattern, version=version) for s in source):
                    add('CAST_ONLY_IN_QUOTES', index, f'cast_mentions:{name}', name,
                        [_citation(s, m.start(), m.end()) for s, m in mentions],
                        '称呼只在引语中出现；可能是谈及或现场呼语，需确认参与方式。')
            fields = [('summary', scene.summary), *[(f'beats:{i}', beat) for i, beat in enumerate(scene.beats)]]
            for span in source:
                text = span.normalized_text
                for clause in _CLAUSE.finditer(text):
                    qualifiers = _outside(clause.group(), _QUALIFIER.pattern, version=version)
                    # Use original paragraph offsets to exclude quoted clauses.
                    ranges = _source_quoted_ranges(text, version)
                    if not qualifiers or any(left < clause.start() < right for left, right in ranges):
                        continue
                    for marker in qualifiers:
                        tail = clause.group()[marker.end():].strip()
                        tail = re.sub(r'^(?:并|却|也|还)+', '', tail)
                        if len(tail) < 3:
                            continue
                        needle = tail[:4]
                        for field, content in fields:
                            matches = [m for m in _CLAUSE.finditer(content) if needle in m.group()]
                            if any(not _QUALIFIER.search(m.group()) for m in matches):
                                add('MODALITY_POSSIBLY_DROPPED', index, field, content,
                                    [_citation(span, clause.start(), clause.end())],
                                    '候选复用了限定后的短语却未在同分句保留限定词；限定范围和同义改写须复核。')
        for char in review.raw.characters:
            if char.traits and index == 0:
                notices.append({'code': 'TRAITS_NOT_ASSESSED', 'character': char.mention,
                                'traits': list(char.traits)})
    if version == VERSION:
        additional_risks(review, add=add, notices=notices, citation=_citation,
                         outside=lambda text, pattern: _outside(text, pattern, version=version))
    unique = {row['id']: row for row in risks}
    report = {'version': version, 'input_sha256': review.fingerprint(),
        'status': 'REVIEW_REQUIRED' if unique else 'NO_CONFIGURED_RISKS_DETECTED',
        'risks': list(unique.values()), 'notices': notices,
        'semantic_fidelity_certified': False, 'automatic_publication_allowed': False}
    report['report_sha256'] = fingerprint(report)
    return report
