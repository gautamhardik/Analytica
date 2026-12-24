"""Async Postgres access. Each query borrows its own pooled connection, so callers may gather them."""

import ssl
from collections.abc import Mapping
from typing import Any

from sqlalchemy import Pool, text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.core.config import settings


def make_engine(query_timeout: float | None, poolclass: type[Pool] | None = None) -> AsyncEngine:
    """``query_timeout`` is in seconds; None lets a query run for as long as it needs."""
    connect_args: dict[str, Any] = {"timeout": 10, "command_timeout": query_timeout}
    if settings.db_requires_tls:
        # Encrypts and also verifies the certificate, unlike libpq's sslmode=require.
        connect_args["ssl"] = ssl.create_default_context()
    options: dict[str, Any] = {"poolclass": poolclass} if poolclass else {
        "pool_size": settings.db_pool_size, "max_overflow": settings.db_max_overflow,
        "pool_timeout": 10, "pool_recycle": 1800, "pool_pre_ping": True,
    }
    return create_async_engine(settings.async_database_url, connect_args=connect_args, **options)


engine = make_engine(settings.db_query_timeout_ms / 1000)


async def fetch_all(sql: str, params: Mapping[str, Any] | None = None) -> list[dict[str, Any]]:
    async with engine.connect() as conn:
        result = await conn.execute(text(sql), params or {})
        return [dict(row) for row in result.mappings()]


async def fetch_one(sql: str, params: Mapping[str, Any] | None = None) -> dict[str, Any] | None:
    rows = await fetch_all(sql, params)
    return rows[0] if rows else None
