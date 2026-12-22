"""One-click Kite basket (Zerodha "offsite order execution").

The page this writes holds the session's orders. Opening it in your browser and pressing
a button sends the basket to Kite (kite.zerodha.com/connect/basket); Kite shows every
order filled in, and nothing is placed until you confirm there. No static IP is needed
because you place the orders yourself in Kite.

Needs an api_key from a Kite Connect app (developers.kite.trade). Zerodha's pages do not
say whether a free Personal app's key works for baskets; if Kite refuses it, use the
orders.csv the session also writes and place the orders by hand.

Kite allows at most 10 orders per basket, so sells and buys are separate baskets and a
longer list is split. Place the SELL basket first.
"""
from __future__ import annotations

import html
import json

import pandas as pd

KITE_BASKET_URL = "https://kite.zerodha.com/connect/basket"
MAX_PER_BASKET = 10


def kite_order(row, variety: str = "regular", tag: str = "arsenal") -> dict:
    return {
        "variety": variety,
        "exchange": "NSE",
        "tradingsymbol": row["tradingsymbol"],
        "transaction_type": row["side"].upper(),
        "order_type": "LIMIT",
        "product": "CNC",
        "quantity": int(row["qty"]),
        "price": float(row["limit_price"]),
        "validity": "DAY",
        "readonly": False,
        "tag": tag[:8],
    }


def baskets(orders: pd.DataFrame, variety: str = "regular") -> list[tuple[str, list[dict]]]:
    out = []
    for side in ("sell", "buy"):
        part = orders[orders["side"] == side]
        rows = [kite_order(r, variety) for _, r in part.iterrows()]
        for k in range(0, len(rows), MAX_PER_BASKET):
            chunk = rows[k:k + MAX_PER_BASKET]
            n = k // MAX_PER_BASKET + 1
            label = f"{side.upper()} basket" + (f" {n}" if len(rows) > MAX_PER_BASKET else "")
            out.append((label, chunk))
    return out


def basket_html(orders: pd.DataFrame, api_key: str, session: str, notes: list[str] = (),
                variety: str = "regular") -> str:
    """Self-contained page: a table of the orders and one button per basket."""
    if not api_key:
        raise ValueError("api_key is required (create a Kite Connect app)")
    parts = []
    for label, rows in baskets(orders, variety):
        payload = html.escape(json.dumps(rows), quote=True)
        lines = "".join(
            f"<tr><td>{html.escape(o['transaction_type'])}</td><td>{html.escape(o['tradingsymbol'])}</td>"
            f"<td class=n>{o['quantity']}</td><td class=n>{o['price']:.2f}</td>"
            f"<td class=n>{o['quantity'] * o['price']:,.0f}</td></tr>" for o in rows)
        parts.append(f"""
<section>
  <h2>{html.escape(label)}</h2>
  <table><tr><th>Side</th><th>Symbol</th><th>Qty</th><th>Limit</th><th>Value (Rs)</th></tr>{lines}</table>
  <form method="post" action="{KITE_BASKET_URL}" target="_blank">
    <input type="hidden" name="api_key" value="{html.escape(api_key, quote=True)}">
    <input type="hidden" name="data" value="{payload}">
    <button type="submit">Open {html.escape(label)} in Kite</button>
  </form>
</section>""")
    note_html = "".join(f"<li>{html.escape(n)}</li>" for n in notes)
    amo = ("<p><b>After-market orders (AMO):</b> placed tonight, they go to the exchange at "
           "tomorrow's open.</p>" if variety == "amo" else "")
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Arsenal session {html.escape(session)}</title>
<style>
 body {{ font: 15px/1.45 system-ui, sans-serif; max-width: 760px; margin: 2rem auto; padding: 0 1rem; color: #1d1d1f; }}
 h1 {{ font-size: 1.4rem; }} h2 {{ font-size: 1.1rem; margin-top: 1.6rem; }}
 table {{ border-collapse: collapse; width: 100%; margin: .5rem 0 .8rem; }}
 th, td {{ border-bottom: 1px solid #ddd; padding: .35rem .5rem; text-align: left; }}
 td.n, th:nth-child(n+3) {{ text-align: right; }}
 button {{ font-size: 1rem; padding: .55rem 1rem; border-radius: 6px; border: 1px solid #387ed1;
          background: #387ed1; color: #fff; cursor: pointer; }}
 .warn {{ background: #fff7e0; border-left: 4px solid #e0a400; padding: .6rem .8rem; }}
</style></head>
<body>
<h1>Arsenal monthly session {html.escape(session)}</h1>
<p class="warn">Place the SELL basket first. Check every order in Kite before confirming:
limit orders, CNC (delivery), NSE. Nothing is placed until you confirm in Kite.</p>
{amo}
<ul>{note_html}</ul>
{''.join(parts) if parts else '<p>No orders this month.</p>'}
</body></html>
"""
