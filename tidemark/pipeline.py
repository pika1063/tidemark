"""End-to-end batch pipeline: CSV -> validated, enriched tables in SQLite + reports/summary.json.
Run:  python -m tidemark.pipeline"""
import json
import sqlite3
import hashlib
import shutil
import time
from contextlib import closing
from datetime import datetime, timezone
import pandas as pd
from . import config as C, ingest, quality, metrics, strain, kpis, forecast


def _swap(tmp, dest, tries=12):
    """Atomically replace dest with tmp. Windows antivirus/indexers can hold a new file for a moment,
    so retry briefly, then fall back to copy."""
    for i in range(tries):
        try:
            tmp.replace(dest)
            return
        except PermissionError:
            time.sleep(0.5)
    shutil.copyfile(tmp, dest)
    try:
        tmp.unlink()
    except OSError:
        pass


def run(raw_csv=None, db_path=None, report_dir=None):
    raw_csv = raw_csv or C.RAW_CSV; db_path = db_path or C.DB_PATH; report_dir = report_dir or C.REPORT_DIR
    reported, ing = ingest.load_raw(raw_csv)
    full = ingest.complete_daily_index(reported)
    flags, qsum = quality.validate(reported, full)
    d = metrics.add_metrics(full)
    th = strain.thresholds(d)
    d["strain_state"] = strain.classify(d, th)
    eps = pd.concat([strain.episodes(d, d["strain_state"], "strain"),
                     strain.episodes(d, d["strain_state"], "relief")], ignore_index=True)
    sens = strain.sensitivity(d)
    fc, fsum = forecast.run(d)
    allk, comp = kpis.compute_kpis(d), kpis.period_comparison(d)

    meta = {"ingest": ing, "quality": qsum, "thresholds": th, "forecast": fsum, "kpis_all": allk,
            "comparison": comp, "sensitivity": sens.to_dict("records"),
            "source_sha256": hashlib.sha256(open(raw_csv, "rb").read()).hexdigest(),
            "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "params": {k: getattr(C, k) for k in ["ROLL_SHORT", "ROLL_LONG", "STRAIN_PCT", "RELIEF_PCT",
                       "MIN_EPISODE_DAYS", "BACKLOG_WINDOW", "BACKLOG_MIN_RUN", "ANOMALY_Z"]}}

    db_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = db_path.with_name(db_path.name + ".building")
    try:
        tmp.unlink(missing_ok=True)
    except PermissionError:
        pass
    out = d.reset_index(); out["date"] = out["date"].dt.date.astype(str)
    for c in out.columns:
        if out[c].dtype == bool:
            out[c] = out[c].astype(int)
    with closing(sqlite3.connect(tmp)) as con:      # close explicitly: Windows keeps the file locked otherwise
        out.to_sql("daily", con, index=False)
        flags.to_sql("flags", con, index=False)
        eps.to_sql("episodes", con, index=False)
        fc.to_sql("forecast", con, index=False)
        pd.DataFrame([{"key": "meta", "value": json.dumps(meta, default=float)}]).to_sql("meta", con, index=False)
        con.execute("CREATE UNIQUE INDEX ix_daily_date ON daily(date)")
        con.commit()
    _swap(tmp, db_path)                        # readers never see a half-built DB

    report_dir.mkdir(parents=True, exist_ok=True)
    (report_dir / "summary.json").write_text(json.dumps(
        {**meta, "episodes": eps.to_dict("records"), "forecast_points": fc.to_dict("records")}, indent=2, default=float))
    return meta


if __name__ == "__main__":
    m = run()
    print(f"Pipeline OK: {m['ingest']['reported_days']} reported days, "
          f"{m['quality']['coverage']['calendar_days']} calendar days, "
          f"forecast model = {m['forecast']['selected_model']}")