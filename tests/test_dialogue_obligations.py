"""Synthetic observations test boundaries, not model accuracy or story quality."""
import json
from copy import deepcopy

import pytest

from packages.agent import dialogue_obligations as audit
from packages.agent import dialogue_pairwise_source as prior
from packages.agent.human_dialogue_review import digest
from scripts import inspect_dialogue_obligations as cli
from scripts.dialogue_human_review import write_json
from scripts.inspect_dialogue_changes import development_cases
from scripts.prepare_dialogue_v2_review import file_sha256


@pytest.fixture
def pair():
    return next(p for p in development_cases() if p["case_id"] == "delegated_message/delegation_omitted")


def requirement(check="delegated_message", status="REQUIRED"):
    return {"requirements": [{"check": c, "requirement": status if c == check else "NOT_REQUIRED",
        "claim": "SYNTHETIC source claim", "reason": "SYNTHETIC source reason",
        "source_evidence_ids": ["S0001"] if c == check and status == "REQUIRED" else []}
        for c in sorted(audit.CHECKS)]}


def observation(candidate, delegation="REPORT_ONLY", repetition="SINGLE_UTTERANCE"):
    text = audit.candidate_payload(candidate)["lines"][0]["text"]
    return {"observations": [{"check": check, "observation": status, "claim": "SYNTHETIC candidate claim",
        "reason": "SYNTHETIC candidate reason", "evidence": [{"line_id": "L0001", "start": 0,
        "end": len(text), "quote": text}]} for check, status in (
            ("delegated_message", delegation), ("narrative_repetition", repetition))]}


def comparison(pair, *, status="REPORT_ONLY", need="REQUIRED"):
    a, b = pair["original"], pair["proposed"]
    return audit.compare_records(audit.build_requirements(requirement(status=need), a),
        audit.build_observations(observation(a, "DELEGATION_EXPRESSED"), a),
        audit.build_observations(observation(b, status), b), a, b)


@pytest.mark.parametrize("field", ["source_context", "character_context", "adaptation_rules", "artifact_id",
                                    "scene_id", "run_id", "unassessable_dimensions"])
def test_candidate_request_cannot_see_source_or_shared_metadata(pair, field):
    before = audit.messages_for_candidate(pair["proposed"])
    changed = deepcopy(pair["proposed"])
    changed[field] = ["naturalness"] if field == "unassessable_dimensions" else "UNIQUE_SOURCE_SECRET"
    assert audit.messages_for_candidate(changed) == before
    assert "UNIQUE_SOURCE_SECRET" not in json.dumps(before)
    payload = json.loads(before[-1]["content"])
    assert set(payload) == {"lines", "evaluation_scope"}
    assert payload["lines"][0]["line_id"] == "L0001" and payload["lines"][0]["speaker"] == "P1"
    assert pair["proposed"]["lines"][0]["text"] == payload["lines"][0]["text"]


def test_speaker_and_line_metadata_anonymized_without_losing_order(pair):
    candidate = deepcopy(pair["proposed"])
    expected = audit.candidate_payload(candidate)
    for n, line in enumerate(candidate["lines"]):
        line["line_id"] = f"SOURCE_LEAK_{n}"
        line["speaker_id"] = f"SOURCE_ACTOR_{n}"
    assert audit.candidate_payload(candidate) == expected
    candidate["lines"][1]["speaker_id"] = candidate["lines"][0]["speaker_id"]
    assert audit.candidate_payload(candidate)["lines"][1]["speaker"] == "P1"


def test_source_request_does_not_receive_candidate_or_prior_verdicts(pair):
    expected = audit.messages_for_source(pair["original"])
    changed = deepcopy(pair["original"])
    changed["lines"][0]["text"] = "UNIQUE_CANDIDATE_MARKER"
    assert audit.messages_for_source(changed) == expected
    assert set(json.loads(expected[-1]["content"])) == {"source_bank", "adaptation_rules", "evaluation_scope"}
    assert "UNIQUE_CANDIDATE_MARKER" not in json.dumps(expected)


@pytest.mark.parametrize("status,blocked", [("REPORT_ONLY", True), ("DELEGATION_DENIED", True),
    ("NOT_OBSERVED", True), ("UNCERTAIN", False), ("DELEGATION_EXPRESSED", False)])
def test_observations_are_not_rewritten_or_auto_accepted(pair, status, blocked):
    result = comparison(pair, status=status)
    assert (result["outcomes"]["proposed"]["status"] == "BLOCKED") is blocked
    assert result["observations"]["proposed"]["wire_response"]["observations"][0]["observation"] == status
    assert result["decision"] == "KEEP_ORIGINAL" and not result["automatic_publication_allowed"]
    assert not result["semantic_fidelity_certified"] and not result["quality_improvement_established"]
    assert not result["applied"] and not result["published"]


