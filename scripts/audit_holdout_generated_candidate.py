"""Read-only generated-candidate audit; literal checks are not content signoff."""
from __future__ import annotations

from collections import Counter

from packages.agent.chapter_analysis import ChapterAnalysisSession
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.audit_narrative_coverage import audit
from scripts.prepare_holdout_generation import PARENT as ANALYSIS
from scripts.recover_holdout_generation_order import DEST as PARENT
from scripts.run_last_ferry import write
from scripts.run_natural_10k_final import ROOT, read, sha

DEST = ROOT / 'data/real_acceptance/direct-generation-screenplay-audit-20261204'


def inspect(run):
    result = run.generation_result()
    if not result or result['outcome'] != 'READY_CANDIDATE' or not result['candidate']:
        raise ValueError('COMPLETE_GENERATED_CANDIDATE_REQUIRED')
    story = run._accepted.model_dump(mode='json')
    spans = [s.model_dump(mode='json') for s in run._spans]
    literal = audit(spans, story, result)
    scenes = result['candidate']['screenplay']['scenes']
    blocks = [b for s in scenes for b in s['blocks']]
    body = [b for b in blocks if b['block_type'] != 'SCENE_HEADING']
    expected = [(d['id'], d['speaker_id'], d['text'], d['source_span_ids'])
                for d in story['dialogues'] if d['speaker_type'] == 'CHARACTER']
    actual = [(b.get('line_id'), b.get('speaker_id'), b['text'], b['source_span_ids'])
              for b in body if b['block_type'] == 'DIALOGUE']
    referenced = {sid for b in body for sid in b['source_span_ids']}
    missing = [s['id'] for s in spans if s['id'] not in referenced]
    packet = run.narrative_output_review()
    scene_order = [s['source_scene_id'] for s in scenes] == [s['id'] for s in story['scenes']]
    text_owner_order_exact = [r[:3] for r in expected] == [r[:3] for r in actual]
    evidence_differences = [{'line_id': e[0], 'expected_source_span_ids': e[3],
                            'actual_source_span_ids': a[3]}
                           for e, a in zip(expected, actual) if e[:3] == a[:3] and e[3] != a[3]]
    if packet is None or packet['unannotated_scene_ids']:
        raise ValueError('GENERATED_NARRATIVE_REVIEW_MISSING')
    review_items = [i for s in packet['scenes'] for i in s['items']]
    summary = {'status': ('CANDIDATE_CONTENT_REVIEW_REQUIRED' if text_owner_order_exact and not missing
                         and scene_order else 'CANDIDATE_CONTENT_FINDINGS_REQUIRE_REPAIR'),
        'full_candidate_generated': True, 'scene_count': len(scenes), 'source_paragraphs': len(spans),
        'spoken_dialogues': len(expected), 'spoken_text_owner_order_exact': text_owner_order_exact,
        'spoken_source_references_exact': expected == actual,
        'spoken_reference_differences': evidence_differences,
        'all_source_paragraphs_referenced': not missing, 'scene_order_exact': scene_order,
        'narrative_review_fragments': len(review_items),
        'fragments_without_non_heading_reference': sum(not i['non_heading_block_ids'] for i in review_items),
        'validation_issues': dict(Counter(i['issue_code'] for i in result['candidate']['validation']['issues'])),
        'literal_coverage_status': literal['status'], 'literal_paragraph_counts': literal['paragraph_counts'],
        'all_reference_records_exact': literal['dialogue_events_exact'],
        'semantic_approval': False, 'human_signoff': False, 'published': False, 'model_calls': 0,
        'limitations': ['Source references do not prove complete meaning or correct staging.',
            'Analysis fragments are not necessarily physical stage scenes.',
            'This is an assisted candidate, not first-pass autonomous success or a final rehearsal script.']}
    return summary, literal, packet


def execute():
    manifest = read(PARENT / 'manifest.json')
    if any('/' in n or '\\' in n or sha(PARENT / n) != h for n, h in manifest.items()):
        raise ValueError('GENERATION_EVIDENCE_CHANGED')
    saved = read(PARENT / 'checkpoint.json')
    run = ChapterAnalysisSession.from_checkpoint(saved)
    state = run.snapshot()
    disk, _ = ChapterCheckpointStore(PARENT / 'chapters.sqlite', read_only=True).load(
        project_id=state['project_id'], run_id=state['run_id'], expected_source_sha256=state['source_sha256'])
    if disk.checkpoint() != saved or run.generation_result() != read(PARENT / 'generation.json'):
        raise ValueError('GENERATION_REOPEN_CHANGED')
    if state['accepted_structure'] != read(ANALYSIS / 'snapshot.json')['accepted_structure']:
        raise ValueError('ACCEPTED_ANALYSIS_CHANGED')
    summary, literal, packet = inspect(run)
    summary['generation_report'] = read(PARENT / 'report.json')
    DEST.mkdir(mode=0o700, exist_ok=False)
    write(DEST / 'report.json', summary)
    write(DEST / 'literal-coverage.json', literal)
    write(DEST / 'narrative-output-review.json', packet)
    write(DEST / 'provenance.json', {'parent_manifest_sha256': sha(PARENT / 'manifest.json'),
        'parent_files_sha256': manifest, 'auditor_sha256': sha(ROOT / 'scripts/audit_holdout_generated_candidate.py'),
        'source_unmodified': True, 'model_calls': 0})
    if any(sha(PARENT / n) != h for n, h in manifest.items()):
        raise ValueError('AUDIT_CHANGED_PARENT')
    write(DEST / 'manifest.json', {n: sha(DEST / n) for n in (
        'report.json', 'literal-coverage.json', 'narrative-output-review.json', 'provenance.json')})
    return summary


if __name__ == '__main__':
    print(execute())
