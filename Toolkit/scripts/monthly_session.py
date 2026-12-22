"""Monthly trading session (Zerodha, one-click Kite baskets).

After market close on your session day:
    python scripts/update_data.py --eod2 <path to eod2>       # 1. fresh data
    python scripts/monthly_session.py --holdings holdings.csv --cash 3150   # 2. orders

  --holdings  Kite > Holdings > download (CSV), or Console holdings. Omit on day one.
  --cash      cash available in Zerodha for equity (Kite > Funds)
  --deposit   money added (+) or withdrawn (-) since the last session
  --kite      read holdings and cash through the free Kite Connect Personal API instead
              (needs KITE_API_SECRET in the environment and a daily login)
  --paper     practise: everything is written but marked paper

Then open sessions/<date>/basket.html, press SELL, confirm in Kite, then BUY.
Next day: python scripts/import_fills.py --session <date> --tradebook tradebook.csv
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import warnings  # noqa: E402
warnings.filterwarnings("ignore", category=RuntimeWarning)

from arsenal.live import session, zerodha  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--holdings", default=None)
    ap.add_argument("--cash", type=float, default=None)
    ap.add_argument("--deposit", type=float, default=0.0)
    ap.add_argument("--kite", action="store_true")
    ap.add_argument("--paper", action="store_true")
    a = ap.parse_args()
    st = session.LiveSettings.load()
    if a.kite:
        r = zerodha.KiteReader(st.kite_api_key, os.environ.get("KITE_API_SECRET"))
        try:
            holdings, cash = r.holdings(), r.cash()
        except Exception:
            print("Log in first:", r.login_url())
            tok = input("Paste the request_token from the address bar after login: ").strip()
            r.start_session(tok)
            holdings, cash = r.holdings(), r.cash()
    else:
        if a.cash is None:
            sys.exit("--cash is required (or use --kite)")
        holdings = zerodha.read_holdings(a.holdings) if a.holdings else {}
        cash = a.cash
    res = session.run(holdings, cash, mode="paper" if a.paper else "live", deposits=a.deposit,
                      settings=st)
    print((res.out_dir / "session.md").read_text())
    print(f"Files: {res.out_dir}")
    if res.blocked:
        sys.exit(2)


if __name__ == "__main__":
    main()
