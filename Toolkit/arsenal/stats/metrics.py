"""Basic performance numbers. Written out plainly so you can check each one by hand
(roadmap phase 1: "explain volatility, drawdown and Sharpe ratio on paper").

Sharpe here = mean daily excess return / std of daily returns x sqrt(periods per year).
Lo (2002) explains when that square-root scaling is wrong (autocorrelated returns); the
paper is not in the repo yet, see stats/overfitting.py for the corrected version.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .. import config


def cagr(equity: pd.Series) -> float:
    years = (equity.index[-1] - equity.index[0]).days / 365.25
    return float((equity.iloc[-1] / equity.iloc[0]) ** (1 / years) - 1) if years > 0 else np.nan


def ann_vol(returns: pd.Series, ppy: int = config.TRADING_DAYS_PER_YEAR) -> float:
    return float(returns.std(ddof=1) * np.sqrt(ppy))


def sharpe(returns: pd.Series, rf_daily: pd.Series | float = 0.0,
           ppy: int = config.TRADING_DAYS_PER_YEAR) -> float:
    ex = returns - (rf_daily.reindex(returns.index).fillna(0.0) if isinstance(rf_daily, pd.Series)
                    else rf_daily)
    sd = ex.std(ddof=1)
    return float(ex.mean() / sd * np.sqrt(ppy)) if sd > 0 else np.nan


def drawdown(equity: pd.Series) -> pd.Series:
    return equity / equity.cummax() - 1


def max_drawdown(equity: pd.Series) -> float:
    return float(drawdown(equity).min())


def longest_underwater_days(equity: pd.Series) -> int:
    peak_date = equity.index[0]
    peak = equity.iloc[0]
    longest = 0
    for d, v in equity.items():
        if v >= peak:
            peak, peak_date = v, d
        else:
            longest = max(longest, (d - peak_date).days)
    return longest


def summary(equity: pd.Series, rf_daily: pd.Series | float = 0.0, turnover: float | None = None) -> dict:
    r = equity.pct_change().dropna()
    out = {"start": str(equity.index[0].date()), "end": str(equity.index[-1].date()),
           "n_days": int(len(r)), "cagr": cagr(equity), "ann_vol": ann_vol(r),
           "sharpe": sharpe(r, rf_daily), "max_drawdown": max_drawdown(equity),
           "longest_underwater_days": longest_underwater_days(equity),
           "worst_day": float(r.min()), "best_day": float(r.max())}
    if turnover is not None:
        out["turnover"] = turnover
    return out


def risk_free_daily(db_path=None) -> pd.Series:
    """Daily risk-free return from the NIFTY 1D RATE index (overnight money market,
    data from June 2016). Earlier dates get 0."""
    from ..data import store
    from ..backtest.holdout import last_insample_day
    s = store.load_panel("close", "2016-01-01", last_insample_day(), symbols=["NIFTY 1D RATE INDEX"],
                         kind="index", db_path=db_path)
    if s.empty:
        return pd.Series(dtype=float)
    return s.iloc[:, 0].pct_change().dropna()
