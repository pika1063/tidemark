"""Step 2 - Data quality & validation. Flags are reported, never silently fixed."""
import numpy as np
import pandas as pd
from . import config as C


def validate(reported, full):
    flags = []

    def add(date, rule, severity, detail):
        flags.append({"date": pd.Timestamp(date).date().isoformat(), "rule": rule,
                      "severity": severity, "detail": detail})

    # coverage / gaps
    missing = full.index[~full["is_reported"]]
    gaps = (~full["is_reported"]).astype(int)
    run = gaps.groupby((gaps != gaps.shift()).cumsum()).cumsum() * gaps
    dow = pd.Series(missing.dayofweek).map(dict(enumerate(["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"])))
    coverage = {
        "calendar_days": len(full), "reported_days": int(full["is_reported"].sum()),
        "missing_days": len(missing),
        "reporting_rate_pct": round(100 * full["is_reported"].mean(), 1),
        "longest_gap_days": int(run.max()),
        "missing_by_weekday": dow.value_counts().reindex(["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], fill_value=0).to_dict(),
    }
    for end in run[(run > 0) & (run.shift(-1, fill_value=0) == 0)].index:
        n = int(run[end]); start = end - pd.Timedelta(days=n - 1)
        if n >= 4:
            add(start, "reporting_gap", "warning", f"{n} consecutive unreported days ending {end.date()}")

    # logical constraints (as specified in the brief)
    r = reported.set_index("date")
    v1 = r[r["transferred"] > r["cbp"]]
    v2 = r[r["discharged"] > r["hhs"]]
    for d, row in v1.iterrows():
        add(d, "transfers_gt_cbp_custody", "info", f"transferred={int(row.transferred)} > cbp_custody={int(row.cbp)}")
    for d, row in v2.iterrows():
        add(d, "discharges_gt_hhs_care", "error", f"discharged={int(row.discharged)} > hhs_care={int(row.hhs)}")
    neg = r[(r[C.STOCKS + C.FLOWS] < 0).any(axis=1)]
    for d in neg.index:
        add(d, "negative_value", "error", "negative count")

    # stock-flow reconciliation on consecutive reported days
    one = r.index.to_series().diff().dt.days == 1
    d_hhs = r["hhs"].diff()[one]
    resid = d_hhs - (r["transferred"] - r["discharged"])[one]
    recon = {"consecutive_day_pairs": int(one.sum()),
             "median_unexplained_hhs_change": float(resid.median()),
             "corr_hhs_change_vs_net_intake": round(float(d_hhs.corr((r["transferred"] - r["discharged"])[one])), 3)}

    # robust anomaly detection on 1-day change in HHS census
    med = d_hhs.median(); mad = (d_hhs - med).abs().median() or 1.0
    z = 0.6745 * (d_hhs - med) / mad
    for d in z[z.abs() > C.ANOMALY_Z].index:
        add(d, "hhs_census_jump", "warning", f"1-day HHS census change {int(d_hhs[d]):+d} (robust z={z[d]:.1f})")

    f = pd.DataFrame(flags, columns=["date", "rule", "severity", "detail"])
    summary = {
        "coverage": coverage, "reconciliation": recon,
        "transfers_gt_cbp_custody": int(len(v1)), "discharges_gt_hhs_care": int(len(v2)),
        "negative_values": int(len(neg)), "census_anomalies": int((z.abs() > C.ANOMALY_Z).sum()),
        "flags_by_rule": f["rule"].value_counts().to_dict(),
    }
    return f, summary
