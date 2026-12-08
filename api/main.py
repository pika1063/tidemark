"""Tidemark REST API (FastAPI). Read-only analytics over the processed UAC dataset.
Security: API-key auth (constant-time compare), per-client rate limiting, strict input validation,
security headers, locked-down CORS, docs disabled in production, no stack traces to clients."""
import hmac
import logging
import os
import time
import uuid
from collections import defaultdict, deque
from datetime import date
from typing import Literal, Optional

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Security
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.security import APIKeyHeader

from tidemark import config as C, service as S

log = logging.getLogger("tidemark.api")
logging.basicConfig(level=os.getenv("TIDEMARK_LOG_LEVEL", "INFO"),
                    format="%(asctime)s %(levelname)s %(message)s")

ENV = os.getenv("TIDEMARK_ENV", "production")
API_KEY = os.getenv("TIDEMARK_API_KEY", "")
RATE_LIMIT = int(os.getenv("TIDEMARK_RATE_LIMIT_PER_MIN", "120"))
CORS_ORIGINS = [o.strip() for o in os.getenv("TIDEMARK_CORS_ORIGINS", "").split(",") if o.strip()]

if not API_KEY and ENV != "dev":
    raise RuntimeError("TIDEMARK_API_KEY must be set (use TIDEMARK_ENV=dev only for local development).")
if API_KEY and len(API_KEY) < 24 and ENV != "dev":
    raise RuntimeError("TIDEMARK_API_KEY must be at least 24 characters.")

app = FastAPI(title="Tidemark API", version="1.0.0",
              description="Care-load analytics for the HHS Unaccompanied Children Program dataset.",
              docs_url="/docs" if ENV == "dev" else None, redoc_url=None,
              openapi_url="/openapi.json" if ENV == "dev" else None)
if CORS_ORIGINS:
    app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS, allow_methods=["GET"],
                       allow_headers=["X-API-Key"], allow_credentials=False)

_hits = defaultdict(deque)


@app.middleware("http")
async def guard(request: Request, call_next):
    rid = uuid.uuid4().hex[:12]
    ip = request.client.host if request.client else "unknown"
    now = time.monotonic(); q = _hits[ip]
    while q and now - q[0] > 60:
        q.popleft()
    if request.url.path != "/health":
        if len(q) >= RATE_LIMIT:
            return JSONResponse({"detail": "Rate limit exceeded"}, status_code=429, headers={"Retry-After": "60"})
        q.append(now)
    try:
        resp = await call_next(request)
    except Exception:                      # never leak internals
        log.exception("unhandled error rid=%s path=%s", rid, request.url.path)
        resp = JSONResponse({"detail": "Internal server error", "request_id": rid}, status_code=500)
    resp.headers.update({
        "X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY", "Referrer-Policy": "no-referrer",
        "Cache-Control": "no-store", "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
        "X-Request-ID": rid})
    log.info("rid=%s ip=%s %s %s -> %s", rid, ip, request.method, request.url.path, resp.status_code)
    return resp


_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def require_key(key: Optional[str] = Security(_key_header)):
    if ENV == "dev" and not API_KEY:
        return
    if not key or not hmac.compare_digest(key.encode(), API_KEY.encode()):
        raise HTTPException(status_code=401, detail="Invalid or missing API key")


def date_range(start: Optional[date] = Query(None, description="YYYY-MM-DD"),
               end: Optional[date] = Query(None, description="YYYY-MM-DD")):
    if start and end and start > end:
        raise HTTPException(status_code=422, detail="start must be on or before end")
    return start, end


@app.get("/health")
def health():
    try:
        m = S.meta()
        return {"status": "ok", "data_through": m["ingest"]["last_date"]}
    except Exception:
        return JSONResponse({"status": "unavailable"}, status_code=503)


v1 = [Depends(require_key)]


@app.get("/api/v1/meta", dependencies=v1)
def meta():
    m = S.meta()
    return {k: m[k] for k in ("ingest", "thresholds", "params", "source_sha256", "built_at")}


@app.get("/api/v1/kpis", dependencies=v1)
def kpis(rng=Depends(date_range)):
    out = S.kpi_summary(*rng)
    if not out.get("days"):
        raise HTTPException(status_code=404, detail="No data in the requested range")
    return out


@app.get("/api/v1/timeseries", dependencies=v1)
def timeseries(rng=Depends(date_range), granularity: Literal["daily", "weekly", "monthly"] = "daily"):
    df = S.timeseries(*rng, granularity=granularity)
    if df.empty:
        raise HTTPException(status_code=404, detail="No data in the requested range")
    return {"granularity": granularity, "rows": len(df), "data": S.jsonable(df)}


@app.get("/api/v1/episodes", dependencies=v1)
def episodes(kind: Optional[Literal["strain", "relief"]] = None):
    df = S.episodes()
    if kind:
        df = df[df["kind"] == kind]
    return {"thresholds": S.meta()["thresholds"], "episodes": S.jsonable(df)}


@app.get("/api/v1/quality", dependencies=v1)
def quality(rule: Optional[Literal["transfers_gt_cbp_custody", "discharges_gt_hhs_care", "hhs_census_jump",
                                    "reporting_gap", "negative_value"]] = None,
            limit: int = Query(200, ge=1, le=2000)):
    return {"summary": S.meta()["quality"], "flags": S.jsonable(S.flags(rule, limit))}


@app.get("/api/v1/forecast", dependencies=v1)
def forecast():
    f = S.forecast()
    return {"model": f["model"], "points": S.jsonable(f["points"])}


@app.get("/api/v1/comparison", dependencies=v1)
def comparison():
    return {"periods": S.meta()["comparison"], "sensitivity": S.meta()["sensitivity"]}
