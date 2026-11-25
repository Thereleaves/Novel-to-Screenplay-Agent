"""Opt-in offline replay of the real browser omission; never calls a model."""
import hashlib
import json
import os

import pytest

from packages.agent.screenplay_content import ScreenplayContentError
from packages.agent.screenplay_normalization import RawScreenplayScene, normalize_screenplay_scene
from packages.domain import SourceSpan, StoryStructure
from packages.prompts.source_order_plan import build_required_recipient_cues
from scripts.serve_budgeted_browser import PROJECT, ROOT, preflight


@pytest.mark.parametrize(("directory", "required_text"), [
    ("borrowed-live-browser-20261116", "许宁对老陈说："),
    ("borrowed-v014-browser-20261117", "老陈对两人说："),
])
def test_captured_registered_alias_omission_is_rejected_without_mutating_evidence(directory, required_text):
    if os.environ.get("LIVE_BROWSER_EVIDENCE") != "1":
        pytest.skip("requires private frozen live-browser evidence")
    session, _, _, _, expected = preflight()
    path = ROOT / "data/real_acceptance" / directory / "structured-browser-004.json"
    original = path.read_bytes()
    raw = RawScreenplayScene.model_validate(json.loads(original)["response"])
    story = StoryStructure.model_validate(expected)
    spans = [SourceSpan.model_validate(s) for s in session.checkpoint()["payload"]["spans"]]
    scene = next(s for s in story.scenes if s.id == raw.source_scene_id)
    selected = [s for s in spans if s.id in scene.source_span_ids]
    cues = build_required_recipient_cues([d for d in story.dialogues if d.scene_id == scene.id],
        selected, [c for c in story.characters if c.id in scene.cast_ids])
    assert any(c["text"] == required_text for c in cues)
    before = raw.model_dump()
    with pytest.raises(ScreenplayContentError, match="VS1B_RECIPIENT_CUE_REQUIRED"):
        normalize_screenplay_scene(raw, scene=scene, structure=story, source_spans=spans,
            project_id=PROJECT, target_format="short_drama")
    assert raw.model_dump() == before
    assert hashlib.sha256(path.read_bytes()).digest() == hashlib.sha256(original).digest()
