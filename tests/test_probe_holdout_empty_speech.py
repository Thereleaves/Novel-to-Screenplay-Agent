from types import SimpleNamespace

import pytest

from scripts import probe_holdout_empty_speech as runner


def result(text=runner.EXPECTED, speaker='four', pending=False):
    return SimpleNamespace(dialogue_lines=[SimpleNamespace(text=text, speaker_id=speaker,
        speaker_type=SimpleNamespace(value='CHARACTER'))], pending_review_ids=['x'] if pending else [])


def test_empty_and_complete_control():
    runner.check_result(SimpleNamespace(dialogue_lines=[]), empty=True)
    runner.check_result(result(), empty=False, expected_speaker='four')
    with pytest.raises(ValueError, match='EMPTY_CUE_PRODUCED_LINES'):
        runner.check_result(result(), empty=True)


@pytest.mark.parametrize('value', [result(text='invented'), result(speaker='other'), result(pending=True)])
def test_control_must_preserve_text_owner_and_readiness(value):
    with pytest.raises(ValueError, match='COMPLETE_SPEECH_CONTROL_FAILED'):
        runner.check_result(value, empty=False, expected_speaker='four')


@pytest.mark.parametrize('stage,calls', [('ADAPT_SCENE', 0), ('EXTRACT_STRUCTURE', 0), ('ATTRIBUTE_DIALOGUE', 2)])
async def test_scope_limit(tmp_path, stage, calls):
    provider = runner.ProbeOnly(object(), tmp_path, 'test')
    provider.calls = calls
    with pytest.raises(ValueError, match='PROBE_SCOPE_OR_LIMIT'):
        await provider.generate_json(stage=stage)
    assert not list(tmp_path.iterdir())
