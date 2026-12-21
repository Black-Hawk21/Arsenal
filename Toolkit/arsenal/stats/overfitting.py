"""Is the Sharpe ratio luck? Thin wrapper over pypbo (esvhd/pypbo, AGPL-3.0), copied
unchanged into third_party/pypbo.

STATUS: copied, not yet checked against the papers. Papers 025 (Lo 2002), 026 (Bailey &
Lopez de Prado 2014, Deflated Sharpe) and 030 (Bailey et al. 2015, PBO) are not in the
repo yet. One part is already verified: the PSR formula below matches the closed form in
tests/test_stats.py. Check the rest when the papers arrive.

All Sharpe ratios here are PER PERIOD (daily), not annualised: PSR and DSR need the
Sharpe in the same units as T, the number of observations.
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd
from scipy import stats

from .. import config

_PYPBO = config.ROOT / "third_party" / "pypbo"
if str(_PYPBO) not in sys.path:
    sys.path.insert(0, str(_PYPBO))
import pypbo  # noqa: E402


def _moments(returns: pd.Series):
    r = returns.dropna()
    sr = r.mean() / r.std(ddof=1)
    return float(sr), len(r), float(stats.skew(r)), float(stats.kurtosis(r, fisher=False))


def psr(returns: pd.Series, target_sharpe_annual: float = 0.0,
        ppy: int = config.TRADING_DAYS_PER_YEAR) -> float:
    """Probabilistic Sharpe Ratio: probability that the true Sharpe exceeds the target,
    allowing for sample length, skew and fat tails."""
    sr, T, sk, ku = _moments(returns)
    return float(pypbo.psr(sr, T, sk, ku, target_sharpe_annual / np.sqrt(ppy)))


def deflated_sharpe(returns: pd.Series, n_trials: int, trial_sharpes_daily=None,
                    sharpe_std_daily: float | None = None) -> float:
    """Deflated Sharpe Ratio. n_trials = every version you ran (see backtest.triallog).

    Needs the spread of Sharpe ratios across your trials: pass their daily Sharpes, or
    their standard deviation. pypbo's approximation needs n_trials >= 5.
    """
    if n_trials < 5:
        raise ValueError("DSR needs at least 5 trials (pypbo's expected-maximum "
                         "approximation); with fewer, report psr() and the trial count.")
    sr, T, sk, ku = _moments(returns)
    if sharpe_std_daily is None:
        if trial_sharpes_daily is None:
            raise ValueError("pass trial_sharpes_daily or sharpe_std_daily")
        sharpe_std_daily = float(np.std(trial_sharpes_daily, ddof=1))
    return float(pypbo.dsr(sr, sharpe_std_daily, n_trials, T, sk, ku))


def min_track_record_years(returns: pd.Series, target_sharpe_annual: float = 0.0,
                           prob: float = 0.95, ppy: int = config.TRADING_DAYS_PER_YEAR) -> float:
    """Years of track record needed before the Sharpe beats the target with `prob`.
    The roadmap's "Sharpe 0.5 needs about 16 years" is this calculation."""
    sr, T, sk, ku = _moments(returns)
    n = pypbo.minTRL(sr, sk, ku, target_sharpe_annual / np.sqrt(ppy), prob)
    return float(n) / ppy


def sharpe_standard_error_iid(sharpe_annual: float, years: float) -> float:
    """Lo (2002) IID standard error of an annualised Sharpe: sqrt((1 + SR^2/2) / years)."""
    return float(np.sqrt((1 + sharpe_annual ** 2 / 2) / years))


def pbo(trial_returns: pd.DataFrame, n_splits: int = 16, metric=None):
    """Probability of Backtest Overfitting (CSCV). Columns = trials, rows = periods.
    Returns pypbo's result object; `.pbo` is the probability."""
    def _sharpe(x):
        x = np.asarray(x)
        return np.mean(x, axis=0) / np.std(x, axis=0, ddof=1)
    return pypbo.pbo(trial_returns, S=n_splits, metric_func=metric or _sharpe,
                     threshold=0, n_jobs=1, plot=False, verbose=False, hist=False)
