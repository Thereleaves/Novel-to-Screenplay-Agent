"""运行配置（从 .env / 环境变量读取）。"""
from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


@dataclass(frozen=True)
class Settings:
    deepseek_api_key: str
    deepseek_base_url: str
    llm_fast_model: str
    llm_quality_model: str
    database_url: str
    project_data_dir: str
    max_source_chars: int
    llm_timeout_seconds: int
    llm_max_stage_retries: int
    app_log_level: str

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            deepseek_api_key=os.getenv("DEEPSEEK_API_KEY", ""),
            deepseek_base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
            llm_fast_model=os.getenv("LLM_FAST_MODEL", "deepseek-chat"),
            llm_quality_model=os.getenv("LLM_QUALITY_MODEL", "deepseek-chat"),
            database_url=os.getenv("DATABASE_URL", "sqlite:///./data/app.db"),
            project_data_dir=os.getenv("PROJECT_DATA_DIR", "./data/projects"),
            max_source_chars=_int("MAX_SOURCE_CHARS", 12000),
            llm_timeout_seconds=_int("LLM_TIMEOUT_SECONDS", 120),
            llm_max_stage_retries=_int("LLM_MAX_STAGE_RETRIES", 1),
            app_log_level=os.getenv("APP_LOG_LEVEL", "INFO"),
        )


settings = Settings.from_env()
