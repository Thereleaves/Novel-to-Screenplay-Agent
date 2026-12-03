"""Explicit, source-bound rehearsal projection; never an automatic prose filter."""
import hashlib
import json


def state_digest(state):
    return hashlib.sha256(json.dumps(state, ensure_ascii=False, sort_keys=True,
                                    separators=(',', ':')).encode()).hexdigest()


def project_rehearsal(state, plan):
    """Keep dialogue immutable; require a disposition for every scoped block.

    Binding checks do not certify semantic completeness or performability. Support
    material is not automatically audience-visible; unresolved essentials block
    readiness. The input state and its canonical candidate are never mutated.
    """
    def fail():
        raise ValueError('INVALID_REHEARSAL_PLAN')

    if plan.get('parent_sha256') != state_digest(state):
        fail()
    scenes = state['generation_result']['candidate']['screenplay']['scenes']
    scope = plan.get('scene_ids', [])
    if not scope or len(set(scope)) != len(scope):
        fail()
    selected = [s for s in scenes if s['id'] in scope]
    if [s['id'] for s in selected] != scope:
        fail()
    blocks = [b for s in selected for b in s['blocks']]
    decisions = plan.get('decisions', [])
    if [d.get('block_id') for d in decisions] != [b['id'] for b in blocks]:
        fail()
    body, appendix, unresolved = [], [], []
    for block, decision in zip(blocks, decisions, strict=True):
        route = decision.get('route')
        text = decision.get('text')
        reason = decision.get('reason')
        if (decision.get('before') != block['text']
                or route not in {'BODY', 'SUPPORT', 'PENDING'}
                or not isinstance(reason, str) or not reason.strip()
                or not isinstance(decision.get('essential'), bool)):
            fail()
        if route == 'BODY':
            if not isinstance(text, str) or not text.strip():
                fail()
        elif text is not None:
            fail()
        if block['block_type'] == 'DIALOGUE' and (route != 'BODY' or text != block['text']):
            fail()
        if route == 'PENDING' or (decision['essential'] and route != 'BODY'):
            unresolved.append(block['id'])
        row = {'block_id': block['id'], 'scene_id': block['scene_id'],
               'source_span_ids': block.get('source_span_ids', []),
               'original': block['text'], 'route': route, 'text': text,
               'reason': reason, 'essential': decision['essential']}
        appendix.append(row)
        if route == 'BODY':
            body.append({'block_id': block['id'], 'kind': block['block_type'],
                         'speaker_id': block.get('speaker_id'), 'text': text})
    return {'schema': 'rehearsal-projection-v1', 'parent_sha256': state_digest(state),
            'scene_ids': scope, 'body': body, 'appendix': appendix,
            'unresolved': unresolved, 'binding_check': 'PASS',
            'status': 'BLOCKED' if unresolved else 'EDITORIAL_REVIEW_REQUIRED',
            'semantic_certified': False, 'published': False}
