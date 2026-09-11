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


class StrictSample(BaseModel):
    model_config = {"extra": "forbid"}
    name: str
    count: int


class _ProbeProvider(DeepSeekProvider):
    """离线伪造 generate_text，验证 generate_json 的本地剥离 / repair 行为。"""

    def __init__(self, responses: list[str]) -> None:
        self._responses = list(responses)
        self.calls = 0
        self.captured: list[list[dict[str, str]]] = []

    async def generate_text(self, *, stage, messages, model_tier="fast", prompt_version="", trace=None):
        self.calls += 1
        self.captured.append(messages)
        return self._responses.pop(0)


class _FakeUsage:
    prompt_tokens = 10
    completion_tokens = 5


class _FakeMessage:
    content = '{"name": "苏晚", "count": 3}'


class _FakeChoice:
    message = _FakeMessage()


class _FakeResponse:
    def __init__(self) -> None:
        self.usage = _FakeUsage()
        self.choices = [_FakeChoice()]


class _FakeCompletions:
    async def create(self, **kwargs):
        return _FakeResponse()


class _FakeChat:
    def __init__(self) -> None:
        self.completions = _FakeCompletions()


class _FakeClient:
    def __init__(self) -> None:
        self.chat = _FakeChat()


async def test_generate_json_schema_injection_and_repair():
    provider = _ProbeProvider(
        ["{ 这不是合法 JSON", '{"name": "苏晚", "count": 3}']
    )
    result = await provider.generate_json(
        stage="extract", messages=[{"role": "user", "content": "解析人物"}], response_model=SampleModel
    )

    assert isinstance(result, SampleModel)
    assert result.name == "苏晚"
    assert result.count == 3

    # 首次调用注入 schema 提示；repair 调用追加 assistant 输出 + 纠错反馈
    first, repair = provider.captured
    assert any("JSON Schema" in m.get("content", "") for m in first)
    assert repair[0]["role"] == "system"
    assert repair[-2]["role"] == "assistant"
    assert "未通过校验" in repair[-1]["content"]


async def test_generate_json_strips_extra_forbidden_locally():
    provider = _ProbeProvider(['{"name": "苏晚", "count": 3, "extra": 1}'])
    result = await provider.generate_json(
        stage="extract", messages=[], response_model=StrictSample
    )

    assert isinstance(result, StrictSample)
    assert result.name == "苏晚"
    assert result.count == 3
    assert provider.calls == 1  # 本地剥离额外字段，未触发模型 repair


async def test_generate_text_logs_prompt_version():
    provider = DeepSeekProvider(api_key="x")
    provider._client = _FakeClient()

    await provider.generate_text(
        stage="extract", messages=[], prompt_version="structure_extract@v0.1"
    )

    record = provider.logger.records[0]
    assert record.prompt_version == "structure_extract@v0.1"
    assert record.stage == "extract"
    assert record.ok is True
