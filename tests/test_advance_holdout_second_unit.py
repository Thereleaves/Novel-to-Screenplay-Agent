from types import SimpleNamespace

import pytest

from scripts import advance_holdout_second_unit as runner


def spans():
    return [SimpleNamespace(id=f'src:d:0:{i}', paragraph_index=i,
        normalized_text=f'{i}我、四叔、短工、祥林嫂、卫老婆子、四婶、祥林嫂的婆婆。') for i in range(16, 39)]


def test_plan_covers_source_and_does_not_cast_absent_recalled_people():
    source = spans()
    parts = runner.build_parts(source)
    assert ''.join(p['summary'] for p in parts) == ''.join(s.normalized_text for s in source)
    assert len(parts) == 8
    assert all('祥林嫂' not in [c['name'] for c in p['cast']] for p in parts[:5])
    assert all('我' not in [c['name'] for c in p['cast']] for p in parts[5:])
    assert [c['name'] for c in parts[-1]['cast']] == ['卫老婆子', '祥林嫂的婆婆']


def test_missing_source_or_cast_is_rejected():
    source = spans()
    with pytest.raises(ValueError, match='UNIT1_SOURCE_SCOPE_CHANGED'):
        runner.build_parts(source[:-1])
    source[0].normalized_text = '没有人物称谓。'
    with pytest.raises(ValueError, match='CAST_SOURCE_REQUIRED'):
        runner.build_parts(source)


@pytest.mark.parametrize('stage,calls', [('ADAPT_SCENE', 0), ('EXTRACT_STRUCTURE', 0), ('ATTRIBUTE_DIALOGUE', 8)])
async def test_no_extra_stage_or_call(tmp_path, stage, calls):
    provider = runner.AttributionOnly(object(), tmp_path, 'test')
    provider.calls = calls
    with pytest.raises(ValueError, match='UNIT1_ATTRIBUTION_SCOPE_OR_LIMIT'):
        await provider.generate_json(stage=stage)
    assert list(tmp_path.iterdir()) == [] and provider.calls == calls
