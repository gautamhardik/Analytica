"""Application settings, read from the environment (or backend/.env)."""

from functools import lru_cache
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL, make_url

BACKEND_DIR = Path(__file__).resolve().parents[2]
PLACEHOLDER_SECRETS = {"", "root", "postgres", "password", "change_me", "changeme"}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", env_file_encoding="utf-8", extra="ignore")

    app_env: Literal["development", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    # postgresql://user:password@host:port/name, exactly as Postgres hosts hand it out.
    database_url: str = "postgresql://localhost/analytica"
    db_pool_size: int = Field(10, ge=1)
    db_max_overflow: int = Field(10, ge=0)
    db_query_timeout_ms: int = Field(15_000, ge=100)

    redis_url: str = ""
    cache_ttl: int = Field(300, ge=1)
    cache_maxsize: int = Field(500, ge=1)

    # The login can only read: serve the derived tables as they are and never rebuild them. Rebuild
    # with "python -m app.cli refresh" as the owner after each import. Meant for serverless hosts.
    warehouse_read_only: bool = False
    # How often to check whether an ETL run changed the fact table (0 disables the check).
    warehouse_check_seconds: int = Field(300, ge=0)

    cors_origins: str = "http://localhost:3000"
    # When set, every data endpoint requires "Authorization: Bearer <token>". It is meant for
    # server-to-server use: never put it in browser code.
    api_token: str = ""
    rate_limit_per_minute: int = Field(240, ge=1)
    # Header that holds the visitor's address. Set it only where the platform always overwrites it.
    client_ip_header: str = ""
    # How long a shared cache (CDN) may keep successful answers. 0 forbids caching.
    cdn_cache_seconds: int = Field(0, ge=0)

    @property
    def _database(self) -> URL:
        return make_url(self.database_url.replace("postgres://", "postgresql://", 1))

    @property
    def async_database_url(self) -> URL:
        # asyncpg does not know libpq options such as sslmode; see db_requires_tls.
        return self._database.set(drivername="postgresql+asyncpg", query={})

    @property
    def db_requires_tls(self) -> bool:
        return self._database.query.get("sslmode") in ("require", "verify-ca", "verify-full")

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
        if self._database.username in (None, "", "root", "postgres"):
            problems.append("DATABASE_URL must use a dedicated application user, not the superuser")
        if (self._database.password or "").lower() in PLACEHOLDER_SECRETS:
            problems.append("the password in DATABASE_URL is empty or a placeholder")
        if self.api_token and self.cdn_cache_seconds:
            problems.append("CDN_CACHE_SECONDS would share token-protected answers with everyone")
        if "*" in self.cors_origin_list:
            problems.append("CORS_ORIGINS must list explicit origins")
        if problems:
            raise ValueError("Unsafe production configuration: " + "; ".join(problems))
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
