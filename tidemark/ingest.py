"""Step 1 - Data ingestion & structuring."""
import pandas as pd
from . import config as C


def load_raw(path=C.RAW_CSV):
    """Read the HHS CSV. Returns (reported_df, stats). Never silently drops information:
    everything removed is counted in `stats`."""
    raw = pd.read_csv(path, thousands=",", dtype=str, keep_default_na=False)
    raw.columns = [c.replace("*", "").strip() for c in raw.columns]
    missing = set(C.COLUMN_MAP) - set(raw.columns)
    if missing:
        raise ValueError(f"CSV is missing expected columns: {sorted(missing)}")
    raw = raw[list(C.COLUMN_MAP)].rename(columns=C.COLUMN_MAP)
    for c in raw.columns:
        raw[c] = raw[c].str.strip()
        if c != "date":                       # keep the comma in "December 21, 2025"
            raw[c] = raw[c].str.replace(",", "", regex=False)
    n_rows = len(raw)
    blank = (raw == "").all(axis=1)
    df = raw[~blank].copy()

    df["date"] = pd.to_datetime(df["date"], format="%B %d, %Y", errors="coerce")
    bad_dates = int(df["date"].isna().sum())
    for c in C.STOCKS + C.FLOWS:
        df[c] = pd.to_numeric(df[c].replace("", pd.NA), errors="coerce")
    df = df.dropna(subset=["date"])
    unparseable = int(df[C.STOCKS + C.FLOWS].isna().any(axis=1).sum())
    dups = int(df["date"].duplicated().sum())
    df = df.drop_duplicates("date", keep="last").sort_values("date").reset_index(drop=True)
    if df.empty:
        raise ValueError("No valid rows parsed from the CSV - check the date format.")
    stats = {
        "raw_rows": n_rows, "blank_rows_removed": int(blank.sum()),
        "unparseable_dates": bad_dates, "rows_with_missing_values": unparseable,
        "duplicate_dates_removed": dups, "reported_days": len(df),
        "first_date": df["date"].min().date().isoformat(),
        "last_date": df["date"].max().date().isoformat(),
    }
    return df, stats


def complete_daily_index(reported):
    """Complete calendar index. Stocks are linearly interpolated on unreported days;
    flows stay NaN (we never invent event counts). `is_reported` records which is which."""
    idx = pd.date_range(reported["date"].min(), reported["date"].max(), freq="D", name="date")
    full = reported.set_index("date").reindex(idx)
    full["is_reported"] = full["hhs"].notna()
    full[C.STOCKS] = full[C.STOCKS].interpolate(method="time")
    return full
