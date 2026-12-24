"""Behaviour that does not need a database."""

import asyncio
from datetime import date, timedelta

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel, ValidationError
from sqlalchemy.exc import OperationalError

from app.core.cache import ResponseCache
from app.core.config import Settings
from app.core.errors import install_error_handlers
from app.domains.reports.service import _csv_cell
from app.middleware.ratelimit import RateLimitMiddleware
from app.middleware.request_context import RequestContextMiddleware
from app.shared.filters import Filters
from app.shared.queries import build_calendar
from app.shared.utils import format_currency, format_number, growth_pct


class Payload(BaseModel):
    value: int


class FakeRedis:
    """Stores bytes like Redis does; can be switched off."""

    def __init__(self):
        self.data, self.up = {}, True

    def _check(self):
        if not self.up:
            raise ConnectionError("down")

    async def get(self, key):
        self._check()
        return self.data.get(key)

    async def set(self, key, value, ex):
        self._check()
        assert isinstance(value, bytes)
        self.data[key] = value


def _cache(redis=None) -> ResponseCache:
    cache = ResponseCache("", ttl=60, maxsize=10)
    cache._redis = redis
    return cache


@pytest.mark.parametrize("redis", [None, FakeRedis()])
def test_cached_response_equals_fresh_response(redis):
    """Regression: with Redis, the second request used to get str(model) and fail with a 500."""
    calls = 0

    async def load():
        nonlocal calls
        calls += 1
        return Payload(value=7)

    async def run():
        cache = _cache(redis)
        return [await cache.get_or_load("k", Payload, load) for _ in range(3)]

    assert asyncio.run(run()) == [Payload(value=7)] * 3
    assert calls == 1


def test_concurrent_requests_load_once():
    calls = 0

    async def load():
        nonlocal calls
        calls += 1
        await asyncio.sleep(0.01)
        return Payload(value=1)

    async def run():
        cache = _cache()
        await asyncio.gather(*(cache.get_or_load("k", Payload, load) for _ in range(20)))

    asyncio.run(run())
    assert calls == 1


def test_redis_outage_falls_back_to_memory():
    redis = FakeRedis()
    redis.up = False

    async def load():
        return Payload(value=3)

    async def run():
        cache = _cache(redis)
        first = await cache.get_or_load("k", Payload, load)
        return first, await cache.get_or_load("k", Payload, load), await cache.ping()

    first, second, backend = asyncio.run(run())
    assert first == second == Payload(value=3)
    assert "unavailable" in backend


def test_new_warehouse_contents_invalidate_the_cache():
    async def run():
        cache = _cache()

        async def one():
            return Payload(value=1)

        async def two():
            return Payload(value=2)

        await cache.get_or_load("k", Payload, one)
        cache.namespace = "after-etl"
        return await cache.get_or_load("k", Payload, two)

    assert asyncio.run(run()) == Payload(value=2)


def test_filters_normalise_and_parameterise():
    f = Filters(state=" sp ", month="2018-05", segment="all", category="")
    assert f.active == {"month": "2018-05", "state": "SP"}
    where, params = f.where()
    assert where == "WHERE month_year = :month AND state_code = :state"
    assert params == {"month": "2018-05", "state": "SP"}
    assert not f.needs_item_grain
    assert Filters(category="toys").needs_item_grain


@pytest.mark.parametrize("bad", [
    {"month": "2018-13"}, {"month": "May"}, {"state": "S'P"}, {"segment": "whale"},
    {"category": "toys' OR 1=1 --"}, {"seller": "abc"},
])
def test_filters_reject_bad_values(bad):
    with pytest.raises(ValidationError):
        Filters(**bad)


def _month(month: str, days: int, orders: int = 100) -> list[dict]:
    first = date.fromisoformat(f"{month}-01")
    return [{"month": month, "order_date": first + timedelta(days=i), "orders": orders} for i in range(days)]


def test_growth_skips_truncated_months():
    """The dataset stops in late August 2018; August must not be reported as a collapse."""
    calendar = build_calendar([*_month("2018-05", 31), *_month("2018-06", 30), *_month("2018-07", 31),
                               *_month("2018-08", 22)])
    assert [m.complete for m in calendar.months] == [True, True, True, False]
    assert calendar.comparison(None) == ("2018-07", "2018-06")
    assert calendar.comparison("2018-06") == ("2018-06", "2018-05")
    assert calendar.comparison("2018-08") is None
    assert calendar.comparison("2018-05") is None


def test_growth_needs_consecutive_months():
    calendar = build_calendar([*_month("2017-10", 31), *_month("2017-12", 31), *_month("2018-01", 31)])
    assert calendar.comparison("2017-12") is None
    assert calendar.comparison("2018-01") == ("2018-01", "2017-12")
    assert build_calendar([]).comparison(None) is None


