"""Narrow, source-bound recipient protection; no semantic equivalence guesses."""
from copy import deepcopy

import pytest

from packages.agent.screenplay_content import ScreenplayContentError
from packages.agent.screenplay_normalization import RawBlock, normalize_screenplay_scene
from packages.agent.single_scene_execution import execute_single_scene
from packages.domain import Character, SpeakerType
from packages.prompts import screenplay_generate_v0_1 as prompt
from packages.prompts.source_order_plan import build_required_recipient_cues
from tests.agent.test_vs1b import RecordingFakeProvider, _inputs, _raw


def context(cue="甲对乙说：", opener="“", closer="”"):
    state, story, spans = _inputs()
    story.characters[0].canonical_name = "甲"
    story.characters.append(Character(id="char:demo:0002", canonical_name="乙"))
    story.scenes[0].cast_ids.append("char:demo:0002")
    text = cue + opener + story.dialogues[0].text + closer
    spans[0].normalized_text = spans[0].original_text = text
    return state, story, spans


def required(story, spans):
    return build_required_recipient_cues(story.dialogues, spans, story.characters)


@pytest.mark.parametrize("cue", ["甲对老乙说：", "甲问老乙："])
def test_registered_recipient_alias_is_preserved_literally_and_enforced(cue):
    _, story, spans = context(cue)
    story.characters[1].aliases = ["老乙"]
    assert required(story, spans)[0]["text"] == cue
    raw = _raw()
    with pytest.raises(ScreenplayContentError, match="VS1B_RECIPIENT_CUE_REQUIRED"):
        normalize(raw, story, spans)
    raw.blocks.insert(1, RawBlock(block_type="ACTION", text=cue,
        source_span_ids=[spans[0].id], transformation_type="QUOTE"))
    assert normalize(raw, story, spans).blocks[1].text == cue
    raw.blocks[1].text = cue.replace("老乙", "乙")
    with pytest.raises(ScreenplayContentError, match="VS1B_RECIPIENT_CUE_REQUIRED"):
        normalize(raw, story, spans)


@pytest.mark.parametrize("problem", ["unknown", "ambiguous", "canonical_collision", "pronoun"])
def test_alias_guard_does_not_infer_unknown_or_ambiguous_identity(problem):
    _, story, spans = context("甲对老乙说：" if problem != "pronoun" else "甲对他说：")
    if problem != "unknown":
        story.characters[1].aliases = ["老乙" if problem != "pronoun" else "他"]
    if problem == "ambiguous":
        story.characters[0].aliases = ["老乙"]
    if problem == "canonical_collision":
        story.characters.append(Character(id="char:demo:0003", canonical_name="老乙"))
    assert required(story, spans) == []


@pytest.mark.parametrize("cue", ["老甲对乙说：", "老甲问乙：", "老甲对两人说：", "老甲对老乙回答："])
def test_registered_speaker_alias_retains_source_name_and_recipient(cue):
    _, story, spans = context(cue)
    story.characters[0].aliases = ["老甲"]
    story.characters[1].aliases = ["老乙"]
    assert required(story, spans)[0]["text"] == cue
    payload = prompt.build_payload(story.scenes[0], story.characters, story.dialogues, spans,
                                  target_format="short_drama")
    assert payload["required_recipient_cues"][0]["text"] == cue
    raw = _raw()
    with pytest.raises(ScreenplayContentError, match="VS1B_RECIPIENT_CUE_REQUIRED"):
        normalize(raw, story, spans)
    raw.blocks.insert(1, RawBlock(block_type="ACTION", text=cue,
        source_span_ids=[spans[0].id], transformation_type="QUOTE"))
    assert normalize(raw, story, spans).blocks[1].text == cue
    raw.blocks[1].text = cue.replace("老甲", "甲")
    with pytest.raises(ScreenplayContentError, match="VS1B_RECIPIENT_CUE_REQUIRED"):
        normalize(raw, story, spans)


@pytest.mark.parametrize("problem", ["unknown", "wrong_speaker", "ambiguous", "canonical_collision", "pronoun"])
def test_speaker_alias_must_belong_uniquely_to_existing_line_speaker(problem):
    _, story, spans = context("他对乙说：" if problem == "pronoun" else "老甲对乙说：")
    if problem == "wrong_speaker":
        story.characters[1].aliases = ["老甲"]
    elif problem != "unknown":
        story.characters[0].aliases = ["他" if problem == "pronoun" else "老甲"]
    if problem == "ambiguous":
        story.characters[1].aliases = ["老甲"]
    elif problem == "canonical_collision":
        story.characters.append(Character(id="char:demo:0003", canonical_name="老甲"))
    assert required(story, spans) == []


def normalize(raw, story, spans):
    return normalize_screenplay_scene(raw, scene=story.scenes[0], structure=story,
        source_spans=spans, project_id="demo", target_format="short_drama")


