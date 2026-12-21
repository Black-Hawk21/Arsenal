"""Settings shared by every tool. Change them here, not inside the tools.

HOLDOUT_START is the most important line in the toolkit. Everything on or after this
date is the hold-out (roadmap phase 3: "lock away the most recent 3-4 years of data
and look at them once, at the end"). Data loaders refuse to return hold-out rows unless
you unlock them on purpose, and every unlock is written to the trial log.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
DB_PATH = DATA_DIR / "arsenal.db"
TRIAL_LOG_PATH = DATA_DIR / "trial_log.db"
TRADE_RECORD_PATH = DATA_DIR / "trade_record.db"
REPORTS_DIR = ROOT / "reports"

# Data ends 18 Dec 2026, so this keeps four years out of sight.
HOLDOUT_START = "2023-01-01"

# ISIN prefixes of ordinary listed shares. INE = Indian equity, IN9 = DVR / partly paid.
# INF is mutual-fund units (ETFs), which the stock tools leave out.
EQUITY_ISIN_PREFIXES = ("INE", "IN9")

TRADING_DAYS_PER_YEAR = 248  # NSE averages about 248-250 sessions a year
