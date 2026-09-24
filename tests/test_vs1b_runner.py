"""Golden one-scene diagnostic checks with an offline Provider."""

from __future__ import annotations

import argparse
import asyncio
from pathlib import Path

import pytest

from packages.domain import SpeakerType
from packages.infra import MockProvider
from scripts.run_vs1b import (
    DEFAULT_SCENE_ID,
    _run,
    load_diagnostic_context,
    run_diagnostic,
)


def test_golden_scene_preflight_is_bounded_and_review_clear() -> None:
    context = load_diagnostic_context()
    assert context.scene.id == DEFAULT_SCENE_ID
    assert len(context.source_spans) == 20
    assert len(context.structure.dialogues) == 11
    assert len(context.structure.scenes) == 1
    assert context.state.pending_review_ids == []
    assert context.message_chars > 0


def test_golden_scene_with_pending_review_is_rejected_before_provider() -> None:
    with pytest.raises(ValueError, match="requires human review"):
        load_diagnostic_context("scene:proj_golden:0002")


def test_golden_scene_fake_provider_normalizes_all_lines() -> None:
    context = load_diagnostic_context()
    blocks = [
        {
            "block_type": "SCENE_HEADING",
            "text": "INT. ROOM - DAY",
            "source_span_ids": [context.source_spans[0].id],
            "transformation_type": "PARAPHRASE",
        }
    ]
    for line in context.structure.dialogues:
        blocks.append(
            {
                "block_type": (
                    "DIALOGUE" if line.speaker_type is SpeakerType.CHARACTER else "ACTION"
                ),
                "speaker_id": line.speaker_id,
                "line_id": line.id,
                "text": line.text,
                "source_span_ids": list(line.source_span_ids),
                "transformation_type": "QUOTE",
                "confidence": (
                    line.confidence if line.speaker_type is SpeakerType.CHARACTER else None
                ),
            }
        )
    provider = MockProvider(
        {"ADAPT_SCENE": {"source_scene_id": context.scene.id, "blocks": blocks}}
    )
    result = asyncio.run(run_diagnostic(provider, context))
    assert result.task_status == "SUCCEEDED"
    assert result.logical_calls == 1
    assert result.screenplay_scene is not None
    assert len(result.screenplay_scene.blocks) == 12
    assert {block.line_id for block in result.screenplay_scene.blocks if block.line_id} == {
        line.id for line in context.structure.dialogues
    }


def test_preflight_cli_prints_metadata_only(capsys: pytest.CaptureFixture[str]) -> None:
    source_text = load_diagnostic_context().source_spans[0].normalized_text
    args = argparse.Namespace(scene_id=DEFAULT_SCENE_ID, execute=False, output=None)
    assert asyncio.run(_run(args)) == 0
    printed = capsys.readouterr().out
    assert "result: READY" in printed
    assert "physical call cap: 2" in printed
    assert source_text not in printed


def test_output_path_inside_repo_is_rejected_before_provider(
    capsys: pytest.CaptureFixture[str],
) -> None:
    args = argparse.Namespace(
        scene_id=DEFAULT_SCENE_ID,
        execute=True,
        output=Path(__file__).parent / "screenplay.json",
    )
    assert asyncio.run(_run(args)) == 2
    assert "OUTPUT_PATH_INVALID" in capsys.readouterr().out
