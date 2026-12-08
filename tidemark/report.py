"""Generates figures, the research paper and the executive summary from the pipeline output.
Every number in the documents is read from the database/summary - nothing is typed by hand.
Run:  python -m tidemark.report   (then optionally `pandoc` to convert to .docx/.pdf)"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from . import config as C, service as S

DOCS = C.ROOT / "docs"
FIG = C.REPORT_DIR / "figures"
INK, TEAL, NAVY, CORAL, AMBER, SEA = "#10242B", "#0E7C86", "#1F4E79", "#C2512F", "#B8651B", "#2F7D5B"
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.alpha": .25})


def n(x): return f"{x:,.0f}"


def figures(d, eps, meta):
    FIG.mkdir(parents=True, exist_ok=True)
    def shade(ax):
        for _, e in eps.iterrows():
            ax.axvspan(pd.Timestamp(e.start), pd.Timestamp(e.end), color=AMBER if e.kind == "strain" else SEA, alpha=.12, lw=0)
    f, ax = plt.subplots(figsize=(8, 3.4))
    ax.plot(d.index, d.total_load, color=INK, lw=1, label="Total load")
    ax.plot(d.index, d.total_load_ma14, color=CORAL, lw=1.2, ls=":", label="14-day average")
    ax.axhline(meta["thresholds"]["strain_level"], color=AMBER, ls="--", lw=.8, label=f"P{C.STRAIN_PCT} strain level")
    shade(ax); ax.set_ylabel("Children"); ax.legend(frameon=False, ncol=3); ax.set_title("Figure 1. Total children under care (CBP + HHS)", loc="left")
    f.tight_layout(); f.savefig(FIG / "fig1_total_load.png", dpi=170); plt.close(f)

    f, (a, b) = plt.subplots(2, 1, figsize=(8, 4.6), sharex=True, height_ratios=[2, 1])
    a.stackplot(d.index, d.hhs, d.cbp, colors=[NAVY, CORAL], labels=["HHS care", "CBP custody"]); a.legend(frameon=False, loc="upper right")
    a.set_ylabel("Children"); a.set_title("Figure 2. CBP vs HHS load, and CBP share of total", loc="left")
    b.plot(d.index, 100 * d.cbp / d.total_load, color=CORAL); b.set_ylabel("CBP share (%)")
    f.tight_layout(); f.savefig(FIG / "fig2_cbp_vs_hhs.png", dpi=170); plt.close(f)

    f, (a, b) = plt.subplots(2, 1, figsize=(8, 4.6), sharex=True)
    a.plot(d.index, d.net_intake_ma14, color=INK, lw=1.2); a.axhline(0, color="#888", lw=.8)
    a.fill_between(d.index, 0, d.net_intake_ma14.where(d.backlog_flag), color=AMBER, alpha=.4, label="backlog flag on")
    a.set_ylabel("14-day mean net intake"); a.legend(frameon=False); a.set_title("Figure 3. Net intake pressure and cumulative balance", loc="left")
    b.plot(d.index, d.cum_net_intake, color=NAVY); b.set_ylabel("Cumulative net intake")
    f.tight_layout(); f.savefig(FIG / "fig3_net_intake.png", dpi=170); plt.close(f)

    f, ax = plt.subplots(figsize=(8, 3.2))
    for m, c in zip(C.FORECAST_MODELS, [INK, TEAL, CORAL, AMBER]):
        ax.plot(range(1, C.FORECAST_HORIZON + 1), meta["forecast"]["models"][m]["mae_by_horizon"], label=m, color=c,
                lw=2.2 if m == meta["forecast"]["selected_model"] else 1)
    ax.set_xlabel("Forecast horizon (days)"); ax.set_ylabel("Backtest MAE (children)"); ax.legend(frameon=False, ncol=4)
    ax.set_title("Figure 4. Rolling-origin backtest error by horizon", loc="left")
    f.tight_layout(); f.savefig(FIG / "fig4_forecast_backtest.png", dpi=170); plt.close(f)


def build():
    d, meta, eps = S.daily(), S.meta(), S.episodes()
    figures(d, eps, meta)
    ing, q, cov, th = meta["ingest"], meta["quality"], meta["quality"]["coverage"], meta["thresholds"]
    K, cmp_, fs = meta["kpis_all"], meta["comparison"], meta["forecast"]
    y = {k: v for k, v in cmp_.items() if k.isdigit()}
    h1, h2 = cmp_["first_half"], cmp_["second_half"]
    se = eps[eps.kind == "strain"].reset_index(drop=True); re = eps[eps.kind == "relief"].reset_index(drop=True)
    big = se.loc[se.days.idxmax()]
    sel = fs["selected_model"]; mae = {m: v["mae"] for m, v in fs["models"].items()}
    gain = 100 * (mae["naive"] - mae[sel]) / mae["naive"]
    last90 = S.kpi_summary(str((d.index[-1] - pd.Timedelta(days=89)).date()))
    fc = S.forecast()["points"]
    sens = pd.DataFrame(meta["sensitivity"])
    corr = q["reconciliation"]["corr_hhs_change_vs_net_intake"]
    hhs_peak = d.hhs.idxmax().date(); hhs_min = d.hhs.idxmin().date()

    ep_tbl = "\n".join(f"| {r.kind} | {r.start} | {r.end} | {r.days} | {n(r.mean_total_load)} | {n(r.peak_total_load)} | {r.mean_net_intake:+.1f} |" for r in eps.itertuples())
    yr_tbl = "\n".join(f"| {k} | {n(v['total_under_care_avg'])} | {n(v['total_under_care_peak'])} | {v['net_intake_pressure']:+.2f} | {v['discharge_offset_ratio']:.2f} | {v['volatility_index']:.2f} | {v['backlog_days_pct']:.0f}% |" for k, v in y.items())
    half_tbl = "\n".join(f"| {k.replace('_', ' ')} ({v['start']} to {v['end']}) | {n(v['total_under_care_avg'])} | {v['net_intake_pressure']:+.2f} | {v['discharge_offset_ratio']:.2f} | {v['volatility_index']:.2f} |" for k, v in [("first_half", h1), ("second_half", h2)])
    sens_tbl = "\n".join(f"| P{r.strain_percentile} | {n(r.threshold_total_load)} | {r.strain_days_pct}% | {r.prolonged_windows} | {r.longest_window_days} |" for r in sens.itertuples())
    mae_tbl = "\n".join(f"| {m}{' (selected)' if m == sel else ''} | {v['mae']:.0f} | {v['mae_by_horizon'][0]:.0f} | {v['mae_by_horizon'][6]:.0f} | {v['mae_by_horizon'][-1]:.0f} |" for m, v in fs["models"].items())

    paper = f"""---
