"""Golden one-scene diagnostic checks with an offline Provider."""

from __future__ import annotations

import argparse
import asyncio
import json
import stat
import sys
from pathlib import Path

import pytest

from packages.domain import ScreenplayBlockType, SpeakerType
from packages.infra import MockProvider
from scripts.run_vs1b import (
    DEFAULT_SCENE_ID,
    _run,
    _write_private_scene,
    load_diagnostic_context,
    run_diagnostic,
)


def test_golden_scene_preflight_is_bounded_and_review_clear() -> None:
    context = load_diagnostic_context()
    assert context.scene.id == DEFAULT_SCENE_ID
    assert len(context.source_spans) == 20
    assert len(context.structure.dialogues) == 12
    line_ids = [line.id for line in context.structure.dialogues]
    assert line_ids.index("line:scene:proj_golden:0001:0012") < line_ids.index(
        "line:scene:proj_golden:0001:0003"
    )
    assert sum(
        line.speaker_type is SpeakerType.INNER_VOICE
        for line in context.structure.dialogues
    ) == 1
    assert len(context.structure.scenes) == 1
    assert context.state.pending_review_ids == []
    assert context.message_chars > 0


def test_golden_scene_with_pending_review_is_rejected_before_provider() -> None:
    with pytest.raises(ValueError, match="requires human review"):
        load_diagnostic_context("scene:proj_golden:0002")


def test_golden_scene_fake_provider_normalizes_all_lines(tmp_path: Path) -> None:
    context = load_diagnostic_context()
    blocks = [
        {
            "block_type": "SCENE_HEADING",
            "text": (
                f"INT. {context.scene.location or '地点未知'} - "
                f"{context.scene.time_of_day.value if context.scene.time_of_day else 'UNKNOWN'}"
            ),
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
    assert len(result.screenplay_scene.blocks) == 13
    assert {block.line_id for block in result.screenplay_scene.blocks if block.line_id} == {
        line.id for line in context.structure.dialogues
    }
    assert any(
        block.line_id == "line:scene:proj_golden:0001:0012"
        and block.block_type is ScreenplayBlockType.ACTION
        for block in result.screenplay_scene.blocks
    )
    output = tmp_path / "private_scene.json"
    _write_private_scene(output, result.screenplay_scene)
    if sys.platform != "win32":
        # POSIX 权限位在 Windows 上由文件系统模拟，0o600 参数不生效；
        # 本地开发（Windows）与 CI（ubuntu-latest）行为不一致，跳过位断言。
        assert stat.S_IMODE(output.stat().st_mode) == 0o600
    assert json.loads(output.read_text(encoding="utf-8"))["source_scene_id"] == context.scene.id
    with pytest.raises(FileExistsError):
        _write_private_scene(output, result.screenplay_scene)


def test_preflight_cli_prints_metadata_only(capsys: pytest.CaptureFixture[str]) -> None:
    source_text = load_diagnostic_context().source_spans[0].normalized_text
    args = argparse.Namespace(scene_id=DEFAULT_SCENE_ID, execute=False, output=None)
    assert asyncio.run(_run(args)) == 0
    printed = capsys.readouterr().out
    assert "result: READY" in printed
    assert "physical call cap: 4" in printed
    assert source_text not in printed


def test_execute_without_credentials_stops_before_provider(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    args = argparse.Namespace(scene_id=DEFAULT_SCENE_ID, execute=True, output=None)
    assert asyncio.run(_run(args)) == 2
    printed = capsys.readouterr().out
    assert "result: CREDENTIALS_MISSING" in printed
    assert load_diagnostic_context().source_spans[0].normalized_text not in printed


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
