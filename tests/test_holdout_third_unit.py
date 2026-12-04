from unittest.mock import AsyncMock

import pytest

from scripts import run_holdout_second_unit as common
from scripts import run_holdout_third_unit as runner


@pytest.mark.parametrize('live', [False, True])
async def test_third_unit_uses_explicit_checkpoint_and_scope(monkeypatch, live):
    execute = AsyncMock(return_value={'status': 'test'})
    monkeypatch.setattr(runner, 'execute', execute)
    assert await runner.run(live=live) == {'status': 'test'}
    execute.assert_awaited_once_with(live=live, parent=runner.PARENT,
        dest=runner.DEST, pins=runner.PINS, accepted_units=2)
    assert runner.PARENT != runner.DEST


def test_explicit_parent_pins_fail_before_load(tmp_path):
    parent = tmp_path / 'parent'
    parent.mkdir()
    (parent / 'chapters.sqlite').write_bytes(b'changed')
    with pytest.raises(ValueError, match='PARENT_EVIDENCE_CHANGED'):
        common.prepare(parent=parent, pins={'chapters.sqlite': 'wrong'}, accepted_units=2)
