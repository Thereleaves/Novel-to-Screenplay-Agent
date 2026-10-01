"""B-owned Prompt runtime assets（``B-P0.1 Prompt Runtime Freeze``）。

每个模块导出一个冻结的 runtime asset：元数据常量 + 确定性 ``build_messages()``。

本包职责边界（与组长交付清单 §2 一致）：

```text
typed input → deterministic message construction
```

因此本包：

- 不调用 Provider，不读取 API key，不发起网络请求；
- 不生成任何 canonical ID（``char:`` / ``scene:`` / ``line:`` / ``block:``）；
- 不定义第二套 raw schema（raw 模型形状以 ``notes/prompts/*.md`` 为准）。

下游调用链：``build_messages()`` → ``Provider.generate_json()`` → raw adapter validation → A5.1a / A5.1b。
"""

from . import dialogue_attribute_v0_1, screenplay_generate_v0_1, structure_extract_v0_1

__all__ = [
    "dialogue_attribute_v0_1",
    "screenplay_generate_v0_1",
    "structure_extract_v0_1",
]