title: "Tidemark: System Capacity and Care-Load Analytics for the HHS Unaccompanied Children Program"
subtitle: "Exploratory analysis, findings and recommendations, {ing['first_date']} to {ing['last_date']}"
---

# Abstract

This paper analyses {ing['reported_days']} reported days of HHS Unaccompanied Alien Children (UAC) Program operational data, completed to a {cov['calendar_days']}-day calendar. We quantify total care load (CBP custody + HHS care), the balance between transfers into HHS and discharges to sponsors, and periods of capacity strain and relief. Total load peaked at **{n(K['total_under_care_peak'])} children on {K['peak_date']}** and fell to **{n(K['total_under_care_latest'])}** by {K['end']}. Prolonged strain (7-day mean load at or above the {th['strain_pct']}th percentile, {n(th['strain_level'])} children) occurred in {len(se)} windows, dominated by a **{big.days}-day window from {big.start} to {big.end}**. A central finding is that high load and building pressure are different signals: during that dominant window, net intake was *negative* (mean {big.mean_net_intake:+.0f} children/day), meaning the system was already draining. Sustained positive net intake (the backlog signal) instead first appears on {d.index[d.backlog_flag].min().date()}, after load had already fallen from its peak. A backtest-selected short-horizon forecast ({sel}) is provided for planning. All figures are computed from the supplied dataset only.

