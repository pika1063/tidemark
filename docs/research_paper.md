---
title: "Tidemark: System Capacity and Care-Load Analytics for the HHS Unaccompanied Children Program"
subtitle: "Exploratory analysis, findings and recommendations, 2023-01-12 to 2025-12-21"
---

# Abstract

This paper analyses 720 reported days of HHS Unaccompanied Alien Children (UAC) Program operational data, completed to a 1075-day calendar. We quantify total care load (CBP custody + HHS care), the balance between transfers into HHS and discharges to sponsors, and periods of capacity strain and relief. Total load peaked at **11,762 children on 2023-12-20** and fell to **2,502** by 2025-12-21. Prolonged strain (7-day mean load at or above the 80th percentile, 8,633 children) occurred in 3 windows, dominated by a **160-day window from 2023-08-09 to 2024-01-15**. A central finding is that high load and building pressure are different signals: during that dominant window, net intake was *negative* (mean -187 children/day), meaning the system was already draining. Sustained positive net intake (the backlog signal) instead first appears on 2024-02-14, after load had already fallen from its peak. A backtest-selected short-horizon forecast (damped14) is provided for planning. All figures are computed from the supplied dataset only.

# 1. Introduction

The UAC Program moves children from CBP custody to HHS care and on to vetted sponsors. Although daily counts are recorded, there is no unified framework for judging when the system is overloaded, whether inflow and outflow are balanced, and whether care delivery is sustainable. This project builds that framework: a reproducible pipeline, a secured API, an interactive dashboard and this report.

# 2. Data and quality assessment

**Source.** One CSV of daily counts with five measures: children apprehended into CBP custody (flow), children in CBP custody (stock), children transferred out of CBP custody (flow), children in HHS care (stock) and children discharged from HHS care (flow).

**Structure.** The file has 1,170 rows, of which 450 are entirely blank; 720 rows contain data, with no duplicate dates, unparseable dates or missing values. Reported dates run from 2023-01-12 to 2025-12-21, i.e. 1075 calendar days, so **355 days (33.0%) are unreported**. Missing days concentrate on Fridays (152) and Saturdays (154) and the longest gap is 9 days, which indicates a reporting calendar rather than random loss.

**Treatment of gaps.** On unreported days the two stock series (CBP custody, HHS care) are linearly interpolated so that load curves are continuous; the three flow series are left empty because event counts cannot be reconstructed. Every row carries an `is_reported` flag. Flow-based metrics use reported days only, and monthly or weekly sums are accompanied by the number of reported days.

**Validation results.**

