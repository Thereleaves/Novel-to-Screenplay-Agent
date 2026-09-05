import pytest

from packages.domain import (
    make_character_id,
    make_correction_rule_id,
    make_dialogue_line_id,
    make_rolebook_id,
    make_scene_id,
    make_screenplay_block_id,
)


def test_id_helpers_are_deterministic() -> None:
    assert make_character_id("proj_demo", 1) == make_character_id("proj_demo", 1)


def test_id_helpers_use_frozen_prefixes_and_zero_padding() -> None:
    scene_id = make_scene_id("proj_demo", 1)
    character_id = make_character_id("proj_demo", 2)

    assert character_id == "char:proj_demo:0002"
    assert scene_id == "scene:proj_demo:0001"
    assert make_dialogue_line_id(scene_id, 3) == "line:scene:proj_demo:0001:0003"
    assert make_screenplay_block_id(scene_id, 4) == "block:scene:proj_demo:0001:0004"
    assert make_rolebook_id("proj_demo", character_id) == (
        "rolebook:proj_demo:char:proj_demo:0002"
    )
    assert make_correction_rule_id("proj_demo", 5) == "rule:proj_demo:0005"


@pytest.mark.parametrize("ordinal", [0, -1])
def test_ordinal_ids_reject_non_positive_values(ordinal: int) -> None:
    with pytest.raises(ValueError):
        make_scene_id("proj_demo", ordinal)
