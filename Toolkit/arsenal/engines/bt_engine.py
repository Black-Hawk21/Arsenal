"""Production backtester: the momentum rules run on `bt` (pmorissette/bt, MIT, PyPI),
an established portfolio-rebalancing engine, with charges from OpenAlgo's Indian cost
model (marketcalls/openalgo, MIT, PyPI). Neither is modified; this file only connects
them to the Arsenal data and strategy code.

How the pieces map
  * prices bt trades at: each stock's OPEN, total-return adjusted (dividends reinvested
    in the stock on the ex-date), so a decision at the month-end close fills at the next
    session's open
  * decisions: arsenal.strategy.momentum (the same code the live session uses), from the
    month-end close; the universe is the point-in-time top 200
  * no trims (roadmap rule): stocks kept keep their current weight; only exits and new
    entries trade, and new entries split the freed cash equally
  * charges: openalgo.backtest.costs.trade_cost (Zerodha preset, NSE delivery) plus the
    DP fee on each sale, at the CURRENT schedule for every date (what you will pay);
    plus slippage as a fraction of traded value
  * delisting: a stock whose data ends is marked down by `delist_return` (Shumway 1997:
    about -30%) on the next session and sold at the next monthly session
  * whole shares (bt's integer_positions), in today's split-adjusted units

arsenal.backtest.engine (the draft written for practice) runs the same rules in a
different way; tests/test_bt_engine.py checks that the two agree.
"""
from __future__ import annotations

import warnings
from dataclasses import dataclass
from functools import lru_cache

import numpy as np
import pandas as pd

from ..data import universe as uni
from ..strategy import momentum as mom

COST_DATE = "2026-12-18"   # schedule used for every trade; move it forward when rates change


@dataclass
class BtSettings:
    capital: float = 25_000.0
    broker: str = "zerodha"
    slippage: float = 0.001
    cost_multiplier: float = 1.0
    delist_return: float = -0.30
    integer_shares: bool = True
    cost_source: str = "openalgo"      # or "arsenal" (arsenal.costs), for cross-checks


@lru_cache(maxsize=4096)
def _openalgo_charges(side: str, value_paise: int, broker: str) -> float:
    from openalgo.backtest import costs as oac
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        c = oac.trade_cost(side, value_paise / 100.0, 1, COST_DATE, exchange="NSE",
                           product="CNC", brokerage=broker).total
        if side == "SELL":
            c += oac.dp_charge(COST_DATE, broker).total
    return float(c)


def charges(side: str, value: float, st: BtSettings) -> float:
    if value <= 0:
        return 0.0
    if st.cost_source == "openalgo":
        c = _openalgo_charges(side, int(round(value * 100)), st.broker)
    else:
        from .. import costs
        c = costs.order_charges(side.lower(), value, st.broker).total
    return (c + value * st.slippage) * st.cost_multiplier


def make_commission(st: BtSettings):
    def commission(quantity, price):
        q = float(quantity)
        if q == 0:
            return 0.0
        return charges("BUY" if q > 0 else "SELL", abs(q) * float(price), st)
    return commission


