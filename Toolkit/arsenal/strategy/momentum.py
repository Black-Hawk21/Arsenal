"""Monthly stock momentum, the roadmap's phase 3 strategy.

Rules (roadmap, "One honest strategy"):
  1. Rank stocks by their 6-month and 12-month returns, divided by volatility.
  2. Hold the top 5 to 10 in equal amounts.
  3. Check once a month. Sell only when a stock has fallen below 30th in the ranking.

Score, following NSE's public description of the Nifty200 Momentum 30 "normalised
momentum score" (6- and 12-month price return adjusted for volatility):
  ratio_L  = price return over L sessions / annualised std of daily log returns (1 year)
  z_L      = cross-sectional z-score of ratio_L among the eligible stocks that day
  z        = 0.5 z_6m + 0.5 z_12m
  score    = 1 + z if z >= 0, else 1 / (1 - z)
STATUS: NSE's methodology document is not in the repo yet. Check against it: the exact
volatility window, whether the latest month is skipped (skip_recent), and the
eligibility filters. Everything is a parameter.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd

from .. import config
from ..backtest.engine import History, equal_weight
from ..data import universe as uni


@dataclass(frozen=True)
class MomentumParams:
    n_hold: int = 10
    exit_rank: int = 30
    lookback_short: int = 126       # sessions, about 6 months
    lookback_long: int = 252        # about 12 months
    vol_window: int = 252
    skip_recent: int = 0            # sessions left out at the end of the lookback
    weight_short: float = 0.5

    def as_dict(self):
        return asdict(self)


def normalised_score(close: pd.DataFrame, p: MomentumParams,
                     eligible: pd.DataFrame | None = None) -> pd.DataFrame:
    """Score for every date and stock (vectorised). `eligible` is a boolean frame of the
    same shape; z-scores are taken only across eligible stocks with full history."""
    c = close
    s = p.skip_recent
    r_s = c.shift(s) / c.shift(s + p.lookback_short) - 1
    r_l = c.shift(s) / c.shift(s + p.lookback_long) - 1
    lr = np.log(c).diff()
    vol = lr.rolling(p.vol_window, min_periods=int(p.vol_window * 0.8)).std() * \
        np.sqrt(config.TRADING_DAYS_PER_YEAR)
    a, b = r_s / vol, r_l / vol
    ok = a.notna() & b.notna() & (vol > 0)
    if eligible is not None:
        ok &= eligible.reindex(index=c.index, columns=c.columns).fillna(False).astype(bool)
    a, b = a.where(ok), b.where(ok)

    def z(x):
        return x.sub(x.mean(axis=1), axis=0).div(x.std(axis=1, ddof=1), axis=0)

    wz = p.weight_short * z(a) + (1 - p.weight_short) * z(b)
    return wz.where(wz < 0, 1 + wz).where(wz >= 0, 1 / (1 - wz)).where(ok)


def membership_frame(universe_long: pd.DataFrame, index: pd.DatetimeIndex,
                     columns) -> pd.DataFrame:
    """Daily boolean frame: True from a month's ranking day until the next ranking day."""
    m = pd.DataFrame(False, index=index, columns=pd.Index(columns))
    dates = sorted(universe_long["date"].unique())
    for k, d in enumerate(dates):
        nxt = dates[k + 1] if k + 1 < len(dates) else None
        rows = (index >= d) & ((index < nxt) if nxt is not None else True)
        syms = [s for s in universe_long.loc[universe_long["date"] == d, "symbol"] if s in m.columns]
        m.loc[rows, syms] = True
    return m


def select(scores_today: pd.Series, held: list[str], p: MomentumParams) -> list[str]:
    """Keep held stocks still ranked within exit_rank; fill up to n_hold from the top."""
    ranked = scores_today.dropna().sort_values(ascending=False)
    rank = {s: i + 1 for i, s in enumerate(ranked.index)}
    keep = [s for s in held if rank.get(s, 10 ** 9) <= p.exit_rank]
    keep = sorted(keep, key=lambda s: rank[s])[: p.n_hold]
    for s in ranked.index:
        if len(keep) >= p.n_hold:
            break
        if s not in keep:
            keep.append(s)
    return keep


def make_strategy(p: MomentumParams, universe_long: pd.DataFrame):
    """Strategy function for backtest.engine.run."""
    need = max(p.lookback_long, p.lookback_short) + p.skip_recent + 2

    def strategy(h: History, weights_now: dict) -> dict:
        members = [s for s in uni.members_on(universe_long, h.date) if s in h.close.columns]
        if not members:
            return {}
        c = h.close[members].iloc[-max(need, p.vol_window + 2):]
        sc = normalised_score(c, p).iloc[-1]
        held = [s for s, w in weights_now.items() if w > 0]
        return equal_weight(select(sc, held, p))

    return strategy


def score_signal(p: MomentumParams, universe_long: pd.DataFrame):
    """Signal function (History -> score frame) for engine.check_no_lookahead."""
    def signal(h: History) -> pd.DataFrame:
        c = h.close
        elig = membership_frame(universe_long, c.index, c.columns)
        return normalised_score(c, p, elig)
    return signal
