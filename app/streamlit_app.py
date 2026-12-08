"""Tidemark dashboard - care-load monitor for the HHS Unaccompanied Children Program."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components
from plotly.subplots import make_subplots

from app import data_client as dc, logic, theme, viz3d
from app.theme import INK, TEAL, NAVY, CORAL, AMBER, SEA, MUTED

st.set_page_config(page_title="Tidemark | UAC care load", page_icon="🌊", layout="wide")
theme.inject()

try:
    META = dc.meta()
except Exception:
    st.error("Cannot reach the analytics backend. Check the API URL/key, or run `python -m tidemark.pipeline`.")
    st.stop()

FIRST, LAST = pd.Timestamp(META["ingest"]["first_date"]).date(), pd.Timestamp(META["ingest"]["last_date"]).date()
DEFAULT_PCT = int(META["thresholds"]["strain_pct"])


@st.cache_data(ttl=300, show_spinner=False)
def get_ts(start, end, gran):
    df = dc.timeseries(start, end, gran)
    df["date"] = pd.to_datetime(df["date"])
    return df


@st.cache_data(ttl=300, show_spinner=False)
def get_kpis(start, end):
    try:
        k = dc.kpis(start, end)
        return k if k.get("days") else None
    except Exception:
        return None


@st.cache_data(ttl=300, show_spinner=False)
def get_episodes():
    return dc.episodes()


FULL = get_ts(str(FIRST), str(LAST), "daily")


def np_round(full, pct):
    """Strain level for the sidebar caption (same rule as tidemark.strain.thresholds)."""
    return int(round(float(full["total_load_ma7"].dropna().quantile(pct / 100))))

# ------------------------------------------------------------------ sidebar
with st.sidebar:
    theme.brand()
    st.caption(f"Data {FIRST} → {LAST}  ·  source: {dc.mode()}")
    theme.section("Period")
    big = get_episodes().query("kind == 'strain'")
    PERIODS = ["Full history", "12 months", "90 days", "Largest strain", "Custom"]
    preset = theme.choose("Period", PERIODS, "Full history", kind="pills")
    if preset == "Custom":
        r = st.date_input("Date range", (FIRST, LAST), min_value=FIRST, max_value=LAST)
        start, end = r if isinstance(r, tuple) and len(r) == 2 else (FIRST, LAST)
    elif preset == "Largest strain" and len(big):
        row = big.loc[big["days"].idxmax()]
        start, end = pd.Timestamp(row["start"]).date(), pd.Timestamp(row["end"]).date()
    elif preset in ("12 months", "90 days"):
        n = 365 if preset == "12 months" else 90
        start, end = max(FIRST, (pd.Timestamp(LAST) - pd.Timedelta(days=n)).date()), LAST
    else:
        start, end = FIRST, LAST
    theme.section("Time granularity")
    gran = theme.choose("Granularity", ["Daily", "Weekly", "Monthly"], "Weekly", kind="segmented").lower()
    theme.section("Display")
    show_ma = st.toggle("Rolling averages (daily view)", True)
    show_strain = st.toggle("Shade strain / relief windows", True)
    theme.section("What-if strain threshold")
    pct = st.slider("Percentile of 7-day mean load", 60, 95, DEFAULT_PCT, 5, label_visibility="collapsed",
                    help="Official setting is P%d. Move it to see how conclusions change." % DEFAULT_PCT)
    st.caption(f"P{pct} → strain level {np_round(FULL, pct):,} children" + ("  (official)" if pct == DEFAULT_PCT else "  (what-if)"))
    st.divider()
    st.caption("No capacity figure exists in the dataset, so strain is relative to the 2023–25 history, not an official limit.")
    st.caption(f"Source SHA-256 {META['source_sha256'][:10]}… · built {META['built_at'][:10]}")

start, end = str(start), str(end)
TH, STATE, EPS = logic.whatif(FULL, pct)
ts = get_ts(start, end, gran)
daily = get_ts(start, end, "daily")
K = get_kpis(start, end)
if K is None or daily.empty:
    st.warning("No data for the selected period.")
    st.stop()
pstart, pend = logic.previous_window(start, end)
P = get_kpis(str(pstart), str(pend)) if pstart >= FIRST else None
dd = daily.set_index("date")


def shade(fig):
    if not show_strain:
        return
    for _, e in EPS.iterrows():
        fig.add_vrect(x0=e["start"], x1=e["end"], fillcolor=AMBER if e["kind"] == "strain" else SEA, opacity=0.10, line_width=0)


def fmt(x, spec, suffix=""):
    return "n/a" if x is None else format(x, spec) + suffix


# ------------------------------------------------------------------ header + status
last_row = dd.iloc[-1].to_dict()
last_row["total_load_ma7"] = dd["total_load_ma7"].iloc[-1]
tier, why = logic.status_tier(last_row, TH["strain_level"])
st.markdown(f"""<div class="hero2"><div><div class="eyebrow">HHS Unaccompanied Children Program</div>
<h1>Care load across the CBP → HHS pipeline</h1>
<div class="sub">{K['start']} → {K['end']} · {K['reported_days']} reported days of {K['days']} calendar days · {gran} view</div></div>
<div class="right">{theme.badge(tier)}<div class="asof">System status as of {K['end']}</div></div></div>
<div class="statusline"><b>{tier}.</b> {why} <i>(strain threshold P{pct}{' - what-if' if pct != DEFAULT_PCT else ''})</i></div>""",
            unsafe_allow_html=True)

kp = lambda key: (P or {}).get(key)
ratio14 = dd["discharged"].rolling(14, min_periods=3).sum() / dd["transferred"].rolling(14, min_periods=3).sum()
theme.kpi_row([
    theme.kpi_card("Children under care", f"{K['total_under_care_latest']:,}",
                   f"avg {K['total_under_care_avg']:,.0f} · daily peak {K['total_under_care_peak']:,}",
                   theme.delta_chip(K["total_under_care_avg"], kp("total_under_care_avg"), "down", pct=True),
                   f"CBP {K['cbp_latest']:,} + HHS {K['hhs_latest']:,} at period end. Peak on {K['peak_date']}.",
                   logic.sparkline_svg(dd["total_load"], NAVY)),
    theme.kpi_card("Net intake pressure", fmt(K["net_intake_pressure"], "+.2f"),
                   f"{fmt(K['mean_net_intake_per_reported_day'], '+.1f')} children / reported day",
                   theme.delta_chip(K["net_intake_pressure"], kp("net_intake_pressure"), "down"),
                   "(Transfers - Discharges) / (Transfers + Discharges). +1 = all inflow, -1 = all outflow.",
                   logic.sparkline_svg(dd["net_intake_ma14"], AMBER)),
    theme.kpi_card("Volatility index", fmt(K["volatility_index"], ".2f", "%"), "std of daily % change in load",
                   theme.delta_chip(K["volatility_index"], kp("volatility_index"), "down"),
                   "Higher = less stable care load.", logic.sparkline_svg(dd["volatility_idx"], CORAL)),
    theme.kpi_card("Backlog accumulation", fmt(K["backlog_accumulation_rate"], "+.1f", "/day"),
                   f"backlog state on {K['backlog_days_pct']:.0f}% of days",
                   theme.delta_chip(K["backlog_accumulation_rate"], kp("backlog_accumulation_rate"), "down", fmt="{:+.1f}"),
                   "Mean net intake while 14-day net intake has been positive for 7+ days.",
                   logic.sparkline_svg(dd["backlog_flag"].astype(float).rolling(30, min_periods=5).mean(), TEAL)),
    theme.kpi_card("Discharge offset ratio", fmt(K["discharge_offset_ratio"], ".2f"), "discharges ÷ transfers",
                   theme.delta_chip(K["discharge_offset_ratio"], kp("discharge_offset_ratio"), "up"),
                   "Above 1.0 the system is relieving itself.", logic.sparkline_svg(ratio14, SEA)),
])
theme.insight_row(logic.insights(K, dd, STATE, pct))

tabs = st.tabs(["Overview", "CBP vs HHS", "Net intake & backlog", "Strain lab", "3D explorer", "Outlook & scenarios", "Data quality"])

# ------------------------------------------------------------------ 1 Overview
with tabs[0]:
    fig = go.Figure()
    fig.add_scatter(x=ts["date"], y=ts["total_load"], name=f"Total load ({gran})", mode="lines+markers",
                    line=dict(color=INK, width=2), marker=dict(size=4, color=INK),
                    hovertemplate="%{x|%d %b %Y}<br><b>%{y:,.0f}</b> children<extra></extra>")
    if show_ma and gran == "daily":
        fig.add_scatter(x=ts["date"], y=ts["total_load_ma7"], name="7-day avg", line=dict(color=TEAL, width=1.5))
        fig.add_scatter(x=ts["date"], y=ts["total_load_ma14"], name="14-day avg", line=dict(color=CORAL, width=1.5, dash="dot"))
    fig.add_hline(y=TH["strain_level"], line=dict(color=AMBER, dash="dash", width=1),
                  annotation_text=f"Strain level P{pct}: {TH['strain_level']:,.0f}", annotation_position="top left")
    pk = ts.loc[ts["total_load"].idxmax()]
    fig.add_annotation(x=pk["date"], y=pk["total_load"], text=f"Peak {pk['total_load']:,.0f}" + ("" if gran == "daily" else f" ({gran} avg)"), showarrow=True, arrowhead=2, ay=-30)
    shade(fig)
    fig.update_xaxes(rangeslider=dict(visible=True, thickness=0.07),
                     rangeselector=dict(bgcolor="#EAF1F3", activecolor="#BFE3E6", bordercolor="#D5E0E3", borderwidth=1, font=dict(size=12), y=1.02, buttons=[dict(count=1, label="1M", step="month", stepmode="backward"),
                                                 dict(count=3, label="3M", step="month", stepmode="backward"),
                                                 dict(count=6, label="6M", step="month", stepmode="backward"),
                                                 dict(count=1, label="1Y", step="year", stepmode="backward"),
                                                 dict(step="all", label="All")]))
    fig.update_layout(title="Total children under care (CBP + HHS)", dragmode="select")
    theme.style_fig(fig, 470)
    st.markdown("<span class='note'>Drag a box on the chart to compute KPIs for just that period. "
                "Amber = prolonged strain, green = prolonged relief.</span>", unsafe_allow_html=True)
    try:
        ev = theme.show(fig, on_select="rerun", selection_mode=("box",), key="overview_chart")
        pts = (ev or {}).get("selection", {}).get("points", []) if isinstance(ev, dict) else getattr(getattr(ev, "selection", None), "points", [])
    except TypeError:                         # older Streamlit without selection events
        theme.show(fig); pts = []
    xs = sorted(pd.to_datetime([p["x"] for p in pts if "x" in p])) if pts else []
    if len(xs) >= 2:
        sk = get_kpis(str(xs[0].date()), str(xs[-1].date()))
        if sk:
            st.markdown(f"**Selected period: {sk['start']} → {sk['end']}** ({sk['days']} days)")
            theme.kpi_row([theme.kpi_card("Avg children under care", f"{sk['total_under_care_avg']:,.0f}", f"peak {sk['total_under_care_peak']:,}"),
                           theme.kpi_card("Net intake pressure", fmt(sk["net_intake_pressure"], "+.2f")),
                           theme.kpi_card("Discharge offset", fmt(sk["discharge_offset_ratio"], ".2f")),
                           theme.kpi_card("Backlog days", f"{sk['backlog_days_pct']:.0f}%"),
                           theme.kpi_card("Volatility", fmt(sk["volatility_index"], ".2f", "%"))])
    if gran == "daily":
        g = go.Figure(go.Bar(x=ts["date"], y=ts["growth_pct"], marker_color=NAVY, name="Growth %"))
        g.update_layout(title="Day-over-day growth in total load (%)")
        theme.show(theme.style_fig(g, 240, legend=False))
    with st.expander("How the indicators are defined"):
        st.markdown("""
