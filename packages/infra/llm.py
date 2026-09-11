"""DeepSeek ProviderAdapter（成员 C 负责）。

封装 OpenAI-compatible 客户端，向上提供 ``generate_json`` / ``generate_text``
两个稳定入口。成员 B 调模型统一写成：:

    result = await provider.generate_json(...)

超时、重试、token 统计、成本估算、调用日志、JSON 校验与一次 repair 全部由本模块处理。
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import Any, Literal, Protocol

from pydantic import BaseModel, ValidationError

ModelTier = Literal["fast", "quality"]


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


@dataclass
class LLMCallRecord:
    """一次模型调用的记录（对应数据库 llm_calls 表）。

    ``prompt_version`` 形如 ``{prompt_id}@{version}``（如 ``structure_extract@v0.1``），
    用于评测按版本分组统计。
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
    error: str | None = None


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
        logger: LLMCallLogger | None = None,
        prices: dict[str, tuple[float, float]] | None = None,
    ) -> None:
        from openai import AsyncOpenAI

        self.fast_model = fast_model
        self.quality_model = quality_model
        self.logger = logger or LLMCallLogger()
        self.prices = prices or _DEFAULT_PRICES
        self._client = AsyncOpenAI(
            api_key=api_key,
            base_url=base_url,
            timeout=timeout_seconds,
            max_retries=max_retries,
        )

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
        model = self._model_for(model_tier)
        t0 = time.monotonic()
        try:
            resp = await self._client.chat.completions.create(
                model=model,
                messages=messages,
            )
        except Exception as exc:  # 记录失败调用
            self.logger.log(
                LLMCallRecord(
                    stage=stage,
                    model=model,
                    model_tier=model_tier,
                    prompt_version=prompt_version,
                    latency_ms=int((time.monotonic() - t0) * 1000),
                    ok=False,
                    error=str(exc),
                )
            )
            raise

        usage = resp.usage
        prompt_tokens = getattr(usage, "prompt_tokens", 0) or 0
        completion_tokens = getattr(usage, "completion_tokens", 0) or 0
        content = (resp.choices[0].message.content or "") if resp.choices else ""

        self.logger.log(
            LLMCallRecord(
                stage=stage,
                model=model,
                model_tier=model_tier,
                prompt_version=prompt_version,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=prompt_tokens + completion_tokens,
                latency_ms=int((time.monotonic() - t0) * 1000),
                cost=self._estimate_cost(model, prompt_tokens, completion_tokens),
            )
        )
        return content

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

        content = await self.generate_text(
            stage=stage,
            messages=msgs,
            model_tier=model_tier,
            prompt_version=prompt_version,
            trace=trace,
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
            repaired = await self.generate_text(
                stage=f"{stage}:repair",
                messages=repair_msgs,
                model_tier=model_tier,
                prompt_version=prompt_version,
                trace=trace,
            )
            try:
                return response_model.model_validate_json(repaired)
            except ValidationError:
                raise ValueError(f"结构化输出经一次 repair 后仍未通过校验: {exc}") from exc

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
