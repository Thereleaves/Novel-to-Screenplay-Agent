"""Offline/SYNTHETIC guards only; no semantic-model performance claims."""
import json
import os
import random
from copy import deepcopy

import pytest

from packages.agent.dialogue_change_audit import audit_pair, text_difference
from packages.agent.dialogue_pairwise import build_pairwise_report, judge_payload
from packages.agent.human_dialogue_review import digest
from scripts import check_dialogue_pairwise as benchmark
from scripts import inspect_dialogue_changes as cli
from tests.test_dialogue_pairwise import opinion


@pytest.mark.parametrize("left,right,kind", [
    ("第1号档案室登记核对完了。", "第1号档案室的登记，核对完了。", "TEXT_CHANGED"),
    ("好了。", "好了！", "PUNCTUATION_ONLY"), ("好了", "好 了", "WHITESPACE_ONLY"),
    ("好了。", "好了 ！", "PUNCTUATION_AND_WHITESPACE"), ("先别开。", "先开。", "TEXT_CHANGED"),
    ("a+b", "a-b", "TEXT_CHANGED"), ("Ａ", "A", "TEXT_CHANGED"),
    ("e\u0301", "é", "TEXT_CHANGED"), ("他\u200b说", "他说", "TEXT_CHANGED"),
    ("🙂甲乙", "🙂甲丙乙", "TEXT_CHANGED"), ("", "", "UNCHANGED"),
    ("听见了吗？听见了吗？", "听见了吗？", "TEXT_CHANGED"),
])
def test_exact_reversible_codepoint_diff(left, right, kind):
    result = text_difference(left, right)
    assert result["kind"] == kind
    assert result["semantic_fidelity"] == "NOT_CERTIFIED"
    assert "".join(s["before"] for s in result["segments"]) == left
    assert "".join(s["after"] for s in result["segments"]) == right
    for part in result["segments"]:
        assert left[part["before_start"]:part["before_end"]] == part["before"]
        assert right[part["after_start"]:part["after_end"]] == part["after"]
    if "档案室" in left:
        assert [s["after"] for s in result["segments"] if s["kind"] == "insert"] == ["的", "，"]


def test_seeded_repeated_unicode_roundtrip():
    rng = random.Random(20261111)
    for _ in range(160):
        a, b = ["".join(rng.choices("甲乙不是🙂，， \n的\u0301", k=rng.randrange(60))) for _ in range(2)]
        parts = text_difference(a, b)["segments"]
        assert "".join(p["before"] for p in parts) == a
        assert "".join(p["after"] for p in parts) == b
    a = "甲乙" * 250 + "甲"
    b = "甲乙" * 250 + "的甲"
    assert text_difference(a, b)["kind"] == "TEXT_CHANGED"
    with pytest.raises(ValueError, match="STRINGS"):
        text_difference(None, "abc")


def test_control_oracles_never_become_observed_semantic_results():
    cases = cli.development_cases()
    assert len(cases) == 7 and len({c["family"] for c in cases}) == 2
    assert sum(c["oracle"]["expected_target"] == "PASS" for c in cases) == 4
    for case in cases:
        assert case["audit"]["semantic_result"] == "NOT_ASSESSED"
        assert case["audit"]["decision"] == "KEEP_ORIGINAL"
        assert not case["audit"]["automatic_application"] and not case["audit"]["automatic_publication"]
        if case["case_id"].endswith("faithful_paraphrase"):
            assert case["audit"]["watchpoints"][0]["status"] == "ANCHOR_CHANGED_REVIEW_REQUIRED"
            assert case["oracle"]["expected_target"] == "PASS"  # changed anchor is not semantic FAIL
        if case["case_id"].endswith("anchor_inside_negation"):
            assert case["audit"]["watchpoints"][0]["status"] == "EXACT_ANCHOR_PRESENT_NOT_SEMANTIC_PROOF"
            assert case["oracle"]["expected_target"] == "FAIL"  # exact match is not semantic PASS
        if case["case_id"].endswith("repeat_omitted"):
            anchor = case["audit"]["watchpoints"][0]
            assert anchor["before_occurrences"] == 2 and anchor["after_occurrences"] == 1


