"""Offline tests for the safe structure Prompt evaluator."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

from packages.agent.structure_normalization import (
    RawStoryStructure,
    StructureCoreNormalizationResult,
)
from packages.domain import StoryStructure
from scripts.eval_structure_prompt import (
    RequestConfig,
    _safe_label,
    aggregate_diagnostic_runs,
    aggregate_runs,
    alias_conflict_candidate_diagnostics,
    build_runtime_input,
    classify_normalization_failure,
    diagnostic_only_run_report,
    dry_run_report,
    evaluate_normalized_structure,
    execute_once,
    prompt_sha256,
    quality_summary_run_report,
    truncated_content_diagnostics,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_runtime_payload_is_identical_between_prompt_versions() -> None:
    _, v0_1_messages, _ = build_runtime_input("v0.1")
    _, v0_2_messages, _ = build_runtime_input("v0.2")

    assert v0_1_messages[0]["content"] != v0_2_messages[0]["content"]
    assert json.loads(v0_1_messages[1]["content"]) == json.loads(
        v0_2_messages[1]["content"]
    )


def test_dry_run_is_explicitly_provider_free() -> None:
    report = dry_run_report("v0.2")

    assert report["mode"] == "DRY_RUN"
    assert report["provider_called"] is False
    assert report["source_spans"] == 219
    assert len(report["prompt_sha256"]) == 64
    assert "messages" not in report
    assert "schema" not in report
    assert "source" not in report


def test_prompt_sha256_hashes_exact_system_message_bytes() -> None:
    messages = [
        {"role": "system", "content": "system\nmessage"},
        {"role": "user", "content": "private source"},
    ]

    assert prompt_sha256(messages) == hashlib.sha256(b"system\nmessage").hexdigest()


def test_prompt_sha256_requires_exactly_one_system_message() -> None:
    for messages in (
        [{"role": "user", "content": "private source"}],
        [
            {"role": "system", "content": "one"},
            {"role": "system", "content": "two"},
        ],
    ):
        try:
            prompt_sha256(messages)
        except ValueError as exc:
            assert str(exc) == "structure evaluation requires exactly one system message"
        else:
            raise AssertionError("prompt_sha256 accepted an invalid system-message count")


def test_diagnostic_only_report_excludes_semantic_labels_and_messages() -> None:
    secret = "PRIVATE_SEMANTIC_LABEL"
    report = diagnostic_only_run_report(
        {
            "run": 1,
            "status": "PASS",
            "prompt_sha256": "a" * 64,
            "finish_reason": "stop",
            "raw_validation": "VALID",
            "normalization": "PASS",
            "alias_conflict_candidate_diagnostics": {
                "alias_conflicts": 0,
                "candidates_total": 0,
                "candidates_valid_unique_match": 0,
                "candidates_zero_match": 0,
                "candidates_multi_match": 0,
            },
            "quality": {"missing_characters": [secret]},
            "exception_message": secret,
            "raw_response": secret,
        }
    )

    assert report["status"] == "PASS"
    assert report["prompt_sha256"] == "a" * 64
    assert "quality" not in report
    assert "exception_message" not in report
    assert "raw_response" not in report
    assert secret not in json.dumps(report)
    assert aggregate_diagnostic_runs([report]) == {
        "requested_runs": 1,
        "pass_runs": 1,
        "raw_valid_runs": 1,
        "normalization_pass_runs": 1,
    }


def test_quality_summary_report_contains_only_numeric_metrics_and_counts() -> None:
    secrets = (
        "PRIVATE_CHARACTER",
        "PRIVATE_ALIAS",
        "PRIVATE_SCENE_TEXT",
        "src:private:0:1",
        "PRIVATE_PENDING",
        "PRIVATE_EXCEPTION",
        "PRIVATE_RAW_RESPONSE",
    )
    metric = {"tp": 1, "fp": 2, "fn": 3, "precision": 0.5, "recall": 0.25, "f1": 1 / 3}
    run = {
        "run": 1,
        "status": "PASS",
        "prompt_sha256": "b" * 64,
        "raw_validation": "VALID",
        "normalization": "PASS",
        "quality": {
            "character": metric,
            "alias": metric,
            "scene_boundary": metric,
            "golden_characters": 12,
            "predicted_characters": 13,
            "golden_scenes": 4,
            "predicted_scenes": 5,
            "missing_characters": [secrets[0]],
            "extra_aliases": [secrets[1]],
            "scene_boundaries": [{"text": secrets[2], "span": secrets[3]}],
            "pending": [{"object": secrets[4]}],
            "gates": {
                "character": "FAIL",
                "alias": "FAIL",
                "scene_boundary": "PASS",
            },
        },
        "exception_message": secrets[5],
        "raw_response": secrets[6],
        "messages": ["PRIVATE_PROMPT"],
        "schema": "PRIVATE_SCHEMA",
    }

    report = quality_summary_run_report(run)
    serialized = json.dumps(report, ensure_ascii=False)

    assert report["quality"] == {
        "character": metric,
        "alias": metric,
        "scene_boundary": metric,
        "golden_characters": 12,
        "predicted_characters": 13,
        "golden_scenes": 4,
        "predicted_scenes": 5,
        "gates": {
            "character": "FAIL",
            "alias": "FAIL",
            "scene_boundary": "PASS",
        },
    }
    for secret in (*secrets, "PRIVATE_PROMPT", "PRIVATE_SCHEMA"):
        assert secret not in serialized


def test_golden_against_itself_scores_perfectly() -> None:
    expected = json.loads(
        (REPO_ROOT / "notes/fixtures/golden/expected_structure.json").read_text(
            encoding="utf-8"
        )
    )
    story = StoryStructure.model_validate(expected)
    normalized = StructureCoreNormalizationResult(
        structure=story,
        unresolved=[],
        pending_review_ids=[],
    )

    report = evaluate_normalized_structure(normalized)

    assert report.character.f1 == 1.0
    assert report.alias.f1 == 1.0
    assert report.scene_boundary.f1 == 1.0
    assert report.gates == {
        "character": "PASS",
        "alias": "PASS",
        "scene_boundary": "PASS",
    }


def test_public_request_config_strips_credentials_and_query() -> None:
    config = RequestConfig(
        base_url="https://user:secret@example.test:4000/v1?token=secret",
        model="model",
        temperature=0.1,
        max_tokens=8192,
        timeout_seconds=180,
        max_retries=0,
        thinking="disabled",
        response_format="json_object",
        no_proxy=False,
    )

    public = config.public_dict()

    assert public["base_url"] == "https://example.test:4000/v1"
    assert "secret" not in json.dumps(public)


def test_safe_label_collapses_and_limits_model_text() -> None:
    assert _safe_label("  a\n b  ") == "a b"
    assert len(_safe_label("x" * 200)) == 80


def test_aggregate_reports_range_and_requires_every_gate() -> None:
    run = {
        "quality": {
            "character": {"f1": 0.9},
            "alias": {"f1": 0.8},
            "scene_boundary": {"f1": 0.75},
            "gates": {"character": "PASS", "alias": "FAIL", "scene_boundary": "PASS"},
        }
    }

    aggregate = aggregate_runs([run])

    assert aggregate["character_f1"] == {"mean": 0.9, "min": 0.9, "max": 0.9}
    assert aggregate["all_gates_passed_every_quality_run"] is False


def test_normalization_failure_classifier_has_fixed_safe_codes() -> None:
    cases = {
        "characters[0].evidence_span_ids references unknown SourceSpan: synthetic": (
            "UNKNOWN_SPAN_REFERENCE"
        ),
        "scenes[0] start_span_id must not follow end_span_id": "SCENE_BOUNDARY_REVERSED",
        "scenes[0].evidence_span_ids fall outside the scene boundary: synthetic": (
            "SCENE_EVIDENCE_OUT_OF_BOUNDARY"
        ),
        "scenes[0] leaves a gap before SourceSpan index 1": "SCENE_GAP",
        "scenes[0] overlaps SourceSpan index 1": "SCENE_OVERLAP",
        "scene boundaries must cover every provided SourceSpan exactly once": (
            "SCENE_INCOMPLETE_COVERAGE"
        ),
        "multiple RawCharacters use the same normalized mention: synthetic": (
            "DUPLICATE_CHARACTER_MENTION"
        ),
        "unresolved[0].candidates[0] must identify exactly one RawCharacter": (
            "ALIAS_CONFLICT_CANDIDATE_INVALID"
        ),
        "unresolved[0] ALIAS_CONFLICT must identify two entities": (
            "ALIAS_CONFLICT_INSUFFICIENT_ENTITIES"
        ),
        "scenes[0].cast_mentions[0] is ambiguous: synthetic": "AMBIGUOUS_CAST_MENTION",
        "source_spans must belong to exactly one document": "INPUT_CONTEXT_INVALID",
        "private model detail synthetic": "OTHER_NORMALIZATION_ERROR",
    }

    assert {
        classify_normalization_failure(ValueError(message))
        for message in cases
    } == set(cases.values())
    for message, expected in cases.items():
        code = classify_normalization_failure(ValueError(message))
        assert code == expected
        assert "synthetic" not in code


def test_alias_conflict_candidate_diagnostics_separates_match_cardinality() -> None:
    raw = RawStoryStructure.model_validate(
        {
            "schema_version": "0.1",
            "characters": [
                {
                    "mention": "甲",
                    "aliases": ["  共同\n称谓  "],
                    "role_type": None,
                    "traits": [],
                    "confidence": 1.0,
                    "evidence_span_ids": ["src:test:0:0"],
                },
                {
                    "mention": "乙",
                    "aliases": ["共同 称谓"],
                    "role_type": None,
                    "traits": [],
                    "confidence": 1.0,
                    "evidence_span_ids": ["src:test:0:0"],
                },
            ],
            "scenes": [],
            "unresolved": [
                {
                    "kind": "ALIAS_CONFLICT",
                    "mention": "歧义称谓",
                    "candidates": ["甲", "不存在", "共同 称谓"],
                    "span_ids": ["src:test:0:0"],
                    "reason": "测试",
                },
                {
                    "kind": "ENTITY_UNSURE",
                    "mention": "忽略",
                    "candidates": ["不存在"],
                    "span_ids": ["src:test:0:0"],
                    "reason": "测试",
                },
            ],
        }
    )

    report = alias_conflict_candidate_diagnostics(raw)

    assert report == {
        "alias_conflicts": 1,
        "candidates_total": 3,
        "candidates_valid_unique_match": 1,
        "candidates_zero_match": 1,
        "candidates_multi_match": 1,
    }
    serialized = json.dumps(report, ensure_ascii=False)
    for private_value in ("甲", "乙", "不存在", "共同", "歧义称谓"):
        assert private_value not in serialized


def test_alias_conflict_candidate_diagnostics_handles_no_conflicts() -> None:
    raw = RawStoryStructure.model_validate(
        {
            "schema_version": "0.1",
            "characters": [],
            "scenes": [],
            "unresolved": [],
        }
    )

    assert alias_conflict_candidate_diagnostics(raw) == {
        "alias_conflicts": 0,
        "candidates_total": 0,
        "candidates_valid_unique_match": 0,
        "candidates_zero_match": 0,
        "candidates_multi_match": 0,
    }


def test_execute_once_attaches_only_safe_alias_conflict_counts_to_raw_valid_run(
    monkeypatch,
) -> None:
    document, _, _ = build_runtime_input("v0.1")
    first_span_id = document.spans[0].id
    last_span_id = document.spans[-1].id
    private_values = ("甲", "乙", "不存在", "共同称谓", "歧义称谓")
    raw_content = json.dumps(
        {
            "schema_version": "0.1",
            "characters": [
                {
                    "mention": private_values[0],
                    "aliases": [private_values[3]],
                    "role_type": None,
                    "traits": [],
                    "confidence": 1.0,
                    "evidence_span_ids": [first_span_id],
                },
                {
                    "mention": private_values[1],
                    "aliases": [private_values[3]],
                    "role_type": None,
                    "traits": [],
                    "confidence": 1.0,
                    "evidence_span_ids": [first_span_id],
                },
            ],
            "scenes": [
                {
                    "start_span_id": first_span_id,
                    "end_span_id": last_span_id,
                    "location": None,
                    "time_of_day": None,
                    "summary": "测试",
                    "beats": [],
                    "boundary_reason": None,
                    "cast_mentions": [],
                    "confidence": 1.0,
                    "evidence_span_ids": [first_span_id, last_span_id],
                }
            ],
            "unresolved": [
                {
                    "kind": "ALIAS_CONFLICT",
                    "mention": private_values[4],
                    "candidates": [private_values[0], private_values[2], private_values[3]],
                    "span_ids": [first_span_id],
                    "reason": "测试",
                }
            ],
        },
        ensure_ascii=False,
    )

    class FakeStream(list):
        def close(self) -> None:
            return None

    class FakeClient:
        def __init__(self, **_kwargs) -> None:
            self.chat = SimpleNamespace(
                completions=SimpleNamespace(
                    create=lambda **_request: FakeStream(
                        [
                            SimpleNamespace(
                                choices=[
                                    SimpleNamespace(
                                        finish_reason="stop",
                                        delta=SimpleNamespace(content=raw_content),
                                    )
                                ],
                                usage=None,
                            )
                        ]
                    )
                )
            )

        def close(self) -> None:
            return None

    monkeypatch.setenv("DEEPSEEK_API_KEY", "private-test-key")
    monkeypatch.setattr("openai.OpenAI", FakeClient)
    report = execute_once(
        "v0.1",
        RequestConfig(
            base_url="https://example.test/v1",
            model="test-model",
            temperature=0.1,
            max_tokens=8192,
            timeout_seconds=10,
            max_retries=0,
            thinking="disabled",
            response_format="json_object",
            no_proxy=False,
        ),
        run_number=1,
    )

    assert report["normalization_failure_code"] == "ALIAS_CONFLICT_CANDIDATE_INVALID"
    assert report["alias_conflict_candidate_diagnostics"] == {
        "alias_conflicts": 1,
        "candidates_total": 3,
        "candidates_valid_unique_match": 1,
        "candidates_zero_match": 1,
        "candidates_multi_match": 1,
    }
    serialized = json.dumps(report, ensure_ascii=False)
    for private_value in (*private_values, first_span_id, last_span_id, "private-test-key"):
        assert private_value not in serialized


def test_truncated_content_diagnostics_contains_counts_only() -> None:
    raw_secret = "RAW_MODEL_TEXT_MUST_NOT_ESCAPE"
    credential_secret = "CREDENTIAL_MUST_NOT_ESCAPE"
    character_secret = "CHARACTER_MUST_NOT_ESCAPE"
    content = (
        '{"schema_version":"0.1","characters":['
        f'{{"mention":"{character_secret}","evidence_span_ids":'
        '["src:synthetic:0:1","src:synthetic:0:1"]}],'
        f'"summary":"{raw_secret}","reason":"{credential_secret}"}}'
        '\n{"schema_version":"0.1","scenes":['
        '{"start_span_id":"src:synthetic:0:2"}'
    )

    report = truncated_content_diagnostics(
        content,
        completion_tokens=1024,
        max_tokens=1024,
    )
    serialized = json.dumps(report)

    assert report["content_chars"] == len(content)
    assert report["completion_token_saturation"] == 1.0
    assert report["field_name_counts"]["schema_version"] == 2
    assert report["field_name_counts"]["characters"] == 1
    assert report["field_name_counts"]["scenes"] == 1
    assert report["source_span_ids_total"] == 3
    assert report["source_span_ids_unique"] == 2
    assert report["json_root_restart_count"] == 1
    for secret in (raw_secret, credential_secret, character_secret, "src:synthetic"):
        assert secret not in serialized


def test_truncated_content_diagnostics_handles_unavailable_usage_safely() -> None:
    report = truncated_content_diagnostics(
        '{"characters":[]',
        completion_tokens=None,
        max_tokens=0,
    )

    assert report["completion_token_saturation"] is None
    assert report["json_root_restart_count"] == 0
