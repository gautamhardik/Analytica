"""API fixtures.

Unit tests need no database. Integration tests build a small warehouse from the ETL fixture in
a throw-away database: set TEST_DATABASE_URL to a Postgres login that may create databases.
"""

import os

import pytest
from sqlalchemy import make_url

TEST_DB = "analytica_test"
SERVER_URL = make_url(os.getenv("TEST_DATABASE_URL", "postgresql://postgres:postgres@127.0.0.1:5432/postgres"))

os.environ.update({
    "APP_ENV": "development", "REDIS_URL": "", "API_TOKEN": "", "WAREHOUSE_CHECK_SECONDS": "0",
    "RATE_LIMIT_PER_MINUTE": "100000", "CORS_ORIGINS": "http://localhost:3000",
    "DATABASE_URL": SERVER_URL.set(database=TEST_DB).render_as_string(hide_password=False),
})


def pytest_collection_modifyitems(items):
    if os.getenv("TEST_DATABASE_URL"):
        return
    skip = pytest.mark.skip(reason="TEST_DATABASE_URL is not set")
    for item in items:
        if "integration" in item.keywords:
            item.add_marker(skip)
