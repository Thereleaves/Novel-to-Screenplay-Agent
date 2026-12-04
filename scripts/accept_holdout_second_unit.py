"""Source-audited, explicitly assisted second-unit acceptance; no model calls."""
from __future__ import annotations

import argparse
import re

from packages.agent.chapter_analysis import ChapterAnalysisSession
from packages.agent.character_profile_review import profile_context
from packages.agent.narrative_layer_review import narrative_context_fingerprint, prepare_reviews
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.advance_holdout_second_unit import DEST as PARENT
from scripts.review_holdout_nonspoken_successor import make_decision
from scripts.run_direct_generation_holdout import PROJECT, RUN
from scripts.run_last_ferry import write
from scripts.run_natural_10k_final import ROOT, read, sha

DEST = ROOT / 'data/real_acceptance/direct-generation-unit1-accepted-20261203'
PINS = {'chapters.sqlite': 'fbcca3eb64025d616626946b245a12448d0274ceb99944ab600c2ce82d292c98',
        'snapshot.json': 'f4bdf07947941d161bfea1aded40e19ce723b56d8f32ff03b705b792b11e8f69'}
SPEAKERS = {18: '四叔', 20: '我', 21: '短工', 22: '我', 23: '短工', 24: '我',
            25: '我', 26: '短工', 27: '我', 28: '短工', 36: '四叔'}


def audit(story, spans):
    if [s.paragraph_index for s in spans] != list(range(16, 39)):
        raise ValueError('UNIT1_SOURCE_CHANGED')
    if [sid for scene in story.scenes for sid in scene.source_span_ids] != [s.id for s in spans]:
        raise ValueError('UNIT1_COVERAGE_CHANGED')
    source = {s.paragraph_index: s for s in spans}
    expected = [(source[i].id, name, text) for i, name in SPEAKERS.items()
                for text in re.findall('“([^”]*)”', source[i].normalized_text)]
    names = {c.id: c.canonical_name for c in story.characters}
    spoken = [d for d in story.dialogues if d.speaker_type.value == 'CHARACTER']
    if (len(expected) != 11 or len(spoken) != len(expected) or any(
            sid not in d.source_span_ids or (names[d.speaker_id], d.text) != (name, text)
            for d, (sid, name, text) in zip(spoken, expected, strict=True))):
        raise ValueError('UNIT1_SPOKEN_TEXT_ORDER_OR_OWNER_CHANGED')
    lookup = {s.id: s.normalized_text for s in spans}
    if len(story.dialogues) != 17 or any(not any(d.text in lookup[sid] for sid in d.source_span_ids)
                                       for d in story.dialogues):
        raise ValueError('UNIT1_NONEXACT_RECORD')


