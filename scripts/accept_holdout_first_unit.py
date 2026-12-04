"""Explicit offline first-unit acceptance, not screenplay or whole-book approval."""
from __future__ import annotations

import argparse
import re

from packages.agent.chapter_analysis import ChapterAnalysisSession
from packages.agent.character_profile_review import profile_context
from packages.agent.narrative_layer_review import narrative_context_fingerprint, prepare_reviews
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.review_holdout_nonspoken_successor import DEST as PARENT
from scripts.run_direct_generation_holdout import PROJECT, RUN
from scripts.run_last_ferry import write
from scripts.run_natural_10k_final import ROOT, read, sha

DEST = ROOT / 'data/real_acceptance/direct-generation-unit0-accepted-20261203'
PINS = {'chapters.sqlite': '5a300c3b29ae63f85b1e0104b761db319b022dd0adba456a56156bf8fbdf2f46',
        'snapshot.json': '911d7be42a2b9a6c84656eff8f8e4482bb9c3fff06a6d0f30935923d9bf9d3b6'}
# Explicit source reading, not a model-generated speaker oracle.
SPEAKERS = {3: '祥林嫂', 4: '我', 5: '祥林嫂', 7: '祥林嫂', 9: '我',
            10: '祥林嫂', 11: '我', 12: '祥林嫂', 13: '我'}


def audit(story, spans):
    if len(spans) != 16 or [s.paragraph_index for s in spans] != list(range(16)):
        raise ValueError('FIRST_UNIT_SOURCE_RANGE_CHANGED')
    if [sid for scene in story.scenes for sid in scene.source_span_ids] != [s.id for s in spans]:
        raise ValueError('SOURCE_COVERAGE_OR_ORDER_CHANGED')
    expected = [(span.id, name, text) for i, name in SPEAKERS.items()
                for span in [spans[i]] for text in re.findall('“([^”]*)”', span.normalized_text)]
    names = {c.id: c.canonical_name for c in story.characters}
    actual = [(d.source_span_ids[0], names[d.speaker_id], d.text)
              for d in story.dialogues if d.speaker_type.value == 'CHARACTER']
    if len(expected) != 12 or actual != expected:
        raise ValueError('SPOKEN_SOURCE_OR_OWNER_MISMATCH')
    source = {s.id: s.normalized_text for s in spans}
    if len(story.dialogues) != 16 or any(not any(d.text in source[sid] for sid in d.source_span_ids)
                                       for d in story.dialogues):
        raise ValueError('DIALOGUE_SOURCE_CHANGED')
    return {'spoken_events': 12, 'record_count': 16, 'source_paragraphs': 16,
        'scene_source_coverage_and_order': 'EXACT', 'spoken_text_order_and_owner': 'EXACT_AGAINST_EXPLICIT_SOURCE_PLAN',
        'narrative_generation_coverage': 'NOT_TESTED',
        'excluded_quote_contexts': '首段称谓/转述“胖了”、习俗术语、书房对联及末段讨论“说不清”不计入现场问答；原段仍完整保留。'}


