"""Request id, access log and security headers (plain ASGI, so streaming is unaffected)."""

import logging
import re
import time
import uuid

from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.logging import request_id

logger = logging.getLogger("analytica")

DOCS_PATHS = ("/docs", "/redoc")
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Opener-Policy": "same-origin",
}
API_CSP = "default-src 'none'; frame-ancestors 'none'"
# Swagger UI and ReDoc load their assets from these hosts; the docs are off in production.
DOCS_CSP = (
    "default-src 'self'; script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://fonts.googleapis.com; "
    "font-src https://fonts.gstatic.com; img-src 'self' data: https://fastapi.tiangolo.com; "
    "worker-src blob:; frame-ancestors 'none'"
)
VALID_REQUEST_ID = re.compile(r"^[A-Za-z0-9_-]{8,64}$")


class RequestContextMiddleware:
    def __init__(self, app: ASGIApp, cdn_seconds: int = 0, uncached: tuple[str, ...] = ()) -> None:
        self.app = app
        self.uncached = uncached
        self.shared_cache = (
            f"public, max-age=0, s-maxage={cdn_seconds}, stale-while-revalidate={cdn_seconds}" if cdn_seconds else ""
        )

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        supplied = Headers(scope=scope).get("x-request-id", "")
        rid = supplied if VALID_REQUEST_ID.match(supplied) else uuid.uuid4().hex
        token = request_id.set(rid)
        started = time.perf_counter()
        status = 500

        async def send_with_headers(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                headers = MutableHeaders(scope=message)
                headers["X-Request-ID"] = rid
                for name, value in SECURITY_HEADERS.items():
                    headers[name] = value
                headers["Content-Security-Policy"] = DOCS_CSP if scope["path"] in DOCS_PATHS else API_CSP
                cacheable = self.shared_cache and status == 200 and scope["path"] not in self.uncached
                headers.setdefault("Cache-Control", self.shared_cache if cacheable else "no-store")
            await send(message)

        try:
            await self.app(scope, receive, send_with_headers)
        finally:
            logger.info("%s %s -> %s (%.0fms)", scope["method"], scope["path"], status,
                        (time.perf_counter() - started) * 1000)
            request_id.reset(token)