def execute(*, save=False):
    if any(sha(PARENT / name) != digest for name, digest in PINS.items()):
        raise ValueError('PARENT_EVIDENCE_CHANGED')
    hashes = {p.name: sha(p) for p in PARENT.iterdir() if p.is_file()}
    original = read(PARENT / 'snapshot.json')
    run, _ = ChapterCheckpointStore(PARENT / 'chapters.sqlite', read_only=True).load(
        project_id=PROJECT, run_id=RUN, expected_source_sha256=original['source_sha256'])
    if run.snapshot() != original or original['analysis_units']['accepted_units'] != 1:
        raise ValueError('UNIT1_BOUNDARY_CHANGED')
    spans = run._current_source()[0]
    audit(run._candidate.story_structure, spans)
    pending = run._candidate.pending_review_ids
    expected = [f'line:scene:holdout-zhufu:0001:{i:04d}' for i in range(1, 5)] + [
        f'line:scene:holdout-zhufu:0005:{i:04d}' for i in range(1, 3)]
    if pending != expected:
        raise ValueError('PENDING_SET_CHANGED')
    decisions = []
    for index, line_id in enumerate(expected, 1):
        line = next(d for d in run._candidate.story_structure.dialogues if d.id == line_id)
        cue = '但是我总觉得不安' if index <= 4 else '我独坐在发出黄光的菜油灯下，想'
        decision = make_decision(line, spans, cue=cue, index=index,
            reason='该段为叙述者的不安、出城意图或灯下思索，无现场发言依据；保留为非口播参考，不指定画外音或新增动作。')
        decision['decision_id'] = f'holdout:unit1:nonspoken:{index}'
        run.review_dialogue_form(expected_fingerprint=run.snapshot()['fingerprint'], decision=decision)
        decisions.append(decision)
    story = run._candidate.story_structure
    stable = {'识字', '出门人', '讲理学', '老监生', '做中人'}
    citations = {name: i for name, i in [('我', 16), ('四叔', 29), ('祥林嫂', 30),
        ('短工', 28), ('卫老婆子', 32), ('四婶', 32), ('祥林嫂的婆婆', 38)]}
    by_index = {s.paragraph_index: s for s in spans}
    removals = []
    for char in story.characters:
        for trait in char.traits:
            if trait in stable:
                continue
            s = by_index[citations[char.canonical_name]]
            removals.append({'character_id': char.id, 'expected_trait': trait,
                'action': 'REMOVE_FROM_GLOBAL_PROFILE', 'reviewer': 'AGENT',
                'reason': '这是局部表现、情绪、特定时代状态或有来源的评价，不据此固定为跨年代全局人格；原文与事件仍保留。',
                'citations': [{'span_id': s.id, 'quote': s.normalized_text}]})
    run.review_character_profiles(expected_fingerprint=run.snapshot()['fingerprint'],
        review={'context_fingerprint': profile_context(story, spans), 'decisions': removals})
    global_names = {c.canonical_name: c.id for c in run._accepted.characters}
    mapping = {c.id: global_names.get(c.canonical_name) for c in run._candidate.story_structure.characters}
    if set(global_names) != {'我', '四叔', '祥林嫂'}:
        raise ValueError('ACCEPTED_IDENTITY_CONTEXT_CHANGED')
    run.accept_current(mapping, expected_fingerprint=run.snapshot()['fingerprint'])
    run = ChapterAnalysisSession.from_checkpoint(run.checkpoint())
    after = run.snapshot()
    if after['analysis_units']['accepted_units'] != 2:
        raise ValueError('UNIT1_ACCEPTANCE_FAILED')
    required = original['structure_source_reviews'][0]['receipt']['review']['decisions'][0]['required_narrative_review']
    ids = [p['span_id'] for p in required['paragraphs']]
    scene = next(s for s in run._accepted.scenes if s.source_span_ids == ids)
    rebound = {**required, 'context_fingerprint': narrative_context_fingerprint(scene,
        [s for s in run._spans if s.id in ids])}
    reviews, _ = prepare_reviews(run._accepted, run._spans, 'stage', {scene.id: rebound})
    run._enforce_narrative_requirements(reviews)
    if hashes != {p.name: sha(p) for p in PARENT.iterdir() if p.is_file()}:
        raise ValueError('PARENT_EVIDENCE_CHANGED')
    report = {'outcome': 'SECOND_UNIT_ACCEPTED', 'accepted_units': 2, 'total_units': 5,
        'model_requests': 0, 'full_text_generated': False, 'published': False,
        'nonspoken_decisions': decisions, 'profile_removals': removals, 'identity_mapping': mapping,
        'spoken_events_checked': 11, 'records_exact_in_cited_source': 17,
        'source_coverage': '23_PARAGRAPHS_EXACT_ORDER', 'generation_coverage': 'NOT_TESTED',
        'required_generation_reviews': reviews, 'parent_evidence_sha256': hashes,
        'remaining_generation_review': '往事概述及心理内容仍需生成时分层及输出检查，本接受不是表演稿签收。',
        'runner_sha256': sha(ROOT / 'scripts/accept_holdout_second_unit.py')}
    if save:
        DEST.mkdir(mode=0o700, exist_ok=False)
        store = ChapterCheckpointStore(DEST / 'chapters.sqlite')
        revision = store.save(run, expected_revision=0, request_id='accept-reviewed-unit1')
        restored, actual = store.load(project_id=PROJECT, run_id=RUN, expected_source_sha256=original['source_sha256'])
        if revision != actual or restored.checkpoint() != run.checkpoint():
            raise ValueError('ACCEPTED_REOPEN_MISMATCH')
        write(DEST / 'snapshot.json', after)
        write(DEST / 'report.json', report)
        write(DEST / 'STOP.json', {'reason': 'UNIT2_NOT_STARTED', 'automatic_continuation': False})
    return {'saved': save, 'accepted_units': 2, 'total_units': 5, 'model_requests': 0,
            'full_text_generated': False, 'global_characters': len(run._accepted.characters)}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--save', action='store_true')
    print(execute(save=parser.parse_args().save))
