"""Export a detached, fully restored real candidate; no model or publication."""
import argparse
import json

from packages.agent.chapter_analysis import ChapterAnalysisSession, fingerprint
from scripts.run_last_ferry import write
from scripts.run_natural_10k_final import DIRECTORY, FinalBudget, load


def prepare():
    _, _, run, revision = load()
    state = run.snapshot()
    result = run.generation_result()
    if (state['status'] != 'COMPLETE_ANALYSIS' or state['error'] or state['candidate']
            or state['analysis_units']['accepted_units'] != len(state['analysis_units']['units'])
            or not result or result['outcome'] != 'READY_CANDIDATE'):
        raise ValueError('COMPLETE_REAL_CANDIDATE_REQUIRED')
    restored = ChapterAnalysisSession.from_checkpoint(run.checkpoint())
    if restored.generation_result() != result:
        raise ValueError('RESTORE_MISMATCH')
    candidate = result['candidate']
    source = {s.id for s in run._spans}
    citations = {sid for scene in candidate['screenplay']['scenes'] for block in scene['blocks']
                 if block['block_type'] != 'SCENE_HEADING' for sid in block['source_span_ids']}
    if not citations <= source:
        raise ValueError('FOREIGN_SOURCE_CITATION')
    lines = [block['line_id'] for scene in candidate['screenplay']['scenes'] for block in scene['blocks']
             if block['line_id'] is not None]
    if sorted(lines) != sorted(d.id for d in run._accepted.dialogues):
        raise ValueError('EXACT_LINE_COVERAGE_REQUIRED')
    return {'revision': revision, 'snapshot': state, 'generation_result': result}, {
        'kind': 'REAL_NATURAL_NOVEL_FULL_CANDIDATE', 'checkpoint_sha256': fingerprint(run.checkpoint()),
        'revision': revision, 'source_paragraphs': len(source), 'cited_paragraphs': len(citations),
        'uncited_paragraphs': sorted(source - citations), 'source_citation_is_not_semantic_approval': True,
        'scenes': len(candidate['screenplay']['scenes']), 'attributed_lines': len(lines),
        'rolebooks': len(candidate['rolebooks']), 'validation_passed': candidate['validation']['passed'],
        'budget': FinalBudget(DIRECTORY / 'budget.sqlite').status(), 'new_model_calls': 0,
        'published': False, 'human_signoff': False, 'windows_word_acceptance': False,
        'source_edition_caveat': 'Frozen input paragraph 19 contains an apparent junction; not an authoritative-edition certification.',
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--save', action='store_true')
    args = parser.parse_args()
    state, receipt = prepare()
    if args.save:
        out = DIRECTORY / 'delivery'
        out.mkdir(mode=0o700, exist_ok=False)
        write(out / 'reading-state.json', state)
        write(out / 'source-spans.json', [s.model_dump(mode='json') for s in load()[2]._spans])
        write(out / 'receipt.json', receipt)
    print(json.dumps(receipt, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
