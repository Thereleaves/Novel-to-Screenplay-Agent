"""Run the real Provider-backed VS1A structure pipeline without printing source or raw output."""

from __future__ import annotations

import argparse
import asyncio
from collections.abc import Iterable
from pathlib import Path

from apps.api.config import Settings
from packages.agent import AgentState, VS1AExecutionError, VS1AMode, run_vs1a
from packages.domain import SpeakerType
from packages.infra import DeepSeekProvider, LLMCallLogger, parse_text

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = REPOSITORY_ROOT / "notes" / "fixtures" / "golden" / "golden_chapter.txt"


def _optional_total(values: Iterable[int | None]) -> int | None:
    observed = [value for value in values if value is not None]
    return sum(observed) if observed else None


def _display(value: object | None) -> str:
    return "unavailable" if value is None else str(value)


def _arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run VS1A through structure, one-scene, or full checkpoint mode.",
    )
    parser.add_argument(
        "--mode",
        choices=[mode.value for mode in VS1AMode],
        required=True,
    )
    parser.add_argument(
        "--source",
        type=Path,
        default=DEFAULT_SOURCE,
        help="UTF-8 text input (defaults to the repository-internal Golden chapter).",
    )
    parser.add_argument("--project-id", default="proj_vs1a_smoke")
    return parser.parse_args()


async def _run(arguments: argparse.Namespace) -> int:
    settings = Settings.from_env()
    print("VS1A Real Provider Smoke")
    print(f"mode: {arguments.mode}")
    if not settings.deepseek_api_key:
        print("result: CREDENTIALS_MISSING")
        return 2

    source_path = arguments.source.resolve()
    text = source_path.read_text(encoding="utf-8")
    document = parse_text(text, filename=source_path.name)
    logger = LLMCallLogger()
    provider = DeepSeekProvider(
        api_key=settings.deepseek_api_key,
        base_url=settings.deepseek_base_url,
        fast_model=settings.llm_fast_model,
        quality_model=settings.llm_quality_model,
        timeout_seconds=settings.llm_timeout_seconds,
        max_retries=settings.llm_max_stage_retries,
        logger=logger,
    )
    state = AgentState(
        run_id="run_vs1a_smoke",
        project_id=arguments.project_id,
        source_artifact_id="source_vs1a_smoke",
    )

    try:
        result = await run_vs1a(
            provider,
            document.spans,
            chapter_id=f"chapter:{arguments.project_id}:0001",
            state=state,
            mode=VS1AMode(arguments.mode),
        )
    except VS1AExecutionError as exc:
        print(f"provider calls: {len(logger.records)}")
        print(f"error code: {exc.code}")
        print(f"task: {exc.task.value}")
        print(f"scene: {_display(exc.scene_id)}")
        print(f"cause type: {_display(exc.cause_type)}")
        print("result: FAIL")
        return 1
    except Exception as exc:  # noqa: BLE001 - CLI boundary must not print raw exception text
        print(f"provider calls: {len(logger.records)}")
        print("error code: VS1A_RUNNER_FAILED")
        print(f"cause type: {type(exc).__name__}")
        print("result: FAIL")
        return 1

    story = result.story_structure
    dialogue_count = len(story.dialogues) if story is not None else sum(
        len(item.dialogue_lines) for item in result.dialogue_results
    )
    unknown_count = sum(
        line.speaker_type is SpeakerType.UNKNOWN
        for item in result.dialogue_results
        for line in item.dialogue_lines
    )
    models = list(dict.fromkeys(
        trace.model for trace in result.call_traces if trace.model is not None
    ))
    prompt_versions = list(dict.fromkeys(
        trace.prompt_version for trace in result.call_traces
    ))
    repaired = [trace.repaired for trace in result.call_traces]

    print(f"provider calls: {len(logger.records)}")
    print(f"logical calls: {len(result.call_traces)}")
    print(f"model: {', '.join(models) if models else 'unavailable'}")
    print(f"prompt versions: {', '.join(prompt_versions)}")
    print(f"characters: {len(result.structure_core.structure.characters)}")
    print(f"scenes: {len(result.structure_core.structure.scenes)}")
    print(f"dialogues: {dialogue_count}")
    print(f"unknown speakers: {unknown_count}")
    print(f"pending: {len(result.pending_review_ids)}")
    print(f"final phase: {result.final_phase.value}")
    print(f"latency ms: {_display(_optional_total(t.latency_ms for t in result.call_traces))}")
    print(f"input tokens: {_display(_optional_total(t.input_tokens for t in result.call_traces))}")
    print(f"output tokens: {_display(_optional_total(t.output_tokens for t in result.call_traces))}")
    print(f"repaired: {repaired}")
    print("result: PASS")
    return 0


def main() -> None:
    raise SystemExit(asyncio.run(_run(_arguments())))


if __name__ == "__main__":
    main()
