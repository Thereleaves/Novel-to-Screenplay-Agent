"""Explicit authored-fixture structure decisions over production HTTP endpoints.

Never infer choices for user documents or rewrite raw Provider candidates.
Acceptance and continuation are separate commands; this helper must not call a model.
"""
from __future__ import annotations

from copy import deepcopy


def plan_structure_review(snapshot: dict, expected: dict) -> list[dict]:
    policy = expected.get("structure_review", {})
    if policy.get("basis") != "SYNTHETIC_AUTHOR_CHOICE_NOT_SOURCE_INFERENCE":
        raise ValueError("Explicit frozen author policy required")
    status = snapshot["run_status"]
    if (status["phase"], status["task"], status["status"]) != (
        "REVIEW", "EXTRACT_STRUCTURE", "WAITING_REVIEW",
    ):
        raise ValueError("Real structure review was not triggered")
    core = snapshot["structure"]
    if (sorted(c["canonical_name"] for c in core["characters"]) != sorted(expected["characters"])
            or len(core["scenes"]) != expected["scene_count"]
            or any(s["location"] != expected["location"]
                   or s["time_of_day"] != expected["time_of_day"] for s in core["scenes"])
            or core["dialogues"]):
        raise ValueError("Unreviewed core does not match the frozen fixture")
    unresolved = snapshot["unresolved"]
    if policy.get("kind") == "alias":
        if not unresolved or any(item["kind"] != "ALIAS_CONFLICT"
                                 or item["mention"] != policy["alias"] for item in unresolved):
            raise ValueError("Unexpected entity or alias conflict; no decisions applied")
        targets = [c for c in core["characters"] if c["canonical_name"] == policy["target"]]
        if len(targets) != 1:
            raise ValueError("Author alias target must identify one existing character")
        return [{"action": "RESOLVE_ALIAS", "alias": policy["alias"],
                 "target_character_id": targets[0]["id"]}]
    if policy.get("kind") == "low_confidence":
        if unresolved or not snapshot["pending_review_ids"]:
            raise ValueError("Only actual low-confidence items can be acknowledged")
        raw = snapshot["snapshot"]["raw"]
        low_count = sum(item["confidence"] < 0.7 for item in [*raw["characters"], *raw["scenes"]])
        if low_count != len(snapshot["pending_review_ids"]):
            raise ValueError("Pending items do not match low-confidence candidates")
        return [{"action": "CONFIRM", "review_id": rid} for rid in snapshot["pending_review_ids"]]
    raise ValueError("Unsupported author review policy")


def exercise_structure_review(client, run_id: str, expected: dict) -> dict:
    def checked(response, status=200):
        if response.status_code != status:
            raise ValueError(f"Unexpected structure-review HTTP status {response.status_code}")
        return response.json()

    base = f"/api/runs/{run_id}"
    route = base + "/structure-review"
    before = checked(client.get(route))
    decisions = plan_structure_review(before, expected)  # All policy checks before writes.
    results = checked(client.get(base + "/results"))
    assert results["screenplay"] is None and not results["rolebooks"] and results["validation"] is None
    def version(value):
        return {"expected_artifact_id": value["artifact_id"],
                "expected_fingerprint": value["fingerprint"]}
    assert client.post(base + "/resume").status_code == 409
    blocked = checked(client.post(route + "/continue", json=version(before)), 409)
    assert blocked["detail"]["code"] == "STRUCTURE_REVIEWS_OUTSTANDING"
    assert checked(client.get(route)) == before
    receipts = []
    for index, decision in enumerate(decisions):
        current = checked(client.get(route))
        body = {**decision, **version(current), "decision_id": f"structure-author:{run_id}:{index}"}
        accepted = checked(client.post(route + "/accept", json=body))
        assert checked(client.post(route + "/accept", json=body)) == {**accepted, "replayed": True}
        conflict = checked(client.post(route + "/accept", json={**body,
            "expected_fingerprint": "different"}), 409)
        assert conflict["detail"]["code"] == "DECISION_ID_CONFLICT"
        stale = checked(client.post(route + "/accept", json={**body,
            "decision_id": body["decision_id"] + ":stale"}), 409)
        assert stale["detail"]["code"] == "STRUCTURE_REVIEW_STALE"
        assert checked(client.get(route)) == accepted
        # Original text, evidence and confidence must survive author acknowledgement.
        old = deepcopy(current["snapshot"])
        new = accepted["snapshot"]
        assert old["source_spans"] == new["source_spans"]
        assert old["raw"]["scenes"] == new["raw"]["scenes"]
        for a, b in zip(old["raw"]["characters"], new["raw"]["characters"], strict=True):
            assert {k: v for k, v in a.items() if k != "aliases"} == {
                k: v for k, v in b.items() if k != "aliases"}
        if decision["action"] == "CONFIRM":
            assert old["raw"] == new["raw"]
        receipts.append({"request": body, "response": accepted})
    after = checked(client.get(route))
    assert not after["pending_review_ids"] and not after["unresolved"]
    assert after["run_status"]["status"] == "PENDING"
    assert after["run_status"]["task"] == "EXTRACT_STRUCTURE"
    assert client.post(base + "/resume").status_code == 409
    remaining = checked(client.get(base + "/results"))
    assert remaining["screenplay"] is None and not remaining["rolebooks"] and remaining["validation"] is None
    return {"scope": "SYNTHETIC_AUTHOR_CHOICE_NOT_SOURCE_INFERENCE", "status": "PENDING",
            "continue_blocked_before_review": True, "resume_blocked_until_attribution": True,
            "source_and_confidence_preserved": True, "replay_conflict_stale_checked": True,
            "receipts": receipts}
