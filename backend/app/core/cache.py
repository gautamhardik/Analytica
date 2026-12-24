"""Response cache: Redis when configured, otherwise an in-process TTL cache.

Values are Pydantic models stored as JSON and validated on the way out, so a cached
response is identical to a fresh one. Keys carry a namespace derived from the warehouse
contents, which means an ETL run invalidates everything without a key scan.
"""

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from weakref import WeakValueDictionary

from cachetools import TTLCache
from pydantic import BaseModel, ValidationError
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.config import settings

logger = logging.getLogger("analytica")

REDIS_RETRY_SECONDS = 30


class ResponseCache:
    def __init__(self, redis_url: str, ttl: int, maxsize: int) -> None:
        self._ttl = ttl
        self._memory: TTLCache[str, bytes] = TTLCache(maxsize=maxsize, ttl=ttl)
        self._locks: WeakValueDictionary[str, asyncio.Lock] = WeakValueDictionary()
        self._redis_down_until = 0.0
        self._redis = (
            Redis.from_url(redis_url, socket_connect_timeout=1, socket_timeout=1) if redis_url else None
        )
        self.namespace = "init"

    def _redis_available(self) -> bool:
        return self._redis is not None and time.monotonic() >= self._redis_down_until

    def _mark_redis_down(self, error: Exception) -> None:
        self._redis_down_until = time.monotonic() + REDIS_RETRY_SECONDS
        logger.warning("Redis unavailable, using the in-process cache for %ss: %s", REDIS_RETRY_SECONDS, error)

    async def _get(self, key: str) -> bytes | None:
        if self._redis_available():
            try:
                return await self._redis.get(key)
            except (RedisError, OSError) as e:
                self._mark_redis_down(e)
        return self._memory.get(key)

    async def _set(self, key: str, value: bytes) -> None:
        if self._redis_available():
            try:
                await self._redis.set(key, value, ex=self._ttl)
                return
            except (RedisError, OSError) as e:
                self._mark_redis_down(e)
        self._memory[key] = value

    async def get_or_load[M: BaseModel](self, key: str, model: type[M], loader: Callable[[], Awaitable[M]]) -> M:
        """Return the cached model, or run ``loader`` once even under concurrent requests."""
        full_key = f"analytica:{self.namespace}:{key}"
        lock = self._locks.setdefault(full_key, asyncio.Lock())
        async with lock:
            raw = await self._get(full_key)
            if raw is not None:
                try:
                    return model.model_validate_json(raw)
                except ValidationError:
                    logger.warning("Dropping a cached value that no longer matches %s", model.__name__)
            value = await loader()
            await self._set(full_key, value.model_dump_json().encode())
            return value

    async def ping(self) -> str:
        """Backend currently in use, for the health endpoint."""
        if self._redis is None:
            return "memory"
        if self._redis_available():
            try:
                await self._redis.ping()
                return "redis"
            except (RedisError, OSError) as e:
                self._mark_redis_down(e)
        return "memory (redis unavailable)"

    async def close(self) -> None:
        if self._redis is not None:
            await self._redis.aclose()


cache = ResponseCache(settings.redis_url, settings.cache_ttl, settings.cache_maxsize)
