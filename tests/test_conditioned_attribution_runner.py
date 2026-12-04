import pytest

from scripts import run_holdout_conditioned_attribution as runner


@pytest.mark.parametrize('stage,count', [('ADAPT_SCENE', 0), ('EXTRACT_STRUCTURE', 0),
                                       ('ATTRIBUTE_DIALOGUE', 4)])
async def test_scope_and_request_cap_block_before_recording(tmp_path, stage, count):
    provider = runner.AttributionOnly(object(), tmp_path, 'test')
    provider.calls = count
    with pytest.raises(ValueError, match='ATTRIBUTION_SCOPE_OR_CALL_LIMIT'):
        await provider.generate_json(stage=stage)
    assert provider.calls == count and list(tmp_path.iterdir()) == []


def test_modified_parent_fails_before_loading_or_reviewing(monkeypatch):
    monkeypatch.setattr(runner, 'sha', lambda path: 'changed')
    with pytest.raises(ValueError, match='PARENT_EVIDENCE_CHANGED'):
        runner.prepare()
