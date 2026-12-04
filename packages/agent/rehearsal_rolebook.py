"""Explicitly scoped rehearsal rolebooks; no name matching or inferred casting.

Stdlib only so the same checks can accompany detached review packages.
"""
from copy import deepcopy


def role_sections(projection, scope, names):
    sections = []
    for row in projection['body']:
        if row['kind'] == 'SCENE_HEADING':
            sections.append({'heading': row, 'rows': []})
        elif not sections:
            raise ValueError('ROLE_SCOPE_MISSING_HEADING')
        else:
            sections[-1]['rows'].append(row)
    if len(sections) != len(scope):
        raise ValueError('ROLE_SCOPE_INCOMPLETE')
    appendix = {r['block_id']: r for r in projection['appendix']}
    for section, binding in zip(sections, scope, strict=True):
        rows = [section['heading'], *section['rows']]
        ids = [r['block_id'] for r in rows]
        participants = binding['character_ids']
        expected_sources = list(dict.fromkeys(sid for r in rows for sid in appendix[r['block_id']]['source_span_ids']))
        if (binding['heading_block_id'] != ids[0] or binding['block_ids'] != ids
                or any(appendix[bid]['scene_id'] != binding['scene_id'] for bid in ids)
                or binding['source_span_ids'] != expected_sources
                or len(set(participants)) != len(participants)
                or any(cid not in names for cid in participants)
                or not isinstance(binding.get('reason'), str) or not binding['reason'].strip()):
            raise ValueError('ROLE_SCOPE_BINDING_CHANGED')
        if any(r['speaker_id'] not in participants for r in rows if r['kind'] == 'DIALOGUE'):
            raise ValueError('ROLE_SCOPE_OMITS_SPEAKER')
        section['binding'] = binding
    return sections


def render_rolebooks(projection, scope, names, cues):
    """Keep every selected scene's directions and opponent lines in source order.

    Opponent lines are labelled context, not added to this actor's spoken lines.
    Explicit scene associations include silent roles or necessary context; they
    are editorial choices, not a claim that every mentioned person is onstage.
    """
    sections = role_sections(projection, scope, names)
    ordered = list(dict.fromkeys(r['speaker_id'] for r in projection['body'] if r['kind'] == 'DIALOGUE'))
    for binding in scope:
        ordered.extend(cid for cid in binding['character_ids'] if cid not in ordered)
    cue_map = {c['after_block_id']: c['text'] for c in cues}
    docs = []
    for cid in ordered:
        paragraphs = [{'text': f'{names[cid]} · 角色试排稿', 'heading': 'title'},
                      {'text': '按明确的角色关联收录场次，保留场内全部动作与对手台词。'
                               '标为“对手台词”的内容仅供接戏，不由本角色朗读；字幕不口播。'}]
        scene_ids = []
        for section in sections:
            if cid not in section['binding']['character_ids']:
                continue
            scene_ids.append(section['binding']['scene_id'])
            paragraphs.append({'text': section['heading']['text'], 'heading': 'section'})
            for row in section['rows']:
                if row['kind'] == 'DIALOGUE':
                    if row['speaker_id'] == cid:
                        paragraphs.extend([{'text': names[cid], 'kind': 'speaker'},
                                           {'text': row['text'], 'kind': 'dialogue'}])
                    else:
                        paragraphs.append({'text': f'对手台词（{names[row["speaker_id"]]}）：{row["text"]}',
                                           'kind': 'narrative'})
                else:
                    paragraphs.extend({'text': line, 'kind': 'narrative'} for line in row['text'].split('\n'))
                if row['block_id'] in cue_map:
                    paragraphs.append({'text': cue_map[row['block_id']], 'kind': 'narrative'})
        docs.append({'name': f'角色试排稿-{names[cid]}', 'character_id': cid,
                     'scene_ids': scene_ids, 'paragraphs': deepcopy(paragraphs)})
    return docs
