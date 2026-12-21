"""The roadmap's "Limits that protect your money", in code.

Check them before every monthly session (phase 4) and in code before every order
(phase 6). Every number is a starting value for YOU to set in your strategy note; they
are not market rules. Edit Limits, not the checks.

Each check returns a list of Violation; an empty list means the order list may go out.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from .. import config

KILL_SWITCH = config.DATA_DIR / "KILL"   # create this file and nothing trades


@dataclass(frozen=True)
class Limits:
    money_cap: float = 25_000.0          # money you put in (see top_up_allowed)
    n_hold: int = 10
    max_position_frac: float = 0.10      # 20% with five stocks, 10% with ten
    position_tolerance: float = 0.02     # a buy may go up to max_position_frac + this
    max_limit_offset: float = 0.01       # limit price within 1% of the last price
    worst_backtest_fall: float = 0.46    # from your strategy note (see reports)
    stop_multiple: float = 1.5           # stop buying at 1.5 x the worst fall
    max_orders_per_day: int = 10         # phase 6
    max_daily_jump: float = 0.20         # data check: unexplained move above 20%

    @property
    def stop_level(self) -> float:
        return min(self.stop_multiple * self.worst_backtest_fall, 0.95)


@dataclass
class Violation:
    rule: str
    symbol: str | None
    detail: str

    def __str__(self):
        return f"[{self.rule}] {self.symbol or ''} {self.detail}".strip()


def check_orders(orders: pd.DataFrame, *, last_price: dict, universe: set, signal_list: set,
                 equity: float, cash: float, peak_equity: float, held_value: dict,
                 lim: Limits = Limits(), today_order_count: int = 0) -> list[Violation]:
    """orders: columns symbol, side ('buy'/'sell'), qty, limit_price."""
    v: list[Violation] = []
    if KILL_SWITCH.exists():
        v.append(Violation("kill switch", None, f"{KILL_SWITCH} exists: nothing trades"))
    if (orders["limit_price"].isna()).any():
        v.append(Violation("limit orders only", None, "every order needs a limit price"))
    if len(orders) + today_order_count > lim.max_orders_per_day:
        v.append(Violation("orders per day", None,
                           f"{len(orders) + today_order_count} > {lim.max_orders_per_day}"))
    fall = 1 - equity / peak_equity if peak_equity > 0 else 0.0
    buys = orders[orders["side"] == "buy"]
    if fall >= lim.stop_level and len(buys):
        v.append(Violation("fall from peak", None,
                           f"down {fall:.0%} from peak, stop level {lim.stop_level:.0%}: "
                           "no buying, review for a month"))
    buy_total = (buys["qty"] * buys["limit_price"].astype(float)).sum()
    sell_total = (orders[orders["side"] == "sell"]["qty"] *
                  orders[orders["side"] == "sell"]["limit_price"]).sum()
    if buy_total > cash + sell_total + 1e-6:
        v.append(Violation("no margin", None,
                           f"buys Rs {buy_total:,.0f} > cash Rs {cash:,.0f} + sells Rs {sell_total:,.0f}"))
    pos_size = equity * lim.max_position_frac
    for _, o in orders.iterrows():
        if pd.isna(o["limit_price"]):
            continue  # already reported under "limit orders only"
        s, lp, q = o["symbol"], float(o["limit_price"]), float(o["qty"])
        last = last_price.get(s)
        if q <= 0 or q != int(q):
            v.append(Violation("whole shares", s, f"quantity {q}"))
        if last is None or pd.isna(last):
            v.append(Violation("price check", s, "no last price"))
            continue
        if abs(lp / last - 1) > lim.max_limit_offset + 1e-12:
            v.append(Violation("order price", s,
                               f"limit {lp:.2f} is {lp / last - 1:+.2%} from last {last:.2f}"))
        if o["side"] == "buy":
            if s not in signal_list:
                v.append(Violation("no tips", s, "not on the script's list"))
            if s not in universe:
                v.append(Violation("which stocks", s, "not in the 200 most traded"))
            if last > pos_size:
                v.append(Violation("share price", s,
                                   f"one share Rs {last:,.0f} > position size Rs {pos_size:,.0f}"))
            after = held_value.get(s, 0.0) + q * lp
            if after > equity * (lim.max_position_frac + lim.position_tolerance):
                v.append(Violation("size of one stock", s,
                                   f"Rs {after:,.0f} = {after / equity:.0%} of equity"))
    return v


def top_up_allowed(equity: float, peak_equity: float) -> bool:
    """Roadmap: 'never top up after a loss'. Adding money is allowed only at a new peak."""
    return equity >= peak_equity


def check_data(close_today: pd.Series, close_prev: pd.Series, expected_date, data_date,
               known_actions: set = frozenset(), lim: Limits = Limits()) -> list[Violation]:
    """Phase 6 data check: today's data present, no unexplained jump above 20%.
    known_actions: symbols with a split/bonus/demerger today (explained jumps)."""
    v = []
    if pd.Timestamp(data_date) < pd.Timestamp(expected_date):
        v.append(Violation("data check", None,
                           f"latest data {pd.Timestamp(data_date).date()}, expected "
                           f"{pd.Timestamp(expected_date).date()}: no trading today"))
    r = (close_today / close_prev - 1).dropna()
    for s, x in r[r.abs() > lim.max_daily_jump].items():
        if s not in known_actions:
            v.append(Violation("data check", s, f"unexplained move {x:+.1%}: no trading today"))
    return v