def total_return_prices(open_: pd.DataFrame, close: pd.DataFrame,
                        dividend: pd.DataFrame | None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Multiply prices by the cumulative dividend factor (dividends reinvested)."""
    if dividend is None:
        return open_, close
    prev = close.shift(1)
    f = (1 + (dividend.reindex_like(close).fillna(0) / prev).fillna(0)).cumprod()
    return open_ * f, close * f


def execution_prices(open_tr: pd.DataFrame, close: pd.DataFrame, last_trade: pd.Series,
                     delist_return: float) -> tuple[pd.DataFrame, dict]:
    """Opens for bt: forward-filled over gaps; after a stock's last trading day its price
    is its last open-adjusted value x (1 + delist_return), held flat."""
    px = open_tr.copy()
    end = close.index[-1]
    delisted = {}
    for s in px.columns:
        lt = last_trade.get(s)
        col = px[s]
        first = col.first_valid_index()
        if first is None:
            continue
        if lt is not None and pd.notna(lt) and pd.Timestamp(lt) < end:
            lt = pd.Timestamp(lt)
            after = px.index > lt
            if after.any():
                last_val = col[:lt].dropna().iloc[-1]
                col = col.where(~after, np.nan)
                col.iloc[np.argmax(after)] = last_val * (1 + delist_return)
                delisted[s] = px.index[np.argmax(after)]
        px[s] = col.ffill().where(px.index >= first)
    return px, delisted


class _MomentumAlgo:
    """bt Algo: on each execution day, choose holdings from the previous close."""

    def __init__(self, scores: dict, p: mom.MomentumParams, delisted: dict, max_price_frac: bool):
        self.scores, self.p, self.delisted = scores, p, delisted
        self.max_price_frac = max_price_frac
        self.log = []

    def __call__(self, target) -> bool:
        now = target.now
        if now not in self.scores:
            return False
        sc = self.scores[now]
        held = [c.name for c in target.children.values()
                if getattr(c, "position", 0) and c.position > 0]
        gone = {s for s in held if s in self.delisted and self.delisted[s] <= now}
        sc = sc.drop([s for s in gone if s in sc.index], errors="ignore")
        keep_and_new = mom.select(sc, [s for s in held if s not in gone], self.p)
        total = target.value
        w = {}
        kept = [s for s in keep_and_new if s in held]
        new = [s for s in keep_and_new if s not in held]
        for s in kept:
            w[s] = target.children[s].value / total if total > 0 else 0.0
        free = max(1.0 - sum(w.values()), 0.0)
        for s in new:
            w[s] = free / len(new)
        target.temp["weights"] = w
        self.log.append((now, sorted(kept), sorted(new), sorted(set(held) - set(keep_and_new))))
        return True


def precompute_scores(close: pd.DataFrame, universe_long: pd.DataFrame,
                      p: mom.MomentumParams, exec_map: dict) -> dict:
    """{execution day: scores computed from the decision day's close}."""
    need = max(p.lookback_long, p.lookback_short, p.vol_window) + p.skip_recent + 2
    out = {}
    for dec, ex in exec_map.items():
        members = [s for s in uni.members_on(universe_long, dec) if s in close.columns]
        i = close.index.get_loc(dec)
        c = close[members].iloc[max(0, i - need): i + 1]
        out[ex] = mom.normalised_score(c, p).iloc[-1]
    return out


def run_momentum(open_: pd.DataFrame, close: pd.DataFrame, dividend: pd.DataFrame | None,
                 last_trade: pd.Series, universe_long: pd.DataFrame, start, end,
                 p: mom.MomentumParams = mom.MomentumParams(),
                 st: BtSettings = BtSettings(), name: str = "momentum"):
    """Run the momentum strategy on bt. Returns (bt result, details dict)."""
    import bt

    o_tr, c_tr = total_return_prices(open_, close, dividend)
    px, delisted = execution_prices(o_tr, close, last_trade, st.delist_return)
    idx = px.index[(px.index >= pd.Timestamp(start)) & (px.index <= pd.Timestamp(end))]
    me = uni.month_ends(idx)
    exec_map = {}
    for d in me:
        k = idx.get_loc(d)
        if k + 1 < len(idx):
            exec_map[d] = idx[k + 1]
    scores = precompute_scores(close, universe_long, p, exec_map)
    algo = _MomentumAlgo(scores, p, delisted, True)
    strat = bt.Strategy(name, [bt.algos.RunOnDate(*scores.keys()), algo, bt.algos.Rebalance()])
    data = px.loc[idx[0]: idx[-1]].dropna(axis=1, how="all")
    test = bt.Backtest(strat, data, initial_capital=st.capital, commissions=make_commission(st),
                       integer_positions=st.integer_shares, progress_bar=False)
    res = bt.run(test)
    equity = test.strategy.values.copy()
    equity.name = name
    tx = res.get_transactions()
    return res, {"equity": equity, "transactions": tx, "decisions": algo.log,
                 "delisted": delisted, "scores": scores}
