"""All completed ratings in these tests are synthetic, not human evidence."""
import json
import os
import subprocess
import sys
import zipfile
from copy import deepcopy

import pytest

from packages.agent.dialogue_quality import (
    PROMPT_VERSION,
    RawQualityAssessment,
    build_quality_report,
)
from packages.agent.human_dialogue_review import (
    REVIEWERS,
    THREE_REVIEWER_PROTOCOL,
    THREE_REVIEWERS,
    digest,
    packets,
    summarize,
    validate_response,
    validate_study,
)
from scripts.dialogue_human_review import pilot_study, prepare, render_packet


@pytest.fixture
async def study():
    return await pilot_study()


def synthetic_response(packet):
    cases = []
    for case in packet["cases"]:
        variants = {}
        for label in ("A", "B"):
            line = case["variants"][label]["lines"][0]
            variants[label] = {
                "dimensions": {name: {"score": None if name in case["unassessable_dimensions"] else 3,
                                      "reason": "Synthetic test only"}
                               for name in packet["rubric"]["dimensions"]},
                "constraints": {name: {"result": "UNCERTAIN", "reason": "Synthetic test only"}
                                for name in packet["rubric"]["hard_constraints"]},
                "citations": [{"line_id": line["line_id"], "quote": line["text"]}],
            }
        cases.append({"item_id": case["item_id"], "variants": variants,
                      "preference": "TIE", "reason": "Synthetic test only"})
    return {"protocol": packet["protocol"], "packet_sha256": packet["packet_sha256"],
            "reviewer": packet["reviewer"], "reviewer_code": "TEST-" + packet["reviewer"],
            "human_confirmed": True, "prior_exposure": "YES", "cases": cases}


def test_packets_reproducible_counterbalanced_and_blinded(study):
    public, private = packets(study)
    assert packets(study) == (public, private)
    left, right = [private[r] for r in REVIEWERS]
    assert [v["pair_id"] for v in left.values()] == [v["pair_id"] for v in reversed(right.values())]
    for assignment in left.values():
        other = next(v for v in right.values() if v["pair_id"] == assignment["pair_id"])
        assert assignment["A"] == other["B"] and assignment["B"] == other["A"]
    for packet in public.values():
        text = json.dumps(packet)
        for secret in ("original_report", "proposed_report", "pair_id", "baseline", "changed",
                       "expected", "review_focus", "prompt_version", "input_sha256", "DRAFT_NOT_CALIBRATED"):
            assert secret not in text
        assert "original_dialogues" in text  # Source context must NOT be hidden.


async def test_seed_changes_packet_binding(study):
    value = study.model_dump()
    value["seed"] += 1
    other = await validate_study(value)
    assert packets(study)[0] != packets(other)[0]


@pytest.mark.parametrize("change", ["context", "duplicate_pair", "duplicate_scene", "partial_report"])
async def test_invalid_study_rejected(study, change):
    value = study.model_dump()
    if change == "context":
        value["pairs"][0]["proposed"]["source_context"] += "altered"
    elif change in {"duplicate_pair", "duplicate_scene"}:
        value["pairs"].append(deepcopy(value["pairs"][0]))
        if change == "duplicate_scene":
            value["pairs"][-1]["pair_id"] = "different"
    else:
        value["pairs"][0]["original_report"] = {}
    with pytest.raises(ValueError):
        await validate_study(value)


def test_empty_partial_and_complete_are_not_calibrated(study):
    public, _ = packets(study)
    responses = [synthetic_response(public[r]) for r in REVIEWERS]
    assert summarize(study, [])["status"] == "AWAITING_REVIEW"
    partial = summarize(study, responses[:1])
    assert partial["missing_reviewers"] == [REVIEWERS[1]]
    complete = summarize(study, responses)
    assert complete["status"] == "PILOT_COMPLETE_NEEDS_DISCUSSION"
    assert complete["scene_pairs"] == 3
    assert complete["real_model_pairs"] == 0
    assert complete["decision"] == "KEEP_ORIGINAL"
    assert complete["rubric_calibrated"] is False
    assert complete["quality_improvement_established"] is False
    assert complete["automatic_publication_allowed"] is False
    assert complete["model_human_comparisons"] == []  # No fabricated model scores for controls.
    assert complete["independence_verified"] is False


@pytest.mark.parametrize("change", ["hash", "slot", "missing_case", "duplicate_case", "variant",
    "dimension", "constraint", "quote", "line", "blank_reason", "unassessable", "not_human", "unknown_field"])
