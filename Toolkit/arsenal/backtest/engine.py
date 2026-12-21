"""Daily backtester. DRAFT: the roadmap says an LLM drafts it and you rewrite the core
loop (`run`) yourself. The tests in tests/test_engine.py must keep passing after your
rewrite; that is how you know your version is right.

Timing (roadmap phase 2): decide at today's close, trade at the next session's open.
The strategy only ever receives data up to and including the decision day.

What it charges
  * every statutory and broker charge from arsenal.costs, per order, DP fee per stock sold
  * slippage: a fraction of traded value per side (default 0.10%), buys fill higher and
    sells lower
  * `cost_multiplier` scales both (2.0 = the roadmap's "costs doubled" test)

Other rules
  * long only, no margin: sells first, then buys from the cash they release
  * dividends: paid in cash to shares held at the previous close on the ex-date
  * a held stock whose data ends (delisted) is sold at its last close x (1 + delist_return),
    default -30% (Shumway 1997: missing delisting returns average about -30%)
  * a stock with no open price on the trade day is not traded that day
  * a sale whose proceeds would not cover its own charges is skipped, so cash never
    goes negative
  * shares are fractional unless integer_shares=True. Integer shares here are in today's
    (split-adjusted) units, so they only approximate the real lot sizes of the past.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

import numpy as np
import pandas as pd

from .. import costs as cost_model
from ..data.universe import month_ends


@dataclass
class Settings:
    capital: float = 25_000.0
    broker: str = "zerodha"
    slippage: float = 0.001
    cost_multiplier: float = 1.0
    integer_shares: bool = False
    delist_return: float = -0.30
    min_trade_value: float = 0.0   # skip trades smaller than this (rupees)
    execution_lag: int = 1         # sessions from decision (close) to trade (open). 1 = next open
    # Trims and top-ups of stocks you keep are skipped when smaller than trade_band x
    # equity. 0 = rebalance exactly; 1.0 = never touch a holding you keep (the roadmap's
    # momentum rule: buy equal amounts, sell only when a stock drops out). New entries and
    # full exits always trade.
    trade_band: float = 0.0


@dataclass
class MarketData:
    """Aligned panels: index = trading dates, columns = symbols."""
    open: pd.DataFrame
    close: pd.DataFrame
    dividend: pd.DataFrame | None = None
    extra: dict = field(default_factory=dict)   # anything else the strategy needs
    last_trade: pd.Series | None = None         # symbol -> last date the stock traded

    def __post_init__(self):
        cols = self.close.columns
        idx = self.close.index
        self.open = self.open.reindex(index=idx, columns=cols)
        if self.dividend is None:
            self.dividend = pd.DataFrame(0.0, index=idx, columns=cols)
        self.dividend = self.dividend.reindex(index=idx, columns=cols).fillna(0.0)
        if self.last_trade is None:
            self.last_trade = self.close.apply(lambda c: c.last_valid_index())


class History:
    """What the strategy may see on decision day t: every panel cut at t."""

    def __init__(self, data: MarketData, i: int):
        self._d, self._i = data, i
        self.date = data.close.index[i]

    def __getattr__(self, name):
        d = object.__getattribute__(self, "_d")
        i = object.__getattribute__(self, "_i")
        if name in ("open", "close", "dividend"):
            return getattr(d, name).iloc[: i + 1]
        if name in d.extra:
            x = d.extra[name]
            return x.loc[: d.close.index[i]]
        raise AttributeError(name)


@dataclass
class Result:
    equity: pd.Series
    trades: pd.DataFrame
    targets: pd.DataFrame
    events: pd.DataFrame
    settings: Settings
    charges_total: float
    slippage_total: float
    dividends_total: float

    @property
    def returns(self) -> pd.Series:
        return self.equity.pct_change().dropna()

    def turnover(self) -> float:
        """Average yearly one-way turnover: sum of traded value / 2 / mean equity / years."""
        if self.trades.empty:
            return 0.0
        years = max((self.equity.index[-1] - self.equity.index[0]).days / 365.25, 1e-9)
        return float(self.trades["value"].abs().sum() / 2 / self.equity.mean() / years)


Strategy = Callable[[History, dict], dict]


def decision_dates(index: pd.DatetimeIndex, start, end, freq: str = "M") -> pd.DatetimeIndex:
    idx = index[(index >= pd.Timestamp(start)) & (index <= pd.Timestamp(end))]
    if freq == "M":
        return month_ends(idx)
    if freq == "W":
        s = pd.Series(idx, index=idx)
        return pd.DatetimeIndex(s.groupby(idx.to_period("W")).max().to_numpy())
    if freq == "D":
        return idx
    if freq == "SA":  # semi-annual, end of May and November (NSE momentum cut-offs)
        me = month_ends(idx)
        return me[me.month.isin([5, 11])]
    raise ValueError(freq)


def run(strategy: Strategy, data: MarketData, start, end, settings: Settings | None = None,
        freq: str = "M", decide_on: pd.DatetimeIndex | None = None) -> Result:
    """Simulate `strategy` from the first session on/after `start` to `end`.

    strategy(history, holdings_weights) -> {symbol: target_weight}; weights sum to <= 1.
    """
    st = settings or Settings()
    m = st.cost_multiplier
    dates = data.close.index
    sel = (dates >= pd.Timestamp(start)) & (dates <= pd.Timestamp(end))
    pos_idx = np.flatnonzero(sel)
    if len(pos_idx) == 0:
        raise ValueError("no trading days in range")
    syms = list(data.close.columns)
    col = {s: j for j, s in enumerate(syms)}
    O = data.open.to_numpy(dtype=float)
    C = data.close.to_numpy(dtype=float)
    Cf = data.close.ffill().to_numpy(dtype=float)
    D = data.dividend.to_numpy(dtype=float)
    last_trade = data.last_trade.reindex(syms)
    decide = set(decide_on if decide_on is not None else
                 decision_dates(dates, dates[pos_idx[0]], dates[pos_idx[-1]], freq))

    cash = st.capital
    shares: dict[str, float] = {}
    pending: dict | None = None
    exec_at = -1
    eq, trades, targets_log, events = [], [], [], []
    charges_total = slip_total = div_total = 0.0

    def value_at(i, use_open=False):
        v = cash
        for s, q in shares.items():
            j = col[s]
            p = O[i, j] if use_open and not np.isnan(O[i, j]) else Cf[i, j]
            v += q * (0.0 if np.isnan(p) else p)
        return v

    for i in pos_idx:
        d = dates[i]
        # 1. dividends to shares held at the previous close
        for s, q in shares.items():
            dv = D[i, col[s]]
            if dv:
                cash += q * dv
                div_total += q * dv
        # 2. delisted holdings: data has ended
        for s in list(shares):
            lt = last_trade.get(s)
            if lt is not None and pd.notna(lt) and d > lt:
                p = Cf[i, col[s]] * (1 + st.delist_return)
                cash += shares[s] * p
                events.append((d, s, "delisted", shares[s], p))
                del shares[s]
        # 3. execute yesterday's decision at today's open
        if pending is not None and i >= exec_at:
            equity_open = value_at(i, use_open=True)
            tgt_val = {s: w * equity_open for s, w in pending.items() if w > 0}
            # sells (including full exits)
            for s in list(shares):
                j = col[s]
                p = O[i, j]
                if np.isnan(p) or p <= 0:
                    continue
                want = tgt_val.get(s, 0.0) / p
                if st.integer_shares:
                    want = np.floor(want)
                q = shares[s] - want
                if q <= 1e-12 or q * p < st.min_trade_value:
                    continue
                if want > 0 and q * p < st.trade_band * equity_open:
                    continue  # a trim of a stock we keep: inside the band
                fill = p * (1 - st.slippage * m)
                value = q * fill
                ch = cost_model.order_charges("sell", value, st.broker, d).total * m
                if value <= ch:
                    continue  # nobody sells Rs 10 of stock to pay a Rs 15 DP fee
                cash += value - ch
                charges_total += ch
                slip_total += q * (p - fill)
                shares[s] -= q
                if shares[s] <= 1e-12:
                    del shares[s]
                trades.append((d, s, "sell", q, p, fill, -value, ch))
            # buys: top-ups inside the band are skipped; if cash is short, every buy is
            # scaled down by the same fraction ("buy equal amounts")
            need = []
            for s, v in tgt_val.items():
                j = col.get(s)
                if j is None:
                    continue
                p = O[i, j]
                if np.isnan(p) or p <= 0:
                    continue
                held = shares.get(s, 0.0)
                gap = v - held * p
                if gap <= max(st.min_trade_value, 1e-9):
                    continue
                if held > 0 and gap < st.trade_band * equity_open:
                    continue
                need.append((gap, s, p))
            total_gap = sum(g for g, _, _ in need)
            if total_gap > 0 and cash > 0:
                # One scale factor for every buy so that value + charges = cash when cash
                # is short (charges are nearly linear in value, so this converges fast).
                def spend(k):
                    return sum(g * k + cost_model.order_charges("buy", g * k, st.broker, d).total * m
                               for g, _, _ in need)
                scale = 1.0
                for _ in range(20):
                    tot = spend(scale)
                    if tot <= cash * (1 + 1e-12):
                        break
                    scale *= cash / tot
                for gap, s, p in sorted(need, reverse=True):
                    fill = p * (1 + st.slippage * m)
                    value = gap * scale
                    if st.integer_shares:
                        value = np.floor(value / fill) * fill
                    if value < max(st.min_trade_value, 1.0):
                        continue
                    ch = cost_model.order_charges("buy", value, st.broker, d).total * m
                    if value + ch > cash:  # rounding left us a few paise short
                        value = (cash - ch) / (1 + 1e-12)
                        if st.integer_shares:
                            value = np.floor(value / fill) * fill
                        if value < max(st.min_trade_value, 1.0):
                            continue
                        ch = cost_model.order_charges("buy", value, st.broker, d).total * m
                    q = value / fill
                    cash -= value + ch
                    charges_total += ch
                    slip_total += q * (fill - p)
                    shares[s] = shares.get(s, 0.0) + q
                    trades.append((d, s, "buy", q, p, fill, value, ch))
            pending = None
        # 4. mark to market at the close
        eq.append((d, value_at(i)))
        # 5. decide at the close
        if d in decide and i != pos_idx[-1] and (pending is None or i >= exec_at):
            ev = value_at(i)
            w_now = {s: q * Cf[i, col[s]] / ev for s, q in shares.items()} if ev > 0 else {}
            tgt = strategy(History(data, i), w_now) or {}
            tot = sum(max(w, 0) for w in tgt.values())
            if tot > 1 + 1e-9:
                tgt = {s: w / tot for s, w in tgt.items()}
            pending = {s: w for s, w in tgt.items() if s in col}
            exec_at = i + st.execution_lag
            for s, w in pending.items():
                targets_log.append((d, s, w))

    equity = pd.Series(dict(eq), name="equity")
    tr = pd.DataFrame(trades, columns=["date", "symbol", "side", "shares", "open", "fill",
                                       "value", "charges"])
    tg = pd.DataFrame(targets_log, columns=["date", "symbol", "weight"])
    evs = pd.DataFrame(events, columns=["date", "symbol", "event", "shares", "price"])
    return Result(equity, tr, tg, evs, st, charges_total, slip_total, div_total)


def equal_weight(symbols) -> dict:
    symbols = list(symbols)
    return {s: 1.0 / len(symbols) for s in symbols} if symbols else {}


def check_no_lookahead(signal: Callable[[History], pd.Series], data: MarketData,
                       sample_dates, tol: float = 1e-10) -> list:
    """Truncation test: a signal computed on data cut at t must equal the same signal's
    value for t computed on the full data. Returns the dates where they differ.

    A signal that reads tomorrow's price (for example close.shift(-1)) fails because the
    cut-off copy has no tomorrow.
    """
    bad = []
    full_i = len(data.close.index) - 1
    full = signal(History(data, full_i))
    for t in sample_dates:
        i = data.close.index.get_loc(pd.Timestamp(t))
        cut = signal(History(data, i))
        a = cut.loc[t] if isinstance(cut, pd.DataFrame) else cut
        b = full.loc[t] if isinstance(full, pd.DataFrame) else None
        if b is None:
            continue
        a, b = a.align(b)
        diff = (a.fillna(0) - b.fillna(0)).abs().max()
        if diff > tol or (a.isna() != b.isna()).any():
            bad.append(pd.Timestamp(t))
    return bad


def delay_test(strategy: Strategy, data: MarketData, start, end, settings: Settings | None = None,
               freq: str = "M", extra_lag: int = 1) -> dict:
    """Run once as normal and once trading `extra_lag` sessions later.

    An honest monthly strategy loses little from a one-day delay. A strategy that has
    tomorrow's price baked into one of its inputs (the leak a truncation test cannot see,
    because the leak happened before the data reached the strategy) loses most of its
    edge. Flag: delayed Sharpe below half the normal Sharpe while the normal Sharpe > 1.
    """
    from ..stats.metrics import sharpe
    st = settings or Settings()
    base = run(strategy, data, start, end, st, freq)
    lag = Settings(**{**st.__dict__, "execution_lag": st.execution_lag + extra_lag})
    slow = run(strategy, data, start, end, lag, freq)
    s0, s1 = sharpe(base.returns), sharpe(slow.returns)
    return {"sharpe": s0, "sharpe_delayed": s1,
            "suspicious": bool(s0 > 1 and s1 < s0 / 2)}


def too_good_to_be_true(result: Result) -> list[str]:
    """Roadmap: "When a result looks great, assume a bug until you have ruled it out."
    Returns the reasons to suspect a bug (empty list = nothing obvious)."""
    from ..stats.metrics import max_drawdown, sharpe
    r = result.returns
    why = []
    if sharpe(r) > 2.5:
        why.append(f"Sharpe {sharpe(r):.1f} above 2.5 for a daily-bar stock strategy")
    if len(r) > 250 and (r > 0).mean() > 0.65:
        why.append(f"{(r > 0).mean():.0%} of days positive")
    if len(r) > 500 and max_drawdown(result.equity) > -0.05:
        why.append("worst fall under 5% over 2+ years")
    return why
