"""Application settings, read from the environment (or backend/.env)."""

from functools import lru_cache
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

BACKEND_DIR = Path(__file__).resolve().parents[2]
PLACEHOLDER_SECRETS = {"", "root", "password", "change_me", "changeme"}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", env_file_encoding="utf-8", extra="ignore")

    app_env: Literal["development", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    db_host: str = "localhost"
    db_port: int = 3306
    db_name: str = "brazilian_ecommerce_dw"
    db_user: str = ""
    db_password: str = ""
    db_pool_size: int = Field(10, ge=1)
    db_max_overflow: int = Field(10, ge=0)
    db_query_timeout_ms: int = Field(15_000, ge=100)

    redis_url: str = ""
    cache_ttl: int = Field(300, ge=1)
    cache_maxsize: int = Field(500, ge=1)

    # How often to check whether an ETL run changed the fact table (0 disables the check).
    warehouse_check_seconds: int = Field(300, ge=0)

    cors_origins: str = "http://localhost:3000"
    # When set, every data endpoint requires "Authorization: Bearer <token>". It is meant for
    # server-to-server use: never put it in browser code.
    api_token: str = ""
    rate_limit_per_minute: int = Field(240, ge=1)

    @property
    def database_url(self) -> URL:
        return URL.create(
            "mysql+aiomysql", username=self.db_user, password=self.db_password,
            host=self.db_host, port=self.db_port, database=self.db_name, query={"charset": "utf8mb4"},
        )

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def docs_enabled(self) -> bool:
        return self.app_env != "production"

    @model_validator(mode="after")
    def _refuse_unsafe_production_config(self) -> Self:
        if self.app_env != "production":
            return self
        problems = []
        if self.db_user in ("", "root"):
            problems.append("DB_USER must be a dedicated application user, not root")
        if self.db_password.lower() in PLACEHOLDER_SECRETS:
            problems.append("DB_PASSWORD is empty or a placeholder")
        if "*" in self.cors_origin_list:
            problems.append("CORS_ORIGINS must list explicit origins")
        if problems:
            raise ValueError("Unsafe production configuration: " + "; ".join(problems))
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