def test_formatting():
    assert format_currency(15_843_553.24) == "R$ 15.84M"
    assert format_currency(160.58) == "R$ 160.58"
    assert format_currency(43_210) == "R$ 43.2K"
    assert format_number(98666) == "98,666"
    assert growth_pct(110, 100) == 10
    assert growth_pct(110, 0) is None


@pytest.mark.parametrize(("cell", "safe"), [
    ("=1+1", "'=1+1"), ("@x", "'@x"), ("sao paulo", "sao paulo"), (-5, -5), (True, 1),
])
def test_csv_cells_cannot_become_formulas(cell, safe):
    assert _csv_cell(cell) == safe


@pytest.mark.parametrize("override", [
    {"database_url": "postgresql://postgres:a-long-secret@db/x"},
    {"database_url": "postgresql://analytica:change_me@db/x"}, {"database_url": "postgresql://analytica@db/x"},
    {"cors_origins": "*"}, {"api_token": "secret", "cdn_cache_seconds": 60},
])
def test_unsafe_production_settings_are_refused(override):
    safe = {"app_env": "production", "database_url": "postgresql://analytica:a-long-secret@db/x",
            "cors_origins": "https://example.com"}
    assert not Settings(_env_file=None, **safe).docs_enabled
    with pytest.raises(ValidationError, match="Unsafe production"):
        Settings(_env_file=None, **{**safe, **override})


def test_database_url_from_a_host_is_accepted_as_is():
    """Neon and others append libpq options that asyncpg would refuse."""
    url = "postgres://u:p@h.neon.tech/db?sslmode=require&channel_binding=require"
    settings = Settings(_env_file=None, database_url=url)
    assert settings.db_requires_tls
    assert settings.async_database_url.render_as_string(hide_password=False) == "postgresql+asyncpg://u:p@h.neon.tech/db"
    assert not Settings(_env_file=None, database_url="postgresql://u:p@localhost/db").db_requires_tls


def _app(limit: int = 1000, ip_header: str = "", cdn_seconds: int = 0) -> TestClient:
    app = FastAPI()
    install_error_handlers(app)
    app.add_middleware(RateLimitMiddleware, limit=limit, exempt=("/health",), ip_header=ip_header)
    app.add_middleware(RequestContextMiddleware, cdn_seconds=cdn_seconds, uncached=("/health",))

    @app.get("/ok")
    async def ok():
        return {}

    @app.get("/health")
    async def health():
        return {}

    @app.get("/db")
    async def db():
        raise OperationalError("SELECT secret", {}, Exception("password=hunter2"))

    @app.get("/boom")
    async def boom():
        raise RuntimeError("secret detail")

    return TestClient(app, raise_server_exceptions=False)


def test_rate_limit_answers_429_and_cannot_be_spoofed():
    """Regression: the limiter used to raise inside middleware (a 500) and trusted X-Forwarded-For."""
    client = _app(limit=3)
    codes = [client.get("/ok", headers={"X-Forwarded-For": f"10.0.0.{i}"}).status_code for i in range(5)]
    assert codes == [200, 200, 200, 429, 429]
    limited = client.get("/ok")
    assert limited.json()["success"] is False
    assert 1 <= int(limited.headers["Retry-After"]) <= 61
    assert client.get("/health").status_code == 200


def test_rate_limit_counts_each_visitor_behind_a_platform_proxy():
    client = _app(limit=1, ip_header="x-real-ip")
    assert [client.get("/ok", headers={"x-real-ip": ip}).status_code for ip in ("1.1.1.1", "2.2.2.2", "1.1.1.1")] \
        == [200, 200, 429]


def test_only_successful_data_answers_may_be_cached_by_a_cdn():
    client = _app(cdn_seconds=60)
    assert "s-maxage=60" in client.get("/ok").headers["Cache-Control"]
    assert {client.get(path).headers["Cache-Control"] for path in ("/health", "/db", "/missing")} == {"no-store"}
    assert _app().get("/ok").headers["Cache-Control"] == "no-store"


@pytest.mark.parametrize(("path", "status"), [("/db", 503), ("/boom", 500), ("/missing", 404)])
def test_errors_share_one_shape_and_leak_nothing(path, status):
    response = _app().get(path)
    assert response.status_code == status
    body = response.json()
    assert body["success"] is False and body["data"] is None
    assert "secret" not in response.text and "hunter2" not in response.text


def test_security_headers_and_request_id():
    response = _app().get("/ok", headers={"X-Request-ID": "abcdef123456"})
    assert response.headers["X-Request-ID"] == "abcdef123456"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert "default-src 'none'" in response.headers["Content-Security-Policy"]
    injected = _app().get("/ok", headers={"X-Request-ID": "bad value!"})
    assert injected.headers["X-Request-ID"] != "bad value!"