- **Total load** = CBP custody + HHS care. **Net intake** = transfers into HHS − discharges (reported days only).
- **Strain** = 7-day mean load at or above the chosen percentile of history; **prolonged** = at least 14 consecutive days.
- **Backlog** = 14-day mean net intake above zero for at least 7 consecutive days.
- **Status tiers**: *Surge* (load ≥ strain level) › *Alert* (backlog flag) › *Watch* (14-day net intake > 0) › *Normal*.
- Unreported days: custody/care counts are interpolated; daily flows are never invented.""")

# ------------------------------------------------------------------ 2 CBP vs HHS
with tabs[1]:
    f = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.65, 0.35], vertical_spacing=0.07,
                      subplot_titles=("Children in each system", "CBP share of total load (%)"))
    f.add_scatter(x=ts["date"], y=ts["hhs"], name="HHS care", stackgroup="one", line=dict(color=NAVY), row=1, col=1)
    f.add_scatter(x=ts["date"], y=ts["cbp"], name="CBP custody", stackgroup="one", line=dict(color=CORAL), row=1, col=1)
    f.add_scatter(x=ts["date"], y=100 * ts["cbp"] / ts["total_load"], name="CBP share %", line=dict(color=CORAL), showlegend=False, row=2, col=1)
    theme.show(theme.style_fig(f, 540))
    a = st.columns(3)
    a[0].metric("CBP custody (period end)", f"{K['cbp_latest']:,}")
    a[1].metric("HHS care (period end)", f"{K['hhs_latest']:,}")
    a[2].metric("HHS share of load", f"{100 * K['hhs_latest'] / K['total_under_care_latest']:.1f}%")
    flow = go.Figure()
    for col, name, c in [("apprehended", "Apprehended into CBP", AMBER), ("transferred", "Transferred to HHS", TEAL), ("discharged", "Discharged to sponsors", SEA)]:
        flow.add_scatter(x=ts["date"], y=ts[col], name=name, line=dict(color=c))
    flow.update_layout(title="Flows" + (" (per day)" if gran == "daily" else f" (sum over reported days in each {gran[:-2]} period)"))
    theme.show(theme.style_fig(flow, 320))

# ------------------------------------------------------------------ 3 Net intake & backlog
with tabs[2]:
    ni = go.Figure()
    ni.add_bar(x=ts["date"], y=ts["net_intake"], name="Net intake", marker_color=[AMBER if (v or 0) > 0 else SEA for v in ts["net_intake"]])
    if show_ma and gran == "daily":
        ni.add_scatter(x=ts["date"], y=ts["net_intake_ma7"], name="7-day avg", line=dict(color=INK, width=1.5))
        ni.add_scatter(x=ts["date"], y=ts["net_intake_ma14"], name="14-day avg", line=dict(color=CORAL, dash="dot"))
    ni.add_hline(y=0, line_color="#888")
    ni.update_layout(title="Net intake (transfers into HHS − discharges)")
    shade(ni); theme.show(theme.style_fig(ni, 360))
    c1, c2 = st.columns(2)
    with c1:
        cum = go.Figure(go.Scatter(x=ts["date"], y=ts["cum_net_intake"], fill="tozeroy", line=dict(color=NAVY), name="Cumulative"))
        cum.update_layout(title="Cumulative net intake (reported days)")
        theme.show(theme.style_fig(cum, 300, legend=False))
    with c2:
        mat = logic.weekday_month_matrix(dd, "net_intake")
        hm = go.Figure(go.Heatmap(z=mat.values, x=mat.columns, y=mat.index, colorscale=[[0, SEA], [0.5, "#F4F7F8"], [1, AMBER]], zmid=0,
                                  colorbar=dict(title="mean/day"), hovertemplate="%{x} %{y}<br>%{z:+.1f}/day<extra></extra>"))
        hm.update_layout(title="Mean net intake by weekday and month", yaxis=dict(autorange="reversed"))
        theme.show(theme.style_fig(hm, 300, legend=False))
    st.markdown(f"Backlog state held on **{K['backlog_days']} days** ({K['backlog_days_pct']}%). Positive net intake on "
                f"**{K['positive_net_intake_days_pct']}%** of reported days. Blank heatmap rows are weekdays with no reports.")
    if gran == "daily":
        v = go.Figure(go.Scatter(x=ts["date"], y=ts["volatility_idx"], line=dict(color=CORAL), name="Volatility"))
        v.update_layout(title="Care-load volatility index (14-day rolling std of daily % change)")
        theme.show(theme.style_fig(v, 260, legend=False))

# ------------------------------------------------------------------ 4 Strain lab
with tabs[3]:
    left, right = st.columns(2)
    with left:
        st.subheader(f"Prolonged windows at P{pct}")
        theme.table(EPS.rename(columns={"mean_total_load": "mean load", "peak_total_load": "peak load", "mean_net_intake": "mean net intake"}))
        st.caption(f"Strain level {TH['strain_level']:,.0f}; relief level {TH['relief_level']:,.0f}. "
                   f"{100 * (STATE == 'strain').sum() / max((STATE != 'n/a').sum(), 1):.1f}% of days are in strain at this setting.")
    with right:
        periods, sens = dc.comparison()
        sf = make_subplots(specs=[[{"secondary_y": True}]])
        sf.add_bar(x=[f"P{p}" for p in sens["strain_percentile"]], y=sens["longest_window_days"], name="Longest window (days)", marker_color=AMBER)
        sf.add_scatter(x=[f"P{p}" for p in sens["strain_percentile"]], y=sens["prolonged_windows"], name="Prolonged windows", line=dict(color=INK), secondary_y=True)
        sf.update_layout(title="Threshold sensitivity (official run)")
        theme.show(theme.style_fig(sf, 330))
    yrs = {k: v for k, v in periods.items() if k.isdigit()}
    cmp_ = make_subplots(rows=1, cols=3, subplot_titles=("Average load", "Discharge offset ratio", "Volatility (%)"))
    cmp_.add_bar(x=list(yrs), y=[v["total_under_care_avg"] for v in yrs.values()], marker_color=NAVY, row=1, col=1)
    cmp_.add_bar(x=list(yrs), y=[v["discharge_offset_ratio"] for v in yrs.values()], marker_color=SEA, row=1, col=2)
    cmp_.add_bar(x=list(yrs), y=[v["volatility_index"] for v in yrs.values()], marker_color=CORAL, row=1, col=3)
    cmp_.update_layout(title="Calendar-year comparison (full history)")
    theme.show(theme.style_fig(cmp_, 300, legend=False))
    rows = [{"period": k.replace("_", " "), "avg load": v["total_under_care_avg"], "net pressure": v["net_intake_pressure"],
             "offset ratio": v["discharge_offset_ratio"], "volatility %": v["volatility_index"], "backlog days %": v["backlog_days_pct"]}
            for k, v in periods.items() if not k.isdigit()]
    st.subheader("Early vs late timeline"); theme.table(pd.DataFrame(rows))

# ------------------------------------------------------------------ 5 3D explorer
with tabs[4]:
    st.markdown("Two rotating WebGL models of the selected period. **Drag** to rotate (auto-rotation resumes from where you leave it), "
                "**scroll** to zoom, **hover** for exact values, use the buttons for fixed views.")
    c1, c2, c3 = st.columns([2, 1, 1])
    model = c1.radio("Model", ["Load–pressure trajectory", "Inflow–outflow–census cloud"], horizontal=True)
    color_by = c2.selectbox("Colour by", ["Time", "Net intake", "Strain state"])
    spin = c3.toggle("Auto-rotate", True)
    state_in_range = STATE.reindex(dd.index)

    @st.cache_data(show_spinner="Building 3D model...", max_entries=8)
    def build3d(kind, color_by, spin, start, end, pct):
        if kind.startswith("Load"):
            fig = viz3d.trajectory_fig(logic.trajectory(dd, state_in_range), TH["strain_level"], color_by)
        else:
            fig = viz3d.cloud_fig(logic.weekly_cloud(dd, state_in_range), color_by)
        return None if fig is None else viz3d.rotating_html(fig, autorotate=spin, speed=12)

    page = build3d(model, color_by, spin, start, end, pct)
    if page is None:
        st.info("Select a longer period (at least ~2 months of data) to draw this model.")
    else:
        try:
            components.html(page, height=680, scrolling=False)
        except Exception:
            st.error("Could not render the 3D view in this browser.")
        if model.startswith("Load"):
            st.markdown("""**How to read it.** Moving **right** = higher total load; **up** the vertical axis = later in time; **front/back** = net intake
