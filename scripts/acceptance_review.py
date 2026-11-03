"""Explicit synthetic-author review exercise over production HTTP endpoints.

This is not a production automatic reviewer. The registered original fixture's
author choices must be fixed before analysis; never infer a speaker for real users.
"""

from __future__ import annotations

from copy import deepcopy


def assert_review_preserves_source(before: dict, after: dict, item: dict) -> None:
    """Allow only the three attribution decision fields to change, never evidence."""
    expected = deepcopy(before)
    matches = [line for line in expected["dialogues"] if line["id"] == item["line_id"]]
    if len(matches) != 1:
        raise ValueError("Review target must identify exactly one source line")
    matches[0].update(
        speaker_id=item["to_character_id"], speaker_type="CHARACTER", review_status="APPROVED",
    )
    if after != expected:
        raise ValueError("Review changed source content or unrelated structure fields")


def plan_synthetic_review(snapshot: dict, expected: dict) -> list[dict]:
    status = snapshot["run_status"]
    if status["phase"] != "REVIEW" or status["status"] != "WAITING_REVIEW":
        raise ValueError("Expected a real waiting-review snapshot")
    story = snapshot["structure"]
    if len(story["scenes"]) != 1:
        raise ValueError("Synthetic review supports one scene only")
    choices = expected.get("review_assignments", [])
    pending = [line for line in story["dialogues"] if line["review_status"] == "PENDING"]
    if not choices or len(choices) != len(pending):
        raise ValueError("Fixed author choices must exactly cover pending lines")
    plan = []
    for choice in choices:
        if choice.get("basis") != "SYNTHETIC_AUTHOR_CHOICE_NOT_SOURCE_INFERENCE":
            raise ValueError("Missing explicit synthetic-author choice provenance")
        lines = [line for line in pending if line["text"] == choice["text"]]
        targets = [c for c in story["characters"] if c["canonical_name"] == choice["to_speaker"]]
        if (len(lines) != 1 or len(targets) != 1
                or targets[0]["id"] not in story["scenes"][0]["cast_ids"]):
            raise ValueError("Ambiguous pending text or target character")
        line = lines[0]
        if line["speaker_type"] != "UNKNOWN" or line["speaker_id"] is not None:
            raise ValueError("This exercise requires genuinely unresolved UNKNOWN lines")
        plan.append({"line_id": line["id"], "to_character_id": targets[0]["id"]})
    if len({item["line_id"] for item in plan}) != len(pending):
        raise ValueError("Duplicate author choices do not cover pending lines")
    return plan


def exercise_review(client, run_id: str, expected: dict, *, apply: bool = False) -> dict:
    def checked(response, status=200):
        if response.status_code != status:
            raise ValueError(f"Unexpected review exercise HTTP status: {response.status_code}")
        return response.json()

    url = f"/api/runs/{run_id}"
    snapshot = checked(client.get(url + "/structure"))
    plan = plan_synthetic_review(snapshot, expected)  # Validate every choice before POSTs.
    before = checked(client.get(url + "/results"))
    assert before["screenplay"] is None and before["rolebooks"] == [] and before["validation"] is None
    blocked = checked(client.post(url + "/resume"), 409)
    assert blocked["detail"]["code"] == "REVIEWS_OUTSTANDING"
    first = plan[0]
    confirm = {
        "decision_id": f"decision:probe:{run_id}", "action": "CONFIRM",
        "expected_structure_artifact_id": snapshot["artifact_id"], "expected_speaker_id": None,
    }
    rejected = checked(client.post(url + f"/reviews/{first['line_id']}/accept", json=confirm), 422)
    assert rejected["detail"]["code"] == "UNKNOWN_SPEAKER_CONFIRM"
    assert checked(client.get(url + "/structure")) == snapshot
    assert checked(client.get(url + "/results")) == before
    report = {
        "scope": "SYNTHETIC_AUTHOR_CHOICE_NOT_SOURCE_INFERENCE; no human reviewer claim",
        "resume_blocked": blocked["detail"]["code"],
        "unknown_confirm_rejected": rejected["detail"]["code"],
        "probe_left_state_unchanged": True, "applied": [],
    }
    if apply:
        for item in plan:
            current = checked(client.get(url + "/structure"))
            request = {
                "decision_id": f"decision:synthetic-author:{run_id}:{item['line_id']}",
                "action": "REASSIGN_SPEAKER", "to_character_id": item["to_character_id"],
                "expected_structure_artifact_id": current["artifact_id"],
                "expected_speaker_id": None,
            }
            endpoint = url + f"/reviews/{item['line_id']}/accept"
            accepted = checked(client.post(endpoint, json=request))
            replayed = checked(client.post(endpoint, json=request))
            assert replayed == {**accepted, "replayed": True}
            conflict = checked(client.post(endpoint, json={
                **request, "action": "CONFIRM", "to_character_id": None,
            }), 409)
            assert conflict["detail"]["code"] == "DECISION_ID_CONFLICT"
            stale = checked(client.post(endpoint, json={
                **request, "decision_id": request["decision_id"] + ":stale",
            }), 409)
            assert stale["detail"]["code"] == "STALE_STRUCTURE_VERSION"
            reviewed = checked(client.get(url + "/structure"))
            assert_review_preserves_source(current["structure"], reviewed["structure"], item)
            report["applied"].append({
                **item, "decision_id": request["decision_id"],
                "structure_artifact_id": accepted["structure_artifact_id"],
                "receipt_replay_identical": True,
                "conflicting_decision_rejected": True, "stale_version_rejected": True,
                "source_and_unrelated_structure_preserved": True,
            })
    after = checked(client.get(url + "/results"))
    assert after["screenplay"] is None and after["rolebooks"] == [] and after["validation"] is None
    report["run_status"] = after["run_status"]
    report["status"] = after["run_status"]["status"]
    assert report["status"] == ("PENDING" if apply else "WAITING_REVIEW")
    return report
