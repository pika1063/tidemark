import numpy as np
import pandas as pd
import pytest
from app import logic


def _daily(n=60):
    idx = pd.date_range("2024-01-01", periods=n)
    d = pd.DataFrame({"total_load": np.linspace(1000, 2000, n), "net_intake": 5.0,
                      "transferred": 20.0, "discharged": 15.0, "hhs": np.linspace(900, 1800, n),
                      "is_reported": True}, index=idx)
    d["total_load_ma7"] = d["total_load"].rolling(7).mean()
    d["net_intake_ma14"] = 5.0
    d["backlog_flag"] = False
    return d


def test_status_tiers_follow_paper_framework():
    assert logic.status_tier({"total_load_ma7": 9000, "net_intake_ma14": -5, "backlog_flag": False}, 8000)[0] == "Surge"
    assert logic.status_tier({"total_load_ma7": 5000, "net_intake_ma14": 3, "backlog_flag": True}, 8000)[0] == "Alert"
    assert logic.status_tier({"total_load_ma7": 5000, "net_intake_ma14": 3, "backlog_flag": False}, 8000)[0] == "Watch"
    assert logic.status_tier({"total_load_ma7": 5000, "net_intake_ma14": -3, "backlog_flag": False}, 8000)[0] == "Normal"
    assert logic.status_tier({"total_load_ma7": np.nan, "net_intake_ma14": np.nan}, 8000)[0] == "Normal"


def test_previous_window_is_adjacent_and_equal_length():
    s, e = logic.previous_window("2024-02-01", "2024-02-10")
    assert (str(s), str(e)) == ("2024-01-22", "2024-01-31")


def test_whatif_threshold_moves_with_percentile():
    d = _daily(); full = d.reset_index(names="date")
    th70, _, _ = logic.whatif(full, 70); th90, _, _ = logic.whatif(full, 90)
    assert th90["strain_level"] > th70["strain_level"]


def test_trajectory_and_cloud_shapes():
    d = _daily(); state = pd.Series("normal", index=d.index)
    t = logic.trajectory(d, state)
    assert len(t) == 54 and t["day"].iloc[0] == 0 and {"load", "pressure", "state"} <= set(t.columns)
    w = logic.weekly_cloud(d, state)
    assert (w["net"] == 5.0).all() and len(w) >= 7


def test_matrices():
    d = _daily()
    m = logic.weekday_month_matrix(d); assert m.shape[0] == 7 and list(m.index)[0] == "Mon"
    c = logic.reporting_calendar(d); assert c.shape[0] == 7 and c.max().max() == 1


def test_scenario_arithmetic():
    t, p, hit = logic.scenario(1000, 1500, 25, 60)
    assert p[0] == 1000 and p[-1] == 2500 and hit == 20
    assert logic.scenario(1000, 1500, 5, 60)[2] is None     # not reached within horizon
    assert logic.scenario(1000, 1500, -10, 60)[2] is None    # draining
    assert logic.scenario(2000, 1500, 0, 10)[2] == 0         # already above


def test_sparkline_svg():
    assert logic.sparkline_svg([1, 2]) == ""                       # too short
    svg = logic.sparkline_svg(list(range(100)) + [np.nan])
    assert svg.startswith("<svg") and "polyline" in svg and svg.count(",") > 50
    assert "polyline" in logic.sparkline_svg([5, 5, 5, 5])            # flat series must not divide by zero


def test_insights_use_real_numbers():
    d = _daily(60)
    K = {"total_under_care_peak": 2000, "total_under_care_latest": 1500, "peak_date": "2024-02-29",
         "discharge_offset_ratio": 0.75, "positive_net_intake_days_pct": 100.0, "backlog_days_pct": 40.0}
    ins = logic.insights(K, d, pd.Series("strain", index=d.index), 80)
    text = " ".join(t for _, t in ins)
    assert "25% below the peak of 2,000" in text and "trailed" in text and "100% of days" in text and len(ins) == 4
