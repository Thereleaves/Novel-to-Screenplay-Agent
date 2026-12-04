from types import SimpleNamespace as NS

import pytest

from scripts.accept_holdout_second_unit import SPEAKERS, audit


def fixture():
    spans = [NS(id=f'src:d:0:{i}', paragraph_index=i, normalized_text='背景。') for i in range(16, 39)]
    lookup = {s.paragraph_index: s for s in spans}
    lines = []
    for i, name in SPEAKERS.items():
        text = f'原段{i}发言。'
        lookup[i].normalized_text = f'“{text}”'
        lines.append(NS(source_span_ids=[lookup[i].id], text=text,
                        speaker_type=NS(value='CHARACTER'), speaker_id=name))
    lines.extend(NS(source_span_ids=[spans[0].id], text='背景。', speaker_type=NS(value='NARRATOR')) for _ in range(6))
    return NS(scenes=[NS(source_span_ids=[s.id for s in spans])], dialogues=lines,
              characters=[NS(id=n, canonical_name=n) for n in set(SPEAKERS.values())]), spans


def test_source_plan_accepts_all_eleven_spoken_events():
    story, spans = fixture()
    audit(story, spans)


def test_speaker_cue_paragraph_may_precede_actual_quote_reference():
    story, spans = fixture()
    story.dialogues[0].source_span_ids.insert(0, spans[1].id)
    audit(story, spans)
    story.dialogues[0].source_span_ids.pop()
    with pytest.raises(ValueError, match='UNIT1_SPOKEN_TEXT_ORDER_OR_OWNER_CHANGED'):
        audit(story, spans)


@pytest.mark.parametrize('change', ['omit', 'owner', 'source', 'nonspoken'])
def test_changed_record_or_source_blocks_acceptance(change):
    story, spans = fixture()
    if change == 'omit':
        story.dialogues.pop(0)
    elif change == 'owner':
        story.dialogues[0].speaker_id = '我'
    elif change == 'source':
        story.scenes[0].source_span_ids.reverse()
    else:
        story.dialogues[-1].text = '新增内容'
    with pytest.raises(ValueError):
        audit(story, spans)
