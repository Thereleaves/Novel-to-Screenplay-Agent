"""防止 runtime asset 与冻结契约文档漂移的护栏测试。

背景（2026-09-15）：``origin/B`` 上组员更新了 ``dialogue_attribute_v0.1.md`` §8 文案，
而 runtime asset 是逐字复制的——若不同步，PR 会把旧文案固化进代码，形成契约与实现漂移。
本测试把「契约文档是唯一事实来源」固化为 CI 断言：任何人改了 §8 而不同步 asset，
或反之，都会在此处失败。
"""

from __future__ import annotations

from pathlib import Path

import pytest

from packages.prompts import dialogue_attribute_v0_1 as dialogue_asset
from packages.prompts import screenplay_generate_v0_1 as screenplay_asset
from packages.prompts import structure_extract_v0_1 as structure_asset

REPO_ROOT = Path(__file__).resolve().parents[2]

DRIFT_MSG = (
    "SYSTEM_MESSAGE 与契约 §8 漂移。notes/prompts/*.md 是唯一事实来源："
    "请以契约文档为准同步 runtime asset；若确需改文案，按交付清单 §8 走"
    "「提出变更 → impact audit → 新版本」流程，不得静默修改任一侧。"
)


@pytest.mark.parametrize(
    ("md_path", "asset", "name"),
    [
        (
            REPO_ROOT / "notes" / "prompts" / "structure_extract_v0.1.md",
            structure_asset,
            "structure_extract@v0.1.5",
        ),
        (
            REPO_ROOT / "notes" / "prompts" / "dialogue_attribute_v0.1.md",
            dialogue_asset,
            "dialogue_attribute@v0.1.2",
        ),
        (
            REPO_ROOT / "notes" / "prompts" / "screenplay_generate_v0.1.md",
            screenplay_asset,
            "screenplay_generate@v0.1.13",
        ),
    ],
    ids=["structure_extract", "dialogue_attribute", "screenplay_generate"],
)
def test_system_message_matches_frozen_doc(md_path: Path, asset, name: str) -> None:
    document = md_path.read_text(encoding="utf-8")
    section = document.split("## 8. Prompt template")[1]
    frozen = section.split("```text")[1].split("```")[0].strip("\n")
    assert asset.SYSTEM_MESSAGE == frozen, f"[{name}] {DRIFT_MSG}"


def test_asset_metadata_matches_doc_header() -> None:
    """契约头部声明 Status = APPROVED_FOR_RUNTIME 时，asset 元数据不得落后。"""
    for md_path, asset in [
        (REPO_ROOT / "notes" / "prompts" / "structure_extract_v0.1.md", structure_asset),
        (REPO_ROOT / "notes" / "prompts" / "dialogue_attribute_v0.1.md", dialogue_asset),
        (REPO_ROOT / "notes" / "prompts" / "screenplay_generate_v0.1.md", screenplay_asset),
    ]:
        header = md_path.read_text(encoding="utf-8").splitlines()[2]
        if "APPROVED_FOR_RUNTIME" in header:
            assert asset.RUNTIME_STATUS == "APPROVED_FOR_RUNTIME", md_path.name