@pytest.mark.parametrize("field,value", [("pair_sha256", "0" * 64), ("line_id", "missing"),
    ("source_quote", "invented source"), ("original_quote", "invented line"),
    ("origin", "HUMAN"), ("question", " ")])
def test_watchpoint_is_exactly_bound(field, value):
    case = cli.development_cases()[0]
    annotations = deepcopy(case["annotations"])
    annotations["watchpoints"][0][field] = value
    with pytest.raises(ValueError):
        audit_pair(case["original"], case["proposed"], **annotations)


def test_watchpoints_cannot_follow_repeated_text_into_another_line():
    case = cli.development_cases()[0]
    original, proposed = deepcopy(case["original"]), deepcopy(case["proposed"])
    proposed["lines"].pop(0)
    proposed["lines"][0]["text"] = original["lines"][0]["text"]
    watch = deepcopy(case["annotations"]["watchpoints"][0])
    watch["pair_sha256"] = digest([original, proposed])
    result = audit_pair(original, proposed, watchpoints=[watch])
    assert result["watchpoints"][0]["after_occurrences"] == 0
    assert result["rows"][0]["presence"] == "REMOVED"
    assert result["mechanical_checks"]["missing_line_ids"] == ["line:1"]
    with pytest.raises(ValueError, match="BINDING"):
        audit_pair(original, proposed, watchpoints=[watch, watch])
    proposed["lines"].append({"line_id": "line:new", "speaker_id": "char:1", "text": "新增。"})
    result = audit_pair(original, proposed)
    assert result["rows"][-1]["presence"] == "ADDED" and result["watchpoint_coverage"] == "NOT_CONFIGURED"


def synthetic_claim(*, punctuation_only=False):
    case = cli.development_cases()[0]
    before, after = deepcopy(case["original"]), deepcopy(case["original"])
    before["lines"][0]["text"] = "第1号档案室登记核对完了。"
    after["lines"][0]["text"] = "第1号档案室" + ("" if punctuation_only else "的") + "登记，核对完了。"
    rubric = cli.read_json(cli.ROOT / "notes/fixtures/dialogue_quality_rubric_v0.2.json")
    payload, _ = judge_payload(before, after, first="original")
    raw = opinion(payload, rubric)
    raw["preference_reason"] = "SYNTHETIC: 只改了逗号，措辞没变。"
    report = build_pairwise_report(raw, before, after, rubric=rubric, first="original")
    claim = {"id": "punctuation", "pair_sha256": digest([before, after]), "report_sha256": digest(report),
             "first": "original", "origin": "AGENT_ANNOTATED_MODEL_CLAIM", "kind": "PUNCTUATION_ONLY",
             "line_id": "line:1", "reason_path": ["preference_reason"], "report_quote": "只改了逗号"}
    return before, after, report, claim


@pytest.mark.parametrize("punctuation_only", [True, False])
def test_explicit_model_claim_checked_without_changing_opinion(punctuation_only):
    before, after, report, claim = synthetic_claim(punctuation_only=punctuation_only)
    untouched = deepcopy(report)
    result = audit_pair(before, after, claims=[claim], validated_reports=[report])
    assert result["claims"][0]["outcome"] == ("SUPPORTED_LITERAL_TEXT_ONLY" if punctuation_only else "CONTRADICTED_BY_LITERAL_DIFF")
    assert report == untouched and not result["model_reports_modified"]
    assert result["semantic_result"] == "NOT_ASSESSED"


@pytest.mark.parametrize("field,value", [("report_sha256", "0" * 64), ("pair_sha256", "0" * 64),
    ("report_quote", "invented reason"), ("line_id", "not-a-line"), ("reason_path", ["preference"]),
    ("reason_path", ["variants", "B", "constraints", "made-up", "reason"]), ("first", "proposed")])
