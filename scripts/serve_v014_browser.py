"""One-shot v0.1.14 full generation browser trial, continuing the settled ledger."""
import argparse
import json

from packages.agent.screenplay_content import CONTENT_CONTRACT
from packages.prompts.screenplay_generate_v0_1 import PROMPT_VERSION
from scripts.run_capacity_200k import SettledBudget
from scripts.serve_budgeted_browser import ROOT, preflight, serve_trial
from scripts.serve_replay_readback import frozen_files

OUTPUT = ROOT / "data/real_acceptance/borrowed-v014-browser-20261117"
REPORT = ROOT / "notes/reviews/A_REGISTERED_RECIPIENT_RETEST_2026-11-17.json"
MAX_ATTEMPTS = 162


def prepare(*, check_runtime=True):
    report = json.loads(REPORT.read_text("utf-8"))
    prior, _ = frozen_files(ROOT, report)
    session, _, _, decision, expected = preflight()
    if check_runtime and (PROMPT_VERSION != "v0.1.14"
            or CONTENT_CONTRACT != "screenplay-content-v5-registered-recipient-alias"):
        raise ValueError("V014_RUNTIME_REQUIRED")
    ledger = prior / "currency.sqlite"
    if ROOT / report["budget"]["active_ledger"] != ledger:
        raise ValueError("LATEST_LEDGER_REQUIRED")
    before = SettledBudget(ledger).status()
    if (before["accounted_cny"] != 4.586386 or before["new_attempts"] != 154
            or before["settled_attempts"] != 154):
        raise ValueError("LATEST_SETTLED_BALANCE_REQUIRED")
    return session, ledger, before, decision, expected


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    serve_trial(prepare=prepare, output=OUTPUT, max_attempts=MAX_ATTEMPTS,
                execute=parser.parse_args().execute, pricing_checked="2026-11-17", parent_report=REPORT)
