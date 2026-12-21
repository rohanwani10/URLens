"""Authenticated API-only deployment. One event loop per worker."""

import hmac
import json
import logging
import os
import re
from collections import Counter, deque
from collections.abc import Awaitable, Callable
from time import monotonic

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from . import api
from .adapters import matrix

LOG = logging.getLogger("uvicorn.error.urlens")
POSTS: dict[str, Callable] = {
    "/api/analyze": api.inspect,
    "/api/replay": api.verify,
    "/api/matrix": api.compare,
    "/api/simulate": api.simulate_chain,
}
PROBES = {"/healthz", "/readyz"}
METRICS = "/metrics"


def failure(code: int, detail: str, **headers: str) -> JSONResponse:
    return JSONResponse({"detail": detail}, status_code=code, headers=headers)


def create_app(*, rpm: int = 120, capacity: int = 16) -> FastAPI:
    """Require distinct runtime-injected client and monitoring credentials."""
    try:
        keys = json.loads(os.environ.get("URLENS_KEYS", "[]"))
    except ValueError:
        raise RuntimeError("Invalid URLENS_KEYS") from None
    monitor = os.environ.get("URLENS_MONITOR_KEY", "")
    if (
        not isinstance(keys, list)
        or not 1 <= len(keys) <= 64
        or not all(
            isinstance(k, str) and re.fullmatch(r"[A-Za-z0-9_-]{32,128}", k)
            for k in [*keys, monitor]
        )
        or len(set([*keys, monitor])) != len(keys) + 1
    ):
        raise RuntimeError("Configure distinct URLENS_KEYS and URLENS_MONITOR_KEY")
    credentials = [("Bearer " + key).encode() for key in [*keys, monitor]]
    windows: list[deque[float]] = [deque() for _ in credentials]
    totals: Counter[int] = Counter()
    elapsed = 0.0
    active = 0
    service = FastAPI(openapi_url=None, redirect_slashes=False)
    for path, endpoint in POSTS.items():
        service.post(path)(endpoint)

    @service.exception_handler(RequestValidationError)
    async def invalid(request: Request, exc: RequestValidationError) -> Response:
        return failure(422, "Invalid request fields")

    def probe() -> bool:
        return matrix("https://example.invalid/")["Node"]["delta"] == []

    available = probe()
    next_probe = monotonic() + 15
    if not available:
        raise RuntimeError("Node URL comparison unavailable")

    @service.get("/healthz")
    async def live() -> dict:
        return {"live": True}

    @service.get("/readyz")
    async def ready() -> Response:
        nonlocal available, next_probe
        if monotonic() >= next_probe:
            next_probe = monotonic() + 15
            available = await run_in_threadpool(probe)
        return JSONResponse({"ready": available}, status_code=200 if available else 503)

    @service.get(METRICS)
    async def metrics() -> dict:
        return {
            "status_counts": dict(totals),
            "total_seconds": elapsed,
            "active": active,
        }

    async def dispatch(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        nonlocal active
        path = request.scope["path"]
        if path in PROBES and request.method == "GET":
            return await call_next(request)
        if not (
            (path in POSTS and request.method == "POST")
            or (path == METRICS and request.method == "GET")
        ):
            return failure(404, "Unknown endpoint")
        auth = request.headers.getlist("authorization")
        supplied = auth[0].encode("latin1") if len(auth) == 1 else b""
        client = next(
            (
                i
                for i, key in enumerate(credentials)
                if hmac.compare_digest(key, supplied)
            ),
            None,
        )
        if client is None:
            return failure(
                401, "Authentication required", **{"WWW-Authenticate": "Bearer"}
            )
        if (client == len(keys)) != (path == METRICS):
            return failure(403, "Forbidden")
        now = monotonic()
        window = windows[client]
        while window and window[0] <= now - 60:
            window.popleft()
        if len(window) >= rpm:
            return failure(
                429,
                "Rate limit exceeded",
                **{"Retry-After": str(max(1, int(61 + window[0] - now)))},
            )
        window.append(now)
        if path == METRICS:
            return await call_next(request)
        if active >= capacity:
            return failure(503, "Service busy", **{"Retry-After": "1"})
        if (
            request.headers.get("content-type", "").split(";")[0].strip().lower()
            != "application/json"
        ):
            return failure(415, "Expected application/json")
        active += 1
        try:
            return await api.checked_request(request, call_next, max_bytes=131072)
        finally:
            active -= 1

    @service.middleware("http")
    async def observe(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        nonlocal elapsed
        start = monotonic()
        try:
            response = await dispatch(request, call_next)
        except Exception:
            response = failure(500, "Internal error")
        duration = monotonic() - start
        elapsed += duration
        totals[response.status_code] += 1
        path = request.scope["path"]
        route = (
            path if path in POSTS or path in PROBES or path == METRICS else "unknown"
        )
        LOG.info(
            json.dumps(
                {
                    "route": route,
                    "status": response.status_code,
                    "ms": round(duration * 1000, 2),
                }
            )
        )
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    return service
