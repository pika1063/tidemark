"""Single source of truth for every parameter used by the pipeline, API and dashboard."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_CSV = Path(os.getenv("TIDEMARK_RAW_CSV", ROOT / "data/raw/HHS_Unaccompanied_Alien_Children_Program.csv"))
DB_PATH = Path(os.getenv("TIDEMARK_DB", ROOT / "data/processed/tidemark.db"))
REPORT_DIR = Path(os.getenv("TIDEMARK_REPORT_DIR", ROOT / "reports"))

# CSV header (asterisk stripped) -> internal name
COLUMN_MAP = {
    "Date": "date",
    "Children apprehended and placed in CBP custody": "apprehended",
    "Children in CBP custody": "cbp",
    "Children transferred out of CBP custody": "transferred",
    "Children in HHS Care": "hhs",
    "Children discharged from HHS Care": "discharged",
}
STOCKS = ["cbp", "hhs"]                       # point-in-time counts (can be interpolated)
FLOWS = ["apprehended", "transferred", "discharged"]  # daily event counts (never invented)

ROLL_SHORT, ROLL_LONG = 7, 14
STRAIN_PCT, RELIEF_PCT = 80, 20               # percentile of 7-day mean total load
MIN_EPISODE_DAYS = 14                         # a "prolonged" window
BACKLOG_WINDOW, BACKLOG_MIN_RUN = 14, 7       # 14d mean net intake > 0 for >= 7 days
ANOMALY_Z = 4.0                               # robust z-score on 1-day HHS change
SENSITIVITY_PCTS = [70, 75, 80, 85, 90]
FORECAST_HORIZON = 14
FORECAST_MODELS = ["naive", "mean7", "drift14", "damped14"]
GRANULARITIES = {"daily": None, "weekly": "W-SUN", "monthly": "MS"}
