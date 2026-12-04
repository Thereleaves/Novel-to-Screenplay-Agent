"""Source-bound editorial successor, offline only; never release the source gate."""
from __future__ import annotations

import argparse
import asyncio

from packages.agent.chapter_analysis import ChapterAnalysisSession, fingerprint
from packages.agent.narrative_layer_review import (
    narrative_context_fingerprint,
    validate_narrative_review,
)
from packages.infra.parsing import parse_text
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.prepare_holdout_checked_successor import DEST as PARENT
from scripts.run_direct_generation_holdout import OUT, PROJECT, RUN
from scripts.run_last_ferry import write
from scripts.run_natural_10k_final import ROOT, read, sha

DEST = ROOT / 'data/real_acceptance/direct-generation-structure-reviewed-20261203'
PINS = {
    'chapters.sqlite': '664ec6e821a9a3d16adab91b128874c8c67aeaf4d31fd161d050d282496ac974',
    'report.json': '8b12e982cd3507d8964c147879f1dba894d3f4d00871ae5fcd1ea5fa5fc32f41',
}


class NoModel:
    async def generate_json(self, **kwargs):
        raise AssertionError('OFFLINE_REVIEW_MUST_NOT_CALL_MODEL')


def part(spans, *, location, cast, summary, reason):
    citations = [{'span_id': s.id, 'quote': s.normalized_text} for s in spans]
    return {'start_span_id': spans[0].id, 'end_span_id': spans[-1].id,
        'summary': summary, 'location': location, 'boundary_reason': reason,
        # Boundary and named cast are explicit in the first source paragraph.
        'citations': [citations[0]],
        'cast': [{'name': name, 'citations': [citations[0]],
                  'reason': '原段直接提及在场参与者；不是新增人物。'} for name in cast]}


def overview_review(scene, span):
    """Pinned-source editorial plan; anchors prove offsets, not semantic approval."""
    text = span.normalized_text
    markers = ['第二天', '第三天', '这是鲁镇年终的大典', '天色愈阴暗了']
    starts = [text.index(m) for m in markers]
    if starts[0] != 0 or starts != sorted(set(starts)):
        raise ValueError('OVERVIEW_SOURCE_BOUNDARY_CHANGED')
    fragments = []
    for i, (start, end) in enumerate(zip(starts, starts[1:] + [len(text)], strict=True)):
        anchor = ['第二天', '第三天', '年终', '下午'][i]
        offset = text.index(anchor, start, end)
        fragments.append({'start': start, 'end': end, 'quote': text[start:end],
            'layer': 'CURRENT_EVENT' if i == 3 else 'BACKGROUND',
            'time_anchor': {'start': offset, 'end': offset + len(anchor), 'quote': anchor}})
    review = {'context_fingerprint': narrative_context_fingerprint(scene, [span]),
        'paragraphs': [{'span_id': span.id, 'fragments': fragments}], 'reviewer': 'AGENT',
        'reason': '前两片是连续数日的访友概述，第三片为年终习俗，末片为下午返回书房；不统一为同一夜晚。'}
    return validate_narrative_review(scene, [span], review)


