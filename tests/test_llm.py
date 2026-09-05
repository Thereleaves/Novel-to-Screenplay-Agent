"""LLM ProviderAdapter 单测（成员 C）。"""
import pytest
from pydantic import BaseModel

from packages.infra.llm import (
    DeepSeekProvider,
    LLMCallLogger,
    LLMCallRecord,
    MockProvider,
)


class SampleModel(BaseModel):
    name: str
    count: int


async def test_mock_provider_generate_json_dict():
    provider = MockProvider(handlers={"extract": {"name": "苏晚", "count": 3}})
    result = await provider.generate_json(
        stage="extract_story", messages=[], response_model=SampleModel
    )
    assert isinstance(result, SampleModel)
    assert result.name == "苏晚"
    assert result.count == 3


async def test_mock_provider_generate_json_string():
    provider = MockProvider(handlers={"extract": '{"name": "林澈", "count": 1}'})
    result = await provider.generate_json(
        stage="extract_story", messages=[], response_model=SampleModel
    )
    assert result.name == "林澈"


async def test_mock_provider_generate_text():
    provider = MockProvider(handlers={"adapt": "你好"})
    out = await provider.generate_text(stage="adapt_scene", messages=[])
    assert out == "你好"


def test_with_schema_injects_into_existing_system():
    msgs = [{"role": "system", "content": "你是编剧"}]
    out = DeepSeekProvider._with_schema(msgs, '{"type": "object"}')
    assert out[0]["role"] == "system"
    assert "JSON Schema" in out[0]["content"]
    assert len(out) == 1


def test_with_schema_prepends_when_no_system():
    msgs = [{"role": "user", "content": "你好"}]
    out = DeepSeekProvider._with_schema(msgs, '{"type": "object"}')
    assert out[0]["role"] == "system"
    assert len(out) == 2


def test_estimate_cost():
    provider = DeepSeekProvider(api_key="x", prices={"m": (2.0, 8.0)})
    cost = provider._estimate_cost("m", 1_000_000, 1_000_000)
    assert cost == pytest.approx(10.0)


def test_llm_call_logger():
    logger = LLMCallLogger()
    logger.log(LLMCallRecord(stage="x", model="m", model_tier="fast"))
    assert len(logger.records) == 1