def test_invalid_response_rejected(study, change):
    packet = packets(study)[0][REVIEWERS[0]]
    value = synthetic_response(packet)
    variant = value["cases"][0]["variants"]["A"]
    if change == "hash":
        value["packet_sha256"] = "old"
    elif change == "slot":
        value["reviewer"] = REVIEWERS[1]
    elif change == "missing_case":
        value["cases"].pop()
    elif change == "duplicate_case":
        value["cases"][1] = deepcopy(value["cases"][0])
    elif change == "variant":
        value["cases"][0]["variants"].pop("B")
    elif change == "dimension":
        variant["dimensions"].pop("naturalness")
    elif change == "constraint":
        variant["constraints"].pop(next(iter(variant["constraints"])))
    elif change == "quote":
        variant["citations"][0]["quote"] = "fabricated citation"
    elif change == "line":
        variant["citations"][0]["line_id"] = "other-scene-line"
    elif change == "blank_reason":
        variant["dimensions"]["naturalness"]["reason"] = " \n "
    elif change == "unassessable":
        variant["dimensions"]["character_consistency"]["score"] = 3
    elif change == "not_human":
        value["human_confirmed"] = False
    else:
        value["automatic_publication_allowed"] = True
    with pytest.raises(ValueError):
        validate_response(packet, value)


@pytest.mark.parametrize("score", [True, False, "3", 2.5, 0, 6, float("nan")])
def test_scores_are_strict(study, score):
    packet = packets(study)[0][REVIEWERS[0]]
    response = synthetic_response(packet)
    response["cases"][0]["variants"]["A"]["dimensions"]["naturalness"]["score"] = score
    with pytest.raises(ValueError):
        validate_response(packet, response)


def test_duplicate_reviewers_and_same_person_rejected(study):
    public, _ = packets(study)
    responses = [synthetic_response(public[r]) for r in REVIEWERS]
    with pytest.raises(ValueError, match="DUPLICATE_REVIEWER"):
        summarize(study, [responses[0], responses[0]])
    responses[1]["reviewer_code"] = responses[0]["reviewer_code"].upper() + " "
    with pytest.raises(ValueError, match="DISTINCT_REVIEWER"):
        summarize(study, responses)


def test_disagreement_and_missingness_not_averaged(study):
    public, _ = packets(study)
    responses = [synthetic_response(public[r]) for r in REVIEWERS]
    response = responses[0]["cases"][0]
    response["variants"]["A"]["dimensions"]["naturalness"]["score"] = None
    response["variants"]["B"]["dimensions"]["naturalness"]["score"] = 5
    response["variants"]["B"]["constraints"]["说话人归属正确"]["result"] = "FAIL"
    response["preference"] = "A"
    summary = summarize(study, responses)
    assert len(summary["disagreements"]) == 4
    assert any(row.get("values") == [None, 3] for row in summary["disagreements"])


