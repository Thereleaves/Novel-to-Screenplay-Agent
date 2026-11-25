"""Fixed v0.1.15 five-scene browser successor after the speaker-alias repair."""
import argparse
import hashlib
import json

from packages.agent.screenplay_content import CONTENT_CONTRACT
from packages.prompts.screenplay_generate_v0_1 import PROMPT_VERSION
from scripts.run_capacity_200k import SettledBudget
from scripts.serve_budgeted_browser import ROOT, preflight, serve_trial
from scripts.serve_replay_readback import frozen_files

OUTPUT = ROOT / "data/real_acceptance/borrowed-v015-browser-20261117"
REPORT = ROOT / "notes/reviews/A_V014_BROWSER_ACCEPTANCE_2026-11-17.json"
MAX_ATTEMPTS = 167


def prepare(*, check_runtime=True):
    report = json.loads(REPORT.read_text("utf-8"))
    prior, files = frozen_files(ROOT, report)
    manifest = files["browser-receipt.json"]["exports"]
    expected = {"candidate.json", "screenplay.docx", "rolebook-1.docx", "rolebook-2.docx", "rolebook-3.docx"}
    if len(manifest) != len(expected) or {row["file"] for row in manifest} != expected:
        raise ValueError("FROZEN_EXPORT_MANIFEST_CHANGED")
    for row in manifest:
        if hashlib.sha256((prior / "exports" / row["file"]).read_bytes()).hexdigest() != row["sha256"]:
            raise ValueError("FROZEN_EXPORT_CHANGED")
    session, _, _, decision, structure = preflight()
    if check_runtime and (PROMPT_VERSION != "v0.1.15"
            or CONTENT_CONTRACT != "screenplay-content-v6-registered-participant-alias"):
        raise ValueError("V015_RUNTIME_REQUIRED")
    ledger = prior / "currency.sqlite"
    if ROOT / report["budget"]["active_ledger"] != ledger:
        raise ValueError("LATEST_LEDGER_REQUIRED")
    before = SettledBudget(ledger).status()
    if (before["accounted_cny"] != 4.745868 or before["new_attempts"] != 159
            or before["settled_attempts"] != 159):
        raise ValueError("LATEST_SETTLED_BALANCE_REQUIRED")
    return session, ledger, before, decision, structure


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    serve_trial(prepare=prepare, output=OUTPUT, max_attempts=MAX_ATTEMPTS,
                execute=parser.parse_args().execute, pricing_checked="2026-11-17", parent_report=REPORT)
