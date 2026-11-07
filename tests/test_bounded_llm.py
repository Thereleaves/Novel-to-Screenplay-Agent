import asyncio
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from pydantic import BaseModel

from packages.infra.bounded_llm import BoundedDeepSeekProvider, RequestBudget
from packages.infra.llm import DeepSeekProvider, _CompletionResult


def budget(tmp_path, **kwargs):
    return RequestBudget(tmp_path / "budget.sqlite", max_requests=kwargs.get("count", 2),
                         max_input_chars=kwargs.get("chars", 10000), max_output_tokens=128)


def test_restart_does_not_reset_and_changed_limits_fail(tmp_path):
    budget(tmp_path).reserve([{"content": "hello"}])
    again = budget(tmp_path)
    assert again.status()["reserved_requests"] == 1
    again.reserve([])
    with pytest.raises(ValueError, match="EXHAUSTED"):
        again.reserve([])
    with pytest.raises(ValueError, match="CONFIGURATION_MISMATCH"):
        budget(tmp_path, count=3)


def test_parallel_reservations_cannot_overspend(tmp_path):
    allowance = budget(tmp_path)
    def reserve(_):
        try:
            allowance.reserve([])
            return True
        except ValueError:
            return False
    with ThreadPoolExecutor(max_workers=8) as pool:
        assert sum(pool.map(reserve, range(20))) == 2


def test_oversize_input_does_not_call_or_consume(tmp_path):
    allowance = budget(tmp_path, chars=3)
    with pytest.raises(ValueError, match="INPUT_BUDGET"):
        allowance.reserve([{"content": "long"}])
    assert allowance.status()["reserved_requests"] == 0


@pytest.mark.parametrize("value", [0, -1, True, 1.5])
def test_invalid_budget(tmp_path, value):
    with pytest.raises(ValueError):
        budget(tmp_path, count=value)


@pytest.mark.asyncio
async def test_generation_budget_keeps_cumulative_cap_across_restart(tmp_path, monkeypatch):
    calls = []
    async def completion(self, **kwargs):
        calls.append(self.max_output_tokens)
        return _CompletionResult("ok", "test", "stop", 1, 1, 2)
    monkeypatch.setattr(DeepSeekProvider, "_request_completion", completion)
    cumulative = budget(tmp_path)
    cumulative.reserve([])
    stage = RequestBudget(tmp_path / "generation.sqlite", max_requests=8,
                          max_input_chars=10000, max_output_tokens=8192)
    provider = BoundedDeepSeekProvider(budget=stage, cumulative_budget=cumulative, api_key="test-only")
    try:
        await provider.generate_text(stage="ADAPT_SCENE", messages=[])
        with pytest.raises(ValueError, match="EXHAUSTED"):
            await provider.generate_text(stage="ADAPT_SCENE", messages=[])
        assert calls == [8192]
        assert budget(tmp_path).status()["reserved_requests"] == 2
        assert stage.status()["reserved_requests"] == 1
        assert cumulative.max_output_tokens == 128
    finally:
        await provider.close()


@pytest.mark.parametrize("tier,action,arguments", [
    ("small", "generate", {"retry": True}),
    ("medium", "analyze", {"retry": True}),
    ("medium", "generate", {}),
    ("medium", "generate", {"retry": 1}),
])
def test_expanded_profile_requires_explicit_generation_retry(tier, action, arguments):
    from scripts.continue_chapter_real_model import validate_generation_profile
    with pytest.raises(ValueError, match="EXPLICIT_MEDIUM_RETRY"):
        validate_generation_profile(True, tier, action, arguments)
    validate_generation_profile(True, "medium", "generate", {"retry": True})


@pytest.mark.asyncio
async def test_repair_is_counted_at_transport_boundary(tmp_path, monkeypatch):
    calls = []
    async def completion(self, **kwargs):
        calls.append(kwargs)
        return _CompletionResult('invalid' if len(calls) == 1 else '{"answer":1}',
                                 'test', 'stop', 1, 1, 2)
    monkeypatch.setattr(DeepSeekProvider, "_request_completion", completion)
    class Result(BaseModel):
        answer: int
    provider = BoundedDeepSeekProvider(budget=budget(tmp_path), api_key="test-only")
    try:
        assert provider._client.max_retries == 0
        result = await provider.generate_json(stage="test", messages=[], response_model=Result)
        assert result.answer == 1
        assert provider.budget.status()["reserved_requests"] == len(calls) == 2
        with pytest.raises(ValueError, match="EXHAUSTED"):
            await provider.generate_text(stage="test", messages=[])
        assert len(calls) == 2
    finally:
        await provider.close()


@pytest.mark.asyncio
async def test_cancelled_request_is_not_refunded(tmp_path, monkeypatch):
    async def completion(self, **kwargs):
        raise asyncio.CancelledError
    monkeypatch.setattr(DeepSeekProvider, "_request_completion", completion)
    provider = BoundedDeepSeekProvider(budget=budget(tmp_path), api_key="test-only")
    try:
        with pytest.raises(asyncio.CancelledError):
            await provider.generate_text(stage="test", messages=[])
        assert provider.budget.status()["reserved_requests"] == 1
    finally:
        await provider.close()


@pytest.mark.parametrize("script", ["serve_chapter_experiment.py", "check_chapter_real_model.py",
                                   "continue_chapter_real_model.py", "serve_chapter_readback.py",
                                   "check_dialogue_calibration.py"])
def test_cli_defaults_to_no_writes_no_requests(tmp_path, script):
    root = Path(__file__).resolve().parents[1]
    env = dict(os.environ)
    env.pop("PYTHONPATH", None)
    env.pop("DEEPSEEK_API_KEY", None)
    target = tmp_path / "must-not-exist"
    result = subprocess.run([sys.executable, str(root / "scripts" / script),
                             "--workdir", str(target)], cwd=tmp_path, env=env,
                            capture_output=True, text=True, timeout=10, check=False)
    assert result.returncode == 0 and "DRY_RUN" in result.stdout
    assert not target.exists()
