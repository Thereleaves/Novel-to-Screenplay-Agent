"""Offline provenance/content guards, not a model literary-quality assessment."""
import hashlib
import json
import re
from pathlib import Path

from packages.infra.parsing import parse_text

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "notes/fixtures/literary/kong_yiji_hui_20261126"


def test_literary_excerpt_is_frozen_and_importable():
    raw = BASE.with_suffix(".txt").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == "d8d1a1f59a960d34273db1a6d20e2af02367b8f75db19ee19b8f3e3396844e96"
    document = parse_text(raw.decode(), filename=BASE.with_suffix(".txt").name)
    assert len(document.chapters) == 1 and len(document.spans) == 1
    assert document.text == raw.decode().strip()
    assert len(document.text) >= 300


def test_oracle_quotes_thoughts_and_events_match_source():
    source = BASE.with_suffix(".txt").read_text()
    oracle = json.loads(BASE.with_suffix(".expected.json").read_text())
    quotes = re.findall(r"『([^』]+)』", source)
    assert quotes == [d["text"] for d in oracle["dialogues"]]
    assert len(quotes) == 5
    assert [d["speaker"] for d in oracle["dialogues"]] == ["孔乙己", "孔乙己", "孔乙己", "我", "孔乙己"]
    for thought in oracle["non_spoken_thoughts"]:
        assert source.count(thought) == 1
        assert all(thought not in quote for quote in quotes)
    positions = []
    for anchor in oracle["ordered_anchors"]:
        assert source.count(anchor) == 1
        positions.append(source.index(anchor))
    assert positions == sorted(positions)
    assert oracle["provenance"]["ai_authored_source"] is False
    assert oracle["quality_policy"]["no_expected_numeric_score"] is True
