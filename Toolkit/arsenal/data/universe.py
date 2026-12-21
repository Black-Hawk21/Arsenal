"""Point-in-time universe: "for each past month, use the 200 most traded stocks on that
date" (roadmap phase 2).

Rule: on the last trading day of each month, rank main-board equities by their MEDIAN
daily traded value (Rs) over the previous 126 sessions (about six months). A stock needs
at least 100 trading days in that window and a close on the ranking day. Series BZ
(suspended / non-compliant) is excluded on the ranking day. Only data up to the ranking
day is used, so a stock that later delists is still in the universe while it traded.

`index_members` wraps marketcalls' india-index-pit-universe (MIT, third_party/) for a
cross-check against real index membership: Nifty 50/100/500, Midcap 150, Smallcap 250
and more, from 2015 or launch. Nifty 200 itself is not in that dataset.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

from .. import config
from . import store

PIT_DIR = config.ROOT / "third_party" / "india_index_pit_universe"


def month_ends(dates: pd.DatetimeIndex) -> pd.DatetimeIndex:
    s = pd.Series(dates, index=dates)
    return pd.DatetimeIndex(s.groupby([dates.year, dates.month]).max().to_numpy())


def top_by_traded_value(traded_value: pd.DataFrame, series_code: pd.DataFrame | None = None,
                        n: int = 200, window: int = 126, min_days: int = 100,
                        rank_dates: pd.DatetimeIndex | None = None) -> pd.DataFrame:
    """Return long table: date, symbol, rank, median_traded_value."""
    tv = traded_value.where(traded_value > 0)
    med = tv.rolling(window, min_periods=min_days).median()
    rank_dates = month_ends(tv.index) if rank_dates is None else rank_dates
    rows = []
    for d in rank_dates:
        m = med.loc[d]
        ok = tv.loc[d].notna() & m.notna()
        if series_code is not None and d in series_code.index:
            ok &= series_code.loc[d].fillna(0) != 2  # 2 = BZ
        top = m[ok].sort_values(ascending=False).head(n)
        for r, (s, v) in enumerate(top.items(), start=1):
            rows.append((d, s, r, v))
    return pd.DataFrame(rows, columns=["date", "symbol", "rank", "median_traded_value"])


def build_monthly_universe(start: str, end: str, n: int = 200, db_path=None,
                           unlock_holdout: str | None = None) -> pd.DataFrame:
    """Load traded values from the store and rank every month-end from `start` to `end`."""
    warm = (pd.Timestamp(start) - pd.Timedelta(days=270)).strftime("%Y-%m-%d")
    tv = store.load_panel("traded_value", warm, end, db_path=db_path,
                          unlock_holdout=unlock_holdout)
    sc = store.load_panel("series_code", warm, end, db_path=db_path,
                          unlock_holdout=unlock_holdout)
    me = month_ends(tv.index)
    me = me[(me >= pd.Timestamp(start)) & (me <= pd.Timestamp(end))]
    return top_by_traded_value(tv, sc, n=n, rank_dates=me)


def members_on(universe: pd.DataFrame, date) -> list[str]:
    """Members from the latest ranking on or before `date`."""
    d = pd.Timestamp(date)
    past = universe[universe["date"] <= d]
    if past.empty:
        return []
    last = past["date"].max()
    return past[past["date"] == last].sort_values("rank")["symbol"].tolist()


def index_members(index: str, date: str, symbols: str = "as_traded") -> list[str]:
    """Real index constituents on `date` from marketcalls' dataset (cross-check only)."""
    if str(PIT_DIR) not in sys.path:
        sys.path.insert(0, str(PIT_DIR))
    import pit_universe  # noqa: E402  (third_party, MIT)
    kw = {} if symbols == "as_traded" else {"symbols": "current"}
    return list(pit_universe.members(index, date, **kw))
