"""Read-only source-form comparison; not checkpoint migration or review approval."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from packages.agent.dialogue_source_form import source_form_review_reasons
from scripts.run_natural_10k_final import ROOT, read, sha


def compare(directory):
    paths = sorted(directory.glob('input-*.json'))
    sources = {}
    for path in paths:
        request = read(path)
        if request['stage'] == 'ATTRIBUTE_DIALOGUE':
            payload = json.loads(request['messages'][1]['content'])
            scene = payload['scene']['scene_id']
            if scene in sources:
                raise ValueError('AMBIGUOUS_SCENE_REQUEST')
            sources[scene] = {span['id']: span['normalized_text'] for span in payload['source_spans']}
    snapshot = read(directory / 'snapshot.json')
    changes, still_pending, count = [], [], 0
    for result in snapshot['candidate']['dialogue_results']:
        payloads = {item['line_id']: item for item in result['review_payloads']}
        spans = sources[result['scene_id']]
        for line in result['dialogue_lines']:
            count += 1
            before = payloads[line['id']].get('source_form_review_reasons', [])
            after = source_form_review_reasons(line['text'], line['speaker_type'],
                line['evidence_level'], line['confidence'], [spans[sid] for sid in line['source_span_ids']])
            if before != after:
                changes.append({'line_id': line['id'], 'before': before, 'after': after})
            if after:
                still_pending.append({'line_id': line['id'], 'reasons': after})
    return {'kind': 'OFFLINE_SOURCE_FORM_COMPARISON', 'checked_lines': count,
        'changed': changes, 'remaining_source_form_reviews': still_pending,
        'original_run_status': snapshot['status'], 'review_actions': 0,
        'model_requests': 0, 'full_text_generated': False,
        'limitations': 'Only source-form reasons recomputed; no semantic approval or checkpoint upgrade.',
        'rule_sha256': sha(ROOT / 'packages/agent/dialogue_source_form.py'),
        'evidence_sha256': {p.name: sha(p) for p in [*paths, directory / 'snapshot.json',
                                                   directory / 'report.json', directory / 'STOP.json']}}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    print(json.dumps(compare(parser.parse_args().directory), ensure_ascii=False, indent=2))