async def prepare(*, save=False):
    if any(sha(PARENT / name) != digest for name, digest in PINS.items()):
        raise ValueError('PARENT_EVIDENCE_CHANGED')
    parent_hashes = {p.name: sha(p) for p in PARENT.iterdir() if p.is_file()}
    if sha(OUT / 'source.txt') != read(PARENT / 'report.json')['source_sha256']:
        raise ValueError('SOURCE_CHANGED')
    doc = parse_text((OUT / 'source.txt').read_text(encoding='utf-8'), filename='chapter-experiment.txt')
    source_hash = fingerprint({'spans': [s.model_dump() for s in doc.spans]})
    run, _ = ChapterCheckpointStore(PARENT / 'chapters.sqlite', read_only=True).load(
        project_id=PROJECT, run_id=RUN, expected_source_sha256=source_hash)
    before = run.snapshot()
    spans, _ = run._current_source()
    if len(spans) != 16:
        raise ValueError('EXPECTED_FIRST_UNIT_SCOPE_CHANGED')

    def apply(index, parts, reason, *, restate=False):
        decision = {'scene_index': index, 'parts': parts, 'reviewer': 'AGENT', 'reason': reason}
        if restate:
            decision['revision_kind'] = 'RESTATE_SINGLE_SCENE'
        run.review_scene_partition(expected_fingerprint=run.snapshot()['fingerprint'], decision=decision)
        restored = ChapterAnalysisSession.from_checkpoint(run.checkpoint())
        if restored.checkpoint() != run.checkpoint():
            raise ValueError('REVIEW_REPLAY_MISMATCH')

    apply(0, [
        part(spans[:1], location='鲁四老爷的宅子里', cast=['我', '四叔'],
             summary=spans[0].normalized_text, reason='返乡当夜及四叔宅中谈话，截止原段末。'),
        part(spans[1:2], location=None, cast=['我'], summary=spans[1].normalized_text,
             reason='随后数日、习俗概述及下午返回书房；混合地点不指定为单一现场，段内时间仍需复核。')],
        '按原段边界分开返乡当夜和随后数日；不切开原段、不将习俗改成现场。')
    original_scenes = before['candidate']['structure_review_snapshot']['raw']['scenes']
    apply(2, [part(spans[2:14], location='河边', cast=['我', '祥林嫂'],
        summary=original_scenes[1]['summary'], reason=original_scenes[1]['boundary_reason'])],
        '采用原文逐字地点河边；未新增人物或改变问答范围。', restate=True)
    apply(3, [part(spans[14:16], location='四叔的家中', cast=['我'],
        summary=original_scenes[2]['summary'],
        reason='承接河边问答后的离开、返回及自我思索；原文未明确在此结束回忆，故不作该时间断言。')],
        '纠正无来源的回忆结束断言，并将地点绑定原文四叔的家中。', restate=True)
    current = run.snapshot()
    scene = run._candidate.structure_core.structure.scenes[1]
    annotation = overview_review(scene, spans[1])
    saved = run.checkpoint()
    try:
        await run.continue_current(NoModel(), expected_fingerprint=current['fingerprint'])
    except ValueError as exc:
        if str(exc) != 'STRUCTURE_SOURCE_REVIEW_REQUIRED':
            raise
    else:
        raise ValueError('SOURCE_GATE_UNEXPECTEDLY_RELEASED')
    if run.checkpoint() != saved:
        raise ValueError('BLOCKED_CONTINUE_CHANGED_STATE')
    if parent_hashes != {p.name: sha(p) for p in PARENT.iterdir() if p.is_file()}:
        raise ValueError('PARENT_EVIDENCE_CHANGED')
    report = {'kind': 'OFFLINE_EXPLICIT_EDITORIAL_SUCCESSOR', 'model_requests': 0,
        'accepted_units': 0, 'published': False, 'full_text_generated': False,
        'source_gate_still_blocks': True, 'parent_evidence_sha256': parent_hashes,
        'before_source_context': before['structure_source_checks']['current'],
        'after_source_context': current['structure_source_checks']['current'],
        'scene_partition_reviews': current['scene_partition_reviews'],
        'narrative_review_draft': annotation, 'narrative_scene_id': scene.id,
        'narrative_review_applied_to_generation': False,
        'implementation_sha256': {p.relative_to(ROOT).as_posix(): sha(p)
            for p in sorted((ROOT / 'packages').rglob('*.py'))},
        'runner_sha256': sha(ROOT / 'scripts/review_holdout_structure_successor.py')}
    if save:
        DEST.mkdir(mode=0o700, exist_ok=False)
        store = ChapterCheckpointStore(DEST / 'chapters.sqlite')
        revision = store.save(run, expected_revision=0, request_id='source-bound-scene-review')
        restored, actual = store.load(project_id=PROJECT, run_id=RUN, expected_source_sha256=source_hash)
        if actual != revision or restored.checkpoint() != saved:
            raise ValueError('SAVED_REVIEW_REPLAY_MISMATCH')
        write(DEST / 'report.json', report)
        write(DEST / 'STOP.json', {'reason': 'INTRAPARAGRAPH_TIME_REVIEW_REQUIRED',
                                 'automatic_continuation': False})
    return {'saved': save, 'directory': str(DEST) if save else None, 'model_requests': 0,
        'scenes': len(run._candidate.structure_core.structure.scenes),
        'remaining_risks': [r['code'] for r in report['after_source_context']['report']['risks']],
        'source_gate_still_blocks': True}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--save', action='store_true')
    print(asyncio.run(prepare(save=parser.parse_args().save)))
