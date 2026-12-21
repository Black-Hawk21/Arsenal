"""Monthly session: print the buy/sell list and run the limit checks.

    python scripts/make_order_list.py --date 2022-12-30 --cash 25000
    python scripts/make_order_list.py --date 2022-12-30 --holdings my_holdings.csv --cash 3200

holdings CSV: symbol,qty (whole shares you hold now). --peak is your highest equity so
far (for the fall-from-peak stop). Add --log paper|live to write the planned orders to
data/trade_record.db; after placing them, record fills with arsenal.trading.record.log_fill.

From phase 4 on, the date will be after the hold-out start; pass --live to allow that
(the read is logged). Until then, use in-sample dates to practise.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

from arsenal.data import store, universe  # noqa: E402
from arsenal.strategy import momentum as mom  # noqa: E402
from arsenal.trading import limits, orders, record  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    ap.add_argument("--cash", type=float, required=True)
    ap.add_argument("--holdings", default=None)
    ap.add_argument("--peak", type=float, default=None)
    ap.add_argument("--n-hold", type=int, default=10)
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--log", choices=["paper", "live"], default=None)
    a = ap.parse_args()
    reason = "live/paper monthly session order list" if a.live else None
    d = pd.Timestamp(a.date)
    start = (d - pd.Timedelta(days=600)).strftime("%Y-%m-%d")
    uni = universe.build_monthly_universe((d - pd.Timedelta(days=40)).strftime("%Y-%m-%d"),
                                          a.date, unlock_holdout=reason)
    members = universe.members_on(uni, d)
    close = store.load_panel("close", start, a.date, symbols=members, unlock_holdout=reason)
    hold = {}
    if a.holdings:
        h = pd.read_csv(a.holdings)
        hold = dict(zip(h["symbol"], h["qty"].astype(int)))
        extra = [s for s in hold if s not in close.columns]
        if extra:
            close = close.join(store.load_panel("close", start, a.date, symbols=extra,
                                                unlock_holdout=reason))
    p = mom.MomentumParams(n_hold=a.n_hold)
    o, sc = orders.order_list(close, members, hold, a.cash, p)
    last = close.iloc[-1]
    equity = a.cash + sum(q * last.get(s, 0) for s, q in hold.items())
    lim = limits.Limits(n_hold=a.n_hold, max_position_frac=1 / a.n_hold)
    v = limits.check_orders(o, last_price=last.to_dict(), universe=set(members),
                            signal_list=set(sc.index[: lim.n_hold * 3]), equity=equity,
                            cash=a.cash, peak_equity=a.peak or equity,
                            held_value={s: q * last.get(s, 0) for s, q in hold.items()}, lim=lim)
    print(f"Session {d.date()}  data through {close.index[-1].date()}  equity Rs {equity:,.0f}")
    print("\nTop 15 by momentum score:")
    print(sc.head(15).round(3).to_string())
    print("\nOrders (limit orders, place by hand):")
    print(o.to_string(index=False) if len(o) else "  none")
    print("\nLimit checks:", "PASS" if not v else "")
    for x in v:
        print("  BLOCKED", x)
    if a.log and len(o) and not v:
        ids = record.log_planned(str(d.date()), o, last.to_dict(), mode=a.log)
        print(f"\nlogged as orders {ids} in the trade record")


if __name__ == "__main__":
    main()
