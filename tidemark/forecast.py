"""Short-horizon forecast of total care load with a rolling-origin backtest.
The model used by the API is chosen by the backtest, and that choice is stored with the results."""
import numpy as np
import pandas as pd
from . import config as C


def _predict(history, model, h):
    last = history[-1]
    if model == "naive":
        return np.full(h, last)
    if model == "mean7":
        return np.full(h, history[-7:].mean())
    slope = (history[-1] - history[-15]) / 14
    if model == "drift14":
        return last + slope * np.arange(1, h + 1)
    if model == "damped14":
        phi = 0.9
        return last + slope * np.cumsum(phi ** np.arange(1, h + 1))
    raise ValueError(model)


def backtest(series, min_train=90, step=7):
    y = series.to_numpy(float); H = C.FORECAST_HORIZON
    errs = {m: [] for m in C.FORECAST_MODELS}          # list of arrays (H,)
    for t in range(min_train, len(y) - H, step):
        for m in C.FORECAST_MODELS:
            errs[m].append(y[t:t + H] - _predict(y[:t], m, H))
    res = {}
    for m, e in errs.items():
        e = np.array(e)
        res[m] = {"mae": float(np.abs(e).mean()), "mae_by_horizon": np.abs(e).mean(axis=0).round(1).tolist(),
                  "errors": e}
    return res


def run(d):
    s = d["total_load"].dropna()
    bt = backtest(s)
    best = min(C.FORECAST_MODELS, key=lambda m: bt[m]["mae"])
    H = C.FORECAST_HORIZON
    point = _predict(s.to_numpy(float), best, H)
    e = bt[best]["errors"]
    lo = point + np.percentile(e, 10, axis=0)
    hi = point + np.percentile(e, 90, axis=0)
    dates = pd.date_range(s.index[-1] + pd.Timedelta(days=1), periods=H)
    fc = pd.DataFrame({"date": dates.date.astype(str), "yhat": point.round(0), "lo": lo.round(0), "hi": hi.round(0)})
    summary = {"selected_model": best, "horizon_days": H, "interval": "empirical 10th-90th percentile of backtest errors",
               "backtest_origins": int(len(e)),
               "models": {m: {"mae": round(bt[m]["mae"], 1), "mae_by_horizon": bt[m]["mae_by_horizon"]} for m in C.FORECAST_MODELS}}
    return fc, summary
