import numpy as np
import pandas as pd
import pytest
pytest.importorskip("plotly"); pytest.importorskip("streamlit")
from app import logic, viz3d


def _daily(n=120):
    idx = pd.date_range("2024-01-01", periods=n)
    rng = np.random.default_rng(0)
    d = pd.DataFrame({"transferred": 20 + rng.normal(0, 2, n), "discharged": 18 + rng.normal(0, 2, n),
                      "hhs": np.linspace(1000, 1500, n), "is_reported": True}, index=idx)
    d["total_load_ma7"] = np.linspace(1100, 1700, n)
    d["net_intake_ma14"] = np.sin(np.linspace(0, 6, n)) * 5
    return d, pd.Series("normal", index=idx)


def test_trajectory_figure_and_rotation_html():
    d, state = _daily()
    fig = viz3d.trajectory_fig(logic.trajectory(d, state), strain_level=1400, color_by="Time")
    assert fig is not None and len(fig.data) >= 4          # line, markers, planes, start/end
    html = viz3d.rotating_html(fig, autorotate=True, speed=12)
    assert "requestAnimationFrame" in html and "TM.toggle" in html and '"on": true' in html


def test_all_colour_modes_build():
    d, state = _daily()
    for mode in ["Time", "Net intake", "Strain state"]:
        assert viz3d.trajectory_fig(logic.trajectory(d, state), 1400, mode) is not None
        assert viz3d.cloud_fig(logic.weekly_cloud(d, state), mode) is not None


def test_too_little_data_returns_none():
    d, state = _daily(5)
    assert viz3d.trajectory_fig(logic.trajectory(d, state), 1400) is None
    assert viz3d.cloud_fig(logic.weekly_cloud(d, state)) is None


def test_cloud_axes_match_definitions():
    d, state = _daily()
    w = logic.weekly_cloud(d, state)
    fig = viz3d.cloud_fig(w)
    assert np.allclose(fig.data[0].x, w["transferred"]) and np.allclose(fig.data[0].y, w["discharged"])
    assert np.allclose(fig.data[0].z, w["hhs"])