"""Free generation preflight and source-bound review worksheet; never dispatch."""
from __future__ import annotations

import json
from dataclasses import asdict

from packages.agent.chapter_analysis import ChapterAnalysisSession
from packages.agent.multi_scene_plan import build_multi_scene_plan
from packages.agent.narrative_layer_review import (
    build_reviewed_messages,
    prepare_reviews,
    request_fingerprint,
    validate_narrative_review,
)
from packages.agent.screenplay_normalization import RawScreenplayScene
from packages.agent.state import RunLifecycleStatus
from packages.domain import Phase
from packages.infra.llm import DeepSeekProvider
from packages.prompts.screenplay_generate_v0_1 import build_messages
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.accept_holdout_fifth_unit import audit_all
from scripts.run_last_ferry import write
from scripts.run_natural_10k_final import DIRECTORY, ROOT, FinalBudget, read, sha

PARENT = ROOT / 'data/real_acceptance/direct-generation-all-units-accepted-20261204'
DEST = ROOT / 'data/real_acceptance/direct-generation-generation-preflight-20261204'


def prepare(run, reviews):
    before = run.checkpoint()
    if ChapterAnalysisSession.from_checkpoint(before).checkpoint() != before:
        raise ValueError('GENERATION_PREFLIGHT_REOPEN_CHANGED')
    run._require_current_source_policy()
    state = run.snapshot()
    if state['status'] != 'COMPLETE_ANALYSIS' or state['error'] or run.generation_result() is not None:
        raise ValueError('COMPLETE_UNGENERATED_ANALYSIS_REQUIRED')
    story, spans = run._accepted, run._spans
    if [sid for scene in story.scenes for sid in scene.source_span_ids] != [s.id for s in spans]:
        raise ValueError('GENERATION_SOURCE_COVERAGE_OR_ORDER_CHANGED')
    checked, _ = prepare_reviews(story, spans, 'stage', reviews)
    run._enforce_narrative_requirements(checked)
    artifact = 'experimental-structure:' + state['project_id'] + ':generation-preflight'
    plan = build_multi_scene_plan(story, spans, structure_artifact_id=artifact,
        state=run._state.model_copy(update={'phase': Phase.ADAPT, 'structure_artifact_id': artifact,
                                          'lifecycle_status': RunLifecycleStatus.PENDING}))
    if plan.status != 'READY':
        raise ValueError('GENERATION_REVIEW_GATE_BLOCKED')
    rows, worksheet = [], []
    schema = json.dumps(RawScreenplayScene.model_json_schema(), ensure_ascii=False)
    for scene in story.scenes:
        source = [s for s in spans if s.id in scene.source_span_ids]
        cast = [c for c in story.characters if c.id in scene.cast_ids]
        lines = [d for d in story.dialogues if d.scene_id == scene.id]
        annotation = checked.get(scene.id)
        if annotation is not None:
            validation = validate_narrative_review(scene, source, annotation)
            reviewed_ids = {p['span_id'] for p in annotation['paragraphs']}
            messages = build_reviewed_messages(scene, cast, lines, source, target_format='stage', review=annotation)
            coverage = validation['coverage']
        else:
            reviewed_ids = set()
            coverage = 'NOT_REVIEWED'
            messages = build_messages(scene, cast, lines, source, target_format='stage')
        # Include the provider's real schema injection, without creating a client.
        wire = DeepSeekProvider._with_schema(messages, schema)
        quote = FinalBudget.request_quote(model='deepseek-flash', messages=wire,
                                         response_format={'type': 'json_object'})
        rows.append({'scene_id': scene.id, 'paragraph_indices': [s.paragraph_index for s in source],
            'source_chars': sum(len(s.normalized_text) for s in source),
            'spoken_records': sum(d.speaker_type.value == 'CHARACTER' for d in lines),
            'nonspoken_records': sum(d.speaker_type.value != 'CHARACTER' for d in lines),
            'narrative_coverage': coverage, 'request_sha256': request_fingerprint(messages),
            'provisional_request_quote': quote})
        worksheet.append({'scene': scene.model_dump(mode='json'),
            'cast': [c.model_dump(mode='json') for c in cast],
            'dialogues': [d.model_dump(mode='json') for d in lines],
            'source': [s.model_dump(mode='json') for s in source],
            'existing_narrative_review': annotation,
            'unreviewed_span_ids': [s.id for s in source if s.id not in reviewed_ids],
            'review_questions': ['背景、回忆、转述、惯常行为与现场动作是否区分？',
                '否定、推测、时间转换是否保留，是否误把想象变成现场？',
                '未具名群体发言是否保留不同接话者，不合成同一已知人物？',
                '第一人称与非口播资料是否仅作来源，不擅自新增台词或画外音？']})
    missing = [r['scene_id'] for r in rows if r['narrative_coverage'] != 'FULL_SCENE']
    if run.checkpoint() != before:
        raise ValueError('GENERATION_PREFLIGHT_MUTATED_SESSION')
    return {'status': 'NARRATIVE_PREPARATION_REQUIRED' if missing else 'INPUT_PREFLIGHT_READY',
        'model_calls': 0, 'generated': False, 'published': False, 'human_signoff': False,
        'source_span_coverage_and_order': 'EXACT', 'paragraph_count': len(spans),
        'scene_count': len(rows), 'fully_annotated_scenes': len(rows) - len(missing),
        'missing_or_partial_scene_ids': missing, 'plan': asdict(plan), 'scenes': rows,
        'all_requests_reservation_micro_cny': sum(r['provisional_request_quote']['reservation_micro_cny'] for r in rows),
        'cost_note': 'These are conservative per-request reservations, not predicted bills. '
            'Unannotated prompts will change after review. Usage settlement may release unused reservations; '
            'the live ledger must independently enforce the cumulative cap before every call.',
        'scope_note': 'Analysis fragments are not necessarily physical stage scenes. '
            'This worksheet requires explicit review and grants no publication or semantic certification.'}, worksheet


