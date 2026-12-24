"""Analytica API: read-only analytics over the Olist e-commerce warehouse."""

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.cache import cache
from app.core.config import settings
from app.core.database import engine
from app.core.errors import install_error_handlers
from app.core.logging import configure_logging
from app.core.warehouse import WAREHOUSE_ERRORS, refresh_if_changed, watch_warehouse
from app.domains.catalog.router import router as catalog_router
from app.domains.customers.router import router as customers_router
from app.domains.exec_summary.router import router as exec_summary_router
from app.domains.executive.router import router as executive_router
from app.domains.forecasting.router import router as forecasting_router
from app.domains.forecasting.service import get_forecast
from app.domains.geography.router import router as geography_router
from app.domains.insights.router import router as insights_router
from app.domains.products.router import router as products_router
from app.domains.reports.router import router as reports_router
from app.domains.sales.router import router as sales_router
from app.domains.segmentation.router import router as segmentation_router
from app.domains.segmentation.service import get_segmentation
from app.middleware.auth import verify_token
from app.middleware.ratelimit import RateLimitMiddleware
from app.middleware.request_context import RequestContextMiddleware

VERSION = "2.0.0"
API_PREFIX = "/api/v1"
HEALTH_PATHS = (f"{API_PREFIX}/health", f"{API_PREFIX}/health/live")

configure_logging(settings.log_level)
logger = logging.getLogger("analytica")


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    # A broken model artifact should stop the deployment, not surface on the first request.
    get_forecast()
    get_segmentation()
    try:
        await refresh_if_changed()
    except WAREHOUSE_ERRORS:
        # Keep serving: /health reports the problem and the watcher retries.
        logger.exception("The warehouse is not ready")
    watcher = asyncio.create_task(watch_warehouse()) if settings.warehouse_check_seconds else None
    yield
    if watcher:
        watcher.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await watcher
    await cache.close()
    await engine.dispose()


app = FastAPI(
    title="Analytica API", version=VERSION, description=__doc__, lifespan=lifespan,
    docs_url="/docs" if settings.docs_enabled else None,
    redoc_url="/redoc" if settings.docs_enabled else None,
    openapi_url="/openapi.json" if settings.docs_enabled else None,
)
install_error_handlers(app)

# The last one added runs first: request context, CORS, rate limit, gzip.
app.add_middleware(GZipMiddleware, minimum_size=1024)
app.add_middleware(RateLimitMiddleware, limit=settings.rate_limit_per_minute, exempt=HEALTH_PATHS,
                   ip_header=settings.client_ip_header)
app.add_middleware(
    CORSMiddleware, allow_origins=settings.cors_origin_list, allow_methods=["GET"],
    allow_headers=["Authorization", "X-Request-ID"], expose_headers=["X-Request-ID", "Content-Disposition"],
)
app.add_middleware(RequestContextMiddleware, cdn_seconds=settings.cdn_cache_seconds, uncached=HEALTH_PATHS)

for router in (
    catalog_router, executive_router, exec_summary_router, sales_router, customers_router, products_router,
    geography_router, insights_router, segmentation_router, forecasting_router, reports_router,
):
    app.include_router(router, prefix=API_PREFIX, dependencies=[Depends(verify_token)])


class Health(BaseModel):
    status: str
    database: str
    warehouse: str
    cache: str
    version: str


@app.get(f"{API_PREFIX}/health/live", tags=["System"])
async def live() -> dict[str, str]:
    """The process is up."""
    return {"status": "ok"}


@app.get(f"{API_PREFIX}/health", tags=["System"])
async def health(response: Response) -> Health:
    """Ready to serve: 503 until the database answers and the derived tables exist."""
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        database = "healthy"
        if cache.namespace == "init" and settings.warehouse_read_only:
            # No watcher runs on serverless hosts, so recover from a failed start here.
            with contextlib.suppress(*WAREHOUSE_ERRORS):
                await refresh_if_changed()
    except (SQLAlchemyError, OSError):
        database = "unavailable"
    warehouse = "ready" if cache.namespace != "init" else "not ready"
    ok = database == "healthy" and warehouse == "ready"
    if not ok:
        response.status_code = 503
    return Health(status="ok" if ok else "unavailable", database=database, warehouse=warehouse,
                  cache=await cache.ping(), version=VERSION)
