"""NSE cash-market tick sizes (in force since 15 Apr 2025; NSE circular CMTR67133):

    below Rs 250       0.01
    250 - 1,000        0.05
    1,000 - 5,000      0.10
    5,000 - 10,000     0.50
    10,000 - 20,000    1.00
    above 20,000       5.00

NSE re-bands stocks periodically on past prices, so a stock near a boundary may sit in
the neighbouring band. Rounding to the COARSER of the two ticks is valid in either band.
"""
from __future__ import annotations

import math

BANDS = [(250, 0.01), (1_000, 0.05), (5_000, 0.10), (10_000, 0.50), (20_000, 1.00),
         (float("inf"), 5.00)]


def tick_for(price: float) -> float:
    for upper, tick in BANDS:
        if price < upper:
            return tick
    return BANDS[-1][1]


def safe_tick(price: float, margin: float = 0.10) -> float:
    """Coarsest tick of the bands within +/- margin of the price."""
    return max(tick_for(price * (1 - margin)), tick_for(price), tick_for(price * (1 + margin)))


def round_to_tick(price: float, side: str) -> float:
    """Buys round down (never pay more than planned), sells round up."""
    t = safe_tick(price)
    n = price / t
    n = math.floor(n + 1e-9) if side == "buy" else math.ceil(n - 1e-9)
    return round(n * t, 2)
