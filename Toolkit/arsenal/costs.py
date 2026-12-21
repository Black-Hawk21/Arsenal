"""Indian equity-delivery charges (roadmap: "every charge in the cost table, plus slippage").

Rates checked against zerodha.com/charges and groww.in/pricing on 21 Dec 2026:
  STT                 0.1% of value, buy and sell
  NSE transaction     0.00307% of value, buy and sell (includes the IPFT levy)
  SEBI fee            Rs 10 per crore = 0.0001%, buy and sell
  Stamp duty          0.015% of value, buy only
  GST                 18% of (brokerage + transaction + SEBI)
  Brokerage           Zerodha: 0. Groww: 0.1% per order, min Rs 5, max Rs 20 (+ GST)
  DP charge (sell)    Zerodha: Rs 15.34 per stock per day, GST included
                      Groww: Rs 20 + 18% GST = Rs 23.60 per stock per day
These reproduce the roadmap's round-trip table to the rupee (tests/test_costs.py).

When rates change, add a new Schedule with its start date to SCHEDULES; old trades keep
the old rates. Backtests that use dates before the first schedule get the first
schedule's rates, i.e. today's costs applied to history, which is what you will pay.
Slippage is separate: see backtest.engine (default 0.10% per side).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd


@dataclass(frozen=True)
class Broker:
    name: str
    brokerage_pct: float = 0.0       # of order value
    brokerage_min: float = 0.0       # Rs per executed order
    brokerage_max: float = float("inf")
    dp_fee: float = 0.0              # Rs per stock sold per day, GST included


@dataclass(frozen=True)
class Schedule:
    start: str
    stt: float = 0.001
    exchange_txn: float = 0.0000307
    sebi: float = 0.000001
    stamp_buy: float = 0.00015
    gst: float = 0.18
    brokers: dict = field(default_factory=dict)


ZERODHA = Broker("zerodha", dp_fee=15.34)
GROWW = Broker("groww", brokerage_pct=0.001, brokerage_min=5.0, brokerage_max=20.0,
               dp_fee=20.0 * 1.18)

SCHEDULES = [Schedule(start="2026-04-01", brokers={"zerodha": ZERODHA, "groww": GROWW})]


def schedule_for(date=None) -> Schedule:
    if date is None:
        return SCHEDULES[-1]
    d = pd.Timestamp(date)
    best = SCHEDULES[0]
    for s in SCHEDULES:
        if pd.Timestamp(s.start) <= d:
            best = s
    return best


@dataclass
class Charges:
    brokerage: float = 0.0
    stt: float = 0.0
    exchange_txn: float = 0.0
    sebi: float = 0.0
    stamp: float = 0.0
    gst: float = 0.0
    dp: float = 0.0

    @property
    def total(self) -> float:
        return (self.brokerage + self.stt + self.exchange_txn + self.sebi + self.stamp
                + self.gst + self.dp)

    def __add__(self, o: "Charges") -> "Charges":
        return Charges(*(getattr(self, f) + getattr(o, f) for f in
                         ("brokerage", "stt", "exchange_txn", "sebi", "stamp", "gst", "dp")))


def order_charges(side: str, value: float, broker: str = "zerodha", date=None,
                  dp: bool | None = None) -> Charges:
    """Charges for ONE executed delivery order of `value` rupees.

    side: "buy" or "sell". dp: charge the DP fee (default: yes on a sell). The DP fee is
    per stock per day, so if you sell one stock in two orders on the same day pass
    dp=False for the second.
    """
    side = side.lower()
    if side not in ("buy", "sell"):
        raise ValueError("side must be 'buy' or 'sell'")
    if value <= 0:
        return Charges()
    s = schedule_for(date)
    b = s.brokers[broker]
    brokerage = min(max(value * b.brokerage_pct, b.brokerage_min), b.brokerage_max) \
        if b.brokerage_pct or b.brokerage_min else 0.0
    c = Charges(
        brokerage=brokerage,
        stt=value * s.stt,
        exchange_txn=value * s.exchange_txn,
        sebi=value * s.sebi,
        stamp=value * s.stamp_buy if side == "buy" else 0.0,
    )
    c.gst = s.gst * (c.brokerage + c.exchange_txn + c.sebi)
    if (dp if dp is not None else side == "sell"):
        c.dp = b.dp_fee
    return c


def round_trip(value: float, broker: str = "zerodha", sell_value: float | None = None,
               date=None) -> float:
    """Total charges to buy `value` and later sell `sell_value` (default: same value)."""
    sv = value if sell_value is None else sell_value
    return (order_charges("buy", value, broker, date) + order_charges("sell", sv, broker, date)).total
