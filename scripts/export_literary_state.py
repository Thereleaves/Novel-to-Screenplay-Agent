"""Read-only saved-candidate export; no provider, reanalysis or publication."""
import json

from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.check_literary_analysis import audit
from scripts.run_last_ferry import write
from scripts.run_literary_trial import OUTPUT, PROJECT, RUN, SOURCE, initial_session


def export():
    session, revision = ChapterCheckpointStore(OUTPUT / 'chapters.sqlite', read_only=True).load(
        project_id=PROJECT, run_id=RUN, expected_source_sha256=initial_session().snapshot()['source_sha256'])
    result = session.generation_result()
    if not result or result['outcome'] != 'READY_CANDIDATE':
        raise ValueError('NO_COMPLETE_CANDIDATE')
    oracle = json.loads(SOURCE.with_suffix('.expected.json').read_text())
    reviewed = audit(session.snapshot()['accepted_structure'], oracle, SOURCE.read_text())
    if not reviewed['ready_for_content_review']:
        raise ValueError('SOURCE_REVIEW_FAILED')
    candidate = result['candidate']
    names = {c['id']: c['canonical_name'] for c in session.snapshot()['accepted_structure']['characters']}
    blocks = [b for s in candidate['screenplay']['scenes'] for b in s['blocks']]
    spoken = [{'speaker': names[b['speaker_id']], 'text': b['text']}
              for b in blocks if b['block_type'] == 'DIALOGUE']
    if spoken != oracle['dialogues']:
        raise ValueError('GENERATED_DIALOGUE_MISMATCH')
    body = '\n'.join(b['text'] for b in blocks)
    positions = [body.find(anchor) for anchor in oracle['ordered_anchors']]
    if any(p < 0 for p in positions) or positions != sorted(positions):
        raise ValueError('GENERATED_ANCHOR_ORDER_MISMATCH')
    write(OUTPUT / 'reading-state.json', {'revision': revision, 'snapshot': session.snapshot(),
        'generation_result': result, 'proposal_decisions_enabled': False,
        'source_spans': session.checkpoint()['payload']['spans']})
    write(OUTPUT / 'export-audit.json', {**reviewed, 'generated_spoken_quotes': len(spoken),
        'ordered_anchors': len(positions), 'semantic_approval': False, 'human_signoff': False,
        'note': '背景仍为叙述性文本；内心话显示标记不等于完成画外音/动作化设计。'})
    print(str(OUTPUT / 'reading-state.json'))


if __name__ == '__main__':
    export()
