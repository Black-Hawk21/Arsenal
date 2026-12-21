"""How much of a result is luck? Resample the daily returns in blocks so that volatility
clustering is kept (stationary bootstrap, Politis & Romano 1994, via the `arch` package,
copied as is from PyPI). Paper 043 is not in the repo yet; arch's documentation describes
the method.

Uses
  * sharpe_interval: 90% band for the Sharpe ratio
  * drawdown_distribution: how deep a fall to expect from this return stream. Feeds the
    roadmap's stop rule "fall from peak: 1.5 times the worst fall in your backtest".
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from arch.bootstrap import StationaryBootstrap

from .. import config


def _block(returns: pd.Series) -> int:
    try:
        from arch.bootstrap import optimal_block_length
        b = optimal_block_length(returns.dropna().to_numpy())
        return max(int(round(float(b["stationary"].iloc[0]))), 5)
    except Exception:
        return 20


def sharpe_interval(returns: pd.Series, reps: int = 2000, level: float = 0.90,
                    seed: int = 0, ppy: int = config.TRADING_DAYS_PER_YEAR) -> tuple:
    r = returns.dropna().to_numpy()
    bs = StationaryBootstrap(_block(returns), r, seed=seed)
    f = lambda x: np.array([x.mean() / x.std(ddof=1) * np.sqrt(ppy)])  # noqa: E731
    ci = bs.conf_int(f, reps=reps, method="percentile", size=level)
    return float(ci[0, 0]), float(ci[1, 0])


def drawdown_distribution(returns: pd.Series, horizon_days: int | None = None,
                          reps: int = 2000, seed: int = 0) -> pd.Series:
    """Max drawdown of `reps` resampled paths of `horizon_days` (default: same length).
    Returns the drawdowns as positive fractions; use .quantile(0.95) etc."""
    r = returns.dropna().to_numpy()
    n = horizon_days or len(r)
    bs = StationaryBootstrap(_block(returns), r, seed=seed)
    out = []
    for data in bs.bootstrap(reps):
        x = data[0][0][:n]
        eq = np.cumprod(1 + x)
        out.append(1 - (eq / np.maximum.accumulate(eq)).min())
    return pd.Series(out, name="max_drawdown")
