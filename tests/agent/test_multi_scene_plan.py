"""Offline planning boundary. No model calls and no production rollout."""
import copy

import pytest

from packages.agent.multi_scene_plan import MultiScenePlanError, build_multi_scene_plan
from packages.agent.state import AgentState
from packages.domain import Phase
from tests.agent.test_source_order import context


def inputs():
    data = context(["第一场。", "第二场。"], [("第一场。", True, 0), ("第二场。", True, 1)])
    story = data["structure"]
    scene = story.scenes[0]
    second = scene.model_copy(deep=True, update={
        "id": "scene:demo:0002", "source_span_ids": ["src:doc:0:1"],
    })
    scene.source_span_ids = ["src:doc:0:0"]
    story.scenes = [second, scene]  # Input order is deliberately reversed.
    story.dialogues[1].scene_id = second.id
    state = AgentState(run_id="run:demo:1", project_id="demo", phase=Phase.ADAPT,
                       source_artifact_id="source:demo:1", structure_artifact_id="structure:demo:v1")
    return story, data["source_spans"], state


def run(story, spans, state):
    return build_multi_scene_plan(story, spans, state=state,
                                  structure_artifact_id="structure:demo:v1")


def test_orders_scenes_and_keeps_global_identity_without_mutation():
    story, spans, state = inputs()
    before = copy.deepcopy((story, spans, state))
    plan = run(story, spans, state)
    assert plan.status == "READY"
    assert [s.scene_id for s in plan.scenes] == ["scene:demo:0001", "scene:demo:0002"]
    assert plan.scenes[0].cast_ids == plan.scenes[1].cast_ids
    assert plan.scenes[1].line_ids == (story.dialogues[1].id,)
    assert (story, spans, state) == before
    assert run(story, spans[::-1], state) == plan


@pytest.mark.parametrize("gate", ["pending", "unknown", "checkpoint"])
def test_any_scene_review_blocks_whole_plan(gate):
    story, spans, state = inputs()
    line = story.dialogues[1]
    if gate == "pending":
        line.review_status = "PENDING"
    elif gate == "unknown":
        line.speaker_type, line.speaker_id = "UNKNOWN", None
    else:
        state.pending_review_ids = [line.id]
    plan = run(story, spans, state)
    assert plan.status == "BLOCKED_REVIEW"
    assert plan.pending_review_ids == (line.id,)


@pytest.mark.parametrize("damage", [
    "stale", "running", "duplicate_scene", "duplicate_line", "duplicate_span",
    "overlap", "missing_span", "orphan", "wrong_cast", "line_evidence",
    "review_id", "multi_document", "coordinates", "empty",
])
def test_rejects_unsafe_plans_with_redacted_errors(damage):
    story, spans, state = inputs()
    if damage == "stale":
        state.structure_artifact_id = "other"
    elif damage == "running":
        state.lifecycle_status = "RUNNING"
    elif damage == "duplicate_scene":
        story.scenes.append(story.scenes[0])
    elif damage == "duplicate_line":
        story.dialogues.append(story.dialogues[0])
    elif damage == "duplicate_span":
        spans.append(spans[0])
    elif damage == "overlap":
        story.scenes[0].source_span_ids.append("src:doc:0:0")
    elif damage == "missing_span":
        story.scenes[0].source_span_ids = ["missing"]
    elif damage == "orphan":
        story.dialogues[0].scene_id = "missing"
    elif damage == "wrong_cast":
        story.scenes[1].cast_ids = []
    elif damage == "line_evidence":
        story.dialogues[0].source_span_ids = ["src:doc:0:1"]
    elif damage == "review_id":
        state.pending_review_ids = ["missing"]
    elif damage == "multi_document":
        spans[1].document_id = "other"
    elif damage == "coordinates":
        spans[1].paragraph_index = 0
    elif damage == "empty":
        story.scenes = []
    with pytest.raises(MultiScenePlanError) as error:
        run(story, spans, state)
    assert "第一场" not in str(error.value)
    assert error.value.__context__ is None