def execute():
    manifest = read(PARENT / 'manifest.json')
    if set(manifest) != {'source.txt', 'chapters.sqlite', 'checkpoint.json', 'snapshot.json',
                         'required-generation-reviews.json', 'report.json'}:
        raise ValueError('PARENT_MANIFEST_SCOPE_CHANGED')
    if any(sha(PARENT / name) != digest for name, digest in manifest.items()):
        raise ValueError('PARENT_MANIFEST_MISMATCH')
    snapshot = read(PARENT / 'snapshot.json')
    run, _ = ChapterCheckpointStore(PARENT / 'chapters.sqlite', read_only=True).load(
        project_id=snapshot['project_id'], run_id=snapshot['run_id'],
        expected_source_sha256=snapshot['source_sha256'])
    if run.checkpoint() != read(PARENT / 'checkpoint.json') or run.snapshot() != snapshot:
        raise ValueError('PARENT_CHECKPOINT_OR_SNAPSHOT_CHANGED')
    _, required = audit_all(run)
    if required != read(PARENT / 'required-generation-reviews.json'):
        raise ValueError('REQUIRED_NARRATIVE_REVIEWS_CHANGED')
    ledger = DIRECTORY / 'budget.sqlite'
    ledger_before = sha(ledger)
    report, worksheet = prepare(run, required)
    report['budget'] = FinalBudget(ledger).status()
    report['remaining_micro_cny'] = round((10 - report['budget']['accounted_cny']) * 1000000)
    report['can_guarantee_all_requests_at_full_reservation'] = (
        report['all_requests_reservation_micro_cny'] <= report['remaining_micro_cny'])
    if (sha(ledger) != ledger_before
            or any(sha(PARENT / name) != digest for name, digest in manifest.items())):
        raise ValueError('PREFLIGHT_CHANGED_PARENT_OR_LEDGER')
    DEST.mkdir(mode=0o700, exist_ok=False)
    write(DEST / 'report.json', report)
    write(DEST / 'review-worksheet.json', worksheet)
    write(DEST / 'provenance.json', {'parent_files_sha256': manifest,
        'parent_manifest_sha256': sha(PARENT / 'manifest.json'), 'ledger_sha256': ledger_before,
        'implementation_sha256': {p.relative_to(ROOT).as_posix(): sha(p)
            for p in [*sorted((ROOT / 'packages').rglob('*.py')), ROOT / 'scripts/prepare_holdout_generation.py',
                      ROOT / 'scripts/run_natural_10k_final.py']}})
    write(DEST / 'manifest.json', {n: sha(DEST / n)
        for n in ('report.json', 'review-worksheet.json', 'provenance.json')})
    return {k: report[k] for k in ('status', 'scene_count', 'fully_annotated_scenes',
        'remaining_micro_cny', 'all_requests_reservation_micro_cny', 'model_calls')}


if __name__ == '__main__':
    print(json.dumps(execute(), ensure_ascii=False))
