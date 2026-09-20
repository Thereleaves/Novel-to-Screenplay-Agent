"""Safely evaluate structure Prompt versions without persisting model output.

The CLI is fail-closed: a Provider call requires the explicit ``--execute`` flag.
Raw content, source text, messages, schema text, and API keys never enter the
public result object or stdout.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import time
import unicodedata
from dataclasses import asdict, dataclass
from pathlib import Path
from statistics import mean
from typing import Any, Literal
from urllib.parse import urlsplit, urlunsplit

from packages.agent.structure_normalization import (
    RawStoryStructure,
    StructureCoreNormalizationResult,
    normalize_structure_core,
)
from packages.infra import DeepSeekProvider, parse_text
from packages.prompts import structure_extract_v0_1, structure_extract_v0_2

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
GOLDEN_DIRECTORY = REPOSITORY_ROOT / "notes" / "fixtures" / "golden"
DEFAULT_SOURCE = GOLDEN_DIRECTORY / "golden_chapter.txt"
DEFAULT_EXPECTED = GOLDEN_DIRECTORY / "expected_structure.json"
DEFAULT_SPANS = GOLDEN_DIRECTORY / "spans.json"

PromptVersion = Literal["v0.1", "v0.2"]
NormalizationFailureCode = Literal[
    "UNKNOWN_SPAN_REFERENCE",
    "SCENE_BOUNDARY_REVERSED",
    "SCENE_EVIDENCE_OUT_OF_BOUNDARY",
    "SCENE_GAP",
    "SCENE_OVERLAP",
    "SCENE_INCOMPLETE_COVERAGE",
    "DUPLICATE_CHARACTER_MENTION",
    "ALIAS_CONFLICT_CANDIDATE_INVALID",
    "ALIAS_CONFLICT_INSUFFICIENT_ENTITIES",
    "AMBIGUOUS_CAST_MENTION",
    "INPUT_CONTEXT_INVALID",
    "OTHER_NORMALIZATION_ERROR",
]

CHARACTER_GATE = 0.85
ALIAS_GATE = 0.85
SCENE_GATE = 0.75
PROXY_VARIABLES = (
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "ALL_PROXY",
    "http_proxy",
    "https_proxy",
    "all_proxy",
)
RAW_STRUCTURE_FIELD_NAMES = (
    "schema_version",
    "characters",
    "mention",
    "aliases",
    "role_type",
    "traits",
    "confidence",
    "evidence_span_ids",
    "scenes",
    "start_span_id",
    "end_span_id",
    "location",
    "time_of_day",
    "summary",
    "beats",
    "boundary_reason",
    "cast_mentions",
    "unresolved",
    "kind",
    "candidates",
    "span_ids",
    "reason",
)
DIAGNOSTIC_RUN_FIELDS = (
    "run",
    "status",
    "prompt_sha256",
    "finish_reason",
    "ttft_seconds",
    "wall_seconds",
    "prompt_tokens",
    "completion_tokens",
    "total_tokens",
    "content_chars",
    "timeout",
    "raw_validation",
    "validation_error_type",
    "normalization",
    "normalization_error_type",
    "normalization_failure_code",
    "cause_type",
    "http_status",
    "alias_conflict_candidate_diagnostics",
    "truncation_diagnostics",
)
QUALITY_METRIC_NAMES = ("character", "alias", "scene_boundary")
QUALITY_METRIC_FIELDS = ("tp", "fp", "fn", "precision", "recall", "f1")
SOURCE_SPAN_ID_PATTERN = re.compile(r'"(src:[^"\\\s]+)"')
JSON_ROOT_PATTERN = re.compile(r'\{\s*"schema_version"\s*:')


@dataclass(frozen=True)
class Metrics:
    tp: int
    fp: int
    fn: int
    precision: float
    recall: float
    f1: float


@dataclass(frozen=True)
class QualityReport:
    character: Metrics
    alias: Metrics
    scene_boundary: Metrics
    golden_characters: int
    predicted_characters: int
    golden_scenes: int
    predicted_scenes: int
    missing_characters: list[str]
    extra_characters: list[str]
    missing_aliases: list[str]
    extra_aliases: list[str]
    scene_boundaries: list[dict[str, object]]
    segmentation: str
    unresolved: list[dict[str, object]]
    pending: list[dict[str, object]]
    gates: dict[str, str]


@dataclass(frozen=True)
class RequestConfig:
    base_url: str
    model: str
    temperature: float
    max_tokens: int
    timeout_seconds: float
    max_retries: int
    thinking: Literal["disabled", "enabled", "omit"]
    response_format: Literal["json_object", "omit"]
    no_proxy: bool

    def public_dict(self) -> dict[str, object]:
        return {
            "base_url": _safe_url(self.base_url),
            "model": self.model,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "timeout_seconds": self.timeout_seconds,
            "max_retries": self.max_retries,
            "thinking": self.thinking,
            "response_format": self.response_format,
            "no_proxy": self.no_proxy,
        }


def _safe_url(value: str) -> str:
    parsed = urlsplit(value)
    host = parsed.hostname or ""
    if parsed.port is not None:
        host = f"{host}:{parsed.port}"
    return urlunsplit((parsed.scheme, host, parsed.path.rstrip("/"), "", ""))


def _safe_label(value: str, *, limit: int = 80) -> str:
    collapsed = " ".join(value.split())
    return collapsed if len(collapsed) <= limit else f"{collapsed[: limit - 1]}…"


def _normalize_name(value: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", value).split()).casefold()


def classify_normalization_failure(exc: BaseException) -> NormalizationFailureCode:
    """Map internal normalizer details to a fixed, non-disclosing public code."""

    message = str(exc)
    rules: tuple[tuple[str, NormalizationFailureCode], ...] = (
        ("references unknown SourceSpan", "UNKNOWN_SPAN_REFERENCE"),
        ("start_span_id must not follow end_span_id", "SCENE_BOUNDARY_REVERSED"),
        ("evidence_span_ids fall outside the scene boundary", "SCENE_EVIDENCE_OUT_OF_BOUNDARY"),
        ("leaves a gap before SourceSpan index", "SCENE_GAP"),
        ("overlaps SourceSpan index", "SCENE_OVERLAP"),
        ("scene boundaries must cover every provided SourceSpan exactly once", "SCENE_INCOMPLETE_COVERAGE"),
        ("multiple RawCharacters use the same normalized mention", "DUPLICATE_CHARACTER_MENTION"),
        ("must identify exactly one RawCharacter", "ALIAS_CONFLICT_CANDIDATE_INVALID"),
        ("ALIAS_CONFLICT must identify two entities", "ALIAS_CONFLICT_INSUFFICIENT_ENTITIES"),
        ("cast_mentions", "AMBIGUOUS_CAST_MENTION"),
    )
    for marker, code in rules:
        if marker in message:
            return code
    input_context_markers = (
        "project_id must",
        "chapter_id must",
        "source_spans must",
        "duplicate SourceSpan id",
    )
    if any(marker in message for marker in input_context_markers):
        return "INPUT_CONTEXT_INVALID"
    return "OTHER_NORMALIZATION_ERROR"


def alias_conflict_candidate_diagnostics(raw: RawStoryStructure) -> dict[str, int]:
    """Count ALIAS_CONFLICT candidate match cardinalities without exposing values."""

    semantic_owners: dict[str, set[int]] = {}
    for character_index, character in enumerate(raw.characters):
        for value in (character.mention, *character.aliases):
            normalized = " ".join(value.split())
            semantic_owners.setdefault(normalized, set()).add(character_index)

    conflict_count = 0
    candidate_count = 0
    unique_match_count = 0
    zero_match_count = 0
    multi_match_count = 0
    for unresolved in raw.unresolved:
        if unresolved.kind != "ALIAS_CONFLICT":
            continue
        conflict_count += 1
        for candidate in unresolved.candidates:
            candidate_count += 1
            owner_count = len(semantic_owners.get(" ".join(candidate.split()), set()))
            if owner_count == 0:
                zero_match_count += 1
            elif owner_count == 1:
                unique_match_count += 1
            else:
                multi_match_count += 1

    return {
        "alias_conflicts": conflict_count,
        "candidates_total": candidate_count,
        "candidates_valid_unique_match": unique_match_count,
        "candidates_zero_match": zero_match_count,
        "candidates_multi_match": multi_match_count,
    }


def truncated_content_diagnostics(
    content: str,
    *,
    completion_tokens: int | None,
    max_tokens: int,
) -> dict[str, object]:
    """Return aggregate-only diagnostics for an incomplete JSON response."""

    span_ids = SOURCE_SPAN_ID_PATTERN.findall(content)
    root_count = len(JSON_ROOT_PATTERN.findall(content))
    saturation = (
        completion_tokens / max_tokens
        if completion_tokens is not None and max_tokens > 0
        else None
    )
    return {
        "content_chars": len(content),
        "completion_token_saturation": saturation,
        "field_name_counts": {
            field_name: content.count(f'"{field_name}"')
            for field_name in RAW_STRUCTURE_FIELD_NAMES
        },
        "source_span_ids_total": len(span_ids),
        "source_span_ids_unique": len(set(span_ids)),
        "json_root_restart_count": max(0, root_count - 1),
    }


def _metrics(tp: int, fp: int, fn: int) -> Metrics:
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return Metrics(tp=tp, fp=fp, fn=fn, precision=precision, recall=recall, f1=f1)


def _prompt_asset(version: PromptVersion):
    return {
        "v0.1": structure_extract_v0_1,
        "v0.2": structure_extract_v0_2,
    }[version]


def build_runtime_input(
    version: PromptVersion,
    *,
    source_path: Path = DEFAULT_SOURCE,
) -> tuple[Any, list[dict[str, str]], int]:
    """Build the real runtime messages and return only schema length as metadata."""

    source_text = source_path.read_text(encoding="utf-8")
    document = parse_text(source_text, filename=source_path.name)
    messages = _prompt_asset(version).build_messages(document.spans)
    schema = json.dumps(RawStoryStructure.model_json_schema(), ensure_ascii=False)
    final_messages = DeepSeekProvider._with_schema(messages, schema)
    return document, final_messages, len(schema)


def prompt_sha256(messages: list[dict[str, str]]) -> str:
    """Fingerprint the exact schema-injected system message sent to the Provider."""

    system_messages = [message["content"] for message in messages if message["role"] == "system"]
    if len(system_messages) != 1:
        raise ValueError("structure evaluation requires exactly one system message")
    return hashlib.sha256(system_messages[0].encode("utf-8")).hexdigest()


def _boundary(span_ids: list[str], paragraph_by_id: dict[str, int]) -> tuple[int, int]:
    indexes = [paragraph_by_id[span_id] for span_id in span_ids]
    return min(indexes), max(indexes)


def _scene_matching(
    predicted: list[tuple[int, int]],
    golden: list[tuple[int, int]],
) -> dict[int, int]:
    adjacency = {
        predicted_index: sorted(
            [
                golden_index
                for golden_index, golden_boundary in enumerate(golden)
                if abs(predicted_boundary[0] - golden_boundary[0]) <= 1
                and abs(predicted_boundary[1] - golden_boundary[1]) <= 1
            ],
            key=lambda golden_index: (
                abs(predicted_boundary[0] - golden[golden_index][0])
                + abs(predicted_boundary[1] - golden[golden_index][1])
            ),
        )
        for predicted_index, predicted_boundary in enumerate(predicted)
    }
    golden_to_predicted: dict[int, int] = {}

    def augment(predicted_index: int, seen: set[int]) -> bool:
        for golden_index in adjacency[predicted_index]:
            if golden_index in seen:
                continue
            seen.add(golden_index)
            if golden_index not in golden_to_predicted or augment(
                golden_to_predicted[golden_index], seen
            ):
                golden_to_predicted[golden_index] = predicted_index
                return True
        return False

    for predicted_index in range(len(predicted)):
        augment(predicted_index, set())
    return {predicted_index: golden_index for golden_index, predicted_index in golden_to_predicted.items()}


def evaluate_normalized_structure(
    normalized: StructureCoreNormalizationResult,
    *,
    expected_path: Path = DEFAULT_EXPECTED,
    spans_path: Path = DEFAULT_SPANS,
) -> QualityReport:
    expected = json.loads(expected_path.read_text(encoding="utf-8"))
    span_rows = json.loads(spans_path.read_text(encoding="utf-8"))
    paragraph_by_id = {row["id"]: int(row["paragraph_index"]) for row in span_rows}

    golden_characters = {
        _normalize_name(item["canonical_name"]): item for item in expected["characters"]
    }
    predicted_characters = {
        _normalize_name(item.canonical_name): item
        for item in normalized.structure.characters
    }
    matched_names = sorted(set(golden_characters) & set(predicted_characters))
    character_metrics = _metrics(
        len(matched_names),
        len(predicted_characters) - len(matched_names),
        len(golden_characters) - len(matched_names),
    )
    missing_characters = sorted(
        _safe_label(golden_characters[key]["canonical_name"])
        for key in set(golden_characters) - set(predicted_characters)
    )
    extra_characters = sorted(
        _safe_label(predicted_characters[key].canonical_name)
        for key in set(predicted_characters) - set(golden_characters)
    )

    alias_tp = alias_fp = alias_fn = 0
    missing_aliases: list[str] = []
    extra_aliases: list[str] = []
    for key in matched_names:
        golden_item = golden_characters[key]
        predicted_item = predicted_characters[key]
        golden_aliases = {
            _normalize_name(alias): alias for alias in golden_item.get("aliases", [])
        }
        predicted_aliases = {
            _normalize_name(alias): alias for alias in predicted_item.aliases
        }
        golden_set = set(golden_aliases)
        predicted_set = set(predicted_aliases)
        alias_tp += len(golden_set & predicted_set)
        alias_fp += len(predicted_set - golden_set)
        alias_fn += len(golden_set - predicted_set)
        canonical_name = _safe_label(golden_item["canonical_name"])
        missing_aliases.extend(
            f"{canonical_name}: {_safe_label(golden_aliases[alias])}"
            for alias in sorted(golden_set - predicted_set)
        )
        extra_aliases.extend(
            f"{canonical_name}: {_safe_label(predicted_aliases[alias])}"
            for alias in sorted(predicted_set - golden_set)
        )
    alias_metrics = _metrics(alias_tp, alias_fp, alias_fn)

    golden_boundaries = [
        _boundary(scene["source_span_ids"], paragraph_by_id)
        for scene in expected["scenes"]
    ]
    predicted_boundaries = [
        _boundary(scene.source_span_ids, paragraph_by_id)
        for scene in normalized.structure.scenes
    ]
    predicted_to_golden = _scene_matching(predicted_boundaries, golden_boundaries)
    scene_metrics = _metrics(
        len(predicted_to_golden),
        len(predicted_boundaries) - len(predicted_to_golden),
        len(golden_boundaries) - len(predicted_to_golden),
    )
    boundary_summaries = []
    for predicted_index, predicted_boundary in enumerate(predicted_boundaries):
        matched = predicted_index in predicted_to_golden
        if matched:
            golden_index = predicted_to_golden[predicted_index]
        else:
            golden_index = min(
                range(len(golden_boundaries)),
                key=lambda index: (
                    abs(predicted_boundary[0] - golden_boundaries[index][0])
                    + abs(predicted_boundary[1] - golden_boundaries[index][1])
                ),
            )
        golden_boundary = golden_boundaries[golden_index]
        boundary_summaries.append(
            {
                "predicted": list(predicted_boundary),
                "nearest_golden": list(golden_boundary),
                "delta": [
                    predicted_boundary[0] - golden_boundary[0],
                    predicted_boundary[1] - golden_boundary[1],
                ],
                "matched_with_tolerance": matched,
            }
        )

    if len(predicted_boundaries) > len(golden_boundaries):
        segmentation = "OVER_SEGMENTATION"
    elif len(predicted_boundaries) < len(golden_boundaries):
        segmentation = "UNDER_SEGMENTATION"
    else:
        segmentation = "NO_COUNT_SEGMENTATION_BIAS"

    unresolved = [
        {
            "kind": item.kind,
            "mention": _safe_label(item.mention),
            "candidates": [_safe_label(candidate) for candidate in item.candidates],
        }
        for item in normalized.unresolved
    ]
    characters_by_id = {item.id: item for item in normalized.structure.characters}
    scenes_by_id = {item.id: item for item in normalized.structure.scenes}
    pending = []
    for pending_id in normalized.pending_review_ids:
        if pending_id in characters_by_id:
            pending.append(
                {
                    "type": "CHARACTER",
                    "object": _safe_label(characters_by_id[pending_id].canonical_name),
                }
            )
        elif pending_id in scenes_by_id:
            pending.append(
                {
                    "type": "SCENE",
                    "object": list(
                        _boundary(scenes_by_id[pending_id].source_span_ids, paragraph_by_id)
                    ),
                }
            )
        else:
            pending.append({"type": "UNKNOWN_OBJECT", "object": None})

    return QualityReport(
        character=character_metrics,
        alias=alias_metrics,
        scene_boundary=scene_metrics,
        golden_characters=len(golden_characters),
        predicted_characters=len(predicted_characters),
        golden_scenes=len(golden_boundaries),
        predicted_scenes=len(predicted_boundaries),
        missing_characters=missing_characters,
        extra_characters=extra_characters,
        missing_aliases=missing_aliases,
        extra_aliases=extra_aliases,
        scene_boundaries=boundary_summaries,
        segmentation=segmentation,
        unresolved=unresolved,
        pending=pending,
        gates={
            "character": "PASS" if character_metrics.f1 >= CHARACTER_GATE else "FAIL",
            "alias": "PASS" if alias_metrics.f1 >= ALIAS_GATE else "FAIL",
            "scene_boundary": "PASS" if scene_metrics.f1 >= SCENE_GATE else "FAIL",
        },
    )


def _clear_proxy_environment() -> None:
    for variable in PROXY_VARIABLES:
        os.environ.pop(variable, None)


def execute_once(
    version: PromptVersion,
    config: RequestConfig,
    *,
    run_number: int,
) -> dict[str, object]:
    """Execute one in-memory evaluation and return a raw-response-free report."""

    from openai import OpenAI

    if config.no_proxy:
        _clear_proxy_environment()
    document, messages, _schema_chars = build_runtime_input(version)
    fingerprint = prompt_sha256(messages)
    api_key = os.environ.get("DEEPSEEK_API_KEY")
    if not api_key:
        return {
            "run": run_number,
            "status": "CREDENTIALS_MISSING",
            "prompt_sha256": fingerprint,
            "raw_validation": "NOT_CHECKED",
            "normalization": "NOT_RUN",
        }

    client = OpenAI(
        api_key=api_key,
        base_url=config.base_url,
        timeout=config.timeout_seconds,
        max_retries=config.max_retries,
    )
    start = time.perf_counter()
    first_content_seconds = None
    content_parts: list[str] = []
    finish_reason = None
    prompt_tokens = completion_tokens = total_tokens = None
    timed_out = False
    cause_type = None
    http_status = None
    stream = None
    try:
        request: dict[str, Any] = {
            "model": config.model,
            "messages": messages,
            "stream": True,
            "temperature": config.temperature,
            "max_tokens": config.max_tokens,
            "stream_options": {"include_usage": True},
        }
        if config.response_format == "json_object":
            request["response_format"] = {"type": "json_object"}
        if config.thinking != "omit":
            request["extra_body"] = {"thinking": {"type": config.thinking}}
        stream = client.chat.completions.create(**request)
        for chunk in stream:
            elapsed = time.perf_counter() - start
            for choice in (getattr(chunk, "choices", None) or []):
                reason = getattr(choice, "finish_reason", None)
                if reason is not None:
                    finish_reason = reason
                delta = getattr(choice, "delta", None)
                piece = getattr(delta, "content", None) if delta is not None else None
                if piece:
                    if first_content_seconds is None:
                        first_content_seconds = elapsed
                    content_parts.append(piece)
            usage = getattr(chunk, "usage", None)
            if usage is not None:
                prompt_tokens = getattr(usage, "prompt_tokens", prompt_tokens)
                completion_tokens = getattr(usage, "completion_tokens", completion_tokens)
                total_tokens = getattr(usage, "total_tokens", total_tokens)
            if elapsed >= config.timeout_seconds and finish_reason is None:
                timed_out = True
                break
    except Exception as exc:  # noqa: BLE001 - safe CLI boundary; never print exception text
        cause_type = type(exc).__name__
        http_status = getattr(exc, "status_code", None)
        timed_out = timed_out or cause_type in {
            "APITimeoutError",
            "ReadTimeout",
            "TimeoutError",
        }
    finally:
        wall_seconds = time.perf_counter() - start
        if stream is not None:
            stream.close()
        client.close()

    report: dict[str, object] = {
        "run": run_number,
        "status": "PROVIDER_COMPLETE" if finish_reason == "stop" else "PROVIDER_INCOMPLETE",
        "prompt_sha256": fingerprint,
        "finish_reason": finish_reason or "unavailable",
        "ttft_seconds": first_content_seconds,
        "wall_seconds": wall_seconds,
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": total_tokens,
        "content_chars": sum(len(part) for part in content_parts),
        "timeout": timed_out,
        "raw_validation": "NOT_CHECKED",
        "normalization": "NOT_RUN",
    }
    if cause_type is not None:
        report["cause_type"] = cause_type
    if http_status is not None:
        report["http_status"] = http_status
    content = "".join(content_parts)
    if finish_reason == "length":
        report["truncation_diagnostics"] = truncated_content_diagnostics(
            content,
            completion_tokens=completion_tokens,
            max_tokens=config.max_tokens,
        )
    if finish_reason != "stop":
        return report

    try:
        raw = RawStoryStructure.model_validate_json(content)
        report["raw_validation"] = "VALID"
        report["alias_conflict_candidate_diagnostics"] = (
            alias_conflict_candidate_diagnostics(raw)
        )
    except Exception as exc:  # noqa: BLE001 - report type only
        report["raw_validation"] = "INVALID"
        report["validation_error_type"] = type(exc).__name__
        return report

    try:
        normalized = normalize_structure_core(
            raw,
            document.spans,
            project_id=f"proj_structure_eval_{version.replace('.', '_')}_{run_number}",
            chapter_id=f"chapter:structure_eval:{version}:{run_number}",
        )
        report["normalization"] = "PASS"
    except Exception as exc:  # noqa: BLE001 - report type only
        report["normalization"] = "FAIL"
        report["normalization_error_type"] = type(exc).__name__
        failure_code = classify_normalization_failure(exc)
        report["normalization_failure_code"] = failure_code
        return report

    report["quality"] = asdict(evaluate_normalized_structure(normalized))
    report["status"] = "PASS"
    return report


def aggregate_runs(runs: list[dict[str, object]]) -> dict[str, object]:
    quality_runs = [run["quality"] for run in runs if isinstance(run.get("quality"), dict)]
    aggregate: dict[str, object] = {
        "requested_runs": len(runs),
        "quality_runs": len(quality_runs),
    }
    for metric_name in ("character", "alias", "scene_boundary"):
        values = [float(run[metric_name]["f1"]) for run in quality_runs]
        aggregate[f"{metric_name}_f1"] = (
            {
                "mean": mean(values),
                "min": min(values),
                "max": max(values),
            }
            if values
            else None
        )
    aggregate["all_gates_passed_every_quality_run"] = bool(quality_runs) and all(
        all(status == "PASS" for status in run["gates"].values())
        for run in quality_runs
    )
    return aggregate


def diagnostic_only_run_report(run: dict[str, object]) -> dict[str, object]:
    """Allowlist a run report so semantic quality labels cannot reach stdout."""

    return {field: run[field] for field in DIAGNOSTIC_RUN_FIELDS if field in run}


def quality_summary_run_report(run: dict[str, object]) -> dict[str, object]:
    """Expose numeric quality metrics while excluding every semantic label."""

    report = diagnostic_only_run_report(run)
    quality = run.get("quality")
    if not isinstance(quality, dict):
        return report

    safe_quality: dict[str, object] = {}
    for metric_name in QUALITY_METRIC_NAMES:
        metric = quality.get(metric_name)
        if isinstance(metric, dict):
            safe_quality[metric_name] = {
                field: metric[field]
                for field in QUALITY_METRIC_FIELDS
                if field in metric
            }
    for count_name in (
        "golden_characters",
        "predicted_characters",
        "golden_scenes",
        "predicted_scenes",
    ):
        if count_name in quality:
            safe_quality[count_name] = quality[count_name]
    gates = quality.get("gates")
    if isinstance(gates, dict):
        safe_quality["gates"] = {
            metric_name: gates[metric_name]
            for metric_name in QUALITY_METRIC_NAMES
            if metric_name in gates
        }
    report["quality"] = safe_quality
    return report


def aggregate_diagnostic_runs(runs: list[dict[str, object]]) -> dict[str, int]:
    """Aggregate only status counts for diagnostic-only public output."""

    return {
        "requested_runs": len(runs),
        "pass_runs": sum(run.get("status") == "PASS" for run in runs),
        "raw_valid_runs": sum(run.get("raw_validation") == "VALID" for run in runs),
        "normalization_pass_runs": sum(
            run.get("normalization") == "PASS" for run in runs
        ),
    }


def dry_run_report(version: PromptVersion) -> dict[str, object]:
    document, messages, schema_chars = build_runtime_input(version)
    return {
        "mode": "DRY_RUN",
        "prompt_version": version,
        "prompt_sha256": prompt_sha256(messages),
        "source_spans": len(document.spans),
        "schema_chars": schema_chars,
        "message_chars": sum(len(message["content"]) for message in messages),
        "message_utf8_bytes": sum(
            len(message["content"].encode("utf-8")) for message in messages
        ),
        "provider_called": False,
    }


def _arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Safely evaluate structure Prompt versions against the Golden fixture.",
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true", help="Build inputs without a Provider call.")
    mode.add_argument("--execute", action="store_true", help="Explicitly allow Provider calls.")
    parser.add_argument("--prompt-version", choices=("v0.1", "v0.2"), required=True)
    parser.add_argument("--base-url", default="https://api.deepseek.com")
    parser.add_argument("--model", default="deepseek-v4-flash")
    parser.add_argument("--temperature", type=float, default=0.1)
    parser.add_argument("--max-tokens", type=int, default=8192)
    parser.add_argument("--timeout", type=float, default=180.0)
    parser.add_argument("--retry", type=int, default=0)
    parser.add_argument("--thinking", choices=("disabled", "enabled", "omit"), default="disabled")
    parser.add_argument("--response-format", choices=("json_object", "omit"), default="json_object")
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--no-proxy", action="store_true")
    public_output = parser.add_mutually_exclusive_group()
    public_output.add_argument(
        "--diagnostic-only",
        action="store_true",
        help="Print only allowlisted failure/coverage aggregates, never quality labels.",
    )
    public_output.add_argument(
        "--quality-summary-only",
        action="store_true",
        help="Print allowlisted numeric quality metrics without semantic labels.",
    )
    return parser.parse_args()


def main() -> None:
    arguments = _arguments()
    version: PromptVersion = arguments.prompt_version
    if arguments.runs < 1 or arguments.runs > 10:
        print(json.dumps({"status": "INVALID_RUN_COUNT"}))
        raise SystemExit(2)
    if arguments.dry_run:
        print(json.dumps(dry_run_report(version), ensure_ascii=False, indent=2))
        return

    config = RequestConfig(
        base_url=arguments.base_url,
        model=arguments.model,
        temperature=arguments.temperature,
        max_tokens=arguments.max_tokens,
        timeout_seconds=arguments.timeout,
        max_retries=arguments.retry,
        thinking=arguments.thinking,
        response_format=arguments.response_format,
        no_proxy=arguments.no_proxy,
    )
    runs = [
        execute_once(version, config, run_number=run_number)
        for run_number in range(1, arguments.runs + 1)
    ]
    if arguments.diagnostic_only:
        public_runs = [diagnostic_only_run_report(run) for run in runs]
    elif arguments.quality_summary_only:
        public_runs = [quality_summary_run_report(run) for run in runs]
    else:
        public_runs = runs
    public_report = {
        "mode": "EXECUTE",
        "prompt_version": version,
        "prompt_sha256": runs[0].get("prompt_sha256") if runs else None,
        "diagnostic_only": arguments.diagnostic_only,
        "quality_summary_only": arguments.quality_summary_only,
        "request": config.public_dict(),
        "runs": public_runs,
        "aggregate": (
            aggregate_diagnostic_runs(public_runs)
            if arguments.diagnostic_only
            else aggregate_runs(public_runs)
        ),
    }
    print(json.dumps(public_report, ensure_ascii=False, indent=2))
    if not runs or any(run["status"] != "PASS" for run in runs):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
