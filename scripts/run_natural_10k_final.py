"""Resumable final-novel work under the user's 2026-12-01 cumulative 10 CNY authority.

One explicit runtime command at a time; review decisions remain source-bound.
Old experiments are read-only. Every HTTP attempt reserves money before sending.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import re
from pathlib import Path

from packages.agent.chapter_analysis import fingerprint
from packages.agent.chapter_runtime import ChapterRuntime
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.check_segmented_chapter import RecordedProvider
from scripts.run_capacity_200k import PRICING, SettledBudget, implementation
from scripts.run_last_ferry import write
from scripts.run_natural_10k_successor import TrialProvider

ROOT = Path(__file__).resolve().parents[1]
DIRECTORY = ROOT / 'data/real_acceptance/natural-10k-final-20261201'
PARENT = ROOT / 'data/real_acceptance/natural-10k-unit1-accepted-20261130'
LEDGER = ROOT / 'data/real_acceptance/natural-10k-unit1-attribution-live-20261130/budget.sqlite'
LEDGER_SHA = '83622d5ca9852e3b02bf5922b87c5810c6e19f8b37ba89c325a6b83b5210367f'
CARRY = 5939492
AUTHORITY = {
    'date': '2026-12-01', 'cumulative_limit_micro_cny': 10000000,
    'approval_text': '接下来不用申请调用授权，总消费不超过十元即可，请持续完善万字小说生成功能，我希望能看到最终版本',
    'scope': 'Complete the natural 10k novel, review, repair and export; no automatic publication',
    'supersedes': 'Future per-step approval/request limits and 2 CNY sub-round limit; old evidence unchanged',
    'carry_micro_cny': CARRY, 'pricing_checked': '2026-12-01',
    'pricing_source': PRICING['source'], 'peak_input_cny_per_million': 2,
    'peak_output_cny_per_million': 8, 'actual_invoice_verified': False,
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


class FinalBudget(SettledBudget):
    """Bind the carried balance and authority as well as the price configuration."""
    def close_unknown_at_full_reservation(self, reservation, *, expected_reserved,
                                          evidence_path, evidence_sha256, reason):
        """Explicit conservative closure, never a claim of measured usage.

        Keep every reserved micro-yuan charged. The closure journal distinguishes
        this accounting decision from settlement using provider token counts.
        """
        if (type(reservation) is not int or reservation <= 0
                or type(expected_reserved) is not int or expected_reserved <= 0
                or not reason.strip()):
            raise ValueError('INVALID_CONSERVATIVE_CLOSURE')
        if sha(evidence_path) != evidence_sha256:
            raise ValueError('FAILURE_EVIDENCE_CHANGED')
        evidence = read(evidence_path)
        if evidence != {'status': 'NO_STRUCTURED_RESPONSE', 'error_type': 'APIConnectionError'}:
            raise ValueError('EXPECTED_CONNECTION_FAILURE_EVIDENCE')
        receipt = {'action': 'CHARGE_FULL_RESERVATION_UNKNOWN_USAGE',
            'reservation': reservation, 'charged_micro_cny': expected_reserved,
            'evidence_path': str(evidence_path.resolve()), 'evidence_sha256': evidence_sha256,
            'reason': reason, 'actual_usage_known': False, 'refund_micro_cny': 0}
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            if (db.execute('SELECT carry,config FROM budget WHERE id=1').fetchone()
                    != (CARRY, json.dumps(PRICING, sort_keys=True))
                    or db.execute('SELECT digest FROM authority').fetchall() != [(fingerprint(AUTHORITY),)]):
                raise ValueError('FINAL_LEDGER_BINDING_CHANGED')
            row = db.execute('SELECT reserved,charged,settled FROM calls WHERE id=?', (reservation,)).fetchone()
            if row != (expected_reserved, expected_reserved, 0):
                raise ValueError('UNKNOWN_RESERVATION_STATE_CHANGED')
            db.execute('CREATE TABLE IF NOT EXISTS conservative_closures '
                       '(reservation INTEGER PRIMARY KEY, receipt TEXT NOT NULL)')
            db.execute('INSERT INTO conservative_closures VALUES (?,?)',
                       (reservation, json.dumps(receipt, ensure_ascii=False, sort_keys=True)))
            db.execute('UPDATE calls SET settled=1 WHERE id=?', (reservation,))
        return receipt

    def status(self):
        result = super().status()
        with self.connect() as db:
            exists = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='conservative_closures'").fetchone()
            count = db.execute('SELECT count(*) FROM conservative_closures').fetchone()[0] if exists else 0
        if count:
            result['conservatively_closed_attempts'] = count
            result['usage_settled_attempts'] = result['settled_attempts'] - count
        return result

    def create(self, carry_micro_cny):
        if carry_micro_cny != CARRY:
            raise ValueError('INVALID_FINAL_CARRY')
        super().create(carry_micro_cny)
        with self.connect() as db:
            db.execute('CREATE TABLE authority (digest TEXT NOT NULL)')
            db.execute('INSERT INTO authority VALUES(?)', (fingerprint(AUTHORITY),))

    @staticmethod
    def request_quote(*, model, messages, response_format):
        """Pure reservation estimate using the same envelope as actual dispatch."""
        if model != PRICING['model']:
            raise ValueError('UNPRICED_MODEL')
        payload = json.dumps({'messages': messages, 'response_format': response_format}, ensure_ascii=False)
        if len(payload) > 40000:
            raise ValueError('INPUT_ENVELOPE_EXCEEDED')
        bound = 2 * len(payload.encode()) + 4096
        amount = bound * 2 + 8192 * 8
        return {'payload_chars': len(payload), 'input_token_bound': bound,
                'reservation_micro_cny': amount, 'max_output_tokens': 8192}

    def reserve(self, *, model, messages, response_format):
        quote = self.request_quote(model=model, messages=messages, response_format=response_format)
        bound, amount = quote['input_token_bound'], quote['reservation_micro_cny']
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            if (db.execute('SELECT carry,config FROM budget WHERE id=1').fetchone()
                    != (CARRY, json.dumps(PRICING, sort_keys=True))
                    or db.execute('SELECT digest FROM authority').fetchall() != [(fingerprint(AUTHORITY),)]):
                raise ValueError('FINAL_LEDGER_BINDING_CHANGED')
            used, pending = db.execute('SELECT coalesce(sum(charged),0), '
                'coalesce(sum(CASE WHEN settled=0 THEN 1 ELSE 0 END),0) FROM calls').fetchone()
            if pending:
                raise ValueError('UNSETTLED_REQUEST_REQUIRES_INVESTIGATION')
            if CARRY + used + amount > 10000000:
                raise ValueError('CURRENCY_BUDGET_EXHAUSTED')
            return db.execute('INSERT INTO calls(reserved,charged,input_bound) VALUES(?,?,?)',
                              (amount, amount, bound)).lastrowid


class FinalProvider(TrialProvider):
    def __init__(self, budget, key, *, capture_prefix=None):
        super().__init__(budget, key)
        self.capture_prefix = capture_prefix
        self.http_count = 0

    async def _request_completion(self, **kwargs):
        from dataclasses import asdict
        result = await super()._request_completion(**kwargs)
        self.http_count += 1
        if self.capture_prefix is not None:
            write(self.capture_prefix.parent / f'{self.capture_prefix.name}-{self.http_count:03d}.json',
                  asdict(result))
        return result

    def scene_resume_identity(self):
        return {'adapter': 'natural-novel-final-v1', 'model': 'deepseek-flash',
                'max_output_tokens': 8192, 'thinking': 'disabled', 'max_retries': 0,
                'json_repair': False, 'quote_repair': False}


class InputRecordedProvider(RecordedProvider):
    def __init__(self, provider, directory, request_id, run=None):
        super().__init__(provider, directory, request_id)
        self.cached = {}
        self.reviewed_generation = {}
        for path in directory.glob('reviewed-generation-*.json'):
            item = read(path)
            original_path = directory / item['capture']
            request_path = directory / item['input']
            if (original_path.name != item['capture'] or request_path.name != item['input']
                    or sha(original_path) != item['capture_sha256']
                    or fingerprint(read(request_path)) != item['request_sha256']
                    or item['reviewer'] != 'AGENT' or len(item['reason']) < 16):
                raise ValueError('INVALID_GENERATION_ORDER_REVIEW')
            before, after = read(original_path)['response'], item['response']
            if (read(request_path)['stage'] != 'ADAPT_SCENE'
                    or {k:v for k,v in before.items() if k != 'blocks'} != {k:v for k,v in after.items() if k != 'blocks'}
                    or sorted(map(fingerprint,before['blocks'])) != sorted(map(fingerprint,after['blocks']))
                    or before['blocks'][0] != after['blocks'][0]):
                raise ValueError('ORDER_REVIEW_MUST_PRESERVE_ALL_BLOCKS')
            self.reviewed_generation[item['request_sha256']] = (item, path, sha(path))
        if run is not None and run._candidate is not None:
            from packages.agent.dialogue_normalization import RawDialogueSet, normalize_dialogue_set
            core = run._candidate.structure_core
            rejected = set()
            for record in directory.glob('rejected-attribution-*.json'):
                item = read(record)
                capture = directory / item['capture']
                if (capture.name != item['capture'] or sha(capture) != item['sha256']
                        or item['reviewer'] != 'AGENT' or len(item['reason']) < 16):
                    raise ValueError('INVALID_ATTRIBUTION_REJECTION')
                rejected.add(capture.name)
            for path in sorted(directory.glob('input-*.json')):
                output = directory / path.name.replace('input-', 'structured-', 1)
                if not output.exists() or output.name in rejected:
                    continue
                request, capture = read(path), read(output)
                if request.get('stage') != 'ATTRIBUTE_DIALOGUE' or capture.get('status') != 'UNNORMALIZED_MODEL_OUTPUT':
                    continue
                try:
                    payload = json.loads(request['messages'][1]['content'])
                    scene = next(s for s in core.structure.scenes if s.id == payload['scene']['scene_id'])
                    raw = RawDialogueSet.model_validate(capture['response'])
                    normalize_dialogue_set(raw, scene, core.structure.characters, run._current_source()[0])
                except (KeyError, ValueError, StopIteration):
                    continue
                self.cached[fingerprint(request)] = (capture, output, sha(output))

    async def generate_json(self, **kwargs):
        request = {
            **{k: v for k, v in kwargs.items() if k not in {'response_model', 'trace'}},
            'response_schema': kwargs['response_model'].model_json_schema()}
        write(self.directory / f'input-{self.request_id}-{self.calls + 1:03d}.json', request)
        reviewed = self.reviewed_generation.get(fingerprint(request))
        if reviewed is not None:
            item, path, digest = reviewed
            if sha(path) != digest:
                raise ValueError('GENERATION_ORDER_REVIEW_CHANGED')
            response = kwargs['response_model'].model_validate(item['response'])
            self.calls += 1
            write(self.directory / f'structured-{self.request_id}-{self.calls:03d}.json', {
                'status': 'EXPLICITLY_REORDERED_MODEL_OUTPUT', 'stage': 'ADAPT_SCENE',
                'response': response.model_dump(mode='json'), 'published': False,
                'review': path.name, 'review_sha256': digest, 'new_model_calls': 0})
            return response
        cached = self.cached.get(fingerprint(request))
        if cached is not None:
            capture, path, digest = cached
            if sha(path) != digest:
                raise ValueError('ATTRIBUTION_CACHE_CHANGED')
            self.calls += 1
            write(self.directory / f'structured-{self.request_id}-{self.calls:03d}.json', capture)
            write(self.directory / f'reuse-{self.request_id}-{self.calls:03d}.json', {
                'source': path.name, 'sha256': digest, 'input_sha256': fingerprint(request),
                'new_model_calls': 0, 'semantic_approval': False})
            return kwargs['response_model'].model_validate(capture['response'])
        return await super().generate_json(**kwargs)


def initialize():
    from scripts.prepare_natural_10k_third_unit import load_parent
    if sha(LEDGER) != LEDGER_SHA or SettledBudget(LEDGER).status()['accounted_cny'] != CARRY / 1000000:
        raise ValueError('LATEST_LEDGER_REQUIRED')
    run, guards, _ = load_parent()
    DIRECTORY.mkdir(mode=0o700, exist_ok=False)
    FinalBudget(DIRECTORY / 'budget.sqlite').create(CARRY)
    ChapterCheckpointStore(DIRECTORY / 'chapters.sqlite').save(run, expected_revision=0, request_id='import-accepted-prefix')
    identity = {k: run.snapshot()[k] for k in ('project_id', 'run_id', 'source_sha256')}
    write(DIRECTORY / 'plan.json', {'authority': AUTHORITY, 'identity': identity,
        'parent_checkpoint_sha256': fingerprint(run.checkpoint()),
        'guards': {**guards, str(LEDGER.relative_to(ROOT)): LEDGER_SHA},
        'initial_implementation': implementation()})
    reviews = read(PARENT / 'preparation.json')['all_accepted_narrative_reviews']
    write(DIRECTORY / 'prefix-narrative-reviews.json', reviews)
    return status()


def load():
    plan = read(DIRECTORY / 'plan.json')
    if plan['authority'] != AUTHORITY:
        raise ValueError('FINAL_AUTHORITY_CHANGED')
    for name, digest in plan['guards'].items():
        if sha(ROOT / name) != digest:
            raise ValueError(f'PARENT_EVIDENCE_CHANGED:{name}')
    store = ChapterCheckpointStore(DIRECTORY / 'chapters.sqlite')
    run, revision = store.load(project_id=plan['identity']['project_id'], run_id=plan['identity']['run_id'],
                              expected_source_sha256=plan['identity']['source_sha256'])
    return plan, store, run, revision


def status():
    _, _, run, revision = load()
    s = run.snapshot()
    return {'revision': revision, 'status': s['status'], 'accepted_units': len(s['receipts']),
        'total_units': len(s['analysis_units']['units']), 'error': s['error'],
        'pending_reviews': (s['candidate'] or {}).get('pending_review_ids'),
        'generation_outcome': s['generation_outcome'],
        'budget': FinalBudget(DIRECTORY / 'budget.sqlite').status()}


async def command(action, request_id, arguments):
    if not re.fullmatch(r'[a-z0-9-]{1,60}', request_id):
        raise ValueError('INVALID_REQUEST_ID')
    plan, store, run, revision = load()
    write(DIRECTORY / f'start-{request_id}.json', {'action': action, 'arguments': arguments,
        'revision': revision, 'checkpoint_sha256': fingerprint(run.checkpoint()),
        'implementation': implementation(), 'runner_sha256': sha(Path(__file__))})
    provider = None
    try:
        if action in {'analyze', 'continue', 'generate'}:
            from dotenv import load_dotenv
            load_dotenv(ROOT / '.env')
            key = os.environ.get('DEEPSEEK_API_KEY')
            if not key:
                raise ValueError('API_KEY_MISSING')
            provider = InputRecordedProvider(FinalProvider(FinalBudget(DIRECTORY / 'budget.sqlite'), key,
                                             capture_prefix=DIRECTORY / f'http-{request_id}'),
                                             DIRECTORY, request_id, run)
        result = await ChapterRuntime(store).execute(**plan['identity'], expected_revision=revision,
            request_id=request_id, action=action, arguments=arguments, provider=provider)
        write(DIRECTORY / f'result-{request_id}.json', result)
        # Full checkpoint is durable in SQLite; this is convenient detached review evidence.
        _, _, after, _ = load()
        write(DIRECTORY / f'snapshot-{request_id}.json', after.snapshot())
        if after.generation_result() is not None:
            write(DIRECTORY / f'generation-{request_id}.json', after.generation_result())
        return {'command_status': result['status'], **status()}
    finally:
        if provider:
            await provider.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action')
    parser.add_argument('--request')
    parser.add_argument('--arguments', type=Path)
    args = parser.parse_args()
    result = (initialize() if args.action == 'init' else status() if args.action == 'status' else
              asyncio.run(command(args.action, args.request, read(args.arguments) if args.arguments else {})))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