(positive = inflow to HHS exceeds discharges). The **amber plane** is the strain level and the **green plane** is net intake = 0.
A path that is past the amber plane but on the far side of the green plane is high load that is already *draining* (the 2023 pattern).""")
        else:
            st.markdown("""**How to read it.** Each point is one **week** (weekly means over reported days). **x** = children transferred into HHS per day,
**y** = discharged per day, **height** = HHS census. Points on the **green balance plane** have transfers = discharges; points on the
x-side of it are adding to the census, points on the y-side are shrinking it. Weeks with fewer than 3 reported days are omitted.""")
        st.caption("Built only from reported data; census values on unreported days are interpolated and flows are never filled in.")

# ------------------------------------------------------------------ 6 Outlook & scenarios
with tabs[5]:
    model_info, pts = dc.forecast()
    pts = pts.copy(); pts["date"] = pd.to_datetime(pts["date"])
    hist = FULL.tail(60)
    st.subheader(f"14-day outlook · {model_info['selected_model']} model (selected by backtest)")
    fo = go.Figure()
    fo.add_scatter(x=hist["date"], y=hist["total_load"], name="Observed", line=dict(color=INK))
    fo.add_scatter(x=pts["date"], y=pts["hi"], line=dict(width=0), showlegend=False, hoverinfo="skip")
    fo.add_scatter(x=pts["date"], y=pts["lo"], fill="tonexty", fillcolor="rgba(14,124,134,0.18)", line=dict(width=0), name="80% interval")
    fo.add_scatter(x=pts["date"], y=pts["yhat"], name="Forecast", line=dict(color=TEAL, dash="dash"))
    theme.show(theme.style_fig(fo, 340))
    mm = model_info["models"]
    st.caption("Backtest MAE (children): " + ", ".join(f"{k} {v['mae']:.0f}" for k, v in mm.items()) +
               f". Trend extrapolation cannot anticipate a sudden surge.")
    st.divider()
    st.subheader("Scenario planner")
    st.markdown("<span class='note'>Arithmetic projection, not a forecast: total load moves by the chosen number of children per day "
                "(net intake changes the HHS census; CBP custody is held at its latest level).</span>", unsafe_allow_html=True)
    s1, s2 = st.columns(2)
    rate = s1.slider("Assumed net change (children/day)", -50, 150, 20)
    horizon = s2.slider("Horizon (days)", 7, 120, 45)
    cur = float(FULL["total_load"].iloc[-1])
    t, proj, hit = logic.scenario(cur, TH["strain_level"], rate, horizon)
    sc = go.Figure()
    sc.add_scatter(x=[(pd.Timestamp(LAST) + pd.Timedelta(days=int(i))) for i in t], y=proj, name="Projected load", line=dict(color=NAVY, width=3))
    sc.add_hline(y=TH["strain_level"], line=dict(color=AMBER, dash="dash"), annotation_text="Strain level")
    theme.show(theme.style_fig(sc, 300))
    m = st.columns(3)
    m[0].metric("Load today", f"{cur:,.0f}")
    m[1].metric(f"Load in {horizon} days", f"{proj[-1]:,.0f}", f"{proj[-1] - cur:+,.0f}")
    m[2].metric("Days until strain level", "already above" if hit == 0 else (f"{hit}" if hit else "not within horizon"))

# ------------------------------------------------------------------ 7 Data quality
with tabs[6]:
    q, fl = dc.quality()
    cov = q["coverage"]
    d = st.columns(4)
    d[0].metric("Reported days", f"{cov['reported_days']} / {cov['calendar_days']}", f"{cov['reporting_rate_pct']}%", delta_color="off")
    d[1].metric("Transfers > CBP custody", q["transfers_gt_cbp_custody"])
    d[2].metric("Discharges > HHS care", q["discharges_gt_hhs_care"])
    d[3].metric("HHS census jumps", q["census_anomalies"])
    cal = logic.reporting_calendar(FULL.set_index("date"))
    rc = go.Figure(go.Heatmap(z=cal.values, x=cal.columns, y=cal.index, colorscale=[[0, "#E6C6B8"], [1, TEAL]], showscale=False,
                              hovertemplate="week of %{x|%d %b %Y}, %{y}<br>%{z:.0f} = reported<extra></extra>"))
    rc.update_layout(title="Reporting calendar (teal = reported, rose = no report)", yaxis=dict(autorange="reversed"))
    theme.show(theme.style_fig(rc, 260, legend=False))
    st.markdown(f"Missing days by weekday: `{cov['missing_by_weekday']}`. Longest gap {cov['longest_gap_days']} days. Daily HHS census change correlates only "
                f"**{q['reconciliation']['corr_hhs_change_vs_net_intake']}** with transfers − discharges, so other admissions/exits sit outside this dataset.")
    rule = st.selectbox("Filter flags", ["all"] + sorted(fl["rule"].unique().tolist()))
    theme.table(fl if rule == "all" else fl[fl["rule"] == rule])
    st.download_button("Download current view (CSV)", ts.to_csv(index=False), "tidemark_view.csv", "text/csv")
