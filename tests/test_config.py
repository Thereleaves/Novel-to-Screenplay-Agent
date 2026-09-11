"""运行配置契约测试。"""

from apps.api.config import Settings


def test_settings_reads_max_source_hanzi(monkeypatch):
    monkeypatch.setenv("MAX_SOURCE_HANZI", "7")

    assert Settings.from_env().max_source_hanzi == 7
