from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=("../.env", ".env"), extra="ignore")

    app_env: str = "development"
    database_url: str | None = None
    groq_api_key: str | None = None
    cors_origins: str = "http://localhost:5173"
    data_dir: str | None = None
    token_ttl_days: int = 30
    eval_token_ttl_days: int = 7
    rate_limit_enabled: bool = True
    simulator_speed: float = 6.0
    confirmation_ttl_minutes: int = 10
    mcp_rate_limit_per_minute: int = 300
    chat_rate_limit_per_minute: int = 30
    llm_cache_dir: str | None = None

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def data_path(self) -> Path:
        if self.data_dir:
            return Path(self.data_dir)
        return Path(__file__).resolve().parents[2] / "data"


@lru_cache
def get_settings() -> Settings:
    return Settings()
