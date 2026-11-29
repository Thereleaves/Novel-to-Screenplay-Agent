"""Read-only replay of saved real responses, not a new live model trial."""
import hashlib
import json
import os
from copy import deepcopy

import pytest

from packages.agent.dialogue_normalization import RawDialogueSet, normalize_dialogue_set
from packages.agent.dialogue_source_form import source_form_review_reasons
from packages.storage.chapter_checkpoints import ChapterCheckpointStore
from scripts.run_kong_yiji_successor import OUTPUT, PROJECT, RUN, SOURCE, fresh

pytestmark = pytest.mark.skipif(os.environ.get('KONG_FULL_EVIDENCE') != '1',
                                reason='private saved real responses, explicit opt-in')


@pytest.fixture
def evidence():
    paths = [OUTPUT / 'chapters.sqlite', OUTPUT / 'budget.sqlite', OUTPUT / 'STOP.json', SOURCE,
             *(OUTPUT / f'structured-step-1-continue-{i:03}.json' for i in range(1, 8))]
    before = {path: hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}
    initial = fresh()  # Parses source only; does not construct a model Provider.
    saved, revision = ChapterCheckpointStore(paths[0], read_only=True).load(project_id=PROJECT,
        run_id=RUN, expected_source_sha256=initial.snapshot()['source_sha256'])
    assert revision == 2
    assert saved.snapshot()['accepted_chapters'] == 0 and saved.generation_result() is None
    assert not saved.snapshot()['publication_allowed']
    raw = [RawDialogueSet.model_validate(json.loads(path.read_text())['response']) for path in paths[4:]]
    yield saved, initial._spans, raw
    assert {path: hashlib.sha256(path.read_bytes()).hexdigest() for path in paths} == before


def test_frozen_first_scene_subject_cut_is_rejected_without_edit(evidence):
    saved, spans, raw = evidence
    core = saved._candidate.structure_core.structure
    before = deepcopy(raw[0].model_dump())
    with pytest.raises(ValueError, match='REPORTED_SPEECH_SUBJECT_TRUNCATED'):
        normalize_dialogue_set(raw[0], core.scenes[0], core.characters, spans)
    assert raw[0].model_dump() == before
    first = raw[0].lines[0]
    assert source_form_review_reasons(first.text, first.speaker_type, first.evidence_level,
        first.confidence, [s.normalized_text for s in spans if s.id in first.span_ids]) == [
            'UNQUOTED_SPEECH_FORM_UNVERIFIED']


def test_frozen_scenes_two_to_seven_only_add_known_type_review(evidence):
    saved, spans, raw = evidence
    core = saved._candidate.structure_core.structure
    original = {line.id: line for line in saved._candidate.story_structure.dialogues}
    flagged = 'line:scene:full-kong-yiji:0002:0011'
    pending = []
    replayed = []
    for index in range(1, 7):
        before = deepcopy(raw[index].model_dump())
        result = normalize_dialogue_set(raw[index], core.scenes[index], core.characters, spans)
        assert raw[index].model_dump() == before
        pending.extend(result.pending_review_ids)
        replayed.extend(result.dialogue_lines)
        for line in result.dialogue_lines:
            expected = original[line.id].model_dump(mode='json')
            if line.id == flagged:
                expected['review_status'] = 'PENDING'
                assert result.review_payloads[-1].source_form_review_reasons == [
                    'NON_CHARACTER_INFERRED_TYPE', 'INNER_VOICE_SOURCE_CUE_UNVERIFIED']
            assert line.model_dump(mode='json') == expected
    assert pending == [flagged]
    assert len(replayed) == 40
    assert len([line for line in replayed if line.text == '温一碗酒。']) == 2
    assert len([line for line in replayed if '十九个钱' in line.text and
                line.scene_id == 'scene:full-kong-yiji:0007']) == 2
    thoughts = [line for line in replayed if line.scene_id == 'scene:full-kong-yiji:0003'
                and line.speaker_type.value == 'INNER_VOICE']
    assert len(thoughts) == 2 and all(line.review_status.value == 'NOT_REQUIRED' for line in thoughts)


def test_old_checkpoint_is_readable_not_retroactively_certified(evidence):
    saved, _, _ = evidence
    snapshot = saved.snapshot()
    assert snapshot['candidate']['pending_review_ids'] == []  # Historical v0.1.3 behavior.
    assert snapshot['candidate']['state']['prompt_versions']['dialogue_attribute'] == 'v0.1.3'
    assert 'source_form_review_reasons' not in snapshot['candidate']['dialogue_results'][1]['review_payloads'][-1]
    assert (OUTPUT / 'STOP.json').is_file()
