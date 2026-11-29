"""Zero-call seven-scene integration from frozen captures; no acceptance/generation.

Default checks in memory. --save writes a new private, non-overwriting checkpoint
and review receipts, never the source trials or their STOP/ledger files.
"""
from __future__ import annotations

import argparse
import asyncio
import json

from packages.agent.chapter_analysis import ChapterAnalysisSession
from packages.agent.chapter_runtime import ChapterRuntime
from packages.agent.dialogue_replay import AttributionReplay, scene_context_sha256
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.check_kong_yiji_partition import EVIDENCE, proposal, verify
from scripts.run_kong_yiji_attribution_probe import OUTPUT as PROBE
from scripts.run_kong_yiji_attribution_probe import inputs
from scripts.run_kong_yiji_successor import OUTPUT as PRIOR
from scripts.run_kong_yiji_successor import PROJECT, ROOT, RUN, SOURCE, fresh, sha
from scripts.run_last_ferry import write

OUTPUT = ROOT / 'data/real_acceptance/kong-yiji-seven-scene-offline-20261129'


def prepare():
    """Reconstruct the reviewed boundary through existing operations, not DB edits."""
    core, spans = inputs()  # Read-only, validates prior STOP/ledger/database/source.
    proposal_report = verify()  # Verifies original five-scene capture, never writes.
    retest = json.loads((ROOT / 'notes/reviews/A_MULTI_SCENE_SOURCE_FORM_2026-11-29.json').read_text())['real_retest']
    for name, digest in retest['frozen_sha256'].items():
        if sha(PROBE / name) != digest:
            raise ValueError('PROBE_EVIDENCE_CHANGED')
    source_hash = fresh().snapshot()['source_sha256']
    run, revision = ChapterCheckpointStore(EVIDENCE / 'chapters.sqlite', read_only=True).load(
        project_id=PROJECT, run_id=RUN, expected_source_sha256=source_hash)
    if revision != 2 or run.snapshot()['accepted_chapters'] or run.generation_result():
        raise ValueError('ORIGINAL_BOUNDARY_CHANGED')
    review = run._candidate.structure_review_snapshot
    decision = proposal(review).model_dump(mode='json')
    span = spans[9]
    decision['character_confirmations'] = [{'character_id': 'char:full-kong-yiji:0007',
        'citations': [{'span_id': span.id, 'quote': span.normalized_text}],
        'reason': '确认原文命名的被提及人物，不确认其在酒店现场'}]
    run.review_scene_partition(expected_fingerprint=run.snapshot()['fingerprint'], decision=decision)
    if run._candidate.structure_core.structure != core:
        raise ValueError('REBUILT_CAPTURE_CONTEXT_CHANGED')
    records = []
    for index, scene in enumerate(core.scenes, 1):
        capture = (PROBE / f'structured-scene-{index}-001.json' if index < 3 else
                   PRIOR / f'structured-step-1-continue-{index:03}.json')
        records.append({'scene_id': scene.id, 'capture_name': capture.relative_to(ROOT).as_posix(),
            'capture_sha256': sha(capture), 'capture_json': capture.read_bytes().decode('utf-8'),
            'context_sha256': scene_context_sha256(run._candidate.structure_core, spans, scene.id)})
    run.replay_saved_attribution(expected_fingerprint=run.snapshot()['fingerprint'], replay={'records': records})
    original, _ = ChapterCheckpointStore(PRIOR / 'chapters.sqlite', read_only=True).load(
        project_id=PROJECT, run_id=RUN, expected_source_sha256=source_hash)
    for index, normalized in enumerate(run._candidate.dialogue_results, 1):
        if index < 3:
            prior_result = PROBE / f'result-scene-{index}.json'
            review_receipt = json.loads((PROBE / f'review-scene-{index}.json').read_text())
            if (review_receipt['status'] != 'PASS' or review_receipt['reviewer'] != 'AGENT'
                    or review_receipt['result_sha256'] != sha(prior_result)
                    or review_receipt['source_sha256'] != sha(SOURCE)
                    or review_receipt['publication_allowed']):
                raise ValueError('PROBE_REVIEW_CHANGED')
            expected = json.loads(prior_result.read_text())['normalized']
        else:
            expected = original._candidate.dialogue_results[index - 1].model_dump(mode='json')
        if normalized.model_dump(mode='json') != expected:
            raise ValueError('SAVED_NORMALIZATION_CHANGED')
    if run._candidate.pending_review_ids:
        raise ValueError('CONTENT_REVIEW_REQUIRED')
    decisions = list(proposal_report['metadata_proposals_verified'])
    # Full-scene review found two more unsupported DAY defaults. The opening
    # describes recurring noon/evening activity; the pre-Mid-Autumn account has
    # no time of day. Neither is evidence for one specific daytime event.
    for scene_index, span_index, reason in (
        (0, 0, '开头是傍午傍晚的反复活动及任职背景，不能固定为一次白天现场'),
        (4, 9, '中秋前两三天只给出日期范围，没有给出现场日夜时刻'),
    ):
        decisions.append({'scene_id': core.scenes[scene_index].id, 'field': 'time_of_day',
            'value': 'UNKNOWN', 'reason': reason,
            'citations': [{'span_id': spans[span_index].id, 'quote': spans[span_index].normalized_text}]})
    return run, decisions


