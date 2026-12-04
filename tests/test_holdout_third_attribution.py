import pytest

from scripts import run_holdout_third_attribution as runner


@pytest.mark.parametrize('stage,calls', [('EXTRACT_STRUCTURE', 0), ('ADAPT_SCENE', 0),
                                       ('ATTRIBUTE_DIALOGUE', 7)])
async def test_scope_and_call_limit(tmp_path, stage, calls):
    provider = runner.AttributionOnly(object(), tmp_path, 'test')
    provider.calls = calls
    with pytest.raises(ValueError, match='UNIT2_ATTRIBUTION_SCOPE_OR_LIMIT'):
        await provider.generate_json(stage=stage)
    assert provider.calls == calls and not list(tmp_path.iterdir())


def test_parent_integrity(monkeypatch):
    monkeypatch.setattr(runner, 'sha', lambda path: 'changed')
    with pytest.raises(ValueError, match='PARENT_EVIDENCE_CHANGED'):
        runner.prepare()
