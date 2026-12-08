"""Dashboard data access: HTTP (via the secured API) when TIDEMARK_API_URL is set, else local service layer."""
import os
import pandas as pd

def get_secret(name, default=""):
    try:
        import streamlit as st
        return str(st.secrets.get(name, os.getenv(name, default)))
    except Exception:
        return os.getenv(name, default)

API_URL = get_secret("TIDEMARK_API_URL").rstrip("/")
API_KEY = get_secret("TIDEMARK_API_KEY")

def _get(path, **params):
    import requests
    r = requests.get(f"{API_URL}{path}", params={k: v for k, v in params.items() if v is not None},
                     headers={"X-API-Key": API_KEY}, timeout=15)
    r.raise_for_status()
    return r.json()


def mode():
    return "API" if API_URL else "local"


def meta():
    if API_URL:
        return _get("/api/v1/meta")
    from tidemark import service as S
    m = S.meta(); return {k: m[k] for k in ("ingest", "thresholds", "params", "source_sha256", "built_at")}


def timeseries(start, end, granularity):
    if API_URL:
        df = pd.DataFrame(_get("/api/v1/timeseries", start=start, end=end, granularity=granularity)["data"])
        df["date"] = pd.to_datetime(df["date"]); return df
    from tidemark import service as S
    return S.timeseries(start, end, granularity)


def kpis(start, end):
    if API_URL:
        return _get("/api/v1/kpis", start=start, end=end)
    from tidemark import service as S
    return S.kpi_summary(start, end)


def episodes():
    if API_URL:
        j = _get("/api/v1/episodes"); return pd.DataFrame(j["episodes"])
    from tidemark import service as S
    return S.episodes()


def quality():
    if API_URL:
        j = _get("/api/v1/quality", limit=2000); return j["summary"], pd.DataFrame(j["flags"])
    from tidemark import service as S
    return S.meta()["quality"], S.flags(limit=2000)


def forecast():
    if API_URL:
        j = _get("/api/v1/forecast"); return j["model"], pd.DataFrame(j["points"])
    from tidemark import service as S
    f = S.forecast(); return f["model"], f["points"]


def comparison():
    if API_URL:
        j = _get("/api/v1/comparison"); return j["periods"], pd.DataFrame(j["sensitivity"])
    from tidemark import service as S
    m = S.meta(); return m["comparison"], pd.DataFrame(m["sensitivity"])