@pytest.mark.parametrize("cue", ["甲对乙说：", "甲对两人说：", "甲对另外两人说：", "甲对众人问：", "甲对大家回答:", "甲问乙：", "甲问大家:"])
@pytest.mark.parametrize("quotes", [("“", "”"), ("「", "」"), ("『", "』"), ('"', '"'), ("＂", "＂")])
def test_explicit_source_cue_is_sent_losslessly_without_guessing(cue, quotes):
    _, story, spans = context(cue, *quotes)
    before = deepcopy((story, spans))
    cues = required(story, spans)
    assert cues == [{"line_id": story.dialogues[0].id, "source_span_id": spans[0].id, "text": cue}]
    payload = prompt.build_payload(story.scenes[0], story.characters, story.dialogues, spans,
                                  target_format="short_drama")
    assert payload["required_recipient_cues"] == cues
    assert (story, spans) == before


@pytest.mark.parametrize("cue", ["甲说：", "他对乙说：", "黑暗里甲对乙说：", "甲对陌生人说：",
    "甲低声对乙说：", "甲没有对乙说：", "乙对甲说：", "甲对乙说话了吗：",
    "甲问陌生人：", "甲问他：", "甲问候乙：", "甲没有问乙：", "乙问甲："])
def test_unsupported_context_is_not_falsely_certified(cue):
    _, story, spans = context(cue)
    assert required(story, spans) == []  # Still needs semantic review, not deletable.


@pytest.mark.parametrize("damage", ["trailing_action", "leading_space", "two_lines", "wrong_span", "multiple_spans", "inner_voice", "duplicate_name", "repeated_quote"])
@pytest.mark.parametrize("cue", ["甲对乙说：", "甲问乙："])
def test_no_forced_alignment_for_ambiguous_or_mixed_paragraphs(damage, cue):
    _, story, spans = context(cue)
    if damage == "trailing_action":
        spans[0].normalized_text += "她走了。"
    elif damage == "leading_space":
        spans[0].normalized_text = " " + spans[0].normalized_text
    elif damage == "two_lines":
        other = story.dialogues[0].model_copy(deep=True)
        other.id += "2"
        story.dialogues.append(other)
    elif damage == "wrong_span":
        story.dialogues[0].source_span_ids = ["src:elsewhere:0:0"]
    elif damage == "multiple_spans":
        story.dialogues[0].source_span_ids.append("src:elsewhere:0:0")
    elif damage == "inner_voice":
        story.dialogues[0].speaker_type = SpeakerType.INNER_VOICE
    elif damage == "duplicate_name":
        story.characters[1].canonical_name = "甲"
    else:
        spans[0].normalized_text += "Hello"
    assert required(story, spans) == []


@pytest.mark.parametrize("mutation", ["missing", "after", "wrong_source", "wrong_recipient", "parenthetical", "opener", "different_line", "not_adjacent"])
@pytest.mark.parametrize("cue_text", ["甲对乙说：", "甲问乙："])
def test_normalizer_blocks_lost_or_misplaced_recipient_before_quote_repair(mutation, cue_text):
    _, story, spans = context(cue_text)
    raw = _raw()
    cue = RawBlock(block_type="ACTION", text=cue_text, source_span_ids=[spans[0].id],
                   transformation_type="QUOTE")
    raw.blocks.insert(1, cue)
    if mutation == "missing":
        raw.blocks.pop(1)
    elif mutation == "after":
        raw.blocks.append(raw.blocks.pop(1))
    elif mutation == "wrong_source":
        cue.source_span_ids = []
    elif mutation == "wrong_recipient":
        cue.text = "甲对大家说："
    elif mutation == "parenthetical":
        cue.block_type = "PARENTHETICAL"
    elif mutation == "opener":
        cue.text += "“"
    elif mutation == "different_line":
        cue.line_id = "line:other:0001"
    else:
        raw.blocks.insert(2, cue.model_copy(update={"text": "另一个动作。"}))
    before = raw.model_dump()
    with pytest.raises(ScreenplayContentError, match="VS1B_RECIPIENT_CUE_REQUIRED") as caught:
        normalize(raw, story, spans)
    assert str(caught.value) == "VS1B_RECIPIENT_CUE_REQUIRED"
    assert raw.model_dump() == before


@pytest.mark.parametrize("cue", ["甲对乙说：", "甲问乙："])
def test_exact_source_cue_is_not_injected_or_merged_with_dialogue(cue):
    _, story, spans = context(cue)
    raw = _raw()
    raw.blocks.insert(1, RawBlock(block_type="ACTION", text=cue,
        source_span_ids=[spans[0].id], transformation_type="QUOTE"))
    before = raw.model_dump()
    result = normalize(raw, story, spans)
    assert [b.text for b in result.blocks[1:]] == [cue, "Hello"]
    assert raw.model_dump() == before


@pytest.mark.asyncio
@pytest.mark.parametrize("cue", ["甲对乙说：", "甲问乙："])
async def test_missing_recipient_fails_pipeline_without_repair_or_candidate(cue):
    state, story, spans = context(cue)
    state.structure_artifact_id = "structure:demo:1"
    raw = _raw()
    raw.blocks[-1].text = "WRONG QUOTE"  # Recipient error must precede paid QUOTE repair.
    provider = RecordingFakeProvider(raw)
    result = await execute_single_scene(provider, story, spans, state=state,
        structure_artifact_id=state.structure_artifact_id, scene_id=story.scenes[0].id,
        target_format="short_drama")
    assert result.outcome == "FAILED" and result.candidate is None
    assert len(provider.calls) == 1
    assert result.state.errors[-1].code == "VS1B_RECIPIENT_CUE_REQUIRED"
