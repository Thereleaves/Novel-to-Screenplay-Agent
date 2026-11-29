"""Multi-scene source-form gates through durable commands; fake Provider only."""
from copy import deepcopy

import pytest

from packages.agent.chapter_analysis import ChapterAnalysisSession
from packages.agent.chapter_runtime import ChapterRuntime
from packages.agent.vs1a import VS1AExecutionError
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from tests.agent.test_vs1a import (
    ALICE_ID,
    BOB_ID,
    RecordingFakeProvider,
    _dialogue,
    _raw_structure,
    _spans,
    _state,
)


def fixture(*, cut_subject=False):
    texts = ['Alice说：“明天见。”', 'Bob心想，我也得回去了。', '街上安静了。']
    if cut_subject:
        texts[0] = 'Alice又说我干不了这事。'
    source = [s.model_copy(update={'original_text': text, 'normalized_text': text})
              for s, text in zip(_spans(), texts, strict=True)]
    lines = [_dialogue(0, speaker_id=ALICE_ID),
             _dialogue(1, speaker_id=None, speaker_type='INNER_VOICE'),
             _dialogue(2, speaker_id=None, speaker_type='NARRATOR')]
    for line_set, text in zip(lines, ['干不了这事。' if cut_subject else '明天见。',
                                     '我也得回去了。', texts[2]], strict=True):
        line_set.lines[0].text = text
    # This valid thought is deliberately uncertain. An explicit review, not a
    # non-character label or high confidence, is required before acceptance.
    lines[1].lines[0].evidence_level = 'E5'
    provider = RecordingFakeProvider([_raw_structure(), *lines])
    return ChapterAnalysisSession(source, state=_state()), provider


@pytest.mark.asyncio
async def test_bad_first_scene_stops_later_attribution_and_survives_restart(tmp_path):
    run, provider = fixture(cut_subject=True)
    with pytest.raises(VS1AExecutionError) as error:
        await run.analyze_next(provider)
    assert error.value.code == 'VS1A_DIALOGUE_NORMALIZATION_FAILED'
    assert error.value.scene_id == 'scene:proj_test:0001'
    assert [call.stage for call in provider.calls] == ['EXTRACT_STRUCTURE', 'ATTRIBUTE_DIALOGUE']
    failed = run.snapshot()
    assert failed['status'] == 'FAILED' and failed['accepted_chapters'] == 0
    assert failed['candidate'] is None and run.generation_result() is None
    assert not failed['publication_allowed']
    store = ChapterCheckpointStore(tmp_path / 'failed.sqlite')
    store.save(run, expected_revision=0, request_id='failed')
    restored, revision = store.load(project_id=failed['project_id'], run_id=failed['run_id'],
                                    expected_source_sha256=failed['source_sha256'])
    assert revision == 1 and restored.snapshot() == failed
    after = RecordingFakeProvider([])
    with pytest.raises(ValueError, match='EXPLICIT_RETRY'):
        await restored.analyze_next(after)
    assert after.calls == []


@pytest.mark.asyncio
async def test_pending_non_character_blocks_accept_and_generate_after_reopen(tmp_path):
    run, provider = fixture()
    store = ChapterCheckpointStore(tmp_path / 'pending.sqlite')
    store.save(run, expected_revision=0, request_id='initial')
    snapshot = run.snapshot()
    owner = {'project_id': snapshot['project_id'], 'run_id': snapshot['run_id'],
             'source_sha256': snapshot['source_sha256']}
    runtime = ChapterRuntime(store)
    result = await runtime.execute(**owner, expected_revision=1, request_id='analyze',
                                   action='analyze', provider=provider)
    assert result['status'] == 'SUCCEEDED'
    assert len(provider.calls) == 4
    snapshot = result['snapshot']
    line_id = 'line:scene:proj_test:0002:0001'
    assert snapshot['candidate']['pending_review_ids'] == [line_id]
    raw_result = deepcopy(snapshot['candidate']['dialogue_results'][1])
    assert raw_result['review_payloads'][0]['source_form_review_reasons'] == ['NON_CHARACTER_INFERRED_TYPE']
    store = ChapterCheckpointStore(store.path)  # Fresh process-equivalent reader.
    restored, revision = store.load(project_id=owner['project_id'], run_id=owner['run_id'],
                                    expected_source_sha256=owner['source_sha256'])
    assert revision == 2 and restored.snapshot() == snapshot
    runtime = ChapterRuntime(store)
    blocked = await runtime.execute(**owner, expected_revision=2, request_id='blocked-accept',
                                    action='accept', arguments={'decisions': {ALICE_ID: None, BOB_ID: None}})
    assert blocked['status'] == 'FAILED'
    assert blocked['snapshot'] == snapshot
    unused = RecordingFakeProvider([])
    blocked_generation = await runtime.execute(**owner, expected_revision=3, request_id='blocked-generate',
        action='generate', arguments={'target_format': 'screenplay'}, provider=unused)
    assert blocked_generation['status'] == 'FAILED' and unused.calls == []
    assert blocked_generation['snapshot'] == snapshot
    assert restored.generation_result() is None and not snapshot['publication_allowed']
    reviewed = await runtime.execute(**owner, expected_revision=4, request_id='review', action='review_dialogue',
        arguments={'review_id': line_id, 'decision_id': 'decision:thought', 'expected_speaker_id': None})
    assert reviewed['status'] == 'SUCCEEDED'
    assert reviewed['snapshot']['candidate']['dialogue_results'][1] == raw_result
    assert reviewed['snapshot']['candidate']['story_structure']['dialogues'][1]['review_status'] == 'APPROVED'
    accepted = await runtime.execute(**owner, expected_revision=5, request_id='accept', action='accept',
                                     arguments={'decisions': {ALICE_ID: None, BOB_ID: None}})
    assert accepted['status'] == 'SUCCEEDED'
    assert len(accepted['snapshot']['accepted_structure']['scenes']) == 3
    restored, revision = store.load(project_id=owner['project_id'], run_id=owner['run_id'],
                                    expected_source_sha256=owner['source_sha256'])
    assert revision == 6 and restored.snapshot() == accepted['snapshot']
    assert restored.generation_result() is None and not restored.snapshot()['publication_allowed']
