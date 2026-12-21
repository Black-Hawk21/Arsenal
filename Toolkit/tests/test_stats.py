import numpy as np
import pandas as pd
import pytest
from scipy import stats

from arsenal.backtest import holdout, triallog
from arsenal.stats import bootstrap, metrics, overfitting


def test_drawdown_by_hand():
    idx = pd.bdate_range("2021-01-01", periods=6)
    eq = pd.Series([100, 120, 90, 100, 130, 117], index=idx, dtype=float)
    assert metrics.max_drawdown(eq) == pytest.approx(90 / 120 - 1)
    assert metrics.drawdown(eq).iloc[-1] == pytest.approx(117 / 130 - 1)


def test_sharpe_by_hand():
    r = pd.Series([0.01, -0.005, 0.002, 0.004, -0.001])
    assert metrics.sharpe(r, ppy=1) == pytest.approx(r.mean() / r.std(ddof=1))


def test_psr_matches_closed_form():
    """PSR = Phi((SR - SR*) sqrt(T-1) / sqrt(1 - g3 SR + (g4 - 1)/4 SR^2)), g4 raw kurtosis.
    Checks the copied pypbo code against the formula itself."""
    rng = np.random.default_rng(0)
    r = pd.Series(rng.normal(0.0005, 0.01, 1500))
    sr = r.mean() / r.std(ddof=1)
    g3, g4 = stats.skew(r), stats.kurtosis(r, fisher=False)
    z = sr * np.sqrt(len(r) - 1) / np.sqrt(1 - g3 * sr + (g4 - 1) / 4 * sr ** 2)
    assert overfitting.psr(r) == pytest.approx(stats.norm.cdf(z), rel=1e-9)


def test_roadmap_claim_sharpe_half_needs_16_years():
    """Roadmap: 'A true Sharpe of 0.5 needs about 16 years to separate skill from luck at
    95%. At 1.0 about four.' That uses the simple standard error 1/sqrt(years):
    t = SR x sqrt(years) = 2 -> years = (2/SR)^2 = 16 and 4.
    Lo (2002)'s IID standard error sqrt((1 + SR^2/2)/years) is wider, so the years needed
    are 4 (1 + SR^2/2) / SR^2: 18 for SR 0.5 and 6 for SR 1.0. Check against paper 025."""
    for sr, simple, lo in ((0.5, 16, 18), (1.0, 4, 6)):
        assert (2 / sr) ** 2 == pytest.approx(simple)
        assert sr / overfitting.sharpe_standard_error_iid(sr, lo) == pytest.approx(2, rel=1e-9)


def test_bootstrap_interval_contains_sample_sharpe():
    rng = np.random.default_rng(1)
    r = pd.Series(rng.normal(0.0006, 0.01, 1500))
    lo, hi = bootstrap.sharpe_interval(r, reps=300)
    assert lo < metrics.sharpe(r) < hi


def test_holdout_lock_and_log():
    with pytest.raises(holdout.HoldoutLocked):
        holdout.check("2024-06-30")
    holdout.check("2022-12-30")  # in-sample: fine
    holdout.check("2024-06-30", unlock_reason="unit test")
    assert len(triallog.holdout_unlocks()) == 1


def test_trial_log_counts():
    assert triallog.n_trials("x") == 0
    triallog.log_trial("x", {"a": 1}, "2010-01-01", "2012-01-01", {"sharpe": 0.5})
    triallog.log_trial("x", {"a": 2}, "2010-01-01", "2012-01-01", {"sharpe": 0.7})
    assert triallog.n_trials("x") == 2
