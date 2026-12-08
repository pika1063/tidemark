import json
import numpy as np
import pandas as pd
import pytest
from tidemark import config as C, ingest, metrics, quality, strain, kpis


def _csv(tmp_path, rows):
    p = tmp_path / "x.csv"
    p.write_text("Date,Children apprehended and placed in CBP custody*,Children in CBP custody,"
                 "Children transferred out of CBP custody,Children in HHS Care,Children discharged from HHS Care\n" + rows)
    return p


def test_ingest_handles_thousands_blank_rows_and_dupes(tmp_path):
    p = _csv(tmp_path, '"January 03, 2023",5,10,4,"1,200",3\n"January 01, 2023",6,12,5,"1,100",2\n'
                       '"January 01, 2023",6,12,5,"1,150",2\n,,,,,\n,,,,,\n')
    df, st = ingest.load_raw(p)
    assert st["blank_rows_removed"] == 2 and st["duplicate_dates_removed"] == 1
    assert list(df["date"]) == sorted(df["date"]) and df["hhs"].tolist() == [1150, 1200]  # last dupe wins


def test_ingest_fails_loudly_on_bad_dates(tmp_path):
    with pytest.raises(ValueError):
        ingest.load_raw(_csv(tmp_path, "2023-01-01,1,1,1,1,1\n"))


def test_complete_index_interpolates_stocks_but_never_flows(tmp_path):
    df, _ = ingest.load_raw(_csv(tmp_path, '"January 01, 2023",5,10,4,"1,000",3\n"January 04, 2023",6,16,5,"1,300",2\n'))
    f = ingest.complete_daily_index(df)
    assert len(f) == 4 and f["is_reported"].tolist() == [True, False, False, True]
    assert f["hhs"].tolist() == [1000, 1100, 1200, 1300]
    assert f.loc["2023-01-02", ["apprehended", "transferred", "discharged"]].isna().all()


def test_validation_flags_rule_violations(tmp_path):
    df, _ = ingest.load_raw(_csv(tmp_path, '"January 01, 2023",5,10,40,"1,000",3\n"January 02, 2023",6,16,5,"1,300",2000\n'))
    flags, s = quality.validate(df, ingest.complete_daily_index(df))
    assert s["transfers_gt_cbp_custody"] == 1 and s["discharges_gt_hhs_care"] == 1


def test_metric_definitions():
    idx = pd.date_range("2023-01-01", periods=30)
    f = pd.DataFrame({"apprehended": 5.0, "cbp": 100.0, "transferred": 20.0, "hhs": np.linspace(1000, 1290, 30),
                      "discharged": 10.0, "is_reported": True}, index=idx)
    d = metrics.add_metrics(f)
    assert (d["total_load"] == d["cbp"] + d["hhs"]).all()
    assert (d["net_intake"] == 10).all() and d["cum_net_intake"].iloc[-1] == 300
    assert d["total_load_ma7"].iloc[6] == pytest.approx(d["total_load"].iloc[:7].mean())
    assert d["backlog_flag"].iloc[-1] and d["backlog_run"].iloc[-1] >= C.BACKLOG_MIN_RUN
    k = kpis.compute_kpis(d)
    assert k["discharge_offset_ratio"] == 0.5 and k["net_intake_pressure"] == pytest.approx(1 / 3, abs=0.01)


def test_run_length():
    s = pd.Series([True, True, False, True, True, True])
    assert metrics.run_length(s).tolist() == [1, 2, 0, 1, 2, 3]


def test_episodes_respect_min_days():
    idx = pd.date_range("2023-01-01", periods=40)
    d = pd.DataFrame({"total_load": 1.0, "net_intake": 0.0}, index=idx)
    st = pd.Series(["normal"] * 40, index=idx); st.iloc[5:25] = "strain"; st.iloc[30:35] = "strain"
    ep = strain.episodes(d, st, "strain", min_days=14)
    assert len(ep) == 1 and ep.iloc[0]["days"] == 20


def test_kpis_empty_window():
    assert kpis.compute_kpis(pd.DataFrame()) == {"days": 0}


def test_pipeline_outputs_on_real_data(built):
    q = built["quality"]["coverage"]
    assert q["reported_days"] == built["ingest"]["reported_days"] == 720
    assert q["calendar_days"] == 1075 and built["quality"]["discharges_gt_hhs_care"] == 0


def test_service_aggregation_and_ranges(built):
    from tidemark import service as S
    daily = S.timeseries(granularity="daily"); month = S.timeseries(granularity="monthly")
    assert len(daily) == 1075 and len(month) == 36
    w = S.timeseries("2024-01-01", "2024-01-31")
    assert w["date"].min() >= pd.Timestamp("2024-01-01") and w["date"].max() <= pd.Timestamp("2024-01-31")
    with pytest.raises(ValueError):
        S.timeseries(granularity="hourly")


def test_selected_forecast_model_is_consistent_everywhere(built):
    """Regression guard for the 'documented model != deployed model' class of bug."""
    from tidemark import service as S
    mae = {m: v["mae"] for m, v in built["forecast"]["models"].items()}
    assert built["forecast"]["selected_model"] == min(mae, key=mae.get)
    assert S.forecast()["model"]["selected_model"] == built["forecast"]["selected_model"]
    assert len(S.forecast()["points"]) == C.FORECAST_HORIZON


def test_kpis_same_via_service_and_summary(built):
    from tidemark import service as S
    assert S.kpi_summary() == built["kpis_all"]


def test_forecast_interval_ordering(built):
    from tidemark import service as S
    p = S.forecast()["points"]
    assert (p["lo"] <= p["yhat"]).all() and (p["yhat"] <= p["hi"]).all()
