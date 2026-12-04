from types import SimpleNamespace as NS

import pytest

from scripts.accept_holdout_first_unit import SPEAKERS, audit


def fixture():
    spans = [NS(id=f'src:d:0:{i}', paragraph_index=i, normalized_text='背景。') for i in range(16)]
    lines = []
    for i, name in SPEAKERS.items():
        texts = [f'第{i}段发言{j}。' for j in range(2 if i in (7, 11, 13) else 1)]
        spans[i].normalized_text = ''.join(f'“{t}”' for t in texts)
        lines.extend(NS(source_span_ids=[spans[i].id], speaker_id=name,
                        speaker_type=NS(value='CHARACTER'), text=t) for t in texts)
    lines.extend(NS(source_span_ids=[spans[0].id], speaker_id=None,
                    speaker_type=NS(value='NARRATOR'), text='背景。') for _ in range(4))
    story = NS(scenes=[NS(source_span_ids=[s.id for s in spans])], dialogues=lines,
               characters=[NS(id=name, canonical_name=name) for name in set(SPEAKERS.values())])
    return story, spans


def test_explicit_spoken_plan_checks_source_order_and_ownership():
    story, spans = fixture()
    assert audit(story, spans)['spoken_events'] == 12


@pytest.mark.parametrize('change', ['missing', 'owner', 'text', 'order', 'source', 'paragraph'])
def test_bad_coverage_or_identity_is_rejected(change):
    story, spans = fixture()
    if change == 'missing':
        story.dialogues.pop(0)
    elif change == 'owner':
        story.dialogues[0].speaker_id = '我'
    elif change == 'text':
        story.dialogues[0].text = '新增台词'
    elif change == 'order':
        story.dialogues[0], story.dialogues[1] = story.dialogues[1], story.dialogues[0]
    elif change == 'source':
        story.scenes[0].source_span_ids.reverse()
    elif change == 'paragraph':
        spans[0].paragraph_index = 99
    with pytest.raises(ValueError):
        audit(story, spans)
