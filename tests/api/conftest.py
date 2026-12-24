"""API fixtures.

Unit tests need no database. Integration tests build a small warehouse from the ETL fixture in
a throw-away schema: set TEST_DB_HOST (and TEST_DB_PORT / TEST_DB_USER / TEST_DB_PASSWORD).
"""

import os

import pytest

TEST_DB = "analytica_test"

os.environ.update({
    "APP_ENV": "development", "REDIS_URL": "", "API_TOKEN": "", "WAREHOUSE_CHECK_SECONDS": "0",
    "RATE_LIMIT_PER_MINUTE": "100000", "CORS_ORIGINS": "http://localhost:3000",
    "DB_HOST": os.getenv("TEST_DB_HOST", "127.0.0.1"), "DB_PORT": os.getenv("TEST_DB_PORT", "3306"),
    "DB_USER": os.getenv("TEST_DB_USER", "root"), "DB_PASSWORD": os.getenv("TEST_DB_PASSWORD", "root"),
    "DB_NAME": TEST_DB,
})


def pytest_collection_modifyitems(items):
    if os.getenv("TEST_DB_HOST"):
        return
    skip = pytest.mark.skip(reason="TEST_DB_HOST is not set")
    for item in items:
        if "integration" in item.keywords:
            item.add_marker(skip)
