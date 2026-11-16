"""Observed Flash output must not bypass the confirmed scene-heading contract."""
import pytest

from packages.agent.screenplay_content import ScreenplayContentError
from packages.domain import TimeOfDay
from packages.prompts.screenplay_generate_v0_1 import SYSTEM_MESSAGE, _scene_payload
from tests.agent.test_screenplay_normalization import _context, _normalize, _raw


def test_source_chapter_title_is_not_a_valid_screenplay_scene_heading():
    _, scene, story, spans = _context()
    scene.location = "第2号登记室"
    raw = _raw()
    raw.blocks[0].text = "第2章 第2号登记室"
    raw.blocks[0].transformation_type = "QUOTE"
    before = raw.model_dump()
    with pytest.raises(ScreenplayContentError, match="SCENE_HEADING_FORMAT_INVALID"):
        _normalize(raw, scene, story, spans)
    assert raw.model_dump() == before  # No silent rewriting of the failed output.


def test_explicit_neutral_heading_for_confirmed_room_and_day_is_valid():
    _, scene, story, spans = _context()
    scene.location = "第2号登记室"
    raw = _raw()
    raw.blocks[0].text = "场景 - 第2号登记室 - 白天"
    raw.blocks[0].transformation_type = "ADDITION"
    raw.blocks[0].source_span_ids = []
    raw.blocks[0].rationale = "仅格式化已确认的地点和时间，不推断内外景"
    normalized = _normalize(raw, scene, story, spans)
    assert normalized.blocks[0].text == raw.blocks[0].text


@pytest.mark.parametrize("time,label", [(None, "未知"), (TimeOfDay.UNKNOWN, "未知"),
    (TimeOfDay.DAWN, "清晨"), (TimeOfDay.DAY, "白天"),
    (TimeOfDay.DUSK, "黄昏"), (TimeOfDay.NIGHT, "夜")])
@pytest.mark.parametrize("location", ["", "第2号登记室", "庭院", "甲 - 乙"])
def test_heading_payload_formats_only_confirmed_metadata(time, label, location):
    _, scene, _, _ = _context()
    scene.location = location
    scene.time_of_day = time
    before = scene.model_dump()
    assert _scene_payload(scene)["expected_heading_text"] == f"场景 - {location or '地点未知'} - {label}"
    assert scene.model_dump() == before
    assert "逐字使用 scene.expected_heading_text" in SYSTEM_MESSAGE
    assert "章节名称，不是剧本场景标题" in SYSTEM_MESSAGE
