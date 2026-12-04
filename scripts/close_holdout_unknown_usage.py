"""Audited full-reservation accounting of lost request 103; no refund or model call."""
import sqlite3

from scripts.run_last_ferry import write
from scripts.run_natural_10k_final import DIRECTORY, ROOT, FinalBudget, sha

DEST = ROOT / 'data/real_acceptance/direct-generation-budget-closure-20261204'
FAILURE = ROOT / 'data/real_acceptance/direct-generation-unit2-attribution-v016-20261204/structured-unit2-006.json'
PIN = 'b23c1e4f7908087b00d142e2c203d0a0c49d1e283daa865f73cef3ce28ab22cd'


def execute():
    budget = FinalBudget(DIRECTORY / 'budget.sqlite')
    before = budget.status()
    if (sha(FAILURE) != PIN or before['new_attempts'] != 103
            or before['settled_attempts'] != 102
            or before['accounted_cny'] != 7.893706):
        raise ValueError('AUDITED_BUDGET_STATE_CHANGED')
    DEST.mkdir(mode=0o700, exist_ok=False)
    with budget.connect() as source, sqlite3.connect(DEST / 'ledger-before.sqlite') as backup:
        source.backup(backup)
    write(DEST / 'start.json', {'before': before, 'failure_sha256': PIN,
        'ledger_backup_sha256': sha(DEST / 'ledger-before.sqlite'),
        'runner_sha256': sha(ROOT / 'scripts/close_holdout_unknown_usage.py')})
    receipt = budget.close_unknown_at_full_reservation(103, expected_reserved=171060,
        evidence_path=FAILURE, evidence_sha256=PIN,
        reason='第103笔对应第三单元后继第6请求，APIConnectionError且没有HTTP用量；保留全额预留为保守费用，不退款、不伪造token，原STOP不变。')
    after = budget.status()
    if before['accounted_cny'] != after['accounted_cny'] or sha(FAILURE) != PIN:
        raise ValueError('CLOSURE_BALANCE_OR_EVIDENCE_CHANGED')
    write(DEST / 'report.json', {'before': before, 'after': after, 'receipt': receipt,
        'model_requests': 0, 'actual_invoice_verified': False})
    return after


if __name__ == '__main__':
    print(execute())
