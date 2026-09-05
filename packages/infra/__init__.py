"""成员 C 运行期基础设施：文本解析、LLM ProviderAdapter、调用日志。"""

from packages.infra.parsing import (
    Chapter,
    NormalizedDocument,
    SourceSpan,
    parse_file,
    parse_text,
)
from packages.infra.llm import (
    DeepSeekProvider,
    LLMCallRecord,
    LLMCallLogger,
    LLMProvider,
    MockProvider,
)

__all__ = [
    "Chapter",
    "NormalizedDocument",
    "SourceSpan",
    "parse_file",
    "parse_text",
    "DeepSeekProvider",
    "LLMCallRecord",
    "LLMCallLogger",
    "LLMProvider",
    "MockProvider",
]
