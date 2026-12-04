"""Explicit non-spoken review in a new offline successor; no unit acceptance."""
from __future__ import annotations

import argparse

from packages.agent.chapter_analysis import ChapterAnalysisSession, fingerprint
from packages.infra.parsing import parse_text
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.run_direct_generation_holdout import OUT, PROJECT, RUN
from scripts.run_holdout_conditioned_attribution import DEST as PARENT
from scripts.run_last_ferry import write
from scripts.run_natural_10k_final import ROOT, read, sha

DEST = ROOT / 'data/real_acceptance/direct-generation-nonspoken-reviewed-20261203'
PINS = {'chapters.sqlite': '62cc102fc7a101e45780225c01fbeef48ab6e44d08bafab744d909ddedab649c',
        'report.json': '380f99cad1efbdf5f9c29eb54b8e2a147f353adbf9445d9ef11263cf7656dac5'}
REASONS = {
    'line:scene:holdout-zhufu:0003:0006': ('我在极短期的踌躇中，想，',
        '原文明确为叙述者踌躇中的考虑，没有说出口；保留原句为非口播参考，不指定画外音或虚构表演动作。'),
    'line:scene:holdout-zhufu:0004:0002': ('但随后也就自笑，觉得',
        '原文自笑、觉得及自我宽慰混合叙述，不是现场发言；整体作为非口播参考保留，不拆造人物台词或新增动作。'),
}


def make_decision(line, spans, *, cue, reason, index):
    source = {s.id: s for s in spans}
    texts = [source[sid].normalized_text for sid in line.source_span_ids]
    if (line.speaker_type.value != 'INNER_VOICE' or line.speaker_id is not None
            or line.review_status.value != 'PENDING'
            or not any(cue in text and line.text in text for text in texts)):
        raise ValueError('NON_SPOKEN_REVIEW_SOURCE_OR_LINE_CHANGED')
    return {'review_id': line.id, 'decision_id': f'holdout:nonspoken:{index}',
        'expected_line_sha256': fingerprint(line.model_dump(mode='json')),
        'target_form': 'NON_SPOKEN_REFERENCE', 'reviewer': 'AGENT', 'reason': reason,
        'citations': [{'span_id': sid, 'quote': source[sid].normalized_text}
                      for sid in line.source_span_ids]}


def execute(*, save=False):
    if any(sha(PARENT / name) != value for name, value in PINS.items()):
        raise ValueError('PARENT_EVIDENCE_CHANGED')
    parent_hashes = {p.name: sha(p) for p in PARENT.iterdir() if p.is_file()}
    from scripts.prepare_direct_generation_holdout import SOURCE_SHA
    if sha(OUT / 'source.txt') != SOURCE_SHA:
        raise ValueError('SOURCE_CHANGED')
    doc = parse_text((OUT / 'source.txt').read_text(encoding='utf-8'), filename='chapter-experiment.txt')
    source_hash = fingerprint({'spans': [s.model_dump() for s in doc.spans]})
    run, _ = ChapterCheckpointStore(PARENT / 'chapters.sqlite', read_only=True).load(
        project_id=PROJECT, run_id=RUN, expected_source_sha256=source_hash)
    before = run.snapshot()
    if set(before['candidate']['pending_review_ids']) != set(REASONS):
        raise ValueError('PENDING_REVIEW_SET_CHANGED')
    spans = run._current_source()[0]
    decisions = []
    for index, (line_id, (cue, reason)) in enumerate(REASONS.items(), start=1):
        line = next(d for d in run._candidate.story_structure.dialogues if d.id == line_id)
        decision = make_decision(line, spans, cue=cue, reason=reason, index=index)
        run.review_dialogue_form(expected_fingerprint=run.snapshot()['fingerprint'], decision=decision)
        decisions.append(decision)
        run = ChapterAnalysisSession.from_checkpoint(run.checkpoint())
    after = run.snapshot()
    old_lines = before['candidate']['story_structure']['dialogues']
    new_lines = after['candidate']['story_structure']['dialogues']
    for old, new in zip(old_lines, new_lines, strict=True):
        permitted = {'speaker_type', 'review_status'} if old['id'] in REASONS else set()
        if {k: v for k, v in old.items() if k not in permitted} != {
                k: v for k, v in new.items() if k not in permitted}:
            raise ValueError('UNEXPECTED_DIALOGUE_MUTATION')
    if (after['candidate']['pending_review_ids'] or
            before['candidate']['dialogue_results'] != after['candidate']['dialogue_results'] or
            before['structure_source_reviews'] != after['structure_source_reviews']):
        raise ValueError('REVIEW_OR_ORIGINAL_EVIDENCE_CHANGED')
    if parent_hashes != {p.name: sha(p) for p in PARENT.iterdir() if p.is_file()}:
        raise ValueError('PARENT_EVIDENCE_CHANGED')
    report = {'outcome': 'LOCAL_NON_SPOKEN_REVIEW_COMPLETE', 'model_requests': 0,
        'decisions': decisions, 'parent_evidence_sha256': parent_hashes,
        'accepted_units': 0, 'full_text_generated': False, 'published': False,
        'source_time_condition_retained': True, 'manual_editorial_decisions': 2,
        'dialogue_text_and_confidence_unchanged': True,
        'budget_snapshot': read(PARENT / 'report.json')['budget_after'],
        'runner_sha256': sha(ROOT / 'scripts/review_holdout_nonspoken_successor.py')}
    if save:
        DEST.mkdir(mode=0o700, exist_ok=False)
        store = ChapterCheckpointStore(DEST / 'chapters.sqlite')
        revision = store.save(run, expected_revision=0, request_id='nonspoken-review')
        restored, actual = store.load(project_id=PROJECT, run_id=RUN, expected_source_sha256=source_hash)
        if actual != revision or restored.checkpoint() != run.checkpoint():
            raise ValueError('SUCCESSOR_REOPEN_MISMATCH')
        write(DEST / 'report.json', report)
        write(DEST / 'snapshot.json', after)
        write(DEST / 'STOP.json', {'reason': 'UNIT_ACCEPTANCE_AND_CONTENT_CHECK_PENDING',
                                 'automatic_continuation': False})
    return {'saved': save, 'outcome': report['outcome'], 'pending_reviews': 0,
            'model_requests': 0, 'accepted_units': 0, 'full_text_generated': False}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--save', action='store_true')
    print(execute(save=parser.parse_args().save))
