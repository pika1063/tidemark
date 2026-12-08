"""Pure-pandas helpers for the dashboard (no Streamlit/Plotly imports, so they are unit-tested)."""
import numpy as np
import pandas as pd
from tidemark import config as C, strain


def status_tier(row, strain_level):
    """Watch / Alert / Surge framework from the research paper, evaluated on one daily row."""
    ma7, ni14, backlog = row.get("total_load_ma7"), row.get("net_intake_ma14"), bool(row.get("backlog_flag", False))
    if pd.notna(ma7) and ma7 >= strain_level:
        return "Surge", f"7-day mean load {ma7:,.0f} is at or above the strain level ({strain_level:,.0f})."
    if backlog:
        return "Alert", "Net intake has been positive for a sustained period (backlog flag on)."
    if pd.notna(ni14) and ni14 > 0:
        return "Watch", f"14-day mean net intake is positive ({ni14:+.1f} children/day)."
    return "Normal", "Load is below the strain level and net intake is not positive."


def previous_window(start, end):
    n = (pd.Timestamp(end) - pd.Timestamp(start)).days + 1
    return (pd.Timestamp(start) - pd.Timedelta(days=n)).date(), (pd.Timestamp(start) - pd.Timedelta(days=1)).date()


def whatif(full, pct):
    """Recompute strain/relief for any percentile, over the FULL history (full has a 'date' column)."""
    d = full.set_index("date")
    th = strain.thresholds(d, strain_pct=pct)
    state = strain.classify(d, th)
    eps = pd.concat([strain.episodes(d, state, "strain"), strain.episodes(d, state, "relief")], ignore_index=True)
    return th, state, eps


def trajectory(d, state):
    """3-D phase path: x = 7-day mean load, y = 14-day mean net intake, z = days since start."""
    t = d[["total_load_ma7", "net_intake_ma14"]].dropna().copy()
    t["state"] = state.reindex(t.index).fillna("normal")
    t["day"] = (t.index - t.index[0]).days
    return t.rename(columns={"total_load_ma7": "load", "net_intake_ma14": "pressure"})


def weekly_cloud(d, state, min_reported=3):
    """3-D cloud: weekly mean transfers/day (x), discharges/day (y), HHS census (z)."""
    r = d.resample("W-SUN")
    w = pd.DataFrame({"transferred": r["transferred"].mean(), "discharged": r["discharged"].mean(),
                      "hhs": r["hhs"].mean(), "reported": r["is_reported"].sum(),
                      "strain_share": (state.reindex(d.index) == "strain").resample("W-SUN").mean()})
    w = w[w["reported"] >= min_reported].dropna(subset=["transferred", "discharged", "hhs"])
    w["net"] = w["transferred"] - w["discharged"]
    w["state"] = np.where(w["strain_share"] >= 0.5, "strain", "normal")
    w["day"] = (w.index - w.index[0]).days if len(w) else []
    return w


def weekday_month_matrix(d, value="net_intake"):
    x = d[d["is_reported"]].copy()
    x["month"] = x.index.to_period("M").astype(str)
    x["dow"] = x.index.dayofweek
    m = x.pivot_table(index="dow", columns="month", values=value, aggfunc="mean")
    m = m.reindex(range(7))
    m.index = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    return m


def reporting_calendar(d):
    x = pd.DataFrame({"rep": d["is_reported"].astype(int)})
    x["week"] = (x.index - pd.to_timedelta(x.index.dayofweek, unit="D"))
    x["dow"] = x.index.dayofweek
    m = x.pivot_table(index="dow", columns="week", values="rep", aggfunc="max").reindex(range(7))
    m.index = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    return m


def scenario(current_load, threshold, rate_per_day, days):
    """Arithmetic projection: load changes by `rate_per_day` children each day, everything else held constant."""
    t = np.arange(0, days + 1)
    proj = current_load + rate_per_day * t
    hit = None
    if current_load >= threshold:
        hit = 0
    elif rate_per_day > 0:
        need = (threshold - current_load) / rate_per_day
        hit = int(np.ceil(need)) if need <= days else None
    return t, proj, hit


def sparkline_svg(values, color="#0E7C86", w=120, h=30, max_points=60):
    """Tiny inline-SVG trend line (no JS, no libraries). Returns '' when there is nothing to draw."""
    v = pd.Series(values).astype(float).replace([np.inf, -np.inf], np.nan).dropna().to_numpy()
    if len(v) < 3:
        return ""
    if len(v) > max_points:
        v = v[np.linspace(0, len(v) - 1, max_points).astype(int)]
    lo, hi = v.min(), v.max()
    span = (hi - lo) or 1.0
    xs = np.linspace(1, w - 1, len(v))
    ys = (h - 3) - (v - lo) / span * (h - 6)
    pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in zip(xs, ys))
    area = f"1,{h} " + pts + f" {w - 1},{h}"
    return (f'<svg class="spark" viewBox="0 0 {w} {h}" width="100%" height="{h}" preserveAspectRatio="none">'
            f'<polygon points="{area}" fill="{color}" opacity="0.12"/>'
            f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="1.6" stroke-linejoin="round"/></svg>')


def insights(K, dd, state, pct):
    """Plain-language takeaways computed from the selected period (nothing hand-written about the data)."""
    out = []
    peak, latest = K["total_under_care_peak"], K["total_under_care_latest"]
    if peak:
        below = 100 * (1 - latest / peak)
        out.append(("Load vs period peak", f"{latest:,} children at period end, {below:.0f}% below the peak of {peak:,} on {K['peak_date']}."))
    tl = dd["total_load"].dropna()
    if len(tl) > 31:
        ch = tl.iloc[-1] - tl.iloc[-31]
        word = "rose" if ch > 0 else "fell" if ch < 0 else "was unchanged"
        out.append(("30-day momentum", f"Total load {word} by {abs(ch):,.0f} children ({100 * ch / tl.iloc[-31]:+.1f}%) over the final 30 days."))
    r = K.get("discharge_offset_ratio")
    if r is not None:
        rel = "exceeded" if r > 1.005 else "trailed" if r < 0.995 else "matched"
        out.append(("Inflow vs outflow", f"Discharges {rel} transfers into HHS (ratio {r:.2f}); net intake was positive on {K['positive_net_intake_days_pct']:.0f}% of reported days."))
    share = 100 * float((state.reindex(dd.index) == "strain").mean())
    out.append(("Strain exposure", f"{share:.0f}% of days in this period were in strain at the P{pct} threshold; backlog state on {K['backlog_days_pct']:.0f}% of days."))
    return out
