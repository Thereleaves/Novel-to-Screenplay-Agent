"""Offline new-story preflight. No provider, server, database creation or writes."""
import argparse
import hashlib
import json
import re

from packages.agent.chapter_analysis import ChapterAnalysisSession
from packages.agent.state import AgentState
from packages.infra.parsing import parse_text
from scripts.run_capacity_200k import SettledBudget
from scripts.serve_replay_readback import ROOT, frozen_files

SOURCE = ROOT / "notes/fixtures/original/fresh_archive_20261117.txt"
ORACLE = SOURCE.with_suffix(".expected.json")


def check_fixture():
    text = SOURCE.read_text("utf-8")
    oracle = json.loads(ORACLE.read_text("utf-8"))
    document = parse_text(text, filename=SOURCE.name)
    spans = document.spans
    quoted = [(s.chapter_index, s.paragraph_index, quote) for s in spans
              for quote in re.findall(r"“([^”]+)”", s.normalized_text)]
    expected = []
    for row in oracle["dialogues"]:
        matches = [s for s in spans if s.chapter_index == row["chapter"]
                   and s.normalized_text == row["cue"] + "“" + row["text"] + "”"]
        if len(matches) != 1 or row["speaker"] not in oracle["characters"]:
            raise ValueError("DIALOGUE_SOURCE_ORACLE_MISMATCH")
        expected.append((matches[0].chapter_index, matches[0].paragraph_index, row["text"]))
    if quoted != expected or len(quoted) != 15:
        raise ValueError("DIALOGUE_ORDER_OR_COUNT_MISMATCH")
    repeats = sum(quote == "先别封。" for _, _, quote in quoted)
    if repeats != 3:
        raise ValueError("REPEATED_DIALOGUE_EVENTS_REQUIRED")
    if {s.chapter_index for s in spans} != set(range(oracle["chapters"])):
        raise ValueError("CHAPTER_BOUNDARY_MISMATCH")
    if text.count(oracle["identity"]["quote"]) != 1:
        raise ValueError("EXPLICIT_IDENTITY_EVIDENCE_REQUIRED")
    positions = {}
    for event in oracle["events"]:
        if text.count(event["literal"]) != 1 or event["id"] in positions:
            raise ValueError("EVENT_ANCHOR_MISMATCH")
        positions[event["id"]] = text.index(event["literal"])
    if any(positions[left] >= positions[right] for left, right in oracle["event_order"]):
        raise ValueError("EVENT_ORDER_MISMATCH")
    for setting in oracle["settings"]:
        if sum(setting["evidence"] in s.normalized_text for s in spans
               if s.chapter_index == setting["chapter"]) != 1:
            raise ValueError("SETTING_EVIDENCE_MISMATCH")
    session = ChapterAnalysisSession(spans, state=AgentState(project_id="fresh-archive",
        run_id="run:fresh-archive:20261117", source_artifact_id=f"experimental-source:{document.source_hash}"),
        max_chapter_chars=6000, split_long_chapters=True)
    snapshot = session.snapshot()
    if (snapshot["accepted_chapters"] != 0 or snapshot["candidate"] is not None
            or session.generation_result() is not None or snapshot["chapter_count"] != 3):
        raise ValueError("FRESH_UNANALYZED_SOURCE_REQUIRED")
    return {"status": "FRESH_SOURCE_PREFLIGHT_PASSED_NOT_MODEL_ACCEPTANCE", "model_calls": 0, "writes": False,
        "source_sha256": snapshot["source_sha256"], "characters_including_whitespace": len(text),
        "chapters": snapshot["chapter_count"], "analysis_units": len(snapshot["analysis_units"]["units"]),
        "source_spans": len(spans), "dialogue_events": len(quoted), "repeated_line_events": repeats,
        "event_anchors": len(positions), "event_order_edges": len(oracle["event_order"]),
        "frozen_sha256": {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in (SOURCE, ORACLE)},
        "live_trial_executed": False}


def budget_preflight():
    report = json.loads((ROOT / "notes/reviews/A_V015_BROWSER_ACCEPTANCE_2026-11-17.json").read_text("utf-8"))
    directory, _ = frozen_files(ROOT, report)
    ledger = directory / "currency.sqlite"
    if ROOT / report["budget"]["active_ledger"] != ledger:
        raise ValueError("LATEST_LEDGER_REQUIRED")
    before = SettledBudget(ledger).status()
    if (before["accounted_cny"] != 4.901308 or before["new_attempts"] != 164
            or before["settled_attempts"] != 164):
        raise ValueError("LATEST_SETTLED_BALANCE_REQUIRED")
    return {**before, "remaining_cny": 5.098692,
        "ledger": str(ledger.relative_to(ROOT)), "ledger_sha256": hashlib.sha256(ledger.read_bytes()).hexdigest()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--with-budget", action="store_true", help="Also check the existing private cumulative ledger read-only")
    args = parser.parse_args()
    result = check_fixture()
    if args.with_budget:
        result["budget"] = budget_preflight()
    print(json.dumps(result, ensure_ascii=False, indent=2))
