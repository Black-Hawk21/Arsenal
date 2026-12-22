"""Buy and sell list for a monthly session (roadmap: "ranks stocks and prints what to
change"). Phase 4: the script prints, you place limit orders by hand.

Rules applied, in order:
  1. Sell anything held that is out of the universe or ranked below exit_rank.
  2. Keep the rest untouched (no trims, no top-ups).
  3. Fill empty slots from the top of the ranking, skipping any stock whose one share
     costs more than the position size (roadmap: "take the next stock in the ranking").
  4. Split available cash equally across the new buys, whole shares only; then spend
     what whole shares left idle one share at a time in rank order, never above
     1/n_hold + 2% of equity in one stock (the limits table's size cap).
  5. Limit prices: buys at last close + offset, sells at last close - offset (default
     0.5%, inside the roadmap's 1% limit), rounded to NSE's tick size.
  6. tradingsymbol: Kite's name for the stock; trade-to-trade (BE series) stocks carry a
     "-BE" suffix in Kite.
"""
from __future__ import annotations

import math

import pandas as pd

from .. import costs as cost_model
from ..live.ticks import round_to_tick
from ..strategy import momentum as mom


def ranking(close: pd.DataFrame, members: list[str], p: mom.MomentumParams) -> pd.Series:
    c = close[[s for s in members if s in close.columns]]
    return mom.normalised_score(c, p).iloc[-1].dropna().sort_values(ascending=False)


def order_list(close: pd.DataFrame, members: list[str], holdings: dict[str, int], cash: float,
               p: mom.MomentumParams = mom.MomentumParams(), offset: float = 0.005,
               broker: str = "zerodha", series: dict | None = None,
               top_up_leftover: bool = True, max_position_frac: float | None = None
               ) -> tuple[pd.DataFrame, pd.Series]:
    """holdings: symbol -> whole shares you hold now. series: symbol -> latest series code
    (1 = BE). Returns (orders, ranking)."""
    sc = ranking(close, members, p)
    rank = {s: i + 1 for i, s in enumerate(sc.index)}
    last = close.iloc[-1]
    equity = cash + sum(q * last.get(s, 0.0) for s, q in holdings.items())
    pos_size = equity / p.n_hold
    max_position_frac = max_position_frac or (1 / p.n_hold + 0.02)
    rows = []
    keep = []
    for s, q in holdings.items():
        if q <= 0:
            continue
        r = rank.get(s)
        if r is None or r > p.exit_rank:
            px = round_to_tick(last[s] * (1 - offset), "sell")
            rows.append({"symbol": s, "side": "sell", "qty": int(q), "limit_price": px,
                         "rank": r, "reason": "out of universe" if r is None else f"rank {r} > {p.exit_rank}"})
        else:
            keep.append(s)
    cash_after = cash + sum(o["qty"] * o["limit_price"] for o in rows)
    cash_after -= sum(cost_model.order_charges("sell", o["qty"] * o["limit_price"], broker).total
                      for o in rows)
    slots = p.n_hold - len(keep)
    picks = []
    for s in sc.index:
        if len(picks) >= slots:
            break
        if s in keep:
            continue
        if last[s] > pos_size:
            continue  # one share costs more than a position
        picks.append(s)
    if picks:
        per = cash_after / len(picks)
        buys = {}
        for s in picks:
            px = round_to_tick(last[s] * (1 + offset), "buy")
            # whole shares whose value plus buy charges fits in the per-stock budget
            q = math.floor(per / px)
            while q > 0 and q * px + cost_model.order_charges("buy", q * px, broker).total > per:
                q -= 1
            buys[s] = [q, px]

        def spend():
            return sum(q * px + cost_model.order_charges("buy", q * px, broker).total
                       for q, px in buys.values() if q > 0)

        # Whole shares leave cash idle. Spend it one share at a time in rank order, never
        # taking a position above max_position_frac of equity (the limits table's cap).
        if top_up_leftover:
            cap = equity * max_position_frac
            changed = True
            while changed:
                changed = False
                for s in picks:
                    q, px = buys[s]
                    if (q + 1) * px <= cap and spend() - (q * px) + (q + 1) * px * 1.0013 <= cash_after:
                        buys[s][0] += 1
                        changed = True
        for s in picks:
            q, px = buys[s]
            if q > 0:
                rows.append({"symbol": s, "side": "buy", "qty": q, "limit_price": px,
                             "rank": rank[s], "reason": f"rank {rank[s]}, new entry"})
    o = pd.DataFrame(rows, columns=["symbol", "side", "qty", "limit_price", "rank", "reason"])
    series = series or {}
    o.insert(1, "tradingsymbol", [f"{x}-BE" if series.get(x) == 1 else x for x in o["symbol"]])
    return o, sc
