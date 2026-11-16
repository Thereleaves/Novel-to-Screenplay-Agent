import pytest

from scripts.check_borrowed_identity import inputs, review


def sample(index=0):
    session, expected = inputs()
    snap = session.snapshot()
    snap["analysis_units"]["current_unit_index"] = index
    unit = snap["analysis_units"]["units"][index]
    names = ["许宁", "周岑", "陈岳" if index == 0 else "老陈"]
    ids = {name: f"c{i}" for i, name in enumerate(["许宁", "周岑", "陈岳"])}
    chars = [{"id": f"c{i}", "canonical_name": n, "aliases": []} for i, n in enumerate(names)]
    dialogues = [{"speaker_id": ids[d["speaker"]], "speaker_type": "CHARACTER", "review_status": "NOT_REQUIRED",
        "text": d["text"], "cue_before": d["cue"], "source_span_ids": d["spans"], "scene_id": "s1"}
        for d in expected if d["spans"][0] in unit["source_span_ids"]]
    snap.update(status="WAITING_REVIEW", candidate={"pending_review_ids": [], "structure_review_snapshot": None,
        "story_structure": {"characters": chars, "dialogues": dialogues, "scenes": [{"id": "s1",
            "source_span_ids": unit["source_span_ids"], "cast_ids": list(ids.values()),
            "location": None, "time_of_day": "UNKNOWN"}]}})
    if index:
        snap["accepted_structure"]["characters"] = [{"id": f"global{i}", "canonical_name": n}
            for i, n in enumerate(["许宁", "周岑", "陈岳"])]
    return snap, expected


def test_source_fixture_and_long_distance_alias():
    session, expected = inputs()
    spans = session.checkpoint()["payload"]["spans"]
    assert len(spans) == 62 and len(expected) == 15
    assert sum(len(s["normalized_text"]) for s in spans) == 6231
    assert len(session.snapshot()["analysis_units"]["units"]) == 3
    assert "老陈和陈岳是同一个人" in spans[1]["normalized_text"]
    assert all("陈岳" not in s["normalized_text"] for s in spans if s["chapter_index"] > 0)
    repeated = [d for d in expected if d["text"] == "先别动。"]
    assert len(repeated) == 2 and repeated[0]["spans"] != repeated[1]["spans"]


@pytest.mark.parametrize("index,count", [(0, 6), (1, 6), (2, 3)])
def test_explicit_identity_decisions_and_narrow_scope(index, count):
    snap, expected = sample(index)
    result = review(snap, expected)
    assert result["decisions"]["c2"] == ("global2" if index else None)
    assert result["dialogues_checked"] == count
    assert result["metadata_status"] == "OBSERVED_NOT_APPROVED"


@pytest.mark.parametrize("mutation", ["speaker", "text", "cue", "source", "pending", "unknown", "duplicate",
                                     "aliases", "coverage", "cast", "line_scene", "order"])
def test_strict_checks_reject_corruption(mutation):
    snap, expected = sample(1)
    story = snap["candidate"]["story_structure"]
    line = story["dialogues"][0]
    if mutation == "speaker":
        line["speaker_id"] = "c0"
    elif mutation == "text":
        line["text"] += "可以打开盒子。"
    elif mutation == "cue":
        line["cue_before"] = "陈岳对许宁说："
    elif mutation == "source":
        line["source_span_ids"] = expected[0]["spans"]
    elif mutation == "pending":
        snap["candidate"]["pending_review_ids"] = ["review"]
    elif mutation == "unknown":
        story["characters"][2]["canonical_name"] = "陈叔"
    elif mutation == "duplicate":
        story["characters"].append({"id": "extra", "canonical_name": "陈岳", "aliases": []})
    elif mutation == "aliases":
        story["characters"][2]["aliases"] = ["周岑"]
    elif mutation == "coverage":
        story["scenes"][0]["source_span_ids"] = []
    elif mutation == "cast":
        story["scenes"][0]["cast_ids"] = ["c0"]
    elif mutation == "line_scene":
        line["scene_id"] = "missing"
    else:
        story["dialogues"].reverse()
    with pytest.raises(ValueError):
        review(snap, expected)


def test_request_limit_before_http(tmp_path, monkeypatch):
    from scripts.run_borrowed_identity import LimitedBudget
    budget = LimitedBudget(tmp_path / "absent.sqlite")
    monkeypatch.setattr(budget, "status", lambda: {"new_attempts": 144})
    with pytest.raises(ValueError, match="TWELVE_REQUEST_LIMIT"):
        budget.reserve(model="deepseek-flash", messages=[], response_format=None)
    assert not budget.path.exists()
