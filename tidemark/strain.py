"""Step 5 - Pressure & stress identification."""
import numpy as np
import pandas as pd
from . import config as C


def thresholds(d, strain_pct=C.STRAIN_PCT, relief_pct=C.RELIEF_PCT):
    s = d[f"total_load_ma{C.ROLL_SHORT}"].dropna()
    return {"strain_pct": strain_pct, "relief_pct": relief_pct,
            "strain_level": float(np.percentile(s, strain_pct)),
            "relief_level": float(np.percentile(s, relief_pct))}


def classify(d, th):
    s = d[f"total_load_ma{C.ROLL_SHORT}"]
    state = pd.Series("normal", index=d.index)
    state[s >= th["strain_level"]] = "strain"
    state[s <= th["relief_level"]] = "relief"
    state[s.isna()] = "n/a"
    return state


def episodes(d, state, label="strain", min_days=C.MIN_EPISODE_DAYS):
    m = state == label
    grp = (m != m.shift()).cumsum()
    rows = []
    for _, g in m.groupby(grp):
        if g.iloc[0] and len(g) >= min_days:
            seg = d.loc[g.index]
            rows.append({"kind": label, "start": g.index[0].date().isoformat(),
                         "end": g.index[-1].date().isoformat(), "days": len(g),
                         "mean_total_load": round(float(seg["total_load"].mean())),
                         "peak_total_load": int(seg["total_load"].max()),
                         "mean_net_intake": None if seg["net_intake"].notna().sum() == 0 else round(float(seg["net_intake"].mean()), 1)})
    return pd.DataFrame(rows, columns=["kind", "start", "end", "days", "mean_total_load", "peak_total_load", "mean_net_intake"])


def sensitivity(d):
    """How the count/length of prolonged strain windows changes with the threshold choice."""
    out = []
    for p in C.SENSITIVITY_PCTS:
        th = thresholds(d, strain_pct=p)
        st = classify(d, th)
        ep = episodes(d, st, "strain")
        out.append({"strain_percentile": p, "threshold_total_load": round(th["strain_level"]),
                    "strain_days_pct": round(100 * float((st == "strain").sum()) / float((st != "n/a").sum()), 1),
                    "prolonged_windows": len(ep), "longest_window_days": int(ep["days"].max()) if len(ep) else 0})
    return pd.DataFrame(out)