| Check | Result |
|---|---|
| Duplicate dates | 0 |
| Negative values | 0 |
| Discharges > HHS care (brief's constraint) | 0 |
| Transfers > CBP custody (brief's constraint) | 86 days |
| Abrupt one-day HHS census changes (robust z > 4) | 19 |
| Correlation of daily HHS census change with transfers minus discharges | 0.217 |

The 86 days on which transfers exceed the end-of-day CBP custody count are reported as informational flags rather than errors: transfers are a daily flow while custody is a point-in-time stock, so a day of rapid turnover can legitimately show more children leaving than remain. Nothing was dropped or altered. The weak correlation (0.217) between census change and net intake is important: HHS care changes for reasons not captured in this dataset (for example admissions from sources other than CBP transfers, and other exits), so net intake is a *pressure indicator*, not an accounting identity for the census.

# 3. Methods

All parameters live in a single configuration module and are stored with the results.

| Metric | Definition |
|---|---|
| Total system load | CBP custody + HHS care |
| Net daily intake | Transfers out of CBP (into HHS) minus HHS discharges; reported days only |
| Growth rate | Day-over-day % change in total load |
| Rolling averages | 7- and 14-day means of load and net intake |
| Backlog indicator | 14-day mean net intake > 0 for at least 7 consecutive days |
| Strain / relief | 7-day mean load at or above P80 (8,633) / at or below P20 (2,398); *prolonged* = at least 14 consecutive days |

**KPIs.** *Total children under care*: CBP + HHS. *Net intake pressure*: (transfers − discharges) / (transfers + discharges), bounded in [−1, 1]. *Care load volatility index*: standard deviation of daily % change in total load on reported days. *Backlog accumulation rate*: mean net intake (children/day) while the backlog flag is on. *Discharge offset ratio*: discharges ÷ transfers; above 1 the system relieves itself.

**Important caveat.** The dataset contains no capacity figure (beds, staff, licensed places). Strain is therefore **relative to this 2023–2025 history**, not an official limit. Section 5 shows how the threshold choice changes conclusions.

**Forecasting.** Four transparent baselines (naive, 7-day mean, 14-day drift, damped 14-day drift) are compared by rolling-origin backtest (139 origins, 1 to 14-day horizons). The model with the lowest mean absolute error is selected programmatically and the same choice is used by the API and dashboard. Prediction intervals are the empirical 10th to 90th percentile of backtest errors.

# 4. Results

## 4.1 System load over time

![](../reports/figures/fig1_total_load.png)

Total load averaged 6,232 children over the full window. HHS census peaked at 11,516 on 2023-12-20 and reached its minimum of 1,972 on 2025-08-21. The load fell steadily through 2025: the yearly averages were 8,805 (2023), 7,295 (2024) and 2,569 (2025).

| Year | Avg load | Peak load | Net intake pressure | Discharge offset | Volatility (%) | Backlog days |
|---|---|---|---|---|---|---|
| 2023 | 8,805 | 11,762 | -0.29 | 1.83 | 1.37 | 0% |
| 2024 | 7,295 | 10,994 | +0.01 | 0.98 | 1.09 | 61% |
| 2025 | 2,569 | 6,471 | -0.27 | 1.75 | 0.86 | 21% |

## 4.2 CBP versus HHS

![](../reports/figures/fig2_cbp_vs_hhs.png)

HHS carries the overwhelming majority of the care load: CBP custody averaged 169 children versus 6,063 in HHS care, and CBP's share of total load averaged 2.4% (maximum 6.4%). Care-load planning for this population is therefore overwhelmingly an HHS sheltering and sponsor-placement problem. Daily apprehensions are strongly related to transfers (correlation 0.89) and the relationship is strongest at a one-day lag (0.92), consistent with a short processing time in CBP custody. HHS census level is strongly tied to discharge volume (correlation 0.92); because larger populations naturally produce more discharges, this reflects scale rather than a lever that can be pulled in isolation.

## 4.3 Net intake and backlog

![](../reports/figures/fig3_net_intake.png)

Over the full window, net intake averaged -44.7 children per reported day (cumulative -32,212), with a net intake pressure of -0.15 and a discharge offset ratio of 1.35: discharges outpaced transfers overall, which is the mechanism behind the decline in load. The backlog flag was on for 300 days (27.9%), all of them from 2024-02-14 onward, at an average of +21.1 children/day. The backlog signal never fired in 2023, when load was at its highest, because outflow exceeded inflow on a sustained basis that year.

## 4.4 Strain and relief windows

| Kind | Start | End | Days | Mean load | Peak load | Mean net intake |
|---|---|---|---|---|---|---|
| strain | 2023-05-03 | 2023-05-19 | 17 | 8,858 | 9,084 | -93.3 |
| strain | 2023-08-09 | 2024-01-15 | 160 | 10,405 | 11,762 | -186.8 |
| strain | 2024-02-14 | 2024-03-21 | 37 | 8,971 | 9,327 | +19.3 |
| relief | 2025-03-02 | 2025-05-12 | 72 | 2,263 | 2,425 | -1.1 |
| relief | 2025-07-05 | 2025-11-23 | 142 | 2,180 | 2,421 | -3.2 |

The 160-day strain window (2023-08-09 to 2024-01-15) accounts for the majority of strain-days. Relief windows occur only in 2025. Volatility was highest in the first half of the timeline (1.34% versus 0.92%), so the later period is both lower and steadier.

## 4.5 Early versus late timeline

| Period | Avg load | Net intake pressure | Discharge offset | Volatility (%) |
|---|---|---|---|---|
| first half (2023-01-12 to 2024-07-01) | 8,599 | -0.19 | 1.48 | 1.34 |
| second half (2024-07-02 to 2025-12-21) | 3,869 | -0.01 | 1.02 | 0.92 |

The early half averaged 8,599 children against 3,869 in the late half. Early-period discharges outpaced transfers by a wide margin (ratio 1.48); in the late period the system moved close to balance (ratio 1.02), and the 61% backlog-state share in 2024 shows that near-balance at high load is itself fragile.

## 4.6 Current position and outlook

In the most recent 90 days (to 2025-12-21) load ranged between 2,167 and 2,522, net intake pressure was +0.01, the discharge offset ratio 0.98 and volatility 0.38%: a low, balanced and stable system.

![](../reports/figures/fig4_forecast_backtest.png)

| Model | MAE (all horizons) | MAE day 1 | MAE day 7 | MAE day 14 |
|---|---|---|---|---|
| naive | 250 | 56 | 240 | 436 |
| mean7 | 335 | 151 | 327 | 513 |
| drift14 | 245 | 53 | 214 | 453 |
| damped14 (selected) | 219 | 52 | 198 | 383 |

The selected model (damped14) reduces mean absolute error by 12.5% relative to the naive last-value baseline. It projects total load of 2,505 on 2025-12-22 and 2,526 on 2026-01-04 (80% interval 1,758 to 3,138). Errors grow with horizon, and because the model extrapolates recent trend it cannot anticipate a sudden surge; its value is for routine short-term bed and staffing planning, not for warning of regime change.

# 5. From metrics to decisions

**Threshold sensitivity.** Because strain is defined relative to history, the percentile matters:

| Percentile | Load threshold | Days in strain | Prolonged windows | Longest window (days) |
|---|---|---|---|---|
| P70 | 8,004 | 30.0% | 3 | 243 |
| P75 | 8,269 | 25.1% | 3 | 167 |
| P80 | 8,633 | 20.0% | 3 | 160 |
| P85 | 9,167 | 15.1% | 1 | 153 |
| P90 | 9,976 | 10.0% | 2 | 61 |

At every threshold tested the principal strain period lies between August 2023 and March 2024 (it splits into two windows at P90), whereas the number and length of separate windows is not stable. Operational use should therefore adopt a threshold derived from real capacity (licensed beds and staffed capacity) rather than a percentile once that data is available.

**Proposed three-tier trigger framework** (using indicators the dashboard already computes):

| Tier | Trigger | Suggested response |
|---|---|---|
| Watch | 14-day mean net intake turns positive | Review discharge pipeline and sponsor-vetting queue; refresh the 14-day forecast |
| Alert | Backlog flag on (≥7 consecutive days of positive 14-day net intake) | Pre-position shelter and clinical staffing; weekly leadership review |
| Surge | 7-day mean total load ≥ 8,633 | Activate surge capacity; daily review of load, net intake and forecast upper bound |

Two reading rules follow from the findings. First, *level* and *direction* must be read together: high load with negative net intake (the 2023 pattern) calls for sustaining capacity while it drains, whereas persistently positive net intake at moderate load (the 2024 pattern) calls for early action before the level becomes high. Second, planning for beds should use the forecast upper bound, not the point estimate. As an arithmetic guide, each sustained +10 children/day of net intake adds about 70 children to the census per week.

# 6. Limitations

1. No capacity data: strain is relative, not absolute.
2. 33% of calendar days are unreported; stocks are interpolated and flows are unknown on those days. Weekly and monthly flow sums cover reported days only.
3. HHS census changes are only weakly explained by transfers minus discharges (correlation 0.217); the dataset omits other admission and exit routes.
4. The 86 transfers-versus-custody flags are consistent with flow/stock timing but cannot be resolved without the source system's definitions.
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

Pipeline: `python -m tidemark.pipeline`; documents: `python -m tidemark.report`; tests: `pytest`. Source file SHA-256: `061af0a97a1b3bda...`; database built 2026-11-23T16:35:00+00:00. All parameters are listed in `tidemark/config.py` and stored with the results.