@pytest.mark.parametrize("need", ["NOT_REQUIRED", "UNCERTAIN"])
def test_absence_does_not_block_when_requirement_unestablished(pair, need):
    assert comparison(pair, need=need)["outcomes"]["proposed"]["status"] == "REVIEW_REQUIRED_NOT_ACCEPTED"


@pytest.mark.parametrize("status,blocked", [("REPORT_ONLY", False), ("NOT_OBSERVED", False),
                                          ("DELEGATION_DENIED", True)])
def test_excerpt_absence_not_whole_scene_omission(pair, status, blocked):
    for origin in ("original", "proposed"):
        pair[origin]["evaluation_scope"] = "EXCERPT"
    assert (comparison(pair, status=status)["outcomes"]["proposed"]["status"] == "BLOCKED") is blocked


@pytest.mark.parametrize("mutation", ["unknown", "duplicate", "missing_evidence", "duplicate_check", "extra", "blank"])
def test_source_requirement_rejects_invalid_inputs(pair, mutation):
    raw = requirement()
    if mutation == "unknown":
        raw["requirements"][0]["source_evidence_ids"] = ["L0001"]
    elif mutation == "duplicate":
        raw["requirements"][0]["source_evidence_ids"] *= 2
    elif mutation == "missing_evidence":
        raw["requirements"][0]["source_evidence_ids"] = []
    elif mutation == "duplicate_check":
        raw["requirements"][1] = deepcopy(raw["requirements"][0])
    elif mutation == "extra":
        raw["verdict"] = "PASS"
    else:
        raw["requirements"][0]["reason"] = "无。"
    snapshot = deepcopy(raw)
    with pytest.raises(ValueError):
        audit.build_requirements(raw, pair["original"])
    assert raw == snapshot


@pytest.mark.parametrize("mutation", ["source_id", "quote", "start", "end", "bool_offset", "duplicate_span",
    "duplicate_check", "wrong_type", "extra", "blank", "no_evidence"])
def test_candidate_evidence_strictly_bound(pair, mutation):
    raw = observation(pair["proposed"])
    span = raw["observations"][0]["evidence"][0]
    if mutation == "source_id":
        span["line_id"] = "S0001"
    elif mutation == "quote":
        span["quote"] = "invented source clause"
    elif mutation == "start":
        span["start"] = 1
    elif mutation == "end":
        span["end"] += 1
    elif mutation == "bool_offset":
        span["start"] = False
    elif mutation == "duplicate_span":
        raw["observations"][0]["evidence"].append(deepcopy(span))
    elif mutation == "duplicate_check":
        raw["observations"][1] = deepcopy(raw["observations"][0])
    elif mutation == "wrong_type":
        raw["observations"][0]["observation"] = "REPEATED_UTTERANCE"
    elif mutation == "extra":
        raw["source_evidence_ids"] = ["S0001"]
    elif mutation == "blank":
        raw["observations"][0]["reason"] = "-"
    else:
        raw["observations"][0]["evidence"] = []
    with pytest.raises(ValueError):
        audit.build_observations(raw, pair["proposed"])


@pytest.mark.parametrize("spans,valid", [([(0, 2), (2, 4)], True), ([(0, 4)], False),
    ([(0, 3), (2, 4)], False), ([(0, 2), (0, 2)], False)])
def test_repetition_requires_distinct_exact_occurrences(pair, spans, valid):
    candidate = deepcopy(pair["proposed"])
    candidate["lines"][0]["text"] = "😀。😀。"
    raw = observation(candidate, repetition="REPEATED_UTTERANCE")
    raw["observations"][1]["evidence"] = [{"line_id": "L0001", "start": a, "end": b,
        "quote": candidate["lines"][0]["text"][a:b]} for a, b in spans]
    if valid:
        assert audit.build_observations(raw, candidate)["wire_response"] == raw
    else:
        with pytest.raises(ValueError):
            audit.build_observations(raw, candidate)


@pytest.mark.parametrize("field", ["source", "candidate", "raw", "certified"])
def test_replay_rejects_modified_binding(pair, field):
    a, b = pair["original"], pair["proposed"]
    src = audit.build_requirements(requirement(), a)
    left = audit.build_observations(observation(a), a)
    right = audit.build_observations(observation(b), b)
    if field == "source":
        src["input_sha256"] = "0" * 64
    elif field == "candidate":
        b["lines"][0]["text"] += "changed"
    elif field == "raw":
        right["wire_response"]["observations"][0]["claim"] = "changed"
    else:
        right["semantic_support_certified"] = True
    with pytest.raises(ValueError):
        audit.compare_records(src, left, right, a, b)