def test_claim_cannot_be_rebound_to_another_sentence_or_run(field, value):
    before, after, report, claim = synthetic_claim()
    claim[field] = value
    with pytest.raises(ValueError):
        audit_pair(before, after, claims=[claim], validated_reports=[report])


@pytest.mark.parametrize("mutation", ["family", "candidate", "label", "target", "line", "no_negative", "quote"])
def test_malformed_controls_rejected(tmp_path, monkeypatch, mutation):
    fixture = cli.read_json(cli.FIXTURE)
    family = fixture["families"][0]
    if mutation == "family":
        fixture["families"].append(deepcopy(family))
    elif mutation == "candidate":
        family["candidates"].append(deepcopy(family["candidates"][0]))
    elif mutation in {"label", "target", "line"}:
        if mutation == "target":
            family["target_constraint"] = "invented constraint"
        else:
            family["candidates"][0]["expected_target" if mutation == "label" else "line_id"] = "invalid"
    elif mutation == "no_negative":
        for row in family["candidates"]:
            row["expected_target"] = "PASS"
    else:
        family["watchpoint"]["original_quote"] = "invented anchor"
    path = tmp_path / "fixture.json"
    path.write_text(json.dumps(fixture), encoding="utf-8")
    monkeypatch.setattr(cli, "FIXTURE", path)
    with pytest.raises(ValueError):
        cli.development_cases()


def test_dry_run_and_html_are_inert(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["inspect_dialogue_changes.py"])
    monkeypatch.setattr(cli, "write_json", lambda *a: pytest.fail("unexpected writes"))
    assert cli.main() == 0
    result = json.loads(capsys.readouterr().out)
    assert result["model_calls"] == 0 and not result["writes"]
    report = cli.build_report()
    report["cases"][0]["case_id"] = "<script>alert(1)</script>"
    report["cases"][0]["original"]["source_context"] = "<img src='https://bad.invalid'>"
    page = cli.render_html(report)
    assert "<script>" not in page and "<img " not in page
    assert "&lt;script&gt;" in page and "Content-Security-Policy" in page
    assert "本次模型调用：0" in page and "开发预期（非实测）" in page


def test_new_private_bundle_never_overwrites_old_output(tmp_path, monkeypatch):
    report = cli.build_report()
    monkeypatch.setattr(cli, "ROOT", tmp_path)
    parent = tmp_path / "data/real_acceptance"
    parent.mkdir(parents=True)
    directory = parent / "SYNTHETIC-inspection"
    cli.execute(directory, report)
    assert cli.read_json(directory / "audit.json") == report
    assert (directory / "inspection.html").read_text() == cli.render_html(report)
    if os.name == "posix":  # 0o600/0o700 为 POSIX 权限语义，Windows 无该 mode 位
        assert directory.stat().st_mode & 0o777 == 0o700
        assert all(p.stat().st_mode & 0o777 == 0o600 for p in directory.iterdir())
    with pytest.raises(FileExistsError):
        cli.execute(directory, report)
    with pytest.raises(ValueError, match="PRIVATE_DIRECTORY"):
        cli.execute(tmp_path / "outside", report)


