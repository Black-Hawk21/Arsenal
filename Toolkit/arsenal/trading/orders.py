"""Buy and sell list for a monthly session (roadmap: "ranks stocks and prints what to
change"). Phase 4: the script prints, you place limit orders by hand.

Rules applied, in order:
  1. Sell anything held that is out of the universe or ranked below exit_rank.
  2. Keep the rest untouched (no trims, no top-ups).
  3. Fill empty slots from the top of the ranking, skipping any stock whose one share
     costs more than the position size (roadmap: "take the next stock in the ranking").
  4. Split available cash equally across the new buys, whole shares only.
  5. Limit prices: buys at last close + offset, sells at last close - offset (default
     0.5%, inside the roadmap's 1% limit).
"""
from __future__ import annotations

import math

import pandas as pd

from .. import costs as cost_model
from ..strategy import momentum as mom


def ranking(close: pd.DataFrame, members: list[str], p: mom.MomentumParams) -> pd.Series:
    c = close[[s for s in members if s in close.columns]]
    return mom.normalised_score(c, p).iloc[-1].dropna().sort_values(ascending=False)


def order_list(close: pd.DataFrame, members: list[str], holdings: dict[str, int], cash: float,
               p: mom.MomentumParams = mom.MomentumParams(), offset: float = 0.005,
               broker: str = "zerodha") -> tuple[pd.DataFrame, pd.Series]:
    """holdings: symbol -> whole shares you hold now. Returns (orders, ranking)."""
    sc = ranking(close, members, p)
    rank = {s: i + 1 for i, s in enumerate(sc.index)}
    last = close.iloc[-1]
    equity = cash + sum(q * last.get(s, 0.0) for s, q in holdings.items())
    pos_size = equity / p.n_hold
    rows = []
    keep = []
    for s, q in holdings.items():
        if q <= 0:
            continue
        r = rank.get(s)
        if r is None or r > p.exit_rank:
            px = round(last[s] * (1 - offset), 2)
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
        for s in picks:
            px = round(last[s] * (1 + offset), 2)
            # whole shares whose value plus buy charges fits in the per-stock budget
            q = math.floor(per / px)
            while q > 0 and q * px + cost_model.order_charges("buy", q * px, broker).total > per:
                q -= 1
            if q > 0:
                rows.append({"symbol": s, "side": "buy", "qty": q, "limit_price": px,
                             "rank": rank[s], "reason": f"rank {rank[s]}, new entry"})
    return pd.DataFrame(rows, columns=["symbol", "side", "qty", "limit_price", "rank", "reason"]), sc