@pytest.mark.parametrize("reviewers", [2, 3])
async def test_model_comparison_validates_binding_and_keeps_uncertainty(study, reviewers):
    if reviewers == 3:
        study.protocol = THREE_REVIEWER_PROTOCOL
    pair = study.pairs[0]
    for origin in ("original", "proposed"):
        request = getattr(pair, origin)
        citations = [{"line_id": line.line_id, "quote": line.text} for line in request.lines]
        raw = {"dimensions": {d: {"score": None if d in request.unassessable_dimensions else 4,
                "reason": "Synthetic model opinion", "suggestion": "Do not apply", "evidence": citations}
                for d in study.rubric["dimensions"]},
               "constraints": {c: {"result": "PASS", "reason": "Synthetic model opinion", "evidence": citations}
                for c in study.rubric["hard_constraints"]}}
        setattr(pair, origin + "_report", build_quality_report(
            RawQualityAssessment.model_validate(raw), request, rubric=study.rubric,
            prompt_version=PROMPT_VERSION))
    study = await validate_study(study.model_dump())
    public, _ = packets(study)
    summary = summarize(study, [synthetic_response(packet) for packet in public.values()])
    assert summary["comparable_score_count"] == 8 * reviewers
    assert summary["uncomparable_score_count"] == 2 * reviewers
    assert len(summary["disagreements"]) == 10 * reviewers
    assert {row["difference_human_minus_model"] for row in summary["model_human_comparisons"]} == {None, -1}
    changed = study.model_dump()
    changed["pairs"][0]["original_report"]["input_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="MISMATCH"):
        await validate_study(changed)


def test_prepare_zip_only_public_and_no_overwrite(study, tmp_path):
    directory = tmp_path / "pilot"
    assert prepare(directory, study)["status"] == "AWAITING_REVIEW"
    original = (directory / "organizer-private.json").read_bytes()
    for reviewer in REVIEWERS:
        with zipfile.ZipFile(directory / f"{reviewer}.zip") as archive:
            assert set(archive.namelist()) == {"review.html", "packet.json"}
            assert json.loads(archive.read("packet.json"))["reviewer"] == reviewer
            assert b"__PACKET_JSON__" not in archive.read("review.html")
            assert b"original_report" not in archive.read("review.html")
    with pytest.raises(FileExistsError):
        prepare(directory, study)
    assert (directory / "organizer-private.json").read_bytes() == original


def test_html_escapes_embedded_markup(study):
    packet = packets(study)[0][REVIEWERS[0]]
    packet["cases"][0]["source_context"] = '</script><img src=x onerror="alert(1)">'
    rendered = render_packet(packet)
    assert '<img src=x' not in rendered
    assert '\\u003c/script>' in rendered
    assert "connect-src 'none'" in rendered


@pytest.mark.skipif(os.name == 'nt', reason='test pins POSIX-only PATH=/usr/bin:/bin for hermeticity')
def test_cli_plan_no_key_no_writes(tmp_path):
    result = subprocess.run([sys.executable, "scripts/dialogue_human_review.py", "plan"],
                            capture_output=True, text=True, check=True, env={"PATH": "/usr/bin:/bin"})
    value = json.loads(result.stdout)
    assert value["writes"] is False and value["model_calls"] == 0
    assert value["scene_pairs"] == 3


async def test_saved_paths_all_required(tmp_path):
    with pytest.raises(ValueError, match="ALL_SAVED_PAIR_PATHS_REQUIRED"):
        await pilot_study(database=tmp_path / "nonexistent.sqlite")
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("value", [1, "true", False, None])
def test_human_declaration_must_be_literal_true(study, value):
    packet = packets(study)[0][REVIEWERS[0]]
    response = synthetic_response(packet)
    response["human_confirmed"] = value
    with pytest.raises(ValueError):
        validate_response(packet, response)


@pytest.mark.parametrize("key,value", [("dimensions", []), ("hard_constraints", [None]*5),
    ("dimensions", {"naturalness": {}}), ("version", None)])
async def test_bad_rubric_fails_safely(study, key, value):
    raw = study.model_dump()
    raw["rubric"][key] = value
    with pytest.raises(ValueError):
        await validate_study(raw)


def test_v1_fingerprints_preserved(study):
    assert digest(study.model_dump()) == "e8f423fbcae0bb4c03213ca905cc749b272fa4b57f6a7aef191c226d121c3dac"
    public, _ = packets(study)
    assert {r: p["packet_sha256"] for r, p in public.items()} == {
        "reviewer-1": "3dd91a052a02e436af4619ec9fe395c07201fcef9ddb475167f0f15f16ca6bcc",
        "reviewer-2": "052a758e7f83efb74181b2e2b181f089d115ddf929bb80623de613b88d3adb45",
    }


@pytest.mark.parametrize("case_count", [3, 4])
async def test_three_rater_orientation_balance_and_private_labels(study, case_count):
    raw = study.model_dump()
    raw["protocol"] = THREE_REVIEWER_PROTOCOL
    if case_count == 4:
        extra = deepcopy(raw["pairs"][0])
        extra["pair_id"] = "extra-test-scene"
        for origin in ("original", "proposed"):
            extra[origin]["run_id"] = "different-test-run"
        raw["pairs"].append(extra)
    three = await validate_study(raw)
    public, private = packets(three)
    assert packets(three) == (public, private)
    assert tuple(public) == THREE_REVIEWERS
    orders = [tuple(v["pair_id"] for v in private[r].values()) for r in THREE_REVIEWERS]
    assert len(set(orders)) == 3
    original_a = 0
    for pair in three.pairs:
        assignments = [next(v for v in private[r].values() if v["pair_id"] == pair.pair_id)
                       for r in THREE_REVIEWERS]
        assert assignments[0]["A"] == assignments[1]["B"]
        assert sum(a["A"] == "original" for a in assignments) in {1, 2}
        original_a += sum(a["A"] == "original" for a in assignments)
    assert abs(original_a - (3 * case_count - original_a)) <= 1
    for packet in public.values():
        assert len(packet["cases"]) == case_count
        for secret in ("original_report", "proposed_report", "pair_id", "review_focus", "expected"):
            assert secret not in json.dumps(packet)


@pytest.mark.parametrize("slots", [[], [0], [2], [0, 1], [1, 2], [2, 0], [0, 1, 2], [2, 1, 0]])
async def test_three_reviewer_completion_requires_all(slots):
    study = await pilot_study(reviewers=3)
    public, _ = packets(study)
    responses = [synthetic_response(public[THREE_REVIEWERS[i]]) for i in slots]
    result = summarize(study, responses)
    assert result["status"] == ("PILOT_COMPLETE_NEEDS_DISCUSSION" if len(slots) == 3 else "AWAITING_REVIEW")
    assert result["missing_reviewers"] == [r for i, r in enumerate(THREE_REVIEWERS) if i not in slots]
    assert result["expected_reviewers"] == list(THREE_REVIEWERS)
    assert result["rubric_calibrated"] is False and result["decision"] == "KEEP_ORIGINAL"


@pytest.mark.parametrize("slots", [[0, 1, 2], [0, 2], [1, 2]])
async def test_third_reviewer_minority_and_null_not_discarded(slots):
    study = await pilot_study(reviewers=3)
    public, _ = packets(study)
    all_responses = [synthetic_response(public[r]) for r in THREE_REVIEWERS]
    item = all_responses[2]["cases"][0]
    item["variants"]["A"]["dimensions"]["naturalness"]["score"] = None
    item["variants"]["A"]["constraints"]["原文事实与人物意图不变"]["result"] = "FAIL"
    item["preference"] = "B"
    result = summarize(study, [all_responses[i] for i in slots])
    rows = result["disagreements"]
    assert len(rows) == 3
    assert all(row["reviewers"] == [THREE_REVIEWERS[i] for i in slots] for row in rows)
    assert any(row.get("name") == "naturalness" and row["values"][-1] is None for row in rows)
    assert any(row.get("name") == "原文事实与人物意图不变" and row["values"][-1] == "FAIL" for row in rows)
    assert result["decision"] == "KEEP_ORIGINAL"


async def test_old_and_new_packets_and_forged_protocol_cannot_mix(study):
    three = await pilot_study(reviewers=3)
    old = synthetic_response(packets(study)[0]["reviewer-1"])
    new = synthetic_response(packets(three)[0]["reviewer-1"])
    with pytest.raises(ValueError, match="PACKET_MISMATCH"):
        summarize(three, [old])
    with pytest.raises(ValueError, match="PACKET_MISMATCH"):
        summarize(study, [new])
    new["protocol"] = old["protocol"]
    with pytest.raises(ValueError, match="PACKET_MISMATCH"):
        summarize(three, [new])
    third = synthetic_response(packets(three)[0]["reviewer-3"])
    with pytest.raises(ValueError, match="UNEXPECTED_REVIEWER"):
        summarize(study, [third])


async def test_duplicate_third_slot_and_same_person_rejected():
    study = await pilot_study(reviewers=3)
    public, _ = packets(study)
    responses = [synthetic_response(public[r]) for r in THREE_REVIEWERS]
    with pytest.raises(ValueError, match="DUPLICATE_REVIEWER"):
        summarize(study, [responses[2], responses[2]])
    responses[2]["reviewer_code"] = responses[0]["reviewer_code"].upper() + " "
    with pytest.raises(ValueError, match="DISTINCT_REVIEWER"):
        summarize(study, responses)


async def test_three_zips_include_public_guide_only(tmp_path):
    study = await pilot_study(reviewers=3)
    result = prepare(tmp_path / "three", study)
    assert len(result["reviewer_packages"]) == 3
    for filename in result["reviewer_packages"]:
        with zipfile.ZipFile(filename) as z:
            assert set(z.namelist()) == {"review.html", "packet.json", "操作指南.md"}
            guide = z.read("操作指南.md").decode()
            assert "三名组员" in guide
            assert "全部 3 组场景" in guide
            assert "reviewer-3-response.json" in guide
            assert "organizer-private.json" not in guide


@pytest.mark.parametrize("reviewers", [1, 4, "3", True])
async def test_invalid_reviewer_count_rejected(reviewers):
    with pytest.raises(ValueError, match="TWO_OR_THREE_REVIEWERS_REQUIRED"):
        await pilot_study(reviewers=reviewers)


@pytest.mark.skipif(os.name == 'nt', reason='test pins POSIX-only PATH=/usr/bin:/bin for hermeticity')
def test_cli_three_reviewer_plan_no_key():
    result = subprocess.run([sys.executable, "scripts/dialogue_human_review.py", "plan", "--reviewers", "3"],
                            capture_output=True, text=True, check=True, env={"PATH": "/usr/bin:/bin"})
    plan = json.loads(result.stdout)
    assert plan["reviewers"] == list(THREE_REVIEWERS)
    assert plan["protocol"] == THREE_REVIEWER_PROTOCOL
    assert plan["writes"] is False and plan["model_calls"] == 0
