"""Key performance indicators, computed identically for the API, dashboard and reports."""
import numpy as np
import pandas as pd
from . import config as C


def _f(x, n=2):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), n)


def compute_kpis(d):
    """d = metric frame sliced to the window of interest."""
    if d.empty:
        return {"days": 0}
    rep = d[d["is_reported"]]
    tr, dis = rep["transferred"].sum(), rep["discharged"].sum()
    peak_day = d["total_load"].idxmax()
    bk = d[d["backlog_flag"]]
    bk_rep = bk[bk["net_intake"].notna()]
    return {
        "days": len(d), "reported_days": int(len(rep)),
        "start": d.index[0].date().isoformat(), "end": d.index[-1].date().isoformat(),
        "total_under_care_latest": int(round(d["total_load"].iloc[-1])),
        "total_under_care_avg": _f(d["total_load"].mean(), 0),
        "total_under_care_peak": int(round(d["total_load"].max())),
        "peak_date": peak_day.date().isoformat(),
        "cbp_latest": int(round(d["cbp"].iloc[-1])), "hhs_latest": int(round(d["hhs"].iloc[-1])),
        # Net intake pressure: imbalance in [-1, 1]; + means inflow to HHS exceeds discharges
        "net_intake_pressure": _f((tr - dis) / (tr + dis)) if (tr + dis) else None,
        "mean_net_intake_per_reported_day": _f(rep["net_intake"].mean(), 1),
        "total_net_intake": int(rep["net_intake"].sum()),
        "positive_net_intake_days_pct": _f(100 * (rep["net_intake"] > 0).mean(), 1),
        # Volatility: std of daily % growth in total load on reported days
        "volatility_index": _f(d["growth_pct"].where(d["is_reported"]).std()),
        # Backlog accumulation: children/day added while the backlog flag is on
        "backlog_days": int(len(bk)), "backlog_days_pct": _f(100 * len(bk) / len(d), 1),
        "backlog_accumulation_rate": _f(bk_rep["net_intake"].mean(), 1) if len(bk_rep) else 0.0,
        # >1 means discharges outpace transfers into HHS (system relieving itself)
        "discharge_offset_ratio": _f(dis / tr, 3) if tr else None,
    }


def period_comparison(d):
    """Early vs late timeline (halves) and calendar years."""
    mid = d.index[len(d) // 2]
    parts = {"first_half": d[d.index < mid], "second_half": d[d.index >= mid]}
    for y, g in d.groupby(d.index.year):
        parts[str(y)] = g
    return {k: compute_kpis(v) for k, v in parts.items()}
