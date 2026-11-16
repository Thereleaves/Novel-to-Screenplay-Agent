"""Fixed-fixture structural oracle, not general narrative/quality approval."""
from scripts.check_capacity_200k import fresh_session


def review(snapshot: dict) -> dict:
    candidate = snapshot.get("candidate")
    if (snapshot["status"] != "WAITING_REVIEW" or not candidate
            or candidate["pending_review_ids"] or candidate["structure_review_snapshot"]):
        raise ValueError("UNRESOLVED_REVIEW")
    index = snapshot["analysis_units"]["current_unit_index"]
    initial = fresh_session()
    unit = initial.snapshot()["analysis_units"]["units"][index]
    spans = [s for s in initial.checkpoint()["payload"]["spans"] if s["id"] in unit["source_span_ids"]]
    story = candidate["story_structure"]
    expected_character = "char:capacity-200k:0001"
    if (len(story["characters"]) != 1 or story["characters"][0]["id"] != expected_character
            or story["characters"][0]["canonical_name"] != "苏晚"):
        raise ValueError("CHARACTER_ORACLE_MISMATCH")
    if len(story["scenes"]) != 1:
        raise ValueError("FIXED_ROOM_SCENE_COUNT_MISMATCH")
    scene = story["scenes"][0]
    if (scene["source_span_ids"] != unit["source_span_ids"]
            or scene["location"] != f"第{index + 1}号登记室" or scene["time_of_day"] != "DAY"
            or scene["cast_ids"] != [expected_character]):
        raise ValueError("SOURCE_OR_METADATA_MISMATCH")
    expected_spans = [s["id"] for s in spans if '苏晚说：“我记住了。”' in s["normalized_text"]]
    lines = story["dialogues"]
    if (len(lines) != 1 or len(expected_spans) != 1 or lines[0]["text"] != "我记住了。"
            or lines[0]["speaker_id"] != expected_character or lines[0]["source_span_ids"] != expected_spans
            or lines[0]["cue_before"] != "苏晚说："):
        raise ValueError("DIALOGUE_ORACLE_MISMATCH")
    return {"status": "PASS_FIXED_FIXTURE_STRUCTURE_ONLY", "unit": index + 1,
            "fingerprint": snapshot["fingerprint"], "source_span_count": len(spans),
            "reviewer": "agent-engineering-oracle-not-human-signoff",
            "semantic_quality_verified": False,
            "decisions": {expected_character: expected_character if index else None}}
