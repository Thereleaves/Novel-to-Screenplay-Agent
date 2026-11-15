"""DeepSeek ProviderAdapter（成员 C 负责）。

封装 OpenAI-compatible 客户端，向上提供 ``generate_json`` / ``generate_text``
两个稳定入口。成员 B 调模型统一写成：:

    result = await provider.generate_json(...)

超时、重试、token 统计、成本估算、调用日志、JSON 校验与一次 repair 全部由本模块处理。
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from dataclasses import dataclass
from typing import Any, Literal, Protocol

from pydantic import BaseModel, ValidationError

ModelTier = Literal["fast", "quality"]


class LLMOutputTruncatedError(RuntimeError):
    """Provider stopped because the configured output-token limit was reached."""

    def __init__(self) -> None:
        super().__init__("LLM output reached the configured token limit")


class LLMStructuredOutputError(ValueError):
    """Structured output remained invalid after the bounded repair attempt."""

    def __init__(self) -> None:
        super().__init__("LLM structured output validation failed after repair")


class LLMProvider(Protocol):
    """业务层依赖的最小模型接口（工程文档 11.1）。"""

    async def generate_json(
        self,
        *,
        stage: str,
        messages: list[dict[str, str]],
        response_model: type[BaseModel],
        model_tier: ModelTier = "fast",
        prompt_version: str = "",
        trace: Any = None,
    ) -> BaseModel: ...

    async def generate_text(
        self,
        *,
        stage: str,
        messages: list[dict[str, str]],
        model_tier: ModelTier = "fast",
        prompt_version: str = "",
        trace: Any = None,
    ) -> str: ...


def scene_resume_profile(provider: LLMProvider | None) -> dict | None:
    """Unknown adapters cannot opt into reuse by accidentally sharing a class name."""
    identify = getattr(provider, "scene_resume_identity", None)
    if not callable(identify):
        return None
    profile = json.loads(json.dumps(identify(), allow_nan=False))
    if not isinstance(profile, dict) or not profile:
        raise ValueError("INVALID_SCENE_RESUME_PROFILE")
    return profile


@dataclass
class LLMCallRecord:
    """一次模型调用的记录（对应数据库 llm_calls 表）。

    ``prompt_version`` 形如 ``{prompt_id}@{version}``（如 ``structure_extract@v0.1``），
    用于评测按版本分组统计。

    ``request_id`` 与 ``finish_reason`` 当前只存在内存记录中，尚未写入 P0 数据库表。
    """

    stage: str
    model: str
    model_tier: str
    prompt_version: str = ""
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    latency_ms: int = 0
    cost: float = 0.0
    ok: bool = True
    repaired: bool = False
    request_id: str = ""
    finish_reason: str = ""
    error: str | None = None


@dataclass(frozen=True)
class _CompletionResult:
    content: str
    request_id: str
    finish_reason: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int


class LLMCallLogger:
    """内存调用日志，后续通过 sink 接入 SQLite llm_calls。"""

    def __init__(self) -> None:
        self.records: list[LLMCallRecord] = []

    def log(self, record: LLMCallRecord) -> None:
        self.records.append(record)


# 价格表（元 / 百万 token），按运行日配置更新。
_DEFAULT_PRICES: dict[str, tuple[float, float]] = {
    # model: (input_price, output_price)
    "deepseek-chat": (2.0, 8.0),
}


class DeepSeekProvider:
    """OpenAI-compatible 的 DeepSeek 适配器。"""

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str = "https://api.deepseek.com",
        fast_model: str = "deepseek-chat",
        quality_model: str = "deepseek-chat",
        timeout_seconds: float = 120.0,
        max_retries: int = 1,
        max_output_tokens: int = 8192,
        stream: bool = False,
        thinking: dict[str, Any] | None = None,
        reasoning: dict[str, Any] | None = None,
        json_response_format: dict[str, str] | None = None,
        logger: LLMCallLogger | None = None,
        prices: dict[str, tuple[float, float]] | None = None,
    ) -> None:
        from openai import AsyncOpenAI

        if max_output_tokens <= 0:
            raise ValueError("max_output_tokens must be positive")
        if thinking is not None and reasoning is not None:
            raise ValueError("thinking and reasoning cannot both be configured")

        self.fast_model = fast_model
        self.quality_model = quality_model
        self.max_output_tokens = max_output_tokens
        self.stream = stream
        self.thinking = dict(thinking) if thinking is not None else None
        self.reasoning = dict(reasoning) if reasoning is not None else None
        self.json_response_format = (
            dict(json_response_format)
            if json_response_format is not None
            else {"type": "json_object"}
        )
        self.logger = logger or LLMCallLogger()
        self.prices = prices or _DEFAULT_PRICES
        self._client = AsyncOpenAI(
            api_key=api_key,
            base_url=base_url,
            timeout=timeout_seconds,
            max_retries=max_retries,
        )

    def scene_resume_identity(self) -> dict:
        """Non-secret generation identity; budgets are not refunded by reuse.

        Token/output configuration changes conservatively invalidate reuse.
        The endpoint is hashed so a configured URL cannot leak credentials.
        """
        return {"provider": f"{type(self).__module__}.{type(self).__qualname__}",
                "endpoint_sha256": hashlib.sha256(str(self._client.base_url).encode()).hexdigest(),
                "fast_model": self.fast_model, "quality_model": self.quality_model,
                "max_output_tokens": self.max_output_tokens, "stream": self.stream,
                "thinking": self.thinking, "reasoning": self.reasoning,
                "json_response_format": self.json_response_format}

    def _model_for(self, tier: ModelTier) -> str:
        return self.quality_model if tier == "quality" else self.fast_model

    def _estimate_cost(self, model: str, prompt_tokens: int, completion_tokens: int) -> float:
        in_price, out_price = self.prices.get(model, (0.0, 0.0))
        return prompt_tokens / 1_000_000 * in_price + completion_tokens / 1_000_000 * out_price

    async def generate_text(
        self,
        *,
        stage: str,
        messages: list[dict[str, str]],
        model_tier: ModelTier = "fast",
        prompt_version: str = "",
        trace: Any = None,
    ) -> str:
        return await self._generate_text(
            stage=stage,
            messages=messages,
            model_tier=model_tier,
            prompt_version=prompt_version,
            response_format=None,
        )

    async def _generate_text(
        self,
        *,
        stage: str,
        messages: list[dict[str, str]],
        model_tier: ModelTier,
        prompt_version: str,
        response_format: dict[str, str] | None,
        repaired: bool = False,
    ) -> str:
        model = self._model_for(model_tier)
        t0 = time.monotonic()
        try:
            result = await self._request_completion(
                model=model,
                messages=messages,
                response_format=response_format,
            )
        except Exception as exc:
            self.logger.log(
                LLMCallRecord(
                    stage=stage,
                    model=model,
                    model_tier=model_tier,
                    prompt_version=prompt_version,
                    latency_ms=int((time.monotonic() - t0) * 1000),
                    ok=False,
                    repaired=repaired,
                    request_id=self._safe_request_id(exc),
                    error=type(exc).__name__,
                )
            )
            raise

        truncated = result.finish_reason == "length"
        record = LLMCallRecord(
            stage=stage,
            model=model,
            model_tier=model_tier,
            prompt_version=prompt_version,
            prompt_tokens=result.prompt_tokens,
            completion_tokens=result.completion_tokens,
            total_tokens=result.total_tokens,
            latency_ms=int((time.monotonic() - t0) * 1000),
            cost=self._estimate_cost(
                model,
                result.prompt_tokens,
                result.completion_tokens,
            ),
            ok=not truncated,
            repaired=repaired,
            request_id=result.request_id,
            finish_reason=result.finish_reason,
            error="LLMOutputTruncatedError" if truncated else None,
        )
        self.logger.log(record)
        if truncated:
            raise LLMOutputTruncatedError
        return result.content

    async def _request_completion(
        self,
        *,
        model: str,
        messages: list[dict[str, str]],
        response_format: dict[str, str] | None,
    ) -> _CompletionResult:
        request: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "max_tokens": self.max_output_tokens,
            "stream": self.stream,
        }
        if response_format is not None:
            request["response_format"] = response_format

        extra_body: dict[str, Any] = {}
        if self.thinking is not None:
            extra_body["thinking"] = dict(self.thinking)
        if self.reasoning is not None:
            extra_body["reasoning"] = dict(self.reasoning)
        if extra_body:
            request["extra_body"] = extra_body

        if self.stream:
            request["stream_options"] = {"include_usage": True}
            response = await self._client.chat.completions.create(**request)
            return await self._consume_stream(response)

        response = await self._client.chat.completions.create(**request)
        usage = getattr(response, "usage", None)
        prompt_tokens, completion_tokens, total_tokens = self._usage_counts(usage)
        choices = getattr(response, "choices", []) or []
        choice = choices[0] if choices else None
        message = getattr(choice, "message", None)
        content = getattr(message, "content", "") or ""
        return _CompletionResult(
            content=content if isinstance(content, str) else "",
            request_id=self._safe_request_id(response),
            finish_reason=self._finish_reason(choice),
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
        )

    async def _consume_stream(self, response: Any) -> _CompletionResult:
        content_parts: list[str] = []
        request_id = ""
        finish_reason = ""
        prompt_tokens = completion_tokens = total_tokens = 0

        async for chunk in response:
            request_id = request_id or self._safe_request_id(chunk)
            usage = getattr(chunk, "usage", None)
            if usage is not None:
                prompt_tokens, completion_tokens, total_tokens = self._usage_counts(usage)
            choices = getattr(chunk, "choices", []) or []
            if not choices:
                continue
            choice = choices[0]
            chunk_finish_reason = self._finish_reason(choice)
            if chunk_finish_reason:
                finish_reason = chunk_finish_reason
            delta = getattr(choice, "delta", None)
            piece = getattr(delta, "content", None)
            if isinstance(piece, str):
                content_parts.append(piece)

        return _CompletionResult(
            content="".join(content_parts),
            request_id=request_id,
            finish_reason=finish_reason,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
        )

    @staticmethod
    def _usage_counts(usage: Any) -> tuple[int, int, int]:
        prompt_tokens = getattr(usage, "prompt_tokens", 0) or 0
        completion_tokens = getattr(usage, "completion_tokens", 0) or 0
        total_tokens = getattr(usage, "total_tokens", 0) or 0
        if not total_tokens:
            total_tokens = prompt_tokens + completion_tokens
        return prompt_tokens, completion_tokens, total_tokens

    @staticmethod
    def _finish_reason(choice: Any) -> str:
        value = getattr(choice, "finish_reason", None)
        return value if isinstance(value, str) else ""

    @staticmethod
    def _safe_request_id(value: Any) -> str:
        request_id = getattr(value, "request_id", None) or getattr(value, "id", None)
        if not isinstance(request_id, str):
            return ""
        return request_id if re.fullmatch(r"[A-Za-z0-9._:-]{1,128}", request_id) else ""

    async def generate_json(
        self,
        *,
        stage: str,
        messages: list[dict[str, str]],
        response_model: type[BaseModel],
        model_tier: ModelTier = "fast",
        prompt_version: str = "",
        trace: Any = None,
    ) -> BaseModel:
        """带 schema 注入、Pydantic 校验与一次 repair 的结构化输出。

        校验失败时优先本地剥离 ``extra_forbidden`` 字段（不消耗模型调用）；
        仅结构/类型错误才回喂模型做一次 repair。
        """
        schema = json.dumps(response_model.model_json_schema(), ensure_ascii=False)
        msgs = self._with_schema(messages, schema)

        content = await self._generate_text(
            stage=stage,
            messages=msgs,
            model_tier=model_tier,
            prompt_version=prompt_version,
            response_format=self.json_response_format,
        )
        try:
            return response_model.model_validate_json(content)
        except ValidationError as exc:
            # 本地剥离 extra 字段（Domain/Agent 模型为 extra="forbid"）
            stripped = self._strip_extra_fields(content, exc)
            if stripped is not None:
                return response_model.model_validate(stripped)
            # 结构/类型错误：一次 repair 回喂模型（工程文档 11.3）
            repair_msgs = msgs + [
                {"role": "assistant", "content": content},
                {
                    "role": "user",
                    "content": (
                        f"你的 JSON 未通过校验：{exc}\n"
                        "请只输出修正后的 JSON，不要包含任何解释。"
                    ),
                },
            ]
            repaired = await self._generate_text(
                stage=f"{stage}:repair",
                messages=repair_msgs,
                model_tier=model_tier,
                prompt_version=prompt_version,
                response_format=self.json_response_format,
                repaired=True,
            )
            try:
                return response_model.model_validate_json(repaired)
            except ValidationError:
                # ValidationError text may embed model output, so never expose it at this boundary.
                raise LLMStructuredOutputError from None

    @staticmethod
    def _strip_extra_fields(content: str, exc: ValidationError) -> dict[str, Any] | None:
        """若校验失败全部源于 extra_forbidden，本地剥离额外字段后返回 dict；否则 None。"""
        errors = exc.errors()
        if not errors or any(e["type"] != "extra_forbidden" for e in errors):
            return None
        try:
            data = json.loads(content)
        except ValueError:
            return None
        for e in errors:
            loc = e["loc"]
            target: Any = data
            for key in loc[:-1]:
                if isinstance(target, dict) or (isinstance(target, list) and isinstance(key, int)):
                    target = target[key]
                else:
                    return None  # 路径无法定位，交回模型 repair
            last = loc[-1]
            if isinstance(target, dict) and isinstance(last, str):
                target.pop(last, None)
        return data

    @staticmethod
    def _with_schema(messages: list[dict[str, str]], schema: str) -> list[dict[str, str]]:
        hint = (
            "你必须只返回一个合法的 JSON 对象，且严格匹配以下 JSON Schema，"
            f"不要输出任何额外文字：\n{schema}"
        )
        # 若已存在 system 消息则替换首条，否则前置一条
        if messages and messages[0].get("role") == "system":
            new = [dict(messages[0]), *messages[1:]]
            new[0]["content"] = f"{new[0].get('content', '')}\n\n{hint}"
            return new
        return [{"role": "system", "content": hint}, *messages]


class MockProvider:
    """离线 Provider，供测试与无 API key 的 Demo 使用。

    ``handlers`` 用 stage 前缀匹配，返回 dict 或 str；
    未匹配时返回 ``response_model.model_construct()`` 或空字符串。
    """

    def __init__(self, handlers: dict[str, Any] | None = None) -> None:
        self.handlers = handlers or {}

    async def generate_text(
        self,
        *,
        stage: str,
        messages: list[dict[str, str]],
        model_tier: ModelTier = "fast",
        prompt_version: str = "",
        trace: Any = None,
    ) -> str:
        for prefix, value in self.handlers.items():
            if stage.startswith(prefix):
                return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
        return ""

    async def generate_json(
        self,
        *,
        stage: str,
        messages: list[dict[str, str]],
        response_model: type[BaseModel],
        model_tier: ModelTier = "fast",
        prompt_version: str = "",
        trace: Any = None,
    ) -> BaseModel:
        for prefix, value in self.handlers.items():
            if stage.startswith(prefix):
                if isinstance(value, dict):
                    return response_model.model_validate(value)
                if isinstance(value, str):
                    return response_model.model_validate_json(value)
                return value
        return response_model.model_construct()