def manifest(run):
    snapshot = run.snapshot()
    candidate = snapshot['candidate']
    story = candidate['story_structure']
    records = AttributionReplay.model_validate(candidate['attribution_replay']).records
    source_ids = [s.id for s in run._spans]
    if [sid for scene in story['scenes'] for sid in scene['source_span_ids']] != source_ids:
        raise ValueError('SOURCE_COVERAGE_CHANGED')
    if snapshot['accepted_chapters'] or run.generation_result() or snapshot['publication_allowed']:
        raise ValueError('UNACCEPTED_UNPUBLISHED_CANDIDATE_REQUIRED')
    if ChapterAnalysisSession.from_checkpoint(run.checkpoint()).snapshot() != snapshot:
        raise ValueError('CHECKPOINT_ROUNDTRIP_FAILED')
    names = {c['id']: c['canonical_name'] for c in story['characters']}
    return {'status': 'OFFLINE_SEVEN_SCENE_CANDIDATE_NOT_ACCEPTED', 'model_calls': 0,
        'source_file_sha256': sha(SOURCE), 'source_sha256': snapshot['source_sha256'],
        'candidate_fingerprint': snapshot['fingerprint'], 'source_paragraphs': len(source_ids),
        'exact_ordered_coverage': True, 'metadata_reviews': snapshot.get('scene_metadata_reviews', []),
        'scenes': [{'scene_id': scene['id'], 'source_span_ids': scene['source_span_ids'],
            'cast': [names[cid] for cid in scene['cast_ids']], 'time_of_day': scene['time_of_day'],
            'summary': scene['summary'], 'dialogue_count': len(result['dialogue_lines']),
            'capture': record.capture_name, 'capture_sha256': record.capture_sha256,
            'original_prompt_version': record.captured().prompt_version,
            'original_request_context_sha256': record.context_sha256}
            for scene, result, record in zip(story['scenes'], candidate['dialogue_results'], records, strict=True)],
        'dialogue_items': len(story['dialogues']), 'pending_review_ids': candidate['pending_review_ids'],
        'checkpoint_roundtrip': True, 'accepted_chapters': 0, 'generation_allowed': False,
        'screenplay_generated': False, 'publication_allowed': False,
        'provenance_scope': '原请求上下文依据冻结检查点及probe计划重建；不是原始HTTP请求体签名。混合版本原响应按当前规则离线规范化，未发生新调用。',
        'remaining': ['逐场叙事层次与表演呈现决定', '显式接受结构候选后才可安排生成',
                      '全文真实生成需另行授权，旧STOP和调用上限不重置', '完整剧本/角色本/Word最终验收']}


async def execute(save=False):
    run, decisions = prepare()
    if not save:
        for decision in decisions:
            run.review_scene_metadata(expected_fingerprint=run.snapshot()['fingerprint'], decision=decision)
        return manifest(run)
    # All source validation above completes before any output path is created.
    OUTPUT.mkdir(mode=0o700, exist_ok=False)
    write(OUTPUT / 'import.json', {'mode': 'OFFLINE_SAVED_ATTRIBUTION', 'model_calls': 0,
        'snapshot': run.snapshot(), 'metadata_decisions': decisions, 'publication_allowed': False})
    store = ChapterCheckpointStore(OUTPUT / 'chapters.sqlite')
    revision = store.save(run, expected_revision=0, request_id='offline-import')
    owner = {'project_id': PROJECT, 'run_id': RUN, 'source_sha256': run.snapshot()['source_sha256']}
    for index, decision in enumerate(decisions, 1):
        result = await ChapterRuntime(store).execute(**owner, expected_revision=revision,
            request_id=f'metadata-{index}', action='review_scene_metadata', arguments={'decision': decision})
        write(OUTPUT / f'metadata-{index}.json', result)
        if result['status'] != 'SUCCEEDED':
            write(OUTPUT / 'STOP.json', {'reason': 'METADATA_COMMAND_FAILED', 'model_calls': 0})
            raise ValueError('METADATA_COMMAND_FAILED')
        revision = result['revision']
    restored, stored_revision = ChapterCheckpointStore(store.path, read_only=True).load(
        project_id=PROJECT, run_id=RUN, expected_source_sha256=owner['source_sha256'])
    if stored_revision != revision or restored.snapshot() != result['snapshot']:
        raise ValueError('SAVED_CANDIDATE_CHANGED')
    report = manifest(restored)
    report.update(revision=stored_revision, sqlite_reopen=True, checkpoint_sha256=sha(store.path))
    write(OUTPUT / 'review.json', report)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--save', action='store_true', help='Create independent private output, no model calls')
    print(json.dumps(asyncio.run(execute(parser.parse_args().save)), ensure_ascii=False, indent=2))
