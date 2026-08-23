"""ORBITAL EYE — FastAPI application entrypoint."""
from __future__ import annotations

import time
from collections import defaultdict, deque

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.core.db import init_db
from app.api.routes.core import router as core_router
from app.api.routes.analysis import router as analysis_router

settings = get_settings()


from contextlib import asynccontextmanager


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title=settings.app_name, version=settings.version,
              docs_url="/api/docs", openapi_url="/api/openapi.json",
              lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],           # dev preview; restrict via reverse proxy in production
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---- simple sliding-window rate limiter (per client IP) --------------------
_hits: dict[str, deque] = defaultdict(deque)


@app.middleware("http")
async def rate_limit(request: Request, call_next):
    ip = request.client.host if request.client else "unknown"
    now = time.monotonic()
    dq = _hits[ip]
    while dq and now - dq[0] > 60:
        dq.popleft()
    if len(dq) >= settings.rate_limit_per_minute:
        return JSONResponse({"detail": "rate limit exceeded"}, status_code=429)
    dq.append(now)
    return await call_next(request)


# ---- optional API-key guard for mutating endpoints --------------------------
@app.middleware("http")
async def api_key_guard(request: Request, call_next):
    if settings.api_key and request.method in ("POST", "PUT", "DELETE"):
        if request.headers.get("x-api-key") != settings.api_key:
            return JSONResponse({"detail": "invalid or missing API key"}, status_code=401)
    return await call_next(request)


app.include_router(core_router, prefix="/api")
app.include_router(analysis_router, prefix="/api")


@app.get("/")
def root():
    return {"app": settings.app_name, "docs": "/api/docs", "health": "/api/health",
            "mode": "DEMO MODE — SYNTHETIC / PUBLIC DATA" if True else "production"}
