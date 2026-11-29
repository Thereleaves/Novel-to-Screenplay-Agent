"""Authorized two-scene attribution probe; no acceptance, generation or retries.

Independent 0.10 CNY / two-request successor, inside all earlier aggregate caps.
CLI defaults to zero writes/calls. A source-bound AGENT review of scene 1 must
exist before scene 2. Raw responses, old STOP and prior ledger remain immutable.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os

from packages.agent.dialogue_normalization import RawDialogueSet, normalize_dialogue_set
from packages.infra.llm import DeepSeekProvider
from packages.prompts import dialogue_attribute_v0_1 as prompt
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.run_capacity_200k import PRICING, RecordedProvider, SettledBudget, implementation
from scripts.run_kong_yiji_successor import OUTPUT as PARENT
from scripts.run_kong_yiji_successor import PROJECT, ROOT, RUN, SOURCE, TrialProvider, fresh, sha
from scripts.run_last_ferry import write
from scripts.serve_fresh_workflow import ledger_rows

PRECALL = ROOT / 'data/real_acceptance/kong-yiji-attribution-v014-20261129'
OUTPUT = ROOT / 'data/real_acceptance/kong-yiji-attribution-v014-20261129-v2'
CARRY = 5537440
MAX_OUTPUT = 4096
PARENT_HASHES = {
    'chapters.sqlite': '625bcba031c0ed27b88696360890cc1bb0fc039880b9e021f8c10652e1b898e6',
    'budget.sqlite': 'd22ce2678448d97a526e76cd8e8b54274f8c8534cacfab7eb0a947938158e9a8',
    'STOP.json': '55c8dfe10f22e145893915f6544f12437697725843328b973fbda8e78550e8e6',
}


def reserve_envelope(messages, response_format):
    payload = json.dumps({'messages': messages, 'response_format': response_format}, ensure_ascii=False)
    if len(payload) > 40000:
        raise ValueError('INPUT_ENVELOPE_EXCEEDED')
    bound = 2 * len(payload.encode()) + 4096
    return bound, bound * 2 + MAX_OUTPUT * 8


class ProbeBudget(SettledBudget):
    def reserve(self, *, model, messages, response_format):
        if model != 'deepseek-flash':
            raise ValueError('UNPRICED_MODEL')
        bound, amount = reserve_envelope(messages, response_format)
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            carry, config = db.execute('SELECT carry,config FROM budget WHERE id=1').fetchone()
            if carry != CARRY or config != json.dumps(PRICING, sort_keys=True):
                raise ValueError('LEDGER_CHANGED')
            used, count, pending = db.execute(
                'SELECT coalesce(sum(charged),0),count(*),sum(CASE WHEN settled=0 THEN 1 ELSE 0 END) FROM calls').fetchone()
            if pending:
                raise ValueError('UNSETTLED_REQUEST_STOP')
            if count >= 2 or count + 8 >= 15:
                raise ValueError('REQUEST_LIMIT_REACHED')
            if (used + amount > 100000 or 101964 + used + amount > 500000
                    or carry + used + amount > min(7348624, 10000000)):
                raise ValueError('CURRENCY_BUDGET_EXHAUSTED')
            return db.execute('INSERT INTO calls(reserved,charged,input_bound) VALUES(?,?,?)',
                              (amount, amount, bound)).lastrowid

    def settle(self, reservation, prompt_tokens, completion_tokens):
        if type(completion_tokens) is int and completion_tokens > MAX_OUTPUT:
            raise ValueError('USAGE_EXCEEDS_PROFILE')
        super().settle(reservation, prompt_tokens, completion_tokens)


def inputs():
    # A lint-only adjustment occurred after zero-call preparation. Keep that
    # directory and plan intact; it may never contain any paid request.
    if PRECALL.exists():
        prior_config, prior_rows = ledger_rows(PRECALL / 'budget.sqlite')
        if prior_config[0] != CARRY or prior_rows or not (PRECALL / 'STOP.json').is_file():
            raise ValueError('PRECALL_DIRECTORY_NOT_ZERO_CALL_STOP')
    for name, expected in PARENT_HASHES.items():
        if sha(PARENT / name) != expected:
            raise ValueError('PARENT_CHANGED')
    if sha(SOURCE) != '6efbfd5e1b9f4ef78193f914d7fd8e06354d2a6de1d6cb06e46a4604ab875cbb':
        raise ValueError('SOURCE_CHANGED')
    config, rows = ledger_rows(PARENT / 'budget.sqlite')
    if config[0] + sum(row[2] for row in rows) != CARRY or len(rows) != 7 or any(row[4] != 1 for row in rows):
        raise ValueError('PARENT_BALANCE_CHANGED')
    initial = fresh()
    saved, revision = ChapterCheckpointStore(PARENT / 'chapters.sqlite', read_only=True).load(
        project_id=PROJECT, run_id=RUN, expected_source_sha256=initial.snapshot()['source_sha256'])
    if revision != 2 or saved.snapshot()['accepted_chapters'] or saved.generation_result():
        raise ValueError('PARENT_NOT_EXPECTED_CANDIDATE')
    return saved._candidate.structure_core.structure, initial._spans


def scene_messages(core, spans, index):
    if index not in (1, 2):
        raise ValueError('ONLY_FIRST_TWO_SCENES_AUTHORIZED')
    scene = core.scenes[index - 1]
    return prompt.build_messages(scene, [c for c in core.characters if c.id in scene.cast_ids],
                                 [s for s in spans if s.id in scene.source_span_ids])


def plan(core, spans):
    hashes = implementation()
    for name in ['run_kong_yiji_attribution_probe.py', 'run_kong_yiji_successor.py',
                 'run_last_ferry.py', 'serve_fresh_workflow.py']:
        path = ROOT / 'scripts' / name
        hashes[path.relative_to(ROOT).as_posix()] = sha(path)
    envelopes = []
    for index in (1, 2):
        messages = DeepSeekProvider._with_schema(scene_messages(core, spans, index),
            json.dumps(RawDialogueSet.model_json_schema(), ensure_ascii=False))
        _, amount = reserve_envelope(messages, {'type': 'json_object'})
        if amount > 100000:
            raise ValueError('RESERVATION_TOO_LARGE')
        envelopes.append(amount)
    return {'version': 1, 'implementation': hashes, 'parent_hashes': PARENT_HASHES,
        'source_sha256': sha(SOURCE), 'prompt_version': prompt.PROMPT_VERSION,
        'pricing_checked': '2026-11-29', 'pricing_source': PRICING['source'],
        'accounting': 'Peak 2/8 CNY per million, no discount assumptions, usage-settled conservative ledger',
        'model': 'deepseek-flash', 'thinking': 'disabled', 'sdk_retries': 0,
        'max_output_tokens': MAX_OUTPUT, 'automatic_json_repair': False,
        'scene_ids': [s.id for s in core.scenes[:2]], 'request_reservations_micro_cny': envelopes,
        'carry_micro_cny': CARRY, 'additional_micro_cny_limit': 100000, 'max_new_requests': 2,
        'sample_prior_calls': 8, 'sample_prior_micro_cny': 101964,
        'sample_max_calls': 15, 'sample_max_micro_cny': 500000,
        'original_round_ceiling_micro_cny': 7348624, 'cumulative_micro_cny_limit': 10000000,
        'authorization': 'User explicitly approved two calls / 0.10 CNY independent probe on 2026-11-29',
        'publication_allowed': False, 'generation_allowed': False,
        'content_checks': ['No reported predicate turned into direct speech',
            'Narrator commentary is not INNER_VOICE', 'Direct source utterances and repeats preserved',
            'Speaker assignments and cited source spans supported, no invented wording or thoughts',
            'No pending/unresolved normalized review; source text itself is never removed'],
        'stop': 'First failure, pending review, uncertain usage or content mismatch; no retries',
        'next_scene': 'Requires explicit AGENT content review receipt bound to scene 1 result SHA'}


def ensure_next(directory, index):
    if index not in (1, 2):
        raise ValueError('ONLY_FIRST_TWO_SCENES_AUTHORIZED')
    if (directory / 'STOP.json').exists():
        raise ValueError('TRIAL_STOPPED')
    if (directory / f'started-scene-{index}.json').exists():
        raise ValueError('NO_REPEAT_OR_RETRY')
    if index == 2:
        previous = directory / 'result-scene-1.json'
        review_path = directory / 'review-scene-1.json'
        if not previous.is_file() or not review_path.is_file():
            raise ValueError('PREVIOUS_CONTENT_REVIEW_REQUIRED')
        review = json.loads(review_path.read_text())
        if (json.loads(previous.read_text())['status'] != 'NORMALIZED_REQUIRES_CONTENT_REVIEW'
                or review.get('status') != 'PASS' or review.get('reviewer') != 'AGENT'
                or review.get('result_sha256') != sha(previous) or not review.get('reason')):
            raise ValueError('PREVIOUS_REVIEW_INVALID')


async def execute(action):
    core, spans = inputs()
    frozen = plan(core, spans)
    if action == 'preflight':
        print(json.dumps({'status': 'PREFLIGHT_NO_CALLS', 'reservations_micro_cny': frozen['request_reservations_micro_cny'],
                          'carry_micro_cny': CARRY, 'max_calls': 2, 'max_new_cny': 0.10}))
        return
    if action == 'init':
        OUTPUT.mkdir(mode=0o700, exist_ok=False)
        write(OUTPUT / 'plan.json', frozen)
        ProbeBudget(OUTPUT / 'budget.sqlite').create(CARRY)
        print(json.dumps({'status': 'INITIALIZED_NO_CALLS'}))
        return
    if json.loads((OUTPUT / 'plan.json').read_text()) != frozen:
        raise ValueError('FROZEN_TRIAL_CHANGED')
    index = int(action[-1])
    ensure_next(OUTPUT, index)
    from dotenv import load_dotenv
    load_dotenv(ROOT / '.env')
    key = os.environ.get('DEEPSEEK_API_KEY')
    if not key:
        raise ValueError('API_KEY_MISSING')
    budget = ProbeBudget(OUTPUT / 'budget.sqlite')
    base = TrialProvider(budget, key)
    base.max_output_tokens = MAX_OUTPUT
    provider = RecordedProvider(base, OUTPUT, f'scene-{index}')
    write(OUTPUT / f'started-scene-{index}.json', {'scene_id': core.scenes[index - 1].id,
        'prompt_version': prompt.PROMPT_VERSION, 'generation_allowed': False})
    try:
        raw = await provider.generate_json(stage='ATTRIBUTE_DIALOGUE', messages=scene_messages(core, spans, index),
            response_model=RawDialogueSet, model_tier='fast', prompt_version=f'{prompt.PROMPT_ID}@{prompt.PROMPT_VERSION}')
        normalized = normalize_dialogue_set(raw, core.scenes[index - 1], core.characters, spans)
        status = budget.status()
        if status['settled_attempts'] != status['new_attempts']:
            raise ValueError('UNSETTLED_REQUEST_STOP')
        result = {'status': 'PENDING_REVIEW_STOP' if normalized.pending_review_ids else 'NORMALIZED_REQUIRES_CONTENT_REVIEW',
                  'normalized': normalized.model_dump(mode='json'), 'budget': status, 'published': False,
                  'applied_to_session': False, 'content_accepted': False}
        write(OUTPUT / f'result-scene-{index}.json', result)
        if normalized.pending_review_ids:
            write(OUTPUT / 'STOP.json', {'reason': 'PENDING_REVIEW', 'scene_index': index})
        print(json.dumps({'status': result['status'], 'scene': index, 'lines': len(normalized.dialogue_lines),
                          'budget': status}))
    except BaseException as exc:
        if not (OUTPUT / 'STOP.json').exists():
            write(OUTPUT / 'STOP.json', {'reason': 'PROBE_FAILED', 'error_type': type(exc).__name__,
                                        'scene_index': index, 'budget': budget.status()})
        raise
    finally:
        await provider.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', nargs='?', default='preflight', choices=['preflight', 'init', 'scene-1', 'scene-2'])
    try:
        asyncio.run(execute(parser.parse_args().action))
    except Exception as error:  # noqa: BLE001 -- CLI redacts provider details and exits nonzero.
        print(json.dumps({'status': 'PROBE_STOPPED', 'error_type': type(error).__name__}))
        raise SystemExit(2) from None
