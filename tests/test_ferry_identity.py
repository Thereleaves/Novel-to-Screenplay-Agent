import re

import pytest

from scripts.check_ferry_identity import fresh_session, review


def sample(index=0):
    session = fresh_session()
    snapshot = session.snapshot()
    spans = session.checkpoint()["payload"]["spans"]
    snapshot["analysis_units"]["current_unit_index"] = index
    unit = snapshot["analysis_units"]["units"][index]
    names = ["林舟", "顾岚", "陈叔" if index == 0 else "老陈", "孟遥"]
    chars = [{"id": f"c{i}", "canonical_name": name, "aliases": []} for i, name in enumerate(names)]
    lines = []
    for span in spans:
        if span["id"] not in unit["source_span_ids"]:
            continue
        match = re.fullmatch(r"(.+)对(.+)说：“([^”]+)”", span["normalized_text"])
        if match:
            speaker, recipient, text = match.groups()
            lines.append({"speaker_id": chars[names.index(speaker)]["id"], "text": text,
                "cue_before": f"{speaker}对{recipient}说：", "source_span_ids": [span["id"]], "scene_id": "s1"})
    snapshot.update(status="WAITING_REVIEW", candidate={"pending_review_ids": [],
        "structure_review_snapshot": None, "story_structure": {"characters": chars,
            "scenes": [{"id": "s1", "source_span_ids": unit["source_span_ids"],
                "location": ["渡口候船室", "渡口值班室", "候船室门外雨棚"][index],
                "time_of_day": ["DUSK", "NIGHT", "NIGHT"][index], "cast_ids": [c["id"] for c in chars]}],
            "dialogues": lines}})
    if index:
        snapshot["accepted_structure"]["characters"] = [
            {"id": f"global{i}", "canonical_name": name} for i, name in enumerate(["林舟", "顾岚", "陈叔", "孟遥"])]
    return snapshot, spans


@pytest.mark.parametrize("index", [0, 1, 2])
def test_fixed_identity_decisions(index):
    snapshot, spans = sample(index)
    result = review(snapshot, spans, with_dialogue=True)
    assert result["decisions"]["c2"] == ("global2" if index else None)
    assert len(result["expected_dialogues"]) == 4


@pytest.mark.parametrize("mutation", ["speaker", "cue", "source", "duplicate", "alias", "pending", "scene", "missing"])
def test_oracle_stops_on_unsafe_candidate(mutation):
    snapshot, spans = sample(1)
    story = snapshot["candidate"]["story_structure"]
    if mutation == "speaker":
        story["dialogues"][0]["speaker_id"] = "c0"
    elif mutation == "cue":
        story["dialogues"][0]["cue_before"] = "陈叔对孟遥说："
    elif mutation == "source":
        story["dialogues"][0]["source_span_ids"] = [spans[0]["id"]]
    elif mutation == "duplicate":
        story["characters"].append({"id": "extra", "canonical_name": "陈叔", "aliases": []})
    elif mutation == "alias":
        story["characters"][2]["aliases"] = ["林舟"]
    elif mutation == "pending":
        snapshot["candidate"]["pending_review_ids"] = ["unresolved"]
    elif mutation == "scene":
        story["scenes"][0]["time_of_day"] = "DAY"
    else:
        story["dialogues"].pop()
    with pytest.raises(ValueError):
        review(snapshot, spans, with_dialogue=True)


def test_alias_definition_precedes_later_chapters():
    session = fresh_session()
    spans = session.checkpoint()["payload"]["spans"]
    assert len(session.snapshot()["analysis_units"]["units"]) == 3
    assert len(spans) == 27
    assert "这两个称呼指的是同一个检票员" in spans[1]["normalized_text"]
    assert all("陈叔" not in s["normalized_text"] for s in spans if s["chapter_index"] > 0)


def test_request_cap_precedes_http(tmp_path, monkeypatch):
    from scripts.run_ferry_identity import LimitedBudget
    budget = LimitedBudget(tmp_path / "absent.sqlite")
    monkeypatch.setattr(budget, "status", lambda: {"new_attempts": 138})
    with pytest.raises(ValueError, match="TWELVE_REQUEST_LIMIT"):
        budget.reserve(model="deepseek-flash", messages=[], response_format=None)
    assert not budget.path.exists()
