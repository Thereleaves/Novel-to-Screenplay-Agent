"""Narrow offline literal checks, not automatic literary or semantic approval."""
from __future__ import annotations

import json

from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.run_literary_trial import OUTPUT, PROJECT, RUN, SOURCE, initial_session


def audit(story, oracle, source):
    names = {row['id']: row['canonical_name'] for row in story['characters']}
    spoken = [row for row in story['dialogues'] if row['speaker_type'] == 'CHARACTER']
    actual = [{'speaker': names.get(row['speaker_id']), 'text': row['text']} for row in spoken]
    thoughts = [row for row in story['dialogues'] if row['speaker_type'] == 'INNER_VOICE']
    # Strip only the explicit source attribution prefixes, not arbitrary text.
    expected_thoughts = [text.removeprefix('我想，').removeprefix('我暗想')
                         for text in oracle['non_spoken_thoughts']]
    thought_ok = len(thoughts) == len(expected_thoughts) and all(
        row['speaker_id'] is None and row['text'].rstrip('；') == expected
        and row['text'] in source for row, expected in zip(thoughts, expected_thoughts, strict=False))
    checks = {'exact_spoken_text_and_speakers': actual == oracle['dialogues'],
              'inner_voice_not_spoken': thought_ok,
              'unnamed_narrator_preserved': set(names.values()) == {'我', '孔乙己', '掌柜'}}
    # Fixed excerpt oracle only. Not a general NLP rule: mentioning somebody in
    # source text does not establish their physical presence in a particular scene.
    scenes = story.get('scenes', [])
    cast_ok = len(scenes) == 1 and {
        names.get(cid) for cid in scenes[0].get('cast_ids', [])} == {'孔乙己', '我'}
    return {'literal_checks': checks, 'literal_pass': all(checks.values()),
            'source_boundary_checks': {'only_evidenced_live_cast': cast_ok},
            'ready_for_content_review': all(checks.values()) and cast_ok,
            'spoken_count': len(spoken), 'inner_voice_count': len(thoughts),
            'semantic_approval': False, 'publication_allowed': False,
            'remaining_review': ['背景概述与本次事件边界', '动作意图与完成状态',
                                 '生成后的可表演性和内心话呈现']}


if __name__ == '__main__':
    session, _ = ChapterCheckpointStore(OUTPUT / 'chapters.sqlite', read_only=True).load(
        project_id=PROJECT, run_id=RUN, expected_source_sha256=initial_session().snapshot()['source_sha256'])
    snapshot = session.snapshot()
    story = snapshot['candidate']['story_structure'] if snapshot['candidate'] else snapshot['accepted_structure']
    oracle = json.loads(SOURCE.with_suffix('.expected.json').read_text())
    print(json.dumps(audit(story, oracle, SOURCE.read_text()), ensure_ascii=False, indent=2))
