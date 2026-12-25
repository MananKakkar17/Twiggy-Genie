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
    client_ip_header: str = ""
    trusted_proxy_hops: int = 0
    max_body_bytes: int = 262144
    global_rate_limit_per_minute: int = 900
    chat_ip_limit_per_hour: int = 150
    login_failures_before_lock: int = 5
    login_lock_seconds: int = 900
    max_streams_per_user: int = 6
    purge_eval_users_after_days: int = 3
    seed_when_empty: bool = True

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