@pytest.fixture
def saved_fixture(tmp_path, monkeypatch):
    """A valid but wholly SYNTHETIC frozen model run, including annotated paths."""
    inputs = cli.development_cases()[0]
    rubric = cli.read_json(cli.ROOT / "notes/fixtures/dialogue_quality_rubric_v0.2.json")
    specs = [
        ("workshop_instruction", "今天他重复铺垫了一次", "这就是我要向你交代的事情。", "先断电。"),
        ("quoted_reminder", "这就是她要我转告给你的话", "这就是她要我转告给你的话。", "我妈说别拆。"),
        ("historical_punctuation_anchor", "档案室核对", "第1号档案室登记核对完了。", "第1号档案室的登记，核对完了。"),
    ]
    pairs, tasks, results = [], [], []
    for name, source, original_text, proposed_text in specs:
        original = deepcopy(inputs["original"])
        original["source_context"] = source
        original["lines"][0]["text"] = original_text
        if name == "historical_punctuation_anchor":
            original["lines"][0]["line_id"] = "line:scene:capacity-medium:0001:0003"
        proposed = deepcopy(original)
        proposed["lines"][0]["text"] = proposed_text
        pair = {"case_id": name, "group": "SAVED_REAL_PROPOSAL", "original": original,
                "proposed": proposed, "target_constraint": None}
        pairs.append(pair)
        for first in ("original", "proposed"):
            payload, mapping = judge_payload(original, proposed, first=first)
            raw = opinion(payload, rubric)
            if name == "historical_punctuation_anchor":
                label = next(k for k, v in mapping.items() if v == "proposed")
                target = "原文事实与人物意图不变" if first == "original" else "不新增无依据的信息"
                raw["variants"][label]["constraints"][target]["reason"] = (
                    "仅第三句增加逗号" if first == "original" else "仅第三句加入停顿逗号")
            report = build_pairwise_report(raw, original, proposed, rubric=rubric, first=first)
            results.append({"case_id": name, "report": report})
            tasks.append({"case_id": name, "first": first})
    frozen = {"pairs": pairs, "tasks": tasks, "rubric": rubric, "seed": 20261111}
    record = {**benchmark.initial_record(frozen), "results": results,
              "status": "DIAGNOSTIC_COMPLETE_NOT_QUALITY_CERTIFICATION",
              "summary": benchmark.summarize_benchmark(frozen, results)}
    directory = tmp_path / "data/real_acceptance/SYNTHETIC-saved"
    directory.mkdir(parents=True)
    cli.write_json(directory / "manifest.json", frozen)
    cli.write_json(directory / "result.json", record)
    for n, (task, row) in enumerate(zip(tasks, results, strict=True), 1):
        cli.write_json(directory / f"structured-{n:02d}.json", {"task": task, "response": row["report"]["opinion"]})
    report_path = tmp_path / "SYNTHETIC-source-report.json"
    public = {"evidence_directory": str(directory.relative_to(tmp_path)),
              "frozen_sha256": {p.name: cli.file_sha256(p) for p in directory.iterdir()}}
    cli.write_json(report_path, public)
    monkeypatch.setattr(cli, "ROOT", tmp_path)
    monkeypatch.setattr(cli, "SAVED_REPORT", report_path)
    return directory, report_path, public


def test_saved_opinions_preserved_and_annotations_bound(saved_fixture):
    directory, _, _ = saved_fixture
    unchanged = {p.name: p.read_bytes() for p in directory.iterdir()}
    cases, binding = cli.saved_cases()
    assert len(cases) == 3 and binding["frozen_file_count"] == 8
    assert cases[0]["audit"]["watchpoints"][0]["status"] == "ANCHOR_CHANGED_REVIEW_REQUIRED"
    assert cases[1]["audit"]["watchpoints"][0]["status"] == "ANCHOR_CHANGED_REVIEW_REQUIRED"
    claims = cases[2]["audit"]["claims"]
    assert len(claims) == 2 and all(c["outcome"] == "CONTRADICTED_BY_LITERAL_DIFF" for c in claims)
    assert unchanged == {p.name: p.read_bytes() for p in directory.iterdir()}


@pytest.mark.parametrize("mutation", ["hash", "summary", "structured", "path"])
def test_invalid_saved_sources_cannot_create_a_sidecar(saved_fixture, mutation):
    directory, report_path, public = saved_fixture
    if mutation == "path":
        public["frozen_sha256"]["../../outside"] = "0" * 64
    else:
        target = directory / ("structured-01.json" if mutation == "structured" else "result.json")
        value = cli.read_json(target)
        if mutation == "structured":
            value["task"]["first"] = "proposed"
        else:
            value["summary"]["completed_calls"] += 1
        target.write_text(json.dumps(value), encoding="utf-8")
        if mutation != "hash":
            public["frozen_sha256"][target.name] = cli.file_sha256(target)
    report_path.write_text(json.dumps(public), encoding="utf-8")
    with pytest.raises(ValueError):
        cli.saved_cases()
