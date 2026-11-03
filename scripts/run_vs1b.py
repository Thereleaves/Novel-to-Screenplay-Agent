"""Bounded one-scene VS1B diagnostic over the reviewed Golden fixture."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
from dataclasses import dataclass
from pathlib import Path

from packages.agent import (
    AgentState,
    VS1BExecutionError,
    VS1BResult,
    prepare_adapt_scene,
    run_vs1b_one_scene,
)
from packages.domain import (
    DialogueLine,
    Phase,
    Scene,
    ScreenplayScene,
    SourceSpan,
    StoryStructure,
)
from packages.infra import DeepSeekProvider, LLMCallLogger, LLMProvider
from scripts.eval_golden_dialogues import merge_golden_dialogues
from scripts.vs0_fixture import load_golden_inputs

DEFAULT_SCENE_ID = "scene:proj_golden:0001"
PROJECT_ID = "proj_golden"
TARGET_FORMAT = "short_drama"
MAX_OUTPUT_TOKENS = 8192
MAX_TIMEOUT_SECONDS = 120
MAX_PHYSICAL_CALLS = 4  # Two logical calls, each with at most one JSON schema repair.
REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
GOLDEN_COMPANION = (
    REPOSITORY_ROOT / "notes" / "fixtures" / "golden" / "expected_non_character_lines.json"
)


@dataclass(frozen=True)
class DiagnosticContext:
    scene: Scene
    structure: StoryStructure
    source_spans: list[SourceSpan]
    state: AgentState
    message_chars: int


def load_diagnostic_context(scene_id: str = DEFAULT_SCENE_ID) -> DiagnosticContext:
    """Project one Golden scene without treating other scenes as reviewed."""

    inputs = load_golden_inputs()
    if inputs.document.spans != inputs.fixture_spans:
        raise ValueError("Golden parser output differs from the reviewed SourceSpan fixture")
    matches = [scene for scene in inputs.structure.scenes if scene.id == scene_id]
    if len(matches) != 1 or not scene_id.startswith(f"scene:{PROJECT_ID}:"):
        raise ValueError("Expected one Golden scene in the diagnostic project")
    scene = matches[0]
    cast_ids = set(scene.cast_ids)
    span_ids = set(scene.source_span_ids)
    companion = json.loads(GOLDEN_COMPANION.read_text(encoding="utf-8"))
    ordered_lines = merge_golden_dialogues(
        inputs.structure.model_dump(mode="json"),
        companion,
        [span.model_dump(mode="json") for span in inputs.fixture_spans],
    )
    structure = StoryStructure(
        characters=[item for item in inputs.structure.characters if item.id in cast_ids],
        scenes=[scene],
        dialogues=[
            DialogueLine.model_validate(line)
            for line in ordered_lines
            if line["scene_id"] == scene_id
        ],
    )
    spans = [item for item in inputs.document.spans if item.id in span_ids]
    state = AgentState(
        run_id="run:proj_golden:vs1b-diagnostic",
        project_id=PROJECT_ID,
        source_artifact_id="source:proj_golden:fixture",
        phase=Phase.REVIEW,
    )
    plan = prepare_adapt_scene(
        state,
        scene=scene,
        structure=structure,
        source_spans=spans,
        target_format=TARGET_FORMAT,
    )
    if plan.task_status != "READY" or plan.messages is None:
        raise ValueError("Selected Golden scene still requires human review")
    return DiagnosticContext(
        scene=scene,
        structure=structure,
        source_spans=spans,
        state=state,
        message_chars=sum(len(item["content"]) for item in plan.messages),
    )


async def run_diagnostic(provider: LLMProvider, context: DiagnosticContext) -> VS1BResult:
    """Run the already bounded one-scene orchestration with an injected Provider."""

    return await run_vs1b_one_scene(
        provider,
        context.structure,
        context.source_spans,
        scene_id=context.scene.id,
        state=context.state,
        target_format=TARGET_FORMAT,
    )


def _write_private_scene(path: Path, scene: ScreenplayScene) -> None:
    """Create the opt-in output exclusively with owner-only permissions."""

    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as output:
        output.write(scene.model_dump_json(indent=2))


def _arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scene-id", default=DEFAULT_SCENE_ID)
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Generate once, with at most one targeted quote correction after local preflight.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Optional private path for the validated canonical ScreenplayScene JSON.",
    )
    return parser.parse_args()


async def _run(arguments: argparse.Namespace) -> int:
    if arguments.output is not None and not arguments.execute:
        print("result: OUTPUT_REQUIRES_EXECUTE")
        return 2
    try:
        context = load_diagnostic_context(arguments.scene_id)
    except Exception as exc:  # noqa: BLE001 - report only a safe type, never source text
        print(f"result: PREFLIGHT_FAILED ({type(exc).__name__})")
        return 2
    output = arguments.output.resolve() if arguments.output is not None else None
    if output is not None and (
        output.exists()
        or not output.parent.is_dir()
        or output.is_relative_to(REPOSITORY_ROOT)
    ):
        print("result: OUTPUT_PATH_INVALID")
        return 2

    print(f"scene: {context.scene.id}")
    print(f"source spans: {len(context.source_spans)}")
    print(f"reviewed lines: {len(context.structure.dialogues)}")
    print(f"prompt characters: {context.message_chars}")
    print(f"physical call cap: {MAX_PHYSICAL_CALLS}")
    if not arguments.execute:
        print("result: READY")
        return 0

    from apps.api.config import Settings

    settings = Settings.from_env()
    if not settings.deepseek_api_key:
        print("result: CREDENTIALS_MISSING")
        return 2
    logger = LLMCallLogger()
    provider = DeepSeekProvider(
        api_key=settings.deepseek_api_key,
        base_url=settings.deepseek_base_url,
        quality_model=settings.llm_quality_model,
        timeout_seconds=min(settings.llm_timeout_seconds, MAX_TIMEOUT_SECONDS),
        max_retries=0,
        max_output_tokens=MAX_OUTPUT_TOKENS,
        logger=logger,
    )
    try:
        result = await run_diagnostic(provider, context)
    except VS1BExecutionError as exc:
        print(f"physical calls: {len(logger.records)}")
        print(f"error code: {exc.code}")
        print(f"cause type: {exc.cause_type}")
        print("result: FAIL")
        return 1
    except Exception as exc:  # noqa: BLE001 - do not print source/raw response
        print(f"physical calls: {len(logger.records)}")
        print(f"result: RUNNER_FAILED ({type(exc).__name__})")
        return 1

    if result.screenplay_scene is None or result.logical_calls not in (1, 2):
        print("result: NOT_RUN")
        return 1
    if output is not None:
        try:
            _write_private_scene(output, result.screenplay_scene)
        except OSError as exc:
            print(f"result: OUTPUT_WRITE_FAILED ({type(exc).__name__})")
            return 1
    print(f"physical calls: {len(logger.records)}")
    print(f"blocks: {len(result.screenplay_scene.blocks)}")
    print(f"line references: {sum(block.line_id is not None for block in result.screenplay_scene.blocks)}")
    print(f"input tokens: {sum(record.prompt_tokens for record in logger.records)}")
    print(f"output tokens: {sum(record.completion_tokens for record in logger.records)}")
    print(f"latency ms: {sum(record.latency_ms for record in logger.records)}")
    print(f"repair calls: {sum(record.repaired for record in logger.records)}")
    print("result: PASS")
    return 0


def main() -> None:
    raise SystemExit(asyncio.run(_run(_arguments())))


if __name__ == "__main__":
    main()
