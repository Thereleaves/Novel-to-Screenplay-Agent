import pytest

from scripts import run_holdout_second_unit as runner


@pytest.mark.parametrize('stage,calls', [('EXTRACT_STRUCTURE', 1), ('ATTRIBUTE_DIALOGUE', 0),
                                       ('ADAPT_SCENE', 0)])
async def test_only_one_structure_request_before_recording(tmp_path, stage, calls):
    provider = runner.StructureOnly(object(), tmp_path, 'test')
    provider.calls = calls
    with pytest.raises(ValueError, match='ONE_STRUCTURE_REQUEST_ONLY'):
        await provider.generate_json(stage=stage)
    assert provider.calls == calls and list(tmp_path.iterdir()) == []


def test_modified_accepted_parent_is_rejected(monkeypatch):
    monkeypatch.setattr(runner, 'sha', lambda path: 'changed')
    with pytest.raises(ValueError, match='PARENT_EVIDENCE_CHANGED'):
        runner.prepare()