def test_preflight_default_has_no_execution_or_credentials(monkeypatch, capsys):
    monkeypatch.setattr(cli.sys, "argv", ["command"])
    assert cli.main() == 0
    result = json.loads(capsys.readouterr().out)
    assert result["model_calls"] == 0 and not result["writes"]
    assert result["isolated_model_validation"] == "NOT_RUN" and len(result["profiles"]) == 7
    assert all(len(p["inputs"]) == 3 for p in result["profiles"])
    monkeypatch.setattr(cli.sys, "argv", ["command", "--execute"])
    with pytest.raises(SystemExit):
        cli.main()


def test_inspection_retains_failed_wire_and_unattempted_task(pair, tmp_path, monkeypatch):
    # This fake exercises inspection bookkeeping, not actual judge performance.
    tasks = [{"case_id": pair["case_id"], "first": f} for f in ("original", "proposed")]
    frozen = {"pairs": [pair], "tasks": tasks, "rubric": {}}
    raw = {"synthetic": "unchanged rejected opinion"}
    write_json(tmp_path / "manifest.json", frozen)
    write_json(tmp_path / "result.json", {"results": [], "active_task": tasks[0]})
    write_json(tmp_path / "structured-01.json", {"task": tasks[0], "response": raw})
    monkeypatch.setattr(cli, "verify_saved", lambda directory: {"source_status": "FAILED_STOPPED"})
    def reject(*args, **kwargs):
        raise ValueError("SEMANTIC_CONSTRAINT_CONTRADICTION")
    monkeypatch.setattr(prior, "build_pairwise_report", reject)
    snapshot = {p.name: file_sha256(p) for p in tmp_path.iterdir()}
    inspected = cli.inspect_prior(tmp_path)
    assert inspected["responses"][0]["wire_sha256"] == digest(raw)
    assert inspected["responses"][0]["prior_validation"] == "SEMANTIC_CONSTRAINT_CONTRADICTION"
    assert inspected["responses"][0]["isolated_observation"] == "NOT_RUN"
    assert inspected["unattempted_tasks"] == [tasks[1]]
    assert {p.name: file_sha256(p) for p in tmp_path.iterdir()} == snapshot


@pytest.mark.parametrize("failure", ["none", "source", "candidate"])
async def test_three_fresh_contexts_and_failure_evidence_retained(pair, failure):
    calls, saved = [], []
    class Provider:
        async def generate_json(self, **kwargs):
            calls.append(kwargs)
            if len(calls) == 1:
                raw = requirement()
                if failure == "source":
                    raw["requirements"][0]["source_evidence_ids"] = ["L0001"]
            else:
                origin = "original" if len(calls) == 2 else "proposed"
                raw = observation(pair[origin])
                if failure == "candidate":
                    raw["observations"][0]["evidence"][0]["quote"] = "invented evidence"
            return kwargs["response_model"].model_validate(raw)
    if failure == "none":
        result = await audit.observe_pair(Provider(), pair["original"], pair["proposed"],
                                          persist=lambda k, v: saved.append((k, v)))
        assert result["decision"] == "KEEP_ORIGINAL"
    else:
        with pytest.raises(ValueError):
            await audit.observe_pair(Provider(), pair["original"], pair["proposed"],
                                     persist=lambda k, v: saved.append((k, v)))
    assert len(calls) == len(saved) == {"none": 3, "source": 1, "candidate": 2}[failure]
    for n, call in enumerate(calls):
        assert len(call["messages"]) == 2
        assert [m["role"] for m in call["messages"]] == ["system", "user"]
        payload = json.loads(call["messages"][-1]["content"])
        if n:
            assert set(payload) == {"lines", "evaluation_scope"}
            assert call["response_model"] is audit.RawObservations
        else:
            assert call["response_model"] is audit.RawRequirements
        assert saved[n][1]["input_sha256"] == digest(call["messages"])


async def test_pair_mismatch_fails_before_any_request(pair):
    pair["proposed"]["source_context"] = "unrelated story"
    class Provider:
        async def generate_json(self, **kwargs):
            pytest.fail("No request allowed before pair validation")
    with pytest.raises(ValueError, match="PAIR_CONTEXT_MISMATCH"):
        await audit.observe_pair(Provider(), pair["original"], pair["proposed"])