# 1. Introduction

The UAC Program moves children from CBP custody to HHS care and on to vetted sponsors. Although daily counts are recorded, there is no unified framework for judging when the system is overloaded, whether inflow and outflow are balanced, and whether care delivery is sustainable. This project builds that framework: a reproducible pipeline, a secured API, an interactive dashboard and this report.

# 2. Data and quality assessment

**Source.** One CSV of daily counts with five measures: children apprehended into CBP custody (flow), children in CBP custody (stock), children transferred out of CBP custody (flow), children in HHS care (stock) and children discharged from HHS care (flow).

**Structure.** The file has {ing['raw_rows']:,} rows, of which {ing['blank_rows_removed']} are entirely blank; {ing['reported_days']} rows contain data, with no duplicate dates, unparseable dates or missing values. Reported dates run from {ing['first_date']} to {ing['last_date']}, i.e. {cov['calendar_days']} calendar days, so **{cov['missing_days']} days ({100 - cov['reporting_rate_pct']:.1f}%) are unreported**. Missing days concentrate on Fridays ({cov['missing_by_weekday']['Fri']}) and Saturdays ({cov['missing_by_weekday']['Sat']}) and the longest gap is {cov['longest_gap_days']} days, which indicates a reporting calendar rather than random loss.

**Treatment of gaps.** On unreported days the two stock series (CBP custody, HHS care) are linearly interpolated so that load curves are continuous; the three flow series are left empty because event counts cannot be reconstructed. Every row carries an `is_reported` flag. Flow-based metrics use reported days only, and monthly or weekly sums are accompanied by the number of reported days.

**Validation results.**

