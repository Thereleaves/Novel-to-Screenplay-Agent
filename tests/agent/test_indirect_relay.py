"""An earlier instruction narrated by a relay is not a new direct utterance."""
import json
import os
from copy import deepcopy

import pytest

from packages.agent.dialogue_normalization import RawDialogueSet, normalize_dialogue_set
from packages.agent.indirect_relay import unquoted_prior_relay
from packages.domain import SourceSpan, StoryStructure
from tests.agent.test_dialogue_normalization import _characters, _line, _scene, _span

PAYLOAD = "等手续办完再搬运。"
SOURCE = f"甲把乙昨天交代的事转告丙：{PAYLOAD}这是甲对先前安排的转述，乙此时不在场。"


@pytest.mark.parametrize("speaker_type", ["CHARACTER", "NARRATOR", "INNER_VOICE", "UNKNOWN"])
def test_indirect_relay_cannot_be_relabelled_or_confirmed_by_confidence(speaker_type):
    spans = [_span(i) for i in range(3)]
    spans[0] = spans[0].model_copy(update={"original_text": SOURCE, "normalized_text": SOURCE})
    line = _line(PAYLOAD, 0, speaker_type=speaker_type,
                 speaker_id=_characters()[0].id if speaker_type == "CHARACTER" else None,
                 confidence=1.0)
    line.cue_before = "Invented direct cue"
    raw = RawDialogueSet(lines=[line])
    before = deepcopy(raw.model_dump())
    with pytest.raises(ValueError, match="INDIRECT_RELAY_NOT_DIRECT_SPEECH"):
        normalize_dialogue_set(raw, _scene(), _characters(), spans)
    assert raw.model_dump() == before


@pytest.mark.parametrize("text", [
    f"甲把乙上午交代的事转达丙：{PAYLOAD}",
    f"甲复述之前的安排：{PAYLOAD}",
    f"甲转述乙昨晚的吩咐：{PAYLOAD}",
])
def test_bounded_prior_relay_grammar(text):
    assert unquoted_prior_relay(PAYLOAD, [text])


@pytest.mark.parametrize(("line", "text"), [
    (PAYLOAD, f"甲转告丙：{PAYLOAD}"),  # Unquoted direct speech can be legitimate.
    (PAYLOAD, f"甲说：{PAYLOAD}"),
    (PAYLOAD, f"上午甲转告丙：{PAYLOAD}"),
    (PAYLOAD, f"昨天甲转告丙：{PAYLOAD}"),
    (PAYLOAD, f"昨晚甲转达丙：{PAYLOAD}"),
    (PAYLOAD, f"甲站在上午整理过的书架旁转告丙：{PAYLOAD}"),
    (PAYLOAD, f"甲把乙昨天交代的事转告丙：“{PAYLOAD}”"),
    (PAYLOAD, f"甲说：“乙昨天转告丙：{PAYLOAD}”"),
    (PAYLOAD, f"甲心想，{PAYLOAD}"),
    (PAYLOAD, f"甲转述之前的安排后心想：{PAYLOAD}"),
    (PAYLOAD, f"甲转述之前的安排，随后说道：{PAYLOAD}"),
    (PAYLOAD, f"甲转述之前的安排：{PAYLOAD}甲又说：{PAYLOAD}"),
    ("改写出来的指令", SOURCE),
    (PAYLOAD, f"“甲转述之前的安排：{PAYLOAD}"),  # Broken quotes: abstain.
])
def test_do_not_reject_direct_speech_thought_or_ambiguous_text(line, text):
    assert not unquoted_prior_relay(line, [text])


def test_actual_captured_relay_is_rejected_without_changing_private_evidence():
    if os.environ.get("LIVE_BROWSER_EVIDENCE") != "1":
        pytest.skip("Requires private frozen fresh-story evidence")
    from scripts.serve_fresh_workflow import ROOT
    directory = ROOT / "data/real_acceptance/fresh-workflow-20261125"
    path = directory / "browser-click-f4c0d466-5826-48e9-950f-f72b44cc781d.json"
    original = path.read_bytes()
    saved = json.loads(original)["state"]
    story = StoryStructure.model_validate(saved["snapshot"]["candidate"]["story_structure"])
    response = directory / "structured-server-5d1e5daf7eba45b2a98f1b51dfd953e3-002.json"
    raw_bytes = response.read_bytes()
    raw = RawDialogueSet.model_validate(json.loads(raw_bytes)["response"])
    assert len(raw.lines) == 6
    with pytest.raises(ValueError, match="INDIRECT_RELAY_NOT_DIRECT_SPEECH"):
        normalize_dialogue_set(raw, story.scenes[0], story.characters,
            [SourceSpan.model_validate(s) for s in saved["source_spans"]])
    assert original == path.read_bytes()
    assert raw_bytes == response.read_bytes()
