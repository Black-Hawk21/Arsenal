"""Liquidity and spread estimates from daily bars only (no quote data needed).

* Amihud (2002), "Illiquidity and stock returns" (repo: 02/018): mean of |return| /
  rupee volume. Here scaled to "% price move per Rs 1 crore traded".
* EDGE: Ardia, Guidotti & Kroencke (2024) (repo: 02/012), and Corwin & Schultz (2012)
  (repo: 02/020), both through the authors' own `bidask` package (MIT, PyPI), copied as
  is. A value of 0.004 means an estimated quoted spread of 0.4%. Your expected slippage
  on a limit order is roughly half the spread or less.

Use recent windows: EOD2 rounds split-adjusted old prices to Rs 0.05, which adds fake
"spread" to the early history of heavily split stocks.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def amihud(close: pd.DataFrame, traded_value: pd.DataFrame, window: int = 250) -> pd.Series:
    """Amihud illiquidity over the last `window` days for each stock:
    average of |daily return| / (traded value in Rs crore), in percent."""
    r = close.pct_change(fill_method=None).abs()
    tv_cr = traded_value / 1e7
    ill = (r / tv_cr.where(tv_cr > 0)).tail(window)
    return (ill.mean() * 100).rename("amihud_pct_per_crore")


def spreads(ohlc_by_symbol: dict[str, pd.DataFrame], methods=("EDGE", "CS"),
            sign: bool = False) -> pd.DataFrame:
    """One full-window estimate per stock and method. Input frames need open/high/low/close.

    sign=False (default) returns sqrt(|s2|), always positive: biased UP when true spreads
    are tiny, as for large caps. sign=True keeps negative estimates; average those across
    stocks for an unbiased group number (the authors' advice for small spreads).
    """
    from bidask import spread
    rows = {}
    for s, df in ohlc_by_symbol.items():
        x = df[["open", "high", "low", "close"]].dropna()
        if len(x) < 60:
            continue
        try:
            est = spread(x, method=list(methods), sign=sign)
            rows[s] = est.iloc[-1].to_dict()
        except Exception:
            continue
    out = pd.DataFrame.from_dict(rows, orient="index")
    out.columns = [f"spread_{c.lower()}" for c in out.columns]
    return out


def spreads_from_panels(o: pd.DataFrame, h: pd.DataFrame, l: pd.DataFrame, c: pd.DataFrame,
                        symbols=None, methods=("EDGE", "CS"), sign: bool = False) -> pd.DataFrame:
    symbols = list(symbols if symbols is not None else c.columns)
    d = {s: pd.DataFrame({"open": o[s], "high": h[s], "low": l[s], "close": c[s]})
         for s in symbols if s in c.columns}
    return spreads(d, methods, sign=sign)
