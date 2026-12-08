"""Read-only data-access layer. The API and the dashboard (local mode) both go through here,
so a number can never differ between the two."""
import json
import sqlite3
from contextlib import contextmanager
from functools import lru_cache
import pandas as pd
from . import config as C, kpis as K

_FLOW_SUM = ["apprehended", "transferred", "discharged", "net_intake"]
_STOCK_MEAN = ["cbp", "hhs", "total_load"]


@contextmanager
def _con():
    """Read-only connection that is always closed (an open handle blocks file replacement on Windows)."""
    if not C.DB_PATH.exists():
        raise FileNotFoundError(f"{C.DB_PATH} not found - run `python -m tidemark.pipeline` first")
    con = sqlite3.connect(C.DB_PATH.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        yield con
    finally:
        con.close()


@lru_cache(maxsize=1)
def _daily_cached(mtime):
    with _con() as con:
        d = pd.read_sql("SELECT * FROM daily", con, parse_dates=["date"]).set_index("date")
    for c in ["is_reported", "backlog_signal", "backlog_flag"]:
        d[c] = d[c].astype(bool)
    return d


def daily():
    return _daily_cached(C.DB_PATH.stat().st_mtime if C.DB_PATH.exists() else 0).copy()


def window(start=None, end=None):
    d = daily()
    if start:
        d = d[d.index >= pd.Timestamp(start)]
    if end:
        d = d[d.index <= pd.Timestamp(end)]
    return d


def meta():
    with _con() as con:
        return json.loads(con.execute("SELECT value FROM meta WHERE key='meta'").fetchone()[0])


def kpi_summary(start=None, end=None):
    return K.compute_kpis(window(start, end))


def timeseries(start=None, end=None, granularity="daily"):
    if granularity not in C.GRANULARITIES:
        raise ValueError(f"granularity must be one of {list(C.GRANULARITIES)}")
    d = window(start, end)
    rule = C.GRANULARITIES[granularity]
    if rule is None:
        cols = ["apprehended", "cbp", "transferred", "hhs", "discharged", "total_load", "net_intake", "cum_net_intake",
                "growth_pct", "total_load_ma7", "total_load_ma14", "net_intake_ma7", "net_intake_ma14",
                "volatility_idx", "backlog_flag", "strain_state", "is_reported"]
        return d[cols].reset_index()
    r = d.resample(rule)
    out = pd.concat([r[_STOCK_MEAN].mean().round(1), r[_FLOW_SUM].sum(min_count=1),
                     r["cum_net_intake"].last(), r["is_reported"].sum().rename("reported_days"),
                     r["backlog_flag"].mean().rename("backlog_share")], axis=1)
    out["net_intake_per_reported_day"] = (out["net_intake"] / out["reported_days"].where(out["reported_days"] > 0)).round(1)
    out["discharge_offset_ratio"] = (out["discharged"] / out["transferred"]).round(3)
    return out.reset_index()


def episodes():
    with _con() as con:
        return pd.read_sql("SELECT * FROM episodes", con)


def flags(rule=None, limit=1000):
    with _con() as con:
        q, p = "SELECT * FROM flags", []
        if rule:
            q += " WHERE rule = ?"; p.append(rule)
        return pd.read_sql(q + " ORDER BY date LIMIT ?", con, params=p + [int(limit)])


def forecast():
    with _con() as con:
        pts = pd.read_sql("SELECT * FROM forecast", con)
    return {"model": meta()["forecast"], "points": pts}


def jsonable(df):
    df = df.copy()
    for c in df.columns:
        if pd.api.types.is_datetime64_any_dtype(df[c]):
            df[c] = df[c].dt.date.astype(str)
    return df.astype(object).where(df.notna(), None).to_dict("records")