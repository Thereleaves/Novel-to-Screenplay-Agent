import json
import os
from copy import deepcopy

import pytest

from packages.agent.single_scene_execution import execute_single_scene
from scripts.retest_registered_recipient import scoped_context
from tests.agent.test_vs1b import RecordingFakeProvider, _inputs, _raw


@pytest.mark.asyncio
async def test_scoping_reaches_generation_without_changing_source():
    state, story, spans = _inputs()
    state.structure_artifact_id = "structure:demo:1"
    inputs = {"state": state.model_dump(mode="json"), "structure": story.model_dump(mode="json"),
              "spans": [s.model_dump(mode="json") for s in spans]}
    original = deepcopy(inputs)
    scoped, selected, ready = scoped_context(inputs, 0)
    provider = RecordingFakeProvider(_raw())
    result = await execute_single_scene(provider, scoped, selected, state=ready,
        structure_artifact_id=state.structure_artifact_id, scene_id=scoped.scenes[0].id,
        target_format="short_drama")
    assert result.candidate is not None
    assert len(provider.calls) == 1
    assert inputs == original


def test_frozen_live_retest_has_exact_recipient_and_no_waiver():
    if os.environ.get("LIVE_RECIPIENT_RETEST") != "1":
        pytest.skip("requires private live recipient retest evidence")
    from scripts.retest_registered_recipient import ROOT
    from scripts.serve_replay_readback import frozen_files

    report = json.loads((ROOT / "notes/reviews/A_REGISTERED_RECIPIENT_RETEST_2026-11-17.json").read_text())
    _, files = frozen_files(ROOT, report)
    checked = files["content-audit.json"]
    assert checked["literal_audit"]["coverage"]["status"] == "PASS_LITERAL_COVERAGE_ONLY"
    assert checked["decisions"] == checked["unresolved_span_ids"] == []
    blocks = files["scene-04.json"]["screenplay"]["scenes"][0]["blocks"]
    cues = [i for i, b in enumerate(blocks) if b["text"] == "许宁对老陈说："]
    assert len(cues) == 1
    cue, line = blocks[cues[0]], blocks[cues[0] + 1]
    assert cue["block_type"] == "ACTION" and line["block_type"] == "DIALOGUE"
    assert cue["source_span_ids"] == line["source_span_ids"]
    assert line["text"] == "这处先记成待核对，原来的字我不改。"
    assert files["receipt.json"]["budget"]["new_attempts"] == 154
