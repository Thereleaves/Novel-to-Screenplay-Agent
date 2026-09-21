"""成员 C 运行期基础设施：文本解析、LLM ProviderAdapter、调用日志。"""

from packages.infra.llm import (
    DeepSeekProvider,
    LLMCallLogger,
    LLMCallRecord,
    LLMOutputTruncatedError,
    LLMProvider,
    LLMStructuredOutputError,
    MockProvider,
)
from packages.infra.parsing import (
    Chapter,
    NormalizedDocument,
    SourceSpan,
    parse_file,
    parse_text,
)

__all__ = [
    "Chapter",
    "DeepSeekProvider",
    "LLMCallLogger",
    "LLMCallRecord",
    "LLMOutputTruncatedError",
    "LLMProvider",
    "LLMStructuredOutputError",
    "MockProvider",
    "NormalizedDocument",
    "SourceSpan",
    "parse_file",
    "parse_text",
]
