"""Files fetched outside the database, kept in data/external/.

* NSE total-return indices from scripts/fetch_on_laptop.py (jugaad-data's
  index_tri_raw: columns 'Index Name', 'Date', 'TotalReturnsIndex')
* IIM Ahmedabad's Indian Fama-French-Momentum factors (manual download from the IIMA data
  library, survivorship-bias-adjusted version). The loader finds the header row by
  looking for SMB/HML/WML, so small layout changes are fine.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from .. import config

EXTERNAL = config.DATA_DIR / "external"


def tri_path(name: str) -> Path:
    return EXTERNAL / f"{name.replace(' ', '_').lower()}_tri.csv"


def load_tri(name: str = "NIFTY 200", path: Path | None = None) -> pd.Series:
    """Daily total-return index as a Series (dates ascending). Empty if not fetched."""
    p = Path(path or tri_path(name))
    if not p.exists():
        return pd.Series(dtype=float, name=f"{name} TRI")
    df = pd.read_csv(p)
    dcol = next(c for c in df.columns if "date" in c.lower())
    vcol = next(c for c in df.columns if "total" in c.lower() or "tri" in c.lower())
    s = pd.Series(pd.to_numeric(df[vcol].astype(str).str.replace(",", ""), errors="coerce").to_numpy(),
                  index=pd.to_datetime(df[dcol], dayfirst=True, format="mixed", errors="coerce"),
                  name=f"{name} TRI")
    s = s[s.index.notna()].dropna()
    return s[~s.index.duplicated()].sort_index()


def _parse_dates(col: pd.Series) -> pd.DatetimeIndex:
    x = col.astype(str).str.strip()
    if x.str.fullmatch(r"\d{6}").all():          # YYYYMM
        return pd.to_datetime(x, format="%Y%m") + pd.offsets.MonthEnd(0)
    if x.str.fullmatch(r"\d{8}").all():          # YYYYMMDD
        return pd.to_datetime(x, format="%Y%m%d")
    if x.str.fullmatch(r"\d{4}").all():          # YYYY
        return pd.to_datetime(x, format="%Y") + pd.offsets.YearEnd(0)
    return pd.to_datetime(x, dayfirst=True, format="mixed", errors="coerce")


def load_iima(path) -> pd.DataFrame:
    """IIMA factor file -> DataFrame indexed by date, numeric columns as in the file
    (typically market excess return, SMB, HML, WML, risk-free). Values are left in the
    file's units (often percent); correlations do not care."""
    from ..live.zerodha import read_ragged
    p = Path(path)
    raw = read_ragged(p)
    hdr = None
    for i in range(min(len(raw), 50)):
        cells = [str(c).strip().upper() for c in raw.iloc[i].tolist()]
        if any("SMB" in c for c in cells) and any("WML" in c or "UMD" in c or "MOM" in c for c in cells):
            hdr = i
            break
    if hdr is None:
        raise ValueError(f"{p.name}: no header row with SMB and WML found")
    df = raw.iloc[hdr + 1:].copy()
    df.columns = [str(c).strip() for c in raw.iloc[hdr].tolist()]
    df = df.dropna(how="all")
    dates = _parse_dates(df.iloc[:, 0])
    vals = df.iloc[:, 1:].apply(lambda c: pd.to_numeric(c.astype(str).str.replace(",", ""),
                                                        errors="coerce"))
    vals.index = dates
    vals = vals[vals.index.notna()].dropna(how="all", axis=1)
    return vals.sort_index()


def wml_column(df: pd.DataFrame) -> str:
    for key in ("WML", "UMD", "MOM"):
        for c in df.columns:
            if key in c.upper():
                return c
    raise KeyError("no WML/UMD/MOM column")