def execute(*, save=False):
    if any(sha(PARENT / name) != value for name, value in PINS.items()):
        raise ValueError('PARENT_EVIDENCE_CHANGED')
    hashes = {p.name: sha(p) for p in PARENT.iterdir() if p.is_file()}
    source_hash = read(PARENT / 'snapshot.json')['source_sha256']
    run, _ = ChapterCheckpointStore(PARENT / 'chapters.sqlite', read_only=True).load(
        project_id=PROJECT, run_id=RUN, expected_source_sha256=source_hash)
    before = run.snapshot()
    if before['receipts'] or before['candidate']['pending_review_ids'] or before['error']:
        raise ValueError('FIRST_UNIT_NOT_READY')
    spans = run._current_source()[0]
    story = run._candidate.story_structure
    checks = audit(story, spans)
    targets = [('我', '回避责任', 14, '局部自我宽慰不直接推广为全篇固定人格。'),
        ('四叔', '大骂新党', 0, '这是返乡当夜事件而非永久人物特征，原段保留。'),
        ('祥林嫂', '花白头发', 2, '花白是五年前状态，当前已全白；避免全篇沿用错误时间状态。'),
        ('祥林嫂', '瘦削', 2, '这是当前相遇时的外貌，不固定到后续回忆中的各个年代。'),
        ('祥林嫂', '沦为乞丐', 2, '这是当前相遇时的处境，不固定到后续回忆中的各个年代。')]
    by_name = {c.canonical_name: c.id for c in story.characters}
    profile = {'context_fingerprint': profile_context(story, spans), 'decisions': [
        {'character_id': by_name[name], 'expected_trait': trait, 'action': 'REMOVE_FROM_GLOBAL_PROFILE',
         'reviewer': 'AGENT', 'reason': reason,
         'citations': [{'span_id': spans[i].id, 'quote': spans[i].normalized_text}]}
        for name, trait, i, reason in targets]}
    run.review_character_profiles(expected_fingerprint=run.snapshot()['fingerprint'], review=profile)
    mapping = {c.id: None for c in run._candidate.story_structure.characters}
    run.accept_current(mapping, expected_fingerprint=run.snapshot()['fingerprint'])
    run = ChapterAnalysisSession.from_checkpoint(run.checkpoint())
    after = run.snapshot()
    accepted_units = after['analysis_units']['accepted_units']
    total_units = len(after['analysis_units']['units'])
    if accepted_units != 1 or after['candidate'] is not None:
        raise ValueError('FIRST_UNIT_ACCEPTANCE_NOT_COMPLETE')
    audit(run._accepted, spans)
    required = after['structure_source_reviews'][0]['receipt']['review']['decisions'][0]['required_narrative_review']
    ids = [p['span_id'] for p in required['paragraphs']]
    scene = next(s for s in run._accepted.scenes if s.source_span_ids == ids)
    rebound = {**required, 'context_fingerprint': narrative_context_fingerprint(scene,
        [s for s in spans if s.id in ids])}
    reviews, _ = prepare_reviews(run._accepted, run._spans, 'stage', {scene.id: rebound})
    run._enforce_narrative_requirements(reviews)
    if hashes != {p.name: sha(p) for p in PARENT.iterdir() if p.is_file()}:
        raise ValueError('PARENT_EVIDENCE_CHANGED')
    report = {'outcome': 'FIRST_UNIT_ACCEPTED', 'accepted_units': accepted_units,
        'total_units': total_units, 'model_requests': 0, 'full_text_generated': False,
        'published': False, 'checks': checks, 'profile_review': profile, 'identity_mapping': mapping,
        'parent_evidence_sha256': hashes, 'required_generation_reviews': reviews,
        'source_condition_survived_acceptance': True,
        'runner_sha256': sha(ROOT / 'scripts/accept_holdout_first_unit.py')}
    if save:
        DEST.mkdir(mode=0o700, exist_ok=False)
        store = ChapterCheckpointStore(DEST / 'chapters.sqlite')
        revision = store.save(run, expected_revision=0, request_id='accept-reviewed-first-unit')
        restored, actual = store.load(project_id=PROJECT, run_id=RUN, expected_source_sha256=source_hash)
        if revision != actual or restored.checkpoint() != run.checkpoint():
            raise ValueError('ACCEPTED_CHECKPOINT_REOPEN_MISMATCH')
        write(DEST / 'snapshot.json', after)
        write(DEST / 'report.json', report)
        write(DEST / 'STOP.json', {'reason': 'NEXT_UNIT_NOT_STARTED', 'automatic_continuation': False})
    return {'saved': save, 'accepted_units': accepted_units, 'total_units': total_units,
            'model_requests': 0, 'full_text_generated': False, 'source_condition_retained': True}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--save', action='store_true')
    print(execute(save=parser.parse_args().save))
