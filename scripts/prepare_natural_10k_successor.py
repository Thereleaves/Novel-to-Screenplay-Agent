"""Zero-call preparation of a smaller-unit natural-novel successor.

Uses the existing chapter runtime, without rewriting source/chapter identities,
accepting any model analysis or reopening a stopped trial. This script cannot
call a model. --save creates an exclusive preparation directory, not a budget.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from packages.agent.chapter_analysis import ChapterAnalysisSession, fingerprint
from packages.agent.chapter_units import _quote_groups, plan_chapter_units
from packages.agent.state import AgentState
from packages.infra.parsing import parse_text
from packages.prompts import structure_extract_v0_1
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.run_capacity_200k import PRICING, implementation
from scripts.run_last_ferry import write
from scripts.serve_fresh_workflow import ledger_rows

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'data/real_acceptance/natural-10k-guduzhe-preflight-20261126/source.txt'
OLD = ROOT / 'data/real_acceptance/natural-10k-guduzhe-live-20261126'
LATEST_LEDGER = ROOT / 'data/real_acceptance/kong-yiji-generation-tail-20261129/budget.sqlite'
OUTPUT = ROOT / 'data/real_acceptance/natural-10k-successor-prepared-20261129'
PROJECT, RUN = 'natural-guduzhe-v2', 'run:natural-guduzhe-v2:20261129'
SOURCE_HASH = '74e77b212ff7f53dae6689b60584d28712d08296a607ee83e19dcae2fbd86800'
LEDGER_HASH = '4aa961b622ca0157446d6fe753241022b552b9eb5bcc8258e8546e82818118ed'
CARRY = 5744232
MAX_UNIT_CHARS = 2000


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def fresh(text, *, max_chars=MAX_UNIT_CHARS):
    document = parse_text(text, filename='chapter-experiment.txt')
    return ChapterAnalysisSession(document.spans, state=AgentState(
        project_id=PROJECT, run_id=RUN, source_artifact_id=f'experimental-source:{document.source_hash}'),
        max_chapter_chars=max_chars, split_long_chapters=True)


def input_plan(text):
    """Only measure batching. Units are NOT scenes and counts are NOT tokens."""
    session = fresh(text)
    spans = session._spans
    source_ids = [span.id for span in spans]
    groups = _quote_groups(spans)
    snapshot = session.snapshot()
    units = snapshot['analysis_units']['units']
    covered = [sid for unit in units for sid in unit['source_span_ids']]
    if covered != source_ids or len(set(covered)) != len(source_ids):
        raise ValueError('SUCCESSOR_SOURCE_COVERAGE_CHANGED')
    unit_owner = {sid: i for i, unit in enumerate(units) for sid in unit['source_span_ids']}
    if any(len({unit_owner[s.id] for s in group}) != 1 for group in groups):
        raise ValueError('SUCCESSOR_QUOTATION_WAS_CUT')
    positions = {s.id: s.paragraph_index for s in spans}
    comparisons = []
    for limit in (1500, 2000, 3000, 6000):
        try:
            candidate = plan_chapter_units(spans, max_chars=limit, split_long_chapters=True)
            comparisons.append({'max_unit_chars': limit, 'status': 'INPUT_COVERAGE_ONLY',
                'units': [{'normalized_chars': u.normalized_chars,
                    'first_paragraph': positions[u.source_span_ids[0]],
                    'last_paragraph': positions[u.source_span_ids[-1]]} for u in candidate]})
        except ValueError as exc:
            if str(exc) not in {'CHAPTER_QUOTE_BOUNDARY_AMBIGUOUS', 'CHAPTER_ATOMIC_GROUP_TOO_LARGE'}:
                raise
            comparisons.append({'max_unit_chars': limit, 'status': str(exc), 'units': []})
    current, _ = session._current_source()
    messages = structure_extract_v0_1.build_messages(current)
    packet = {
        'kind': 'NATURAL_10K_SOURCE_PREPARATION', 'version': 1,
        'project_id': PROJECT, 'run_id': RUN,
        'source_file_sha256': hashlib.sha256(text.encode('utf-8')).hexdigest(),
        'source_sha256': snapshot['source_sha256'], 'snapshot_fingerprint': snapshot['fingerprint'],
        'paragraphs': len(spans),
        'non_whitespace_characters': sum(not char.isspace() for char in text),
        'cjk_unified_ideographs': sum('\u4e00' <= char <= '\u9fff' for char in text),
        'analysis_units': units, 'max_unit_chars': MAX_UNIT_CHARS,
        'ordered_exact_once_coverage': True, 'cross_paragraph_quotations_intact': True,
        'source_ids_and_chapter_indexes_unchanged': True,
        'largest_atomic_group_chars': max(len('\n\n'.join(s.normalized_text for s in group)) for group in groups),
        'unit_size_comparison': comparisons,
        'first_analysis_request': {'stage': 'EXTRACT_STRUCTURE',
            'prompt_version': f'{structure_extract_v0_1.PROMPT_ID}@{structure_extract_v0_1.PROMPT_VERSION}',
            'messages': messages, 'messages_sha256': fingerprint({'messages': messages})},
        'later_analysis_requests_frozen': False,
        'later_request_note': 'Later prompts depend on previously accepted source context and explicit identity decisions; do not pre-author or invent them.',
        'old_analysis_reused': False, 'old_scene_cache_reused': False,
        'accepted_units': 0, 'generated_screenplay': False, 'published': False,
        'paid_execution_authorized': False, 'model_calls': 0,
        'limits': [
            'Smaller analysis units are a proposed context/output-risk reduction, not proven model-quality improvement.',
            'An input unit boundary is not a scene boundary; cross-unit continuity and identities still require review.',
            'Character counts are not tokens. Full request counts and costs depend on future scenes, review and failures.',
            'Do not turn reported speech, memories, letters or intentions into present dialogue/actions merely to pass checks.',
            'Old STOPs and old budgets remain immutable; any paid successor needs fresh explicit authority and the latest cumulative ledger.',
        ],
    }
    return session, packet


def verify_balance(config, rows):
    if (config is None or config[0] != 5675598 or config[1] != json.dumps(PRICING, sort_keys=True)
            or len(rows) != 3 or any(row[4] != 1 for row in rows)
            or config[0] + sum(row[2] for row in rows) != CARRY):
        raise ValueError('SUCCESSOR_LATEST_SETTLED_LEDGER_REQUIRED')


def evidence():
    if sha(SOURCE) != SOURCE_HASH or sha(LATEST_LEDGER) != LEDGER_HASH:
        raise ValueError('SUCCESSOR_SOURCE_OR_LATEST_LEDGER_CHANGED')
    verify_balance(*ledger_rows(LATEST_LEDGER))
    report = read(ROOT / 'notes/reviews/A_NATURAL_10K_LIVE_REVIEW_2026-11-26.json')
    guarded = {OLD / name: digest for name, digest in report['evidence_sha256'].items()}
    if not (OLD / 'STOP.json').is_file():
        raise ValueError('SUCCESSOR_OLD_STOP_MISSING')
    guarded.update({SOURCE: SOURCE_HASH, LATEST_LEDGER: LEDGER_HASH, OLD / 'STOP.json': sha(OLD / 'STOP.json')})
    accepted_path = ROOT / 'notes/reviews/A_KONG_YIJI_FULL_USER_ACCEPTANCE_2026-11-29.json'
    accepted = read(accepted_path)
    base = ROOT / accepted['evidence_directory']
    guarded.update({accepted_path: sha(accepted_path), ROOT / accepted['delivery_report']: accepted['delivery_report_sha256'],
        base / 'performance-package.json': accepted['package_sha256'],
        base / '孔乙己-全文表演验收材料-v1.zip': accepted['archive_sha256']})
    guarded.update({base / 'word-v1' / f['name']: f['sha256'] for f in accepted['delivered_files']})
    if any(sha(path) != digest for path, digest in guarded.items()):
        raise ValueError('SUCCESSOR_ORIGINAL_EVIDENCE_CHANGED')
    return SOURCE.read_text(encoding='utf-8'), guarded


def prepare():
    text, guarded = evidence()
    session, packet = input_plan(text)
    if packet['non_whitespace_characters'] < 10000:
        raise ValueError('NATURAL_TEN_THOUSAND_CHARACTER_SOURCE_REQUIRED')
    hashes = implementation()
    for name in ('prepare_natural_10k_successor.py', 'run_last_ferry.py', 'serve_fresh_workflow.py'):
        hashes[f'scripts/{name}'] = sha(ROOT / 'scripts' / name)
    packet.update(implementation=hashes,
        original_evidence_sha256={path.relative_to(ROOT).as_posix(): digest for path, digest in guarded.items()},
        latest_carry_micro_cny=CARRY, original_round_ceiling_micro_cny=7348624,
        cumulative_ceiling_micro_cny=10000000)
    if any(sha(path) != digest for path, digest in guarded.items()):
        raise ValueError('SUCCESSOR_ORIGINAL_EVIDENCE_CHANGED')
    return session, packet


def verify_saved(directory, session, packet):
    """Read only; pending import is never promoted to accepted/generated state."""
    if read(directory / 'preparation.json') != packet:
        raise ValueError('SUCCESSOR_PREPARATION_CHANGED')
    receipt = read(directory / 'receipt.json')
    if (set(receipt) != {'kind', 'preparation_sha256', 'checkpoint_sha256', 'revision', 'model_calls'}
            or receipt['kind'] != 'SOURCE_IMPORT_ONLY' or type(receipt['revision']) is not int
            or receipt['revision'] != 1 or type(receipt['model_calls']) is not int or receipt['model_calls'] != 0
            or receipt['preparation_sha256'] != sha(directory / 'preparation.json')
            or receipt['checkpoint_sha256'] != sha(directory / 'chapters.sqlite')):
        raise ValueError('SUCCESSOR_RECEIPT_CHANGED')
    restored, revision = ChapterCheckpointStore(directory / 'chapters.sqlite', read_only=True).load(
        project_id=PROJECT, run_id=RUN, expected_source_sha256=packet['source_sha256'])
    if (revision != 1 or restored.snapshot() != session.snapshot()
            or restored.generation_result() is not None):
        raise ValueError('SUCCESSOR_CHECKPOINT_CHANGED')


def save(directory, session, packet):
    directory.mkdir(mode=0o700, exist_ok=False)
    write(directory / 'preparation.json', packet)
    revision = ChapterCheckpointStore(directory / 'chapters.sqlite').save(
        session, expected_revision=0, request_id='offline-source-import')
    write(directory / 'receipt.json', {'kind': 'SOURCE_IMPORT_ONLY',
        'preparation_sha256': sha(directory / 'preparation.json'),
        'checkpoint_sha256': sha(directory / 'chapters.sqlite'), 'revision': revision, 'model_calls': 0})
    verify_saved(directory, session, packet)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--save', action='store_true')
    group.add_argument('--verify-saved', action='store_true')
    args = parser.parse_args(argv)
    session, packet = prepare()
    if args.save:
        save(OUTPUT, session, packet)
    elif args.verify_saved:
        verify_saved(OUTPUT, session, packet)
    for name, digest in packet['original_evidence_sha256'].items():
        if sha(ROOT / name) != digest:
            raise ValueError('SUCCESSOR_ORIGINAL_EVIDENCE_CHANGED')
    print(json.dumps({'status': 'SAVED_READBACK_PASS' if args.verify_saved else
        'SAVED_SOURCE_IMPORT_ONLY' if args.save else 'PREFLIGHT_NO_CALLS',
        'paragraphs': packet['paragraphs'], 'non_whitespace_characters': packet['non_whitespace_characters'],
        'analysis_units': len(packet['analysis_units']),
        'unit_characters': [u['normalized_chars'] for u in packet['analysis_units']],
        'accepted_units': 0, 'generated_screenplay': False, 'model_calls': 0,
        'latest_carry_micro_cny': packet['latest_carry_micro_cny'],
        'paid_execution_authorized': False, 'publication_allowed': False}, ensure_ascii=False))


if __name__ == '__main__':
    main()