| Check | Result |
|---|---|
| Duplicate dates | {ing['duplicate_dates_removed']} |
| Negative values | {q['negative_values']} |
| Discharges > HHS care (brief's constraint) | {q['discharges_gt_hhs_care']} |
| Transfers > CBP custody (brief's constraint) | {q['transfers_gt_cbp_custody']} days |
| Abrupt one-day HHS census changes (robust z > {C.ANOMALY_Z:g}) | {q['census_anomalies']} |
| Correlation of daily HHS census change with transfers minus discharges | {corr} |

The {q['transfers_gt_cbp_custody']} days on which transfers exceed the end-of-day CBP custody count are reported as informational flags rather than errors: transfers are a daily flow while custody is a point-in-time stock, so a day of rapid turnover can legitimately show more children leaving than remain. Nothing was dropped or altered. The weak correlation ({corr}) between census change and net intake is important: HHS care changes for reasons not captured in this dataset (for example admissions from sources other than CBP transfers, and other exits), so net intake is a *pressure indicator*, not an accounting identity for the census.

# 3. Methods

All parameters live in a single configuration module and are stored with the results.

| Metric | Definition |
|---|---|
| Total system load | CBP custody + HHS care |
| Net daily intake | Transfers out of CBP (into HHS) minus HHS discharges; reported days only |
| Growth rate | Day-over-day % change in total load |
| Rolling averages | {C.ROLL_SHORT}- and {C.ROLL_LONG}-day means of load and net intake |
| Backlog indicator | {C.BACKLOG_WINDOW}-day mean net intake > 0 for at least {C.BACKLOG_MIN_RUN} consecutive days |
| Strain / relief | 7-day mean load at or above P{th['strain_pct']} ({n(th['strain_level'])}) / at or below P{th['relief_pct']} ({n(th['relief_level'])}); *prolonged* = at least {C.MIN_EPISODE_DAYS} consecutive days |

**KPIs.** *Total children under care*: CBP + HHS. *Net intake pressure*: (transfers − discharges) / (transfers + discharges), bounded in [−1, 1]. *Care load volatility index*: standard deviation of daily % change in total load on reported days. *Backlog accumulation rate*: mean net intake (children/day) while the backlog flag is on. *Discharge offset ratio*: discharges ÷ transfers; above 1 the system relieves itself.

**Important caveat.** The dataset contains no capacity figure (beds, staff, licensed places). Strain is therefore **relative to this 2023–2025 history**, not an official limit. Section 5 shows how the threshold choice changes conclusions.

**Forecasting.** Four transparent baselines (naive, 7-day mean, 14-day drift, damped 14-day drift) are compared by rolling-origin backtest ({fs['backtest_origins']} origins, 1 to {fs['horizon_days']}-day horizons). The model with the lowest mean absolute error is selected programmatically and the same choice is used by the API and dashboard. Prediction intervals are the empirical 10th to 90th percentile of backtest errors.

# 4. Results

## 4.1 System load over time

![]({'../reports/figures/fig1_total_load.png'})

Total load averaged {n(K['total_under_care_avg'])} children over the full window. HHS census peaked at {n(d.hhs.max())} on {hhs_peak} and reached its minimum of {n(d.hhs.min())} on {hhs_min}. The load fell steadily through 2025: the yearly averages were {n(y['2023']['total_under_care_avg'])} (2023), {n(y['2024']['total_under_care_avg'])} (2024) and {n(y['2025']['total_under_care_avg'])} (2025).

| Year | Avg load | Peak load | Net intake pressure | Discharge offset | Volatility (%) | Backlog days |
|---|---|---|---|---|---|---|
{yr_tbl}

## 4.2 CBP versus HHS

![]({'../reports/figures/fig2_cbp_vs_hhs.png'})

HHS carries the overwhelming majority of the care load: CBP custody averaged {n(d.cbp.mean())} children versus {n(d.hhs.mean())} in HHS care, and CBP's share of total load averaged {(100 * d.cbp / d.total_load).mean():.1f}% (maximum {(100 * d.cbp / d.total_load).max():.1f}%). Care-load planning for this population is therefore overwhelmingly an HHS sheltering and sponsor-placement problem. Daily apprehensions are strongly related to transfers (correlation {d[d.is_reported].apprehended.corr(d[d.is_reported].transferred):.2f}) and the relationship is strongest at a one-day lag ({d[d.is_reported].apprehended.corr(d[d.is_reported].transferred.shift(-1)):.2f}), consistent with a short processing time in CBP custody. HHS census level is strongly tied to discharge volume (correlation {d[d.is_reported].hhs.corr(d[d.is_reported].discharged):.2f}); because larger populations naturally produce more discharges, this reflects scale rather than a lever that can be pulled in isolation.

## 4.3 Net intake and backlog

![]({'../reports/figures/fig3_net_intake.png'})

Over the full window, net intake averaged {K['mean_net_intake_per_reported_day']:+.1f} children per reported day (cumulative {K['total_net_intake']:+,}), with a net intake pressure of {K['net_intake_pressure']:+.2f} and a discharge offset ratio of {K['discharge_offset_ratio']:.2f}: discharges outpaced transfers overall, which is the mechanism behind the decline in load. The backlog flag was on for {K['backlog_days']} days ({K['backlog_days_pct']}%), all of them from {d.index[d.backlog_flag].min().date()} onward, at an average of {K['backlog_accumulation_rate']:+.1f} children/day. The backlog signal never fired in 2023, when load was at its highest, because outflow exceeded inflow on a sustained basis that year.

## 4.4 Strain and relief windows

| Kind | Start | End | Days | Mean load | Peak load | Mean net intake |
|---|---|---|---|---|---|---|
{ep_tbl}

The {big.days}-day strain window ({big.start} to {big.end}) accounts for the majority of strain-days. Relief windows occur only in 2025. Volatility was highest in the first half of the timeline ({h1['volatility_index']:.2f}% versus {h2['volatility_index']:.2f}%), so the later period is both lower and steadier.

## 4.5 Early versus late timeline

| Period | Avg load | Net intake pressure | Discharge offset | Volatility (%) |
|---|---|---|---|---|
{half_tbl}

The early half averaged {n(h1['total_under_care_avg'])} children against {n(h2['total_under_care_avg'])} in the late half. Early-period discharges outpaced transfers by a wide margin (ratio {h1['discharge_offset_ratio']:.2f}); in the late period the system moved close to balance (ratio {h2['discharge_offset_ratio']:.2f}), and the {y['2024']['backlog_days_pct']:.0f}% backlog-state share in 2024 shows that near-balance at high load is itself fragile.

## 4.6 Current position and outlook

In the most recent 90 days (to {K['end']}) load ranged between {n(d.total_load.tail(90).min())} and {n(d.total_load.tail(90).max())}, net intake pressure was {last90['net_intake_pressure']:+.2f}, the discharge offset ratio {last90['discharge_offset_ratio']:.2f} and volatility {last90['volatility_index']:.2f}%: a low, balanced and stable system.

![]({'../reports/figures/fig4_forecast_backtest.png'})

| Model | MAE (all horizons) | MAE day 1 | MAE day 7 | MAE day {fs['horizon_days']} |
|---|---|---|---|---|
{mae_tbl}

The selected model ({sel}) reduces mean absolute error by {gain:.1f}% relative to the naive last-value baseline. It projects total load of {n(fc.yhat.iloc[0])} on {fc.date.iloc[0]} and {n(fc.yhat.iloc[-1])} on {fc.date.iloc[-1]} (80% interval {n(fc.lo.iloc[-1])} to {n(fc.hi.iloc[-1])}). Errors grow with horizon, and because the model extrapolates recent trend it cannot anticipate a sudden surge; its value is for routine short-term bed and staffing planning, not for warning of regime change.

# 5. From metrics to decisions

**Threshold sensitivity.** Because strain is defined relative to history, the percentile matters:

| Percentile | Load threshold | Days in strain | Prolonged windows | Longest window (days) |
|---|---|---|---|---|
{sens_tbl}

At every threshold tested the principal strain period lies between August 2023 and March 2024 (it splits into two windows at P90), whereas the number and length of separate windows is not stable. Operational use should therefore adopt a threshold derived from real capacity (licensed beds and staffed capacity) rather than a percentile once that data is available.

**Proposed three-tier trigger framework** (using indicators the dashboard already computes):

| Tier | Trigger | Suggested response |
|---|---|---|
| Watch | 14-day mean net intake turns positive | Review discharge pipeline and sponsor-vetting queue; refresh the 14-day forecast |
| Alert | Backlog flag on (≥{C.BACKLOG_MIN_RUN} consecutive days of positive 14-day net intake) | Pre-position shelter and clinical staffing; weekly leadership review |
| Surge | 7-day mean total load ≥ {n(th['strain_level'])} | Activate surge capacity; daily review of load, net intake and forecast upper bound |

Two reading rules follow from the findings. First, *level* and *direction* must be read together: high load with negative net intake (the 2023 pattern) calls for sustaining capacity while it drains, whereas persistently positive net intake at moderate load (the 2024 pattern) calls for early action before the level becomes high. Second, planning for beds should use the forecast upper bound, not the point estimate. As an arithmetic guide, each sustained +10 children/day of net intake adds about 70 children to the census per week.

# 6. Limitations

1. No capacity data: strain is relative, not absolute.
2. {100 - cov['reporting_rate_pct']:.0f}% of calendar days are unreported; stocks are interpolated and flows are unknown on those days. Weekly and monthly flow sums cover reported days only.
3. HHS census changes are only weakly explained by transfers minus discharges (correlation {corr}); the dataset omits other admission and exit routes.
4. The {q['transfers_gt_cbp_custody']} transfers-versus-custody flags are consistent with flow/stock timing but cannot be resolved without the source system's definitions.
5. The forecast is a trend baseline validated on one three-year history that contains a single large surge; it should be re-validated as data accumulates.
6. The analysis is descriptive; it does not identify causes of the changes in load.

# 7. Recommendations

1. **Adopt tiered, indicator-based monitoring** (Section 5) and review thresholds quarterly.
2. **Publish a daily seven-day reporting cadence.** Friday and Saturday are nearly always unreported; closing this gap would remove most interpolation and make flow metrics exact.
3. **Add capacity fields** (licensed and staffed beds) to the dataset so strain can be measured against real limits.
4. **Capture all HHS admission and exit routes** so the census can be reconciled with flows.
5. **Track the discharge offset ratio as the primary relief indicator;** a sustained value below 1.0 means the census is growing, and the longer it persists the larger the backlog.
6. **Use forecast intervals, not point forecasts,** for staffing and shelter planning, and add surge-scenario analysis before relying on the forecast in a rapid-growth period.

# 8. Reproducibility

Pipeline: `python -m tidemark.pipeline`; documents: `python -m tidemark.report`; tests: `pytest`. Source file SHA-256: `{meta['source_sha256'][:16]}...`; database built {meta['built_at']}. All parameters are listed in `tidemark/config.py` and stored with the results.
"""
    DOCS.mkdir(exist_ok=True)
    (DOCS / "research_paper.md").write_text(paper)

    summary = f"""---
title: "Executive Summary: UAC Program Care-Load Analytics"
subtitle: "Data {ing['first_date']} to {ing['last_date']} (Tidemark)"
---

**Bottom line.** The care system is currently **low, balanced and stable**: {n(K['total_under_care_latest'])} children under care on {K['end']} ({n(K['hhs_latest'])} in HHS, {K['cbp_latest']} in CBP), down from a peak of {n(K['total_under_care_peak'])} on {K['peak_date']}.

**Key findings**

- **Load fell sharply.** Yearly average load: {n(y['2023']['total_under_care_avg'])} (2023), {n(y['2024']['total_under_care_avg'])} (2024), {n(y['2025']['total_under_care_avg'])} (2025).
- **HHS is the pressure point.** CBP custody averages only {(100 * d.cbp / d.total_load).mean():.1f}% of total load; shelter and placement capacity in HHS is what needs planning.
- **Strain was concentrated.** One {big.days}-day window ({big.start} to {big.end}) dominated, with load above {n(th['strain_level'])}. Prolonged relief windows occurred only in 2025.
- **High load is not the same as rising pressure.** During the 2023 strain, discharges exceeded transfers (net intake {big.mean_net_intake:+.0f}/day) so the system was draining. The backlog signal appeared later, in 2024, when net intake turned slightly positive.
- **Outflow has caught up with inflow.** Discharges per transfer: {h1['discharge_offset_ratio']:.2f} in the first half of the timeline versus {h2['discharge_offset_ratio']:.2f} in the second. Over the last 90 days: {last90['discharge_offset_ratio']:.2f}.
- **Outlook.** A 14-day projection holds load near {n(fc.yhat.iloc[-1])} (80% range {n(fc.lo.iloc[-1])} to {n(fc.hi.iloc[-1])}). It reflects recent trend and cannot foresee a sudden surge.

**Recommended actions**

1. Adopt the Watch / Alert / Surge indicators in the research paper (Section 5) for routine monitoring.
2. Close the reporting gap: {100 - cov['reporting_rate_pct']:.0f}% of days, mostly Fridays and Saturdays, have no data.
3. Add licensed and staffed capacity to the dataset so strain is measured against real limits rather than historical percentiles.
4. Capture all HHS admission and exit routes; transfers minus discharges explain little of the daily census change (correlation {corr}).

**Caveats.** Strain is relative to 2023–2025, not an official capacity limit. Weekly and monthly flow totals cover reported days only. The analysis is descriptive and uses only the supplied dataset.
"""
    (DOCS / "executive_summary.md").write_text(summary)
    print("Wrote figures, docs/research_paper.md, docs/executive_summary.md")


if __name__ == "__main__":
    build()
