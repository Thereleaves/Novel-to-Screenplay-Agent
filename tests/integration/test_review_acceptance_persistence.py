"""Reviewed Golden structure/checkpoint survive the existing storage adapters.

This verifies round-trip compatibility, not cross-adapter transaction atomicity.
"""

import asyncio

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from packages.agent import AgentState, prepare_adapt_scene, run_vs1b_one_scene
from packages.domain import SpeakerType, StoryStructure
from packages.infra import MockProvider
from packages.storage.artifacts import read_artifact, save_artifact
from packages.storage.db import Base
from packages.storage.models import Project
from packages.storage.runs import load_run, persist_run
from scripts.vs0_fixture import load_golden_inputs, resolve_golden_reviews


def test_golden_reviews_persist_and_reopen_scene_two_ready(tmp_path):
    inputs = load_golden_inputs()
    flow = resolve_golden_reviews(inputs.structure)
    engine = create_engine(f"sqlite:///{tmp_path / 'review.db'}")
    try:
        Base.metadata.create_all(engine)
        with Session(engine) as session:
            session.add(Project(id="proj_golden", name="Review acceptance"))
            session.commit()
            artifact = save_artifact(
                session, project_id="proj_golden", artifact_type="structure",
                data=flow.corrected_structure, data_dir=tmp_path / "artifacts",
            )
            data = flow.final_state.model_dump(mode="python")
            data["structure_artifact_id"] = artifact.id
            persist_run(session, AgentState.model_validate(data))
        with Session(engine) as session:
            state = load_run(session, flow.final_state.run_id)
            _, payload = read_artifact(session, artifact_id=state.structure_artifact_id)
            story = StoryStructure.model_validate(payload)
            scene = next(item for item in story.scenes if item.id == "scene:proj_golden:0002")
            plan = prepare_adapt_scene(
                state, scene=scene, structure=story, source_spans=inputs.document.spans,
                target_format="short_drama",
            )
            assert plan.task_status == "READY"
            assert plan.state.pending_review_ids == []
            assert plan.messages is not None
            lines = [line for line in story.dialogues if line.scene_id == scene.id]
            blocks = [{
                "block_type": "SCENE_HEADING",
                "text": f"内景 - {scene.location or '地点未知'} - {scene.time_of_day.value if scene.time_of_day else 'UNKNOWN'}",
                "source_span_ids": [scene.source_span_ids[0]],
                "transformation_type": "PARAPHRASE",
            }]
            blocks.extend({
                "block_type": (
                    "DIALOGUE" if line.speaker_type is SpeakerType.CHARACTER else "ACTION"
                ),
                "line_id": line.id, "speaker_id": line.speaker_id, "text": line.text,
                "confidence": line.confidence, "source_span_ids": line.source_span_ids,
                "transformation_type": "QUOTE",
            } for line in lines)
            result = asyncio.run(run_vs1b_one_scene(
                MockProvider({"ADAPT_SCENE": {"source_scene_id": scene.id, "blocks": blocks}}),
                story, inputs.document.spans, scene_id=scene.id, state=state,
                target_format="short_drama",
            ))
            assert result.task_status == "SUCCEEDED"
            assert result.logical_calls == 1
            assert len(lines) == 52
            assert result.screenplay_scene is not None
            assert sum(block.line_id is not None for block in result.screenplay_scene.blocks) == 52
    finally:
        engine.dispose()
