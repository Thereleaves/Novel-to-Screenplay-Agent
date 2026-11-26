"""Explicit source-grounded reading decisions; no model call or canonical edit."""
import hashlib
import json

from scripts.run_last_ferry import write
from scripts.run_literary_trial import OUTPUT


def prepare():
    path = OUTPUT / 'reading-state.json'
    state = json.loads(path.read_text())
    candidate_before = json.dumps(state['generation_result'], sort_keys=True, ensure_ascii=False)
    scene = state['generation_result']['candidate']['screenplay']['scenes'][0]
    block = scene['blocks'][1]
    marker = '有一回对我说道：'
    if not block['text'].endswith(marker) or block['block_type'] != 'ACTION':
        raise ValueError('READING_BLOCK_CHANGED')
    sid = block['source_span_ids'][0]
    source = next(s['normalized_text'] for s in state['source_spans'] if s['id'] == sid)
    background_quote = '而且掌柜见了孔乙己，也每每这样问他，引人发笑。'
    if background_quote not in source:
        raise ValueError('BACKGROUND_SOURCE_CHANGED')
    owners = []
    for line, quote in zip([d for d in state['snapshot']['accepted_structure']['dialogues']
                            if d['speaker_type'] == 'INNER_VOICE'], [
        '我想，讨饭一样的人，也配考我么？',
        '我暗想我和掌柜的等级还很远呢，而且我们掌柜也从不将茴香豆上帐'], strict=True):
        if quote not in source or line['text'] not in quote:
            raise ValueError('INNER_OWNER_SOURCE_CHANGED')
        owners.append({'line_id': line['id'], 'before': line['text'],
            'character_id': 'char:literary-kong-yiji:0002', 'span_id': sid, 'quote': quote})
    state['reading_review'] = {
        **{k: state['snapshot'][k] for k in ['project_id', 'run_id', 'source_sha256']},
        'revision': state['revision'], 'reviewer': 'AGENT',
        'reason': '依原文每每/有一回区分惯常背景与本次转入；依我想/我暗想将两处内心归于无名叙述者我。仅阅读层标注，不决定画外音。',
        'splits': [{'block_id': block['id'], 'before': block['text'], 'span_id': sid,
            'quote': background_quote,
            'parts': [{'kind': '背景说明', 'text': block['text'][:-len(marker)]},
                      {'kind': '本场动作', 'text': marker}]}],
        'inner_owners': owners}
    assert json.dumps(state['generation_result'], sort_keys=True, ensure_ascii=False) == candidate_before
    write(OUTPUT / 'reading-state-v2.json', state)
    write(OUTPUT / 'reading-review-v2-receipt.json', {'parent_sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
        'reading_review': state['reading_review'], 'canonical_modified': False, 'model_calls': 0,
        'human_signoff': False})


if __name__ == '__main__':
    prepare()
