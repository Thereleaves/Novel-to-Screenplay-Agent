import json

import pytest

from packages.agent import RawBlock, RawScreenplayScene, VS1BExecutionError
from packages.agent.narrative_layer_review import (
    build_reviewed_messages,
    narrative_context_fingerprint,
)
from packages.agent.narrative_presentation import presentation_plan
from tests.agent.test_narrative_dispatch import inputs, run
from tests.agent.test_vs1b import RecordingFakeProvider, _raw


def setup():
    state, story, spans, review = inputs()
    story.dialogues = []
    review["presentation"] = "LABELED_PROSE_V1"
    plan = presentation_plan({"review": review})
    raw = RawScreenplayScene(source_scene_id=story.scenes[0].id,
        blocks=[_raw().blocks[0], RawBlock(block_type="ACTION",
            text=plan[0]["prefix"] + "叙述者与来客此前相识。", source_span_ids=[spans[0].id],
            transformation_type="PARAPHRASE")])
    return state, story, spans, review, raw


def test_explicit_presentation_payload_and_success():
    state, story, spans, review, raw = setup()
    provider = RecordingFakeProvider(raw)
    result = run(provider, state, story, spans, review)
    assert result.task_status == "SUCCEEDED"
    payload = json.loads(provider.calls[0].messages[1]["content"])
    assert payload["narrative_presentation"][0]["prefix"] == "【背景说明·非口播｜N001】"
    assert "非引语中的第一人称" in provider.calls[0].messages[0]["content"]
    # This fake checks structure, not semantic equivalence of its invented fixture text.


@pytest.mark.parametrize("change", ["unlabeled", "empty", "extra", "wrong_prefix", "speaker"])
def test_invalid_rendering_is_not_success_or_repaired(change):
    state, story, spans, review, raw = setup()
    if change == "unlabeled":
        raw.blocks[1].text = spans[0].normalized_text
    elif change == "empty":
        raw.blocks[1].text = "【背景说明·非口播｜N001】"
    elif change == "extra":
        raw.blocks.append(raw.blocks[1].model_copy(deep=True))
    elif change == "speaker":
        raw.blocks[1].speaker_id = story.characters[0].id
    else:
        raw.blocks[1].text = "【本场动作｜N001】发生了什么。"
    provider = RecordingFakeProvider(raw)
    with pytest.raises(VS1BExecutionError):
        run(provider, state, story, spans, review)
    assert len(provider.calls) == 1


def test_reviewed_dialogue_scene_cannot_enable_presentation():
    state, story, spans, review = inputs()
    review["presentation"] = "LABELED_PROSE_V1"
    provider = RecordingFakeProvider(_raw())
    with pytest.raises(VS1BExecutionError):
        run(provider, state, story, spans, review)
    assert not provider.calls


def test_partial_scene_cannot_enable_presentation():
    _, story, spans, review, _ = setup()
    extra = spans[0].model_copy(deep=True, update={"id": "src:doc_demo:0:1", "paragraph_index": 1})
    spans.append(extra)
    story.scenes[0].source_span_ids.append(extra.id)
    review["context_fingerprint"] = narrative_context_fingerprint(story.scenes[0], spans)
    with pytest.raises(ValueError, match="REQUIRES_FULL_NON_DIALOGUE_SCENE"):
        build_reviewed_messages(story.scenes[0], story.characters, [], spans,
            target_format="话剧", review=review)
