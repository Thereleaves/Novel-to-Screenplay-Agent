import asyncio
import hashlib
import json

import pytest
from pydantic import BaseModel

from scripts import run_direct_generation_holdout as runner


def test_frozen_validation_detects_source_and_added_code(tmp_path, monkeypatch):
    source = tmp_path / 'source.txt'
    source.write_text('test source', encoding='utf-8')
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    monkeypatch.setattr(runner, 'SOURCE_SHA', digest)
    folder = tmp_path / 'packages/agent'
    folder.mkdir(parents=True)
    plan = {'status': 'FROZEN_NOT_EXECUTED', 'source_sha256': digest, 'implementation_sha256': {}}
    (tmp_path / 'plan.json').write_text(json.dumps(plan))
    assert runner.validate_frozen(tmp_path, tmp_path) == plan
    (folder / 'new.py').write_text('# new code')
    with pytest.raises(ValueError, match='IMPLEMENTATION_CHANGED'):
        runner.validate_frozen(tmp_path, tmp_path)
    source.write_text('changed')
    with pytest.raises(ValueError, match='SOURCE_CHANGED'):
        runner.validate_frozen(tmp_path, tmp_path)


@pytest.mark.parametrize(('status', 'snapshot', 'expected'), [
    ('FAILED', {}, 'FIRST_ANALYSIS_FAILED'),
    ('SUCCEEDED', {'error': 'failed'}, 'FIRST_ANALYSIS_FAILED'),
    ('SUCCEEDED', {'candidate': {'pending_review_ids': ['r1']}}, 'BLOCKED_REVIEW'),
    ('SUCCEEDED', {'candidate': {'structure_core': {'unresolved': ['r1']}}}, 'BLOCKED_REVIEW'),
    ('SUCCEEDED', {}, 'FIRST_ANALYSIS_ONLY'),
])
def test_outcome_never_claims_full_generation(status, snapshot, expected):
    assert runner.classify({'status': status}, snapshot) == expected


def test_recorder_writes_input_and_raw_response_and_never_overwrites(tmp_path):
    class Response(BaseModel):
        text: str

    class Provider:
        calls = 0

        async def generate_json(self, **kwargs):
            self.calls += 1
            return Response(text='unchanged')

    provider = Provider()
    kwargs = {'messages': [], 'stage': 'STRUCTURE', 'prompt_version': 'test', 'response_model': Response}
    recorded = runner.FirstResponseRecorder(provider, tmp_path, 'first')
    assert asyncio.run(recorded.generate_json(**kwargs)).text == 'unchanged'
    assert json.loads((tmp_path / 'structured-first-001.json').read_text())['response'] == {'text': 'unchanged'}
    assert 'response_schema' in json.loads((tmp_path / 'input-001.json').read_text())
    with pytest.raises(FileExistsError):
        asyncio.run(runner.FirstResponseRecorder(provider, tmp_path, 'first').generate_json(**kwargs))
    assert provider.calls == 1


def test_preflight_has_no_provider_or_output(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, 'validate_frozen', dict)
    monkeypatch.setattr(runner, 'LIVE', tmp_path / 'must-not-exist')

    class Budget:
        def __init__(self, path):
            pass

        def status(self):
            return {'new_attempts': 70, 'settled_attempts': 70}

    monkeypatch.setattr(runner, 'FinalBudget', Budget)
    assert asyncio.run(runner.execute())['status'] == 'PREFLIGHT_NO_CALLS'
    assert not runner.LIVE.exists()


def test_unsettled_ledger_stops_before_output_or_provider(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, 'validate_frozen', dict)
    monkeypatch.setattr(runner, 'LIVE', tmp_path / 'must-not-exist')

    class Budget:
        def __init__(self, path):
            pass

        def status(self):
            return {'new_attempts': 71, 'settled_attempts': 70}

    monkeypatch.setattr(runner, 'FinalBudget', Budget)
    with pytest.raises(ValueError, match='UNSETTLED_REQUEST'):
        asyncio.run(runner.execute(live=True))
    assert not runner.LIVE.exists()
