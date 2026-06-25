"""
Request-level logging middleware (bonus requirement).

Produces lines in the exact format the brief shows as an example:
    [2024-01-15 10:32:01] POST /customers 201 12ms
"""
import time
from datetime import datetime

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        duration_ms = (time.perf_counter() - start) * 1000

        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        print(
            f"[{timestamp}] {request.method} {request.url.path} "
            f"{response.status_code} {duration_ms:.0f}ms"
        )
        return response
