"""
Application configuration using Pydantic Settings.
Loads from .env file with sensible defaults.
"""

from pathlib import Path
from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # LLM — OpenRouter
    openrouter_api_key: str = ""
    llm_provider: str = "openrouter"
    llm_model: str = "deepseek/deepseek-chat-v3-0324"
    llm_fallback_model: str = "qwen/qwen3-235b-a22b"
    llm_max_tokens: int = 4096
    llm_temperature: float = 0.3

    # Backward-compat alias: if someone still sets GEMINI_API_KEY it is ignored.
    # New projects must use OPENROUTER_API_KEY.

    # App
    app_name: str = "AI Data Analyst Agent"
    app_version: str = "1.0.0"
    debug: bool = False

    # Upload
    max_upload_size_mb: int = 50
    upload_dir: str = "backend/uploads"
    allowed_extensions: str = ".csv,.xlsx,.xls"

    # Database
    database_url: str = "sqlite+aiosqlite:///backend/database/analyst.db"

    # Server
    host: str = "0.0.0.0"
    port: int = 8000
    log_level: str = "INFO"

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    @property
    def allowed_extensions_list(self) -> List[str]:
        return [ext.strip() for ext in self.allowed_extensions.split(",")]

    @property
    def upload_path(self) -> Path:
        path = BASE_DIR / self.upload_dir
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def reports_path(self) -> Path:
        path = BASE_DIR / "backend" / "reports"
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def logs_path(self) -> Path:
        path = BASE_DIR / "backend" / "logs"
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def prompts_path(self) -> Path:
        return BASE_DIR / "backend" / "prompts"

    @property
    def db_path(self) -> str:
        raw = self.database_url.split("///", 1)[-1]
        db_file = BASE_DIR / raw
        db_file.parent.mkdir(parents=True, exist_ok=True)
        return str(db_file)


@lru_cache()
def get_settings() -> Settings:
    return Settings()
