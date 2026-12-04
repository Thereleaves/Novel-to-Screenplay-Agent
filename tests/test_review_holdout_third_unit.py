from types import SimpleNamespace

import pytest

from scripts import review_holdout_third_unit as runner


def spans():
    return [SimpleNamespace(id=f'src:test:0:{i}', paragraph_index=i,
        normalized_text=f'{i}四叔、婆婆、四婶、卫老婆子、阿牛、祥林嫂。') for i in range(39, 64)]


def test_exact_source_coverage_order_and_reported_cast_excluded():
    source = spans()
    parts = runner.build_parts(source)
    assert len(parts) == 7
    assert ''.join(p['summary'] for p in parts) == ''.join(s.normalized_text for s in source)
    assert [c['name'] for c in parts[1]['cast']] == ['四婶', '四叔']
    assert [c['name'] for c in parts[5]['cast']] == ['卫老婆子', '四婶']
    assert [c['name'] for c in parts[2]['cast']] == ['四婶', '阿牛']
    assert all(p['location'] is None for p in parts[:-1])
    assert parts[-1]['location'] == '四叔家的堂前'


def test_source_alias_is_preserved_not_rewritten():
    source = spans()
    source[12].normalized_text = '只有四嫂，每当这些时候，她往往自言自语。'
    part = runner.build_parts(source)[4]
    assert part['summary'] == source[12].normalized_text
    assert part['cast'][0]['name'] == '四婶'
    assert part['cast'][0]['citations'][0]['quote'] == source[12].normalized_text


def test_missing_source_or_participant_fails_closed():
    source = spans()
    with pytest.raises(ValueError, match='UNIT2_SOURCE_SCOPE_CHANGED'):
        runner.build_parts(source[:-1])
    source[5].normalized_text = '无人物证据。'
    with pytest.raises(ValueError, match='CAST_SOURCE_REQUIRED'):
        runner.build_parts(source)


def test_stale_evidence_fails_before_restore(monkeypatch):
    monkeypatch.setattr(runner, 'sha', lambda path: 'changed')
    with pytest.raises(ValueError, match='PARENT_EVIDENCE_CHANGED'):
        runner.prepare()
