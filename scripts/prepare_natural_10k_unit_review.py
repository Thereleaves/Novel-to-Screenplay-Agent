"""Free saved-attribution import and source-bound generation INPUT proposals.

No Provider, acceptance or generation. Profile projection is explicitly NOT yet
applied to ChapterAnalysisSession. Defaults to memory; output directories are new.
"""
from __future__ import annotations

import argparse
import json
from copy import deepcopy
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from packages.agent.chapter_analysis import ChapterAnalysisSession, fingerprint
from packages.agent.dialogue_replay import scene_context_sha256
from packages.agent.narrative_layer_review import (
    build_reviewed_messages,
    prepare_reviews,
    request_fingerprint,
    validate_narrative_review,
)
from packages.domain import StoryStructure
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts import run_natural_10k_attribution as trial
from scripts.run_last_ferry import write

ROOT = trial.ROOT
REPORT = ROOT / 'notes/reviews/A_NATURAL_10K_ATTRIBUTION_TRIAL_2026-11-29.json'
OUTPUT = ROOT / 'data/real_acceptance/natural-10k-unit0-offline-review-20261129'
TARGET = 'screenplay'


class Citation(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    span_id: str = Field(min_length=1)
    quote: str = Field(min_length=1, pattern=r'\S')


class TraitDecision(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    character_id: str = Field(min_length=1)
    expected_trait: str = Field(min_length=1)
    action: Literal['REMOVE_FROM_GLOBAL_PROFILE']
    reviewer: Literal['AGENT', 'HUMAN']
    reason: str = Field(min_length=1, max_length=2000, pattern=r'\S')
    citations: list[Citation] = Field(min_length=1, max_length=8)


class ProfileReview(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    context_fingerprint: str = Field(pattern=r'^[0-9a-f]{64}$')
    decisions: list[TraitDecision] = Field(min_length=1, max_length=100)


def profile_context(story, spans):
    return fingerprint({'story': story.model_dump(mode='json'),
                        'source': [s.model_dump(mode='json') for s in spans]})


def project_profiles(story, spans, value):
    """Explicit all-listed-traits removal in a detached proposal, not a DB edit.

    Exact citations and scope are checkable; the reviewer's semantic judgment is
    not automatically proved. Names, source events and attributed lines stay put.
    """
    story = StoryStructure.model_validate(story.model_dump(mode='json'))
    review = ProfileReview.model_validate(value)
    if review.context_fingerprint != profile_context(story, spans):
        raise ValueError('STALE_PROFILE_PROPOSAL')
    expected = [(c.id, trait) for c in story.characters for trait in c.traits]
    actual = [(d.character_id, d.expected_trait) for d in review.decisions]
    if actual != expected or len(actual) != len(set(actual)):
        raise ValueError('PROFILE_EXACT_ORDERED_TRAIT_SCOPE_REQUIRED')
    source = {s.id: s for s in spans}
    if len(source) != len(spans):
        raise ValueError('PROFILE_SOURCE_DUPLICATED')
    for item in review.decisions:
        ids = [citation.span_id for citation in item.citations]
        if len(ids) != len(set(ids)) or any(c.span_id not in source or
                c.quote != source[c.span_id].normalized_text for c in item.citations):
            raise ValueError('PROFILE_EXACT_SOURCE_CITATION_REQUIRED')
    result = story.model_copy(deep=True)
    for character in result.characters:
        character.traits = []
    return result, {
        'status': 'PROFILE_PROJECTION_NOT_APPLIED_TO_SESSION',
        'review': review.model_dump(mode='json'),
        'before_structure_sha256': fingerprint(story.model_dump(mode='json')),
        'after_structure_sha256': fingerprint(result.model_dump(mode='json')),
        'semantic_verification': 'EXPLICIT_REVIEWER_JUDGMENT',
        'source_events_removed': False, 'applied_to_session': False,
    }


def replay_profile_proposal(story, spans, receipt):
    projected, expected = project_profiles(story, spans, receipt['review'])
    if receipt != expected:
        raise ValueError('PROFILE_PROPOSAL_RECEIPT_CHANGED')
    return projected


def import_captures(original, records, expected_results):
    """Assemble into a new in-memory session through the existing public method."""
    run = ChapterAnalysisSession.from_checkpoint(original.checkpoint())
    run.replay_saved_attribution(expected_fingerprint=run.snapshot()['fingerprint'], replay={'records': records})
    if ([r.model_dump(mode='json') for r in run._candidate.dialogue_results] != expected_results
            or run._candidate.pending_review_ids):
        raise ValueError('OFFLINE_ATTRIBUTION_RESULT_MISMATCH')
    if ChapterAnalysisSession.from_checkpoint(run.checkpoint()).snapshot() != run.snapshot():
        raise ValueError('OFFLINE_ATTRIBUTION_ROUNDTRIP_CHANGED')
    return run


def narration_plan(story, spans, reviews):
    """Source-only presentation decisions, deliberately not an output review."""
    items, source = [], {s.id: s for s in spans}
    for line in story.dialogues:
        if line.speaker_type.value != 'NARRATOR':
            continue
        matches = [source[sid] for sid in line.source_span_ids
                   if source[sid].normalized_text.count(line.text) == 1]
        if len(matches) != 1:
            raise ValueError('NARRATOR_SOURCE_NOT_UNIQUE')
        span, = matches
        start = span.normalized_text.index(line.text)
        end = start + len(line.text)
        paragraph = next(p for p in reviews[line.scene_id]['paragraphs'] if p['span_id'] == span.id)
        parts = []
        for fragment in paragraph['fragments']:
            left, right = max(start, fragment['start']), min(end, fragment['end'])
            if left < right:
                if fragment['layer'] not in {'BACKGROUND', 'CURRENT_EVENT'}:
                    raise ValueError('NARRATOR_PRESENTATION_REQUIRES_EXPLICIT_DECISION')
                parts.append({'span_id': span.id, 'start': left, 'end': right,
                    'quote': span.normalized_text[left:right], 'layer': fragment['layer'],
                    'presentation': 'NON_SPOKEN_SOURCE_NOTE' if fragment['layer'] == 'BACKGROUND'
                                    else 'KEEP_EXISTING_EVENT_AT_ORIGINAL_POSITION'})
        if ''.join(part['quote'] for part in parts) != line.text:
            raise ValueError('NARRATOR_FRAGMENT_COVERAGE_CHANGED')
        items.append({'line_id': line.id, 'source_text': line.text, 'parts': parts,
            'canonical_line_retained': True, 'voiceover_selected': False,
            'output_block_ids_available': False, 'performance_export_allowed': False})
    return {'status': 'SOURCE_PLAN_NOT_OUTPUT_OR_PERFORMANCE_REVIEW', 'items': items,
            'note': '保留来源行；生成后再按实际块复核解释与事件，不擅删行、不自动口播、不复制或提前事件。'}


def previews(story, spans, annotations):
    reviews = {}
    for scene in story.scenes:
        value = deepcopy(annotations[scene.id]['review'])
        source = [s for s in spans if s.id in scene.source_span_ids]
        if validate_narrative_review(scene, source, value)['coverage'] != 'FULL_SCENE':
            raise ValueError('FULL_UNIT_NARRATIVE_REVIEW_REQUIRED')
        if not any(d.scene_id == scene.id for d in story.dialogues):
            value['presentation'] = 'LABELED_PROSE_V1'
        reviews[scene.id] = value
    copied, bindings = prepare_reviews(story, spans, TARGET, reviews)
    requests = []
    for scene in story.scenes:
        lines = [d for d in story.dialogues if d.scene_id == scene.id]
        messages = build_reviewed_messages(scene, [c for c in story.characters if c.id in scene.cast_ids],
            lines, [s for s in spans if s.id in scene.source_span_ids], target_format=TARGET, review=copied[scene.id])
        if request_fingerprint(messages) != bindings[scene.id]:
            raise ValueError('GENERATION_PREVIEW_BINDING_CHANGED')
        requests.append({'scene_id': scene.id, 'binding': bindings[scene.id],
            'line_ids': [d.id for d in lines], 'messages': messages})
    return {'status': 'PROFILE_REVIEWED_INPUT_PREVIEW_NOT_EXECUTABLE',
        'applied_to_session': False, 'paid_execution_authorized': False,
        'reviews': copied, 'requests': requests, 'narrator_plan': narration_plan(story, spans, copied)}


def prepare():
    original, packet = trial.prepare()
    report = trial.read(REPORT)
    if report['execution']['directory'] != trial.OUTPUT.relative_to(ROOT).as_posix():
        raise ValueError('OFFLINE_PARENT_DIRECTORY_CHANGED')
    guards = dict(packet['guarded_sha256'])
    guards[REPORT.relative_to(ROOT).as_posix()] = trial.sha(REPORT)
    guards.update({(trial.OUTPUT / name).relative_to(ROOT).as_posix(): digest
                   for name, digest in report['execution']['files_sha256'].items()})
    trial.check_guards(guards)
    if any(trial.sha(ROOT / name) != digest for name, digest in report['implementation_sha256'].items()):
        raise ValueError('OFFLINE_PARENT_IMPLEMENTATION_CHANGED')
    verified = trial.verify_saved(trial.OUTPUT, packet)
    if (verified['status'] != 'READBACK_VERIFIED_NO_CALLS' or verified['stopped']
            or [s['review'] for s in verified['scenes']] != ['PASS'] * 7
            or verified['budget']['new_attempts'] != 7 or verified['budget']['settled_attempts'] != 7
            or verified['budget']['accounted_cny'] != 5.829156):
        raise ValueError('SEVEN_REVIEWED_SETTLED_RESPONSES_REQUIRED')
    spans, _ = original._current_source()
    audit = trial.prep.profile_audit(original._candidate.structure_review_snapshot)
    core = original._candidate.structure_core
    records, expected = [], []
    for index, scene in enumerate(core.structure.scenes, 1):
        path = trial.OUTPUT / f'structured-scene-{index}-001.json'
        records.append({'scene_id': scene.id, 'capture_name': path.relative_to(ROOT).as_posix(),
            'capture_sha256': trial.sha(path), 'capture_json': path.read_bytes().decode('utf-8'),
            'context_sha256': scene_context_sha256(core, spans, scene.id)})
        expected.append(trial.verify_result(trial.OUTPUT, packet, index)['normalized'])
    run = import_captures(original, records, expected)
    story = run._candidate.story_structure
    decisions = {'context_fingerprint': profile_context(story, spans), 'decisions': [
        {'character_id': item['character_id'], 'expected_trait': item['original_trait'],
         'action': 'REMOVE_FROM_GLOBAL_PROFILE', 'reviewer': 'AGENT',
         'reason': item['reason'], 'citations': item['citations']} for item in audit['items']]}
    projected, receipt = project_profiles(story, spans, decisions)
    if replay_profile_proposal(story, spans, receipt) != projected:
        raise ValueError('PROFILE_PROPOSAL_REPLAY_CHANGED')
    old_preparation = trial.read(ROOT / 'data/real_acceptance/natural-10k-attribution-prepared-20261129/preparation.json')
    generation = previews(projected, spans, old_preparation['narrative_reviews'])
    snapshot = run.snapshot()
    if snapshot['receipts'] or run.generation_result() is not None or snapshot['publication_allowed']:
        raise ValueError('OFFLINE_UNACCEPTED_BOUNDARY_REQUIRED')
    unit_ids = [s.id for s in spans]
    if [sid for scene in story.scenes for sid in scene.source_span_ids] != unit_ids:
        raise ValueError('OFFLINE_FIRST_UNIT_COVERAGE_CHANGED')
    implementation = {'scripts/prepare_natural_10k_unit_review.py': trial.sha(Path(__file__)),
        'notes/contracts/natural_10k_offline_unit_review_v0.1.md': trial.sha(
            ROOT / 'notes/contracts/natural_10k_offline_unit_review_v0.1.md')}
    manifest = {'status': 'OFFLINE_ATTRIBUTION_IMPORTED_PROFILE_APPLICATION_REQUIRED',
        'source_file_sha256': packet['source_file_sha256'], 'source_sha256': snapshot['source_sha256'],
        'project_id': snapshot['project_id'], 'run_id': snapshot['run_id'],
        'checkpoint_fingerprint': fingerprint(run.checkpoint()),
        'source_paragraphs': len(spans), 'source_ranges': len(story.scenes),
        'total_capacity_units': len(snapshot['analysis_units']['units']), 'accepted_units': 0,
        'character_lines': sum(d.speaker_type.value == 'CHARACTER' for d in story.dialogues),
        'narrator_lines': sum(d.speaker_type.value == 'NARRATOR' for d in story.dialogues),
        'profile_decisions': len(receipt['review']['decisions']), 'profiles_applied_to_session': False,
        'original_trait_count': sum(len(c.traits) for c in story.characters),
        'projected_trait_count': sum(len(c.traits) for c in projected.characters),
        'generation_preview_count': len(generation['requests']), 'new_model_calls': 0,
        'new_accounted_micro_cny': 0, 'accounted_micro_cny': 5829156,
        'latest_ledger': (trial.OUTPUT / 'budget.sqlite').relative_to(ROOT).as_posix(),
        'latest_ledger_sha256': trial.sha(trial.OUTPUT / 'budget.sqlite'),
        'generation_allowed': False, 'generated': False, 'published': False, 'human_signoff': False,
        'remaining': ['将来源绑定的人物设定修订接入Session及保存恢复；本投影不能直接替换检查点',
            '明确接受首单元后逐个处理其余六单元；全部接受后才可全文生成',
            '生成后按实际输出块处理NARRATOR的非口播说明及现场事件，不能预先签收Word'],
        'guarded_sha256': guards, 'implementation_sha256': implementation}
    trial.check_guards(guards)
    return run, {'manifest': manifest, 'profile_proposal': receipt,
                 'projected_structure': projected.model_dump(mode='json'), 'generation_previews': generation}


def verify_saved(directory):
    run, expected = prepare()
    names = {'preparation.json', 'receipt.json', 'chapters.sqlite'}
    if {p.name for p in directory.iterdir()} != names:
        raise ValueError('OFFLINE_SAVED_FILE_SET_CHANGED')
    before = {name: trial.sha(directory / name) for name in names}
    if (directory.stat().st_mode & 0o777 != 0o700
            or any((directory / name).stat().st_mode & 0o777 != 0o600 for name in names)):
        raise ValueError('OFFLINE_PRIVATE_PERMISSIONS_REQUIRED')
    if trial.read(directory / 'preparation.json') != expected:
        raise ValueError('OFFLINE_PREPARATION_CHANGED')
    manifest = expected['manifest']
    restored, revision = ChapterCheckpointStore(directory / 'chapters.sqlite', read_only=True).load(
        project_id=manifest['project_id'], run_id=manifest['run_id'], expected_source_sha256=manifest['source_sha256'])
    receipt = {'status': 'SAVED_OFFLINE_ATTRIBUTION_ONLY', 'revision': 1, 'model_calls': 0,
        'checkpoint_fingerprint': fingerprint(run.checkpoint()), 'profiles_applied_to_session': False,
        'files_sha256': {name: before[name] for name in ('preparation.json', 'chapters.sqlite')}}
    if (revision != 1 or restored.checkpoint() != run.checkpoint()
            or trial.read(directory / 'receipt.json') != receipt
            or {name: trial.sha(directory / name) for name in names} != before):
        raise ValueError('OFFLINE_SAVED_BOUNDARY_CHANGED')
    trial.check_guards(manifest['guarded_sha256'])
    return {**summary(manifest), 'readback': 'PASS_NO_CALLS_NO_DATABASE_MUTATION', 'revision': 1}


def save(directory):
    run, packet = prepare()
    directory.mkdir(mode=0o700, exist_ok=False)
    write(directory / 'preparation.json', packet)
    store = ChapterCheckpointStore(directory / 'chapters.sqlite')
    store.path.chmod(0o600)
    store.save(run, expected_revision=0, request_id='offline-source-bound-attribution-import')
    write(directory / 'receipt.json', {'status': 'SAVED_OFFLINE_ATTRIBUTION_ONLY', 'revision': 1,
        'model_calls': 0, 'checkpoint_fingerprint': fingerprint(run.checkpoint()),
        'profiles_applied_to_session': False,
        'files_sha256': {name: trial.sha(directory / name) for name in ('preparation.json', 'chapters.sqlite')}})
    return verify_saved(directory)


def summary(manifest):
    return {k: v for k, v in manifest.items() if k not in {'guarded_sha256', 'implementation_sha256'}}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--output', type=Path)
    group.add_argument('--verify-saved', type=Path)
    args = parser.parse_args(argv)
    result = (verify_saved(args.verify_saved) if args.verify_saved else
              save(args.output) if args.output else summary(prepare()[1]['manifest']))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
