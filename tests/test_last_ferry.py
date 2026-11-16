from copy import deepcopy

import pytest

from scripts.audit_narrative_coverage import audit
from scripts.check_last_ferry import event_audit, inputs


def exact_candidate():
    fixture, spans, story, _state = inputs()
    by_span = {d.source_span_ids[0]: d for d in story.dialogues}
    scenes = []
    for scene in story.scenes:
        blocks = []
        for span in spans:
            if span.id not in scene.source_span_ids:
                continue
            line = by_span.get(span.id)
            if line:
                blocks.extend([
                    {"block_type": "ACTION", "text": line.cue_before, "source_span_ids": [span.id]},
                    {"block_type": "DIALOGUE", "text": line.text, "source_span_ids": [span.id],
                     "line_id": line.id, "speaker_id": line.speaker_id}])
            else:
                blocks.append({"block_type": "ACTION", "text": span.normalized_text, "source_span_ids": [span.id]})
        scenes.append({"blocks": blocks})
    return fixture, spans, story, {"screenplay": {"scenes": scenes}}


def test_fixture_explicit_structure_and_independent_repeated_events():
    f, spans, story, candidate = exact_candidate()
    assert (len(spans), len(story.characters), len(story.scenes), len(story.dialogues)) == (24, 4, 3, 12)
    repeated = [d for d in story.dialogues if d.text == "等一下。"]
    assert len(repeated) == 2 and repeated[0].speaker_id != repeated[1].speaker_id
    assert repeated[0].source_span_ids != repeated[1].source_span_ids
    assert event_audit(f, spans, candidate)["status"] == "PASS_LITERAL_EVENTS_ONLY"
    assert audit([s.model_dump(mode="json") for s in spans], story.model_dump(mode="json"),
                 {"outcome": "READY_CANDIDATE", "candidate": candidate})["status"] == "PASS_LITERAL_COVERAGE_ONLY"


@pytest.mark.parametrize("change", ["speaker", "missing_line", "event", "reverse_edge", "overlap_scene"])
def test_oracle_rejects_source_mismatch(change):
    fixture = deepcopy(inputs()[0])
    if change == "speaker":
        fixture["dialogues"][0]["speaker"] = "陈叔"
    elif change == "missing_line":
        fixture["dialogues"].pop()
    elif change == "event":
        fixture["events"][0]["literal"] = "已经按下按钮"
    elif change == "reverse_edge":
        fixture["event_order"][0].reverse()
    else:
        fixture["scenes"][1]["first"] = 7
    with pytest.raises(ValueError):
        inputs(fixture)


@pytest.mark.parametrize("change", ["negation", "source", "order", "duplicate"])
def test_event_gate_catches_literal_regressions(change):
    f, spans, _, candidate = exact_candidate()
    blocks = candidate["screenplay"]["scenes"][0]["blocks"]
    block = next(b for b in blocks if "没有按下按钮" in b["text"])
    if change == "negation":
        block["text"] = block["text"].replace("没有按下按钮", "按下了按钮")
    elif change == "source":
        block["source_span_ids"] = [spans[0].id]
    elif change == "order":
        blocks.remove(block)
        blocks.append(block)
    else:
        blocks.append(deepcopy(block))
    assert event_audit(f, spans, candidate)["status"] == "REVIEW_REQUIRED"


def test_live_request_cap_blocks_before_missing_ledger_is_opened(tmp_path, monkeypatch):
    from scripts.run_last_ferry import LimitedBudget
    budget = LimitedBudget(tmp_path / "absent.sqlite")
    monkeypatch.setattr(budget, "status", lambda: {"new_attempts": 129})
    with pytest.raises(ValueError, match="SIX_REQUEST_LIMIT"):
        budget.reserve(model="deepseek-flash", messages=[], response_format=None)
    assert not budget.path.exists()


def test_whole_generation_preflight_has_explicit_reviewed_structure_binding():
    from packages.agent.multi_scene_plan import build_multi_scene_plan
    from scripts.check_last_ferry import STRUCTURE_ID
    _, spans, story, state = inputs()
    assert build_multi_scene_plan(story, spans, state=state, structure_artifact_id=STRUCTURE_ID).status == "READY"
