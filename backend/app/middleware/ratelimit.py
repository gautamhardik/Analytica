"""Fixed-window rate limit per client address, kept in memory per worker.

The address comes from the connection. Behind a reverse proxy, run uvicorn with
``--proxy-headers --forwarded-allow-ips <proxy>`` so that only the proxy can set it; a
client-supplied X-Forwarded-For is never trusted here. On a platform that always overwrites a
header with the visitor's address, name that header in CLIENT_IP_HEADER instead.
"""

import time

from starlette.datastructures import Headers
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.errors import error_response

WINDOW_SECONDS = 60


class RateLimitMiddleware:
    def __init__(self, app: ASGIApp, limit: int, exempt: tuple[str, ...] = (), ip_header: str = "") -> None:
        self.app = app
        self.limit = limit
        self.exempt = exempt
        self.ip_header = ip_header
        self._window = 0
        self._counts: dict[str, int] = {}

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"] in self.exempt or scope["method"] == "OPTIONS":
            await self.app(scope, receive, send)
            return
        now = time.time()
        window = int(now // WINDOW_SECONDS)
        if window != self._window:
            # Dropping the previous window also keeps memory bounded.
            self._window, self._counts = window, {}
        client = Headers(scope=scope).get(self.ip_header) if self.ip_header else None
        client = client or (scope["client"][0] if scope.get("client") else "unknown")
        self._counts[client] = self._counts.get(client, 0) + 1
        if self._counts[client] > self.limit:
            retry_after = int((window + 1) * WINDOW_SECONDS - now) + 1
            response = error_response(429, "Too many requests. Please slow down.", {"Retry-After": str(retry_after)})
            await response(scope, receive, send)
            return
        await self.app(scope, receive, send)
