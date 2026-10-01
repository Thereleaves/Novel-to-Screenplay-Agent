"""LLM ProviderAdapter 单测（成员 C）。"""
import pytest
from pydantic import BaseModel

from packages.infra.llm import (
    DeepSeekProvider,
    LLMCallLogger,
    LLMCallRecord,
    LLMOutputTruncatedError,
    LLMStructuredOutputError,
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
    """离线伪造内部请求，验证 generate_json 的本地剥离 / repair 行为。"""

    def __init__(self, responses: list[str]) -> None:
        self._responses = list(responses)
        self.calls = 0
        self.captured: list[list[dict[str, str]]] = []

        self.json_response_format = {"type": "json_object"}

    async def _generate_text(
        self,
        *,
        stage,
        messages,
        model_tier,
        prompt_version,
        response_format,
        repaired=False,
    ):
        self.calls += 1
        self.captured.append(messages)
        return self._responses.pop(0)


class _FakeUsage:
    prompt_tokens = 10
    completion_tokens = 5
    total_tokens = 15


class _FakeMessage:
    content = '{"name": "苏晚", "count": 3}'


class _FakeChoice:
    message = _FakeMessage()
    finish_reason = "stop"


class _FakeResponse:
    def __init__(self) -> None:
        self.id = "request-safe-id"
        self.usage = _FakeUsage()
        self.choices = [_FakeChoice()]


class _FakeCompletions:
    def __init__(self) -> None:
        self.requests = []

    async def create(self, **kwargs):
        self.requests.append(kwargs)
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


async def test_generate_json_final_failure_does_not_expose_model_content():
    provider = _ProbeProvider(["sensitive-first-response", "sensitive-repair-response"])

    with pytest.raises(LLMStructuredOutputError) as raised:
        await provider.generate_json(stage="extract", messages=[], response_model=StrictSample)

    assert provider.calls == 2
    assert "sensitive" not in str(raised.value)
    assert raised.value.__cause__ is None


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
    assert record.request_id == "request-safe-id"
    assert record.finish_reason == "stop"


async def test_generate_text_caps_output_and_passes_thinking_without_response_format():
    provider = DeepSeekProvider(
        api_key="x",
        max_output_tokens=2048,
        thinking={"type": "disabled"},
    )
    provider._client = _FakeClient()

    await provider.generate_text(stage="adapt", messages=[])

    request = provider._client.chat.completions.requests[0]
    assert request["max_tokens"] == 2048
    assert request["stream"] is False
    assert request["extra_body"] == {"thinking": {"type": "disabled"}}
    assert "response_format" not in request


async def test_generate_text_passes_reasoning_control():
    provider = DeepSeekProvider(api_key="x", reasoning={"effort": "low"})
    provider._client = _FakeClient()

    await provider.generate_text(stage="adapt", messages=[])

    request = provider._client.chat.completions.requests[0]
    assert request["extra_body"] == {"reasoning": {"effort": "low"}}


async def test_generate_json_requests_json_object_format():
    provider = DeepSeekProvider(api_key="x")
    provider._client = _FakeClient()

    result = await provider.generate_json(
        stage="extract",
        messages=[],
        response_model=SampleModel,
    )

    assert result == SampleModel(name="苏晚", count=3)
    request = provider._client.chat.completions.requests[0]
    assert request["response_format"] == {"type": "json_object"}


class _LengthChoice(_FakeChoice):
    finish_reason = "length"


class _LengthResponse(_FakeResponse):
    def __init__(self) -> None:
        super().__init__()
        self.choices = [_LengthChoice()]


class _LengthCompletions(_FakeCompletions):
    async def create(self, **kwargs):
        self.requests.append(kwargs)
        return _LengthResponse()


async def test_finish_reason_length_is_terminal_and_safely_logged():
    provider = DeepSeekProvider(api_key="x")
    provider._client = _FakeClient()
    provider._client.chat.completions = _LengthCompletions()

    with pytest.raises(LLMOutputTruncatedError):
        await provider.generate_json(stage="extract", messages=[], response_model=SampleModel)

    assert len(provider._client.chat.completions.requests) == 1
    assert len(provider.logger.records) == 1
    record = provider.logger.records[0]
    assert record.finish_reason == "length"
    assert record.ok is False
    assert record.error == "LLMOutputTruncatedError"
    assert record.prompt_tokens == 10
    assert record.completion_tokens == 5


class _FakeDelta:
    def __init__(self, content=None, reasoning_content=None) -> None:
        self.content = content
        self.reasoning_content = reasoning_content


class _FakeStreamChoice:
    def __init__(self, *, content=None, reasoning_content=None, finish_reason=None) -> None:
        self.delta = _FakeDelta(content, reasoning_content)
        self.finish_reason = finish_reason


class _FakeChunk:
    def __init__(self, *, choices, usage=None, chunk_id="request-stream-id") -> None:
        self.id = chunk_id
        self.choices = choices
        self.usage = usage


class _FakeStream:
    def __init__(self, chunks) -> None:
        self._chunks = chunks

    def __aiter__(self):
        self._iterator = iter(self._chunks)
        return self

    async def __anext__(self):
        try:
            return next(self._iterator)
        except StopIteration as exc:
            raise StopAsyncIteration from exc


class _StreamCompletions(_FakeCompletions):
    async def create(self, **kwargs):
        self.requests.append(kwargs)
        return _FakeStream(
            [
                _FakeChunk(
                    choices=[_FakeStreamChoice(reasoning_content="must-not-be-returned")]
                ),
                _FakeChunk(choices=[_FakeStreamChoice(content='{"name":')]),
                _FakeChunk(choices=[_FakeStreamChoice(content='"苏晚","count":3}')]),
                _FakeChunk(
                    choices=[_FakeStreamChoice(finish_reason="stop")],
                    usage=_FakeUsage(),
                ),
            ]
        )


class _LengthStreamCompletions(_FakeCompletions):
    async def create(self, **kwargs):
        self.requests.append(kwargs)
        return _FakeStream(
            [
                _FakeChunk(choices=[_FakeStreamChoice(content="partial")]),
                _FakeChunk(
                    choices=[_FakeStreamChoice(finish_reason="length")],
                    usage=_FakeUsage(),
                ),
            ]
        )


async def test_stream_and_non_stream_have_consistent_content_and_usage():
    provider = DeepSeekProvider(api_key="x", stream=True)
    provider._client = _FakeClient()
    provider._client.chat.completions = _StreamCompletions()

    result = await provider.generate_json(
        stage="extract",
        messages=[],
        response_model=SampleModel,
    )

    assert result == SampleModel(name="苏晚", count=3)
    request = provider._client.chat.completions.requests[0]
    assert request["stream"] is True
    assert request["stream_options"] == {"include_usage": True}
    record = provider.logger.records[0]
    assert record.request_id == "request-stream-id"
    assert record.finish_reason == "stop"
    assert record.prompt_tokens == 10
    assert record.completion_tokens == 5
    assert record.total_tokens == 15


async def test_stream_length_is_terminal_without_repair():
    provider = DeepSeekProvider(api_key="x", stream=True)
    provider._client = _FakeClient()
    provider._client.chat.completions = _LengthStreamCompletions()

    with pytest.raises(LLMOutputTruncatedError):
        await provider.generate_json(stage="extract", messages=[], response_model=SampleModel)

    assert len(provider._client.chat.completions.requests) == 1
    assert len(provider.logger.records) == 1
    assert provider.logger.records[0].finish_reason == "length"


class _UnsafeFailureCompletions(_FakeCompletions):
    async def create(self, **kwargs):
        self.requests.append(kwargs)
        raise RuntimeError("AUTH_HEADER_SENTINEL secret-value; raw prompt and response")


async def test_failure_log_contains_only_exception_type_not_message():
    provider = DeepSeekProvider(api_key="secret-value")
    provider._client = _FakeClient()
    provider._client.chat.completions = _UnsafeFailureCompletions()

    with pytest.raises(RuntimeError, match="secret-value"):
        await provider.generate_text(
            stage="extract",
            messages=[{"role": "user", "content": "sensitive-source"}],
        )

    record = provider.logger.records[0]
    assert record.error == "RuntimeError"
    public_record = repr(record)
    assert "secret-value" not in public_record
    assert "sensitive-source" not in public_record
    assert "raw prompt" not in public_record


def test_provider_rejects_invalid_runtime_controls():
    with pytest.raises(ValueError, match="positive"):
        DeepSeekProvider(api_key="x", max_output_tokens=0)
    with pytest.raises(ValueError, match="cannot both"):
        DeepSeekProvider(
            api_key="x",
            thinking={"type": "disabled"},
            reasoning={"effort": "low"},
        )


def test_request_id_is_allowlist_sanitized():
    safe = type("Safe", (), {"id": "req_123:part-2"})()
    unsafe = type("Unsafe", (), {"id": "request-id\nraw-response"})()

    assert DeepSeekProvider._safe_request_id(safe) == "req_123:part-2"
    assert DeepSeekProvider._safe_request_id(unsafe) == ""
