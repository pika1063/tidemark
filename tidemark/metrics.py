"""Step 3 - Derived healthcare-capacity metrics (+ step 5 rolling statistics)."""
import numpy as np
import pandas as pd
from . import config as C


def run_length(mask):
    """Length of the current consecutive-True run at every row (0 where False)."""
    b = mask.fillna(False).astype(bool)
    grp = (b != b.shift()).cumsum()
    return b.astype(int).groupby(grp).cumsum()


def add_metrics(full):
    d = full.copy()
    rep = d["is_reported"]
    d["total_load"] = d["cbp"] + d["hhs"]
    d["net_intake"] = d["transferred"] - d["discharged"]            # NaN on unreported days
    d["cum_net_intake"] = d["net_intake"].fillna(0).cumsum()        # reported days only
    d["growth_pct"] = d["total_load"].pct_change() * 100            # day-over-day, calendar days
    d["hhs_growth_pct"] = d["hhs"].pct_change() * 100
    for w in (C.ROLL_SHORT, C.ROLL_LONG):
        d[f"total_load_ma{w}"] = d["total_load"].rolling(w, min_periods=w).mean()
        d[f"net_intake_ma{w}"] = d["net_intake"].rolling(w, min_periods=max(3, w // 3)).mean()
        d[f"hhs_ma{w}"] = d["hhs"].rolling(w, min_periods=w).mean()
        d[f"cbp_ma{w}"] = d["cbp"].rolling(w, min_periods=w).mean()
    # volatility uses reported days only, so interpolation cannot flatten it
    d["volatility_idx"] = d["growth_pct"].where(rep).rolling(C.ROLL_LONG, min_periods=5).std()
    # backlog: sustained positive net intake
    d["backlog_signal"] = d[f"net_intake_ma{C.BACKLOG_WINDOW}"] > 0
    d["backlog_run"] = run_length(d["backlog_signal"])
    d["backlog_flag"] = d["backlog_run"] >= C.BACKLOG_MIN_RUN
    return d
