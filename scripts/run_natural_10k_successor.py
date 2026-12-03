"""One explicit natural-novel successor command; no permission is implied.

Default preflight is free. init requires an operator-recorded human approval,
bound to this source and latest parent ledger. Never create that record on the
user's behalf before approval. Old STOPs/budgets/preparation remain read-only.
No automatic acceptance, retry, quote repair, next command or publication.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
from pathlib import Path

from packages.agent.chapter_analysis import fingerprint
from packages.agent.chapter_runtime import ChapterRuntime
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts import prepare_natural_10k_successor as prep
from scripts.run_capacity_200k import PRICING, CapacityProvider, RecordedProvider, SettledBudget
from scripts.run_last_ferry import write

OUTPUT = prep.ROOT / 'data/real_acceptance/natural-10k-successor-live-20261129'
ROUND_CEILING = 7348624
TOTAL_CEILING = 10000000
COMMANDS = ('analyze', 'continue', 'accept', 'generate', 'review_structure', 'review_dialogue',
            'review_scene_metadata', 'review_entity_identity', 'review_entity_separation',
            'review_scene_partition', 'review_scene_beat')
PAID_COMMANDS = {'analyze', 'continue', 'generate'}


def validate_authorization(value):
    """Validate a bounded operator record, not a substitute for human consent."""
    fixed = {'version': 1, 'scope': 'NATURAL_10K_SUCCESSOR_20261129', 'granted': True,
             'source_file_sha256': prep.SOURCE_HASH, 'parent_ledger_sha256': prep.LEDGER_HASH,
             'carry_micro_cny': prep.CARRY, 'original_round_ceiling_micro_cny': ROUND_CEILING,
             'cumulative_ceiling_micro_cny': TOTAL_CEILING, 'first_failure_stop': True}
    extra = {'approval_text', 'max_new_requests', 'additional_micro_cny_limit', 'pricing_checked'}
    if not isinstance(value, dict) or set(value) != set(fixed) | extra:
        raise ValueError('EXPLICIT_BOUNDED_AUTHORIZATION_REQUIRED')
    if any(type(value[k]) is not type(v) or value[k] != v for k, v in fixed.items()):
        raise ValueError('AUTHORIZATION_SCOPE_CHANGED')
    if (not isinstance(value['approval_text'], str) or not value['approval_text'].strip()
            or type(value['max_new_requests']) is not int or not 1 <= value['max_new_requests'] <= 40
            or type(value['additional_micro_cny_limit']) is not int
            or not 1 <= value['additional_micro_cny_limit'] <= 1000000
            or not isinstance(value['pricing_checked'], str) or not value['pricing_checked'].strip()):
        raise ValueError('AUTHORIZATION_LIMITS_INVALID')


def live_plan(preparation, authority):
    validate_authorization(authority)
    return {'kind': 'NATURAL_10K_SUCCESSOR', 'version': 1, 'authorization': authority,
            'preparation': preparation, 'runner_sha256': prep.sha(Path(__file__)),
            'pricing': PRICING, 'sdk_retries': 0, 'automatic_json_repair': False,
            'automatic_quote_repair': False, 'publication_allowed': False}


class TrialBudget(SettledBudget):
    def __init__(self, path, authority):
        validate_authorization(authority)
        self.additional_limit = authority['additional_micro_cny_limit']
        self.authority_digest = fingerprint(authority)
        super().__init__(path, max_attempts=authority['max_new_requests'])

    def create(self, carry_micro_cny):
        if carry_micro_cny != prep.CARRY:
            raise ValueError('CURRENCY_LEDGER_CHANGED')
        super().create(carry_micro_cny)
        with self.connect() as db:
            db.execute('CREATE TABLE successor_authorization (id INTEGER PRIMARY KEY CHECK(id=1), digest TEXT NOT NULL)')
            db.execute('INSERT INTO successor_authorization VALUES(1,?)', (self.authority_digest,))

    def _check_binding(self, db):
        row = db.execute('SELECT carry,config FROM budget WHERE id=1').fetchone()
        if row != (prep.CARRY, json.dumps(PRICING, sort_keys=True)):
            raise ValueError('CURRENCY_LEDGER_CHANGED')
        if db.execute('SELECT digest FROM successor_authorization WHERE id=1').fetchone() != (self.authority_digest,):
            raise ValueError('FROZEN_AUTHORIZATION_CHANGED')

    def reserve(self, *, model, messages, response_format):
        if model != PRICING['model']:
            raise ValueError('UNPRICED_MODEL')
        payload = json.dumps({'messages': messages, 'response_format': response_format}, ensure_ascii=False)
        if len(payload) > 40000:
            raise ValueError('INPUT_ENVELOPE_EXCEEDED')
        bound = 2 * len(payload.encode()) + 4096
        amount = bound * PRICING['input_cny_per_million'] + PRICING['max_output_tokens'] * PRICING['output_cny_per_million']
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            self._check_binding(db)
            used, count, pending = db.execute(
                'SELECT coalesce(sum(charged),0),count(*),sum(CASE WHEN settled=0 THEN 1 ELSE 0 END) FROM calls').fetchone()
            if pending:
                raise ValueError('UNSETTLED_REQUEST_STOP')
            if count >= self.max_attempts:
                raise ValueError('REQUEST_LIMIT_REACHED')
            if used + amount > self.additional_limit or prep.CARRY + used + amount > min(ROUND_CEILING, TOTAL_CEILING):
                raise ValueError('CURRENCY_BUDGET_EXHAUSTED')
            return db.execute('INSERT INTO calls(reserved,charged,input_bound) VALUES(?,?,?)',
                              (amount, amount, bound)).lastrowid

    def require_settled(self):
        with self.connect() as db:
            self._check_binding(db)
            if db.execute('SELECT count(*) FROM calls WHERE settled=0').fetchone()[0]:
                raise ValueError('UNSETTLED_REQUEST_STOP')


class TrialProvider(CapacityProvider):
    async def generate_json(self, **kwargs):
        # VS1B quote repair is a separate logical call, not the SDK's JSON repair.
        if kwargs.get('prompt_version', '').startswith('screenplay_quote_repair@'):
            raise ValueError('AUTOMATIC_QUOTE_REPAIR_NOT_AUTHORIZED')
        return await super().generate_json(**kwargs)

    async def _generate_text(self, **kwargs):
        if kwargs.get('repaired'):
            raise ValueError('AUTOMATIC_JSON_REPAIR_NOT_AUTHORIZED')
        return await super()._generate_text(**kwargs)


def provider_for(budget, directory, request):
    from dotenv import load_dotenv
    load_dotenv(prep.ROOT / '.env')
    key = os.environ.get('DEEPSEEK_API_KEY')
    if not key:
        raise ValueError('API_KEY_MISSING')
    return RecordedProvider(TrialProvider(budget, key), directory, request)


def stop(directory, reason, request=None):
    path = directory / 'STOP.json'
    if not path.exists():
        write(path, {'reason': reason, 'request': request, 'retry_allowed': False})


def initialize(directory, session, preparation, authority):
    frozen = live_plan(preparation, authority)
    snapshot = session.snapshot()
    if (preparation['source_file_sha256'] != authority['source_file_sha256']
            or snapshot['fingerprint'] != preparation['snapshot_fingerprint']
            or snapshot['source_sha256'] != preparation['source_sha256']
            or snapshot['analysis_units']['accepted_units'] != 0 or snapshot['candidate'] is not None
            or session.generation_result() is not None):
        raise ValueError('FRESH_SOURCE_PREPARATION_REQUIRED')
    directory.mkdir(mode=0o700, exist_ok=False)
    write(directory / 'plan.json', frozen)
    TrialBudget(directory / 'budget.sqlite', authority).create(prep.CARRY)
    revision = ChapterCheckpointStore(directory / 'chapters.sqlite').save(
        session, expected_revision=0, request_id='successor-source-import')
    write(directory / 'import.json', {'revision': revision, 'snapshot': session.snapshot(), 'model_calls': 0})
    return {'status': 'INITIALIZED_NO_CALLS', 'revision': revision, 'publication_allowed': False}


async def command(directory, preparation, *, action, revision, arguments, factory=provider_for):
    frozen = prep.read(directory / 'plan.json')
    if frozen != live_plan(preparation, frozen.get('authorization')):
        raise ValueError('FROZEN_SUCCESSOR_CHANGED')
    if (directory / 'STOP.json').exists():
        raise ValueError('TRIAL_STOPPED')
    for path in directory.glob('started-*.json'):
        if not (directory / path.name.replace('started-', 'result-', 1)).exists():
            stop(directory, 'INCOMPLETE_COMMAND_STOP')
            raise ValueError('INCOMPLETE_COMMAND_STOP')
    if (action not in COMMANDS or type(revision) is not int or revision < 1
            or not isinstance(arguments, dict) or arguments.get('retry')):
        raise ValueError('EXPLICIT_VALID_COMMAND_WITHOUT_RETRY_REQUIRED')
    budget = TrialBudget(directory / 'budget.sqlite', frozen['authorization'])
    try:
        budget.require_settled()
    except ValueError as exc:
        stop(directory, str(exc))
        raise
    store = ChapterCheckpointStore(directory / 'chapters.sqlite')
    _, current_revision = store.load(project_id=prep.PROJECT, run_id=prep.RUN,
                                     expected_source_sha256=preparation['source_sha256'])
    if current_revision != revision:
        raise ValueError('CHECKPOINT_REVISION_CONFLICT')
    request = f'step-{revision}-{action.replace("_", "-")}'
    # Exclusive marker blocks ambiguous interrupted operations before opening a Provider.
    write(directory / f'started-{request}.json', {'action': action, 'arguments': arguments, 'revision': revision})
    provider = None
    try:
        if action in PAID_COMMANDS:
            provider = factory(budget, directory, request)
        result = await ChapterRuntime(store).execute(project_id=prep.PROJECT, run_id=prep.RUN,
            source_sha256=preparation['source_sha256'], expected_revision=revision,
            request_id=request, action=action, arguments=arguments, provider=provider)
        write(directory / f'result-{request}.json', result)
        if result['status'] != 'SUCCEEDED':
            stop(directory, 'COMMAND_FAILED', request)
        budget.require_settled()
        return {'status': result['status'], 'revision': result['revision'], 'budget': budget.status(),
                'receipt': str(directory / f'result-{request}.json'), 'publication_allowed': False}
    except BaseException as exc:
        stop(directory, type(exc).__name__, request)
        raise
    finally:
        if provider is not None:
            await provider.close()


async def execute(args):
    session, preparation = prep.prepare()
    if args.action == 'preflight':
        return {'status': 'PREFLIGHT_NO_CALLS', 'paid_execution_authorized': False,
                'analysis_units': len(preparation['analysis_units']), 'model_calls': 0,
                'carry_micro_cny': prep.CARRY, 'publication_allowed': False}
    prep.verify_saved(prep.OUTPUT, session, preparation)
    if args.action == 'init':
        if args.authorization is None:
            raise ValueError('EXPLICIT_BOUNDED_AUTHORIZATION_REQUIRED')
        return initialize(OUTPUT, session, preparation, prep.read(args.authorization))
    if args.authorization is not None:
        raise ValueError('CANNOT_REPLACE_FROZEN_AUTHORIZATION')
    if args.action == 'stop':
        if not (OUTPUT / 'plan.json').is_file():
            raise ValueError('SUCCESSOR_NOT_INITIALIZED')
        stop(OUTPUT, 'OPERATOR_CONTENT_REVIEW_STOP')
        return {'status': 'STOPPED_NO_CALLS'}
    return await command(OUTPUT, preparation, action=args.action,
                         revision=args.revision, arguments=json.loads(args.arguments))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', nargs='?', default='preflight', choices=['preflight', 'init', 'stop', *COMMANDS])
    parser.add_argument('--authorization', type=Path, help='Human approval record; init only; never auto-generated')
    parser.add_argument('--revision', type=int)
    parser.add_argument('--arguments', default='{}')
    print(json.dumps(asyncio.run(execute(parser.parse_args(argv))), ensure_ascii=False))


if __name__ == '__main__':
    main()
