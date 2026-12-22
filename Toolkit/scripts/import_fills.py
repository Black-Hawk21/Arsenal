"""After a session: record what was actually filled, check costs, reconcile holdings.

    python scripts/import_fills.py --session 2027-04-30 --tradebook tradebook.csv \
        [--charges 41.20] [--holdings-before old.csv] [--holdings-after new.csv]

  --tradebook        Console > Reports > Tradebook > download (CSV)
  --charges          total charges on the contract note(s) for these trades (optional;
                     the model's charges are used where missing)
  --holdings-before  the holdings file you gave the session
  --holdings-after   a fresh holdings download, to check the broker agrees
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

from arsenal.live import zerodha  # noqa: E402
from arsenal.live.session import open_lookup  # noqa: E402
from arsenal.trading import record  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--session", required=True)
    ap.add_argument("--tradebook", required=True)
    ap.add_argument("--charges", type=float, default=None)
    ap.add_argument("--holdings-before", default=None)
    ap.add_argument("--holdings-after", default=None)
    a = ap.parse_args()
    fills = zerodha.read_tradebook(a.tradebook)
    m = record.import_fills(a.session, fills, charges_total=a.charges)
    print("Matched against the plan:")
    print(m.to_string(index=False))
    rep = record.shortfall_report(open_lookup=open_lookup)
    rep = rep[rep["session"] == a.session]
    if len(rep):
        print("\nCosts against what the backtest assumed (charges + 0.10% slippage from the open):")
        cols = ["symbol", "side", "filled_qty", "decision_price", "open_price", "fill_price",
                "slippage_vs_open_pct", "actual_rs", "backtest_assumed_rs", "within_assumption"]
        print(rep[cols].round(4).to_string(index=False))
        if rep["open_price"].isna().any():
            print("\nSome opens are missing: run scripts/update_data.py after the trade day, "
                  "then run this again.")
        known = rep[rep["open_price"].notna()]
        if len(known):
            print(f"\nTotal: actual Rs {known.actual_rs.sum():,.2f} vs assumed Rs "
                  f"{known.backtest_assumed_rs.sum():,.2f}")
    if a.holdings_before and a.holdings_after:
        before = zerodha.read_holdings(a.holdings_before)
        after = zerodha.read_holdings(a.holdings_after)
        f = fills[pd.to_datetime(fills["trade_date"]) >= pd.Timestamp(a.session)]
        diff = record.reconcile(record.expected_holdings(before, f), after)
        print("\nReconciliation:", "broker matches" if diff.empty else "")
        if len(diff):
            print(diff.to_string(index=False))
            sys.exit(3)


if __name__ == "__main__":
    main()
