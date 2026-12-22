"""Trade record (roadmap phase 4: "Log every order: planned price, actual price, charges
and reason"; tracker study plan phase 7: "log decision price, order price and fill price
for every order").

Implementation shortfall (Perold 1988, paper 153, not in the repo yet): the gap between
the price when you decided (the close the list was made from) and what you got, plus
charges. Measured costs must come in at or below what the backtest assumed.
"""
from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path

import pandas as pd

from .. import config
from .. import costs as cost_model

SCHEMA = """
CREATE TABLE IF NOT EXISTS equity(
    date TEXT, equity REAL, cash REAL, holdings_value REAL, deposits REAL DEFAULT 0,
    source TEXT, note TEXT);
CREATE TABLE IF NOT EXISTS orders(
    id INTEGER PRIMARY KEY AUTOINCREMENT, session TEXT, mode TEXT, symbol TEXT, side TEXT,
    qty INTEGER, decision_price REAL, limit_price REAL, fill_price REAL, filled_qty INTEGER,
    charges_actual REAL, broker_order_id TEXT, reason TEXT, notes TEXT, logged_at TEXT,
    fill_date TEXT);
"""


def _con(path: Path | None = None):
    p = Path(path or config.TRADE_RECORD_PATH)
    p.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(p))
    con.executescript(SCHEMA)
    cols = [r[1] for r in con.execute("PRAGMA table_info(orders)")]
    if "fill_date" not in cols:  # databases made by the first version
        con.execute("ALTER TABLE orders ADD COLUMN fill_date TEXT")
    return con


def log_planned(session: str, orders: pd.DataFrame, decision_prices: dict, mode: str = "paper",
                path: Path | None = None) -> list[int]:
    """Write the planned orders (mode 'paper' or 'live') before placing them."""
    con = _con(path)
    ids = []
    for _, o in orders.iterrows():
        cur = con.execute(
            "INSERT INTO orders(session, mode, symbol, side, qty, decision_price, limit_price,"
            " reason, logged_at) VALUES (?,?,?,?,?,?,?,?,?)",
            (session, mode, o["symbol"], o["side"], int(o["qty"]),
             float(decision_prices[o["symbol"]]), float(o["limit_price"]), o.get("reason", ""),
             datetime.now().isoformat(timespec="seconds")))
        ids.append(cur.lastrowid)
    con.commit()
    con.close()
    return ids


def log_fill(order_id: int, fill_price: float, filled_qty: int, charges_actual: float | None = None,
             broker_order_id: str = "", notes: str = "", path: Path | None = None,
             fill_date: str | None = None) -> None:
    """After the order: what you actually got. charges_actual from the contract note."""
    con = _con(path)
    con.execute("UPDATE orders SET fill_price=?, filled_qty=?, charges_actual=?, broker_order_id=?,"
                " notes=?, fill_date=? WHERE id=?",
                (fill_price, filled_qty, charges_actual, broker_order_id, notes,
                 str(fill_date) if fill_date else None, order_id))
    con.commit()
    con.close()


def orders(path: Path | None = None) -> pd.DataFrame:
    con = _con(path)
    df = pd.read_sql_query("SELECT * FROM orders ORDER BY id", con)
    con.close()
    return df


def shortfall_report(path: Path | None = None, broker: str = "zerodha",
                     assumed_slippage: float = 0.001, open_lookup=None) -> pd.DataFrame:
    """Per filled order, two views:

    * vs the decision close (Perold's implementation shortfall): includes the overnight
      move between your decision and the next open, which the backtest has too
    * vs that day's open (when `open_lookup(symbol, date) -> price` can find it): the
      slippage the backtest ASSUMED (0.10% by default). within_assumption compares
      charges + this slippage with the backtest's charges + assumed slippage.
    """
    df = orders(path)
    df = df[df["fill_price"].notna() & (df["filled_qty"] > 0)].copy()
    if df.empty:
        return df
    sign = df["side"].map({"buy": 1, "sell": -1})
    value = df["fill_price"] * df["filled_qty"]
    df["price_shortfall_rs"] = sign * (df["fill_price"] - df["decision_price"]) * df["filled_qty"]
    df["price_shortfall_pct"] = sign * (df["fill_price"] / df["decision_price"] - 1)
    df["charges_model"] = [cost_model.order_charges(s, v, broker).total
                           for s, v in zip(df["side"], value)]
    df["charges_gap_rs"] = df["charges_actual"] - df["charges_model"]
    if open_lookup is not None:
        df["open_price"] = [open_lookup(s, d) if d else None
                            for s, d in zip(df["symbol"], df["fill_date"])]
    else:
        df["open_price"] = None
    df["open_price"] = pd.to_numeric(df["open_price"], errors="coerce")
    df["slippage_vs_open_pct"] = sign * (df["fill_price"] / df["open_price"] - 1)
    slip_rs = sign * (df["fill_price"] - df["open_price"]) * df["filled_qty"]
    charges = df["charges_actual"].fillna(df["charges_model"])
    df["backtest_assumed_rs"] = value * assumed_slippage + df["charges_model"]
    df["actual_rs"] = slip_rs + charges
    df["within_assumption"] = (df["actual_rs"] <= df["backtest_assumed_rs"]).where(
        df["open_price"].notna())
    return df[["session", "mode", "symbol", "side", "filled_qty", "fill_date", "decision_price",
               "open_price", "fill_price", "price_shortfall_pct", "price_shortfall_rs",
               "slippage_vs_open_pct",
               "charges_actual", "charges_model", "charges_gap_rs", "backtest_assumed_rs",
               "actual_rs", "within_assumption"]]


# ------------------------------------------------------------------ equity and fills

def log_equity(day: str, equity: float, cash: float, holdings_value: float,
               deposits: float = 0.0, source: str = "session", note: str = "",
               path: Path | None = None) -> None:
    """One snapshot per session. `deposits`: money added or withdrawn (negative) since the
    last snapshot, so the fall-from-peak and return figures are not fooled by it."""
    con = _con(path)
    con.execute("INSERT INTO equity VALUES (?,?,?,?,?,?,?)",
                (day, equity, cash, holdings_value, deposits, source, note))
    con.commit()
    con.close()


def equity_history(path: Path | None = None, source: str | None = None) -> pd.DataFrame:
    """Snapshots, oldest first. source='live' or 'paper' keeps the two accounts apart."""
    con = _con(path)
    q = "SELECT * FROM equity" + (" WHERE source = ?" if source else "") + " ORDER BY date"
    df = pd.read_sql_query(q, con, params=(source,) if source else None)
    con.close()
    if df.empty:
        return df
    df["date"] = pd.to_datetime(df["date"])
    # performance index: strips out deposits and withdrawals
    idx, prev = [], None
    for e, dep in zip(df["equity"], df["deposits"].fillna(0)):
        if prev is None:
            idx.append(1.0)
        else:
            base = prev[1] + dep
            idx.append(idx[-1] * (e / base if base > 0 else 1.0))
        prev = (idx[-1], e)
    df["index"] = idx
    return df


def peak_and_fall(path: Path | None = None, source: str | None = None) -> tuple[float, float]:
    """(peak of the performance index, current fall from it as a fraction)."""
    h = equity_history(path, source)
    if h.empty:
        return 1.0, 0.0
    peak = h["index"].cummax().iloc[-1]
    return float(peak), float(1 - h["index"].iloc[-1] / peak)


def import_fills(session: str, fills: pd.DataFrame, path: Path | None = None,
                 charges_total: float | None = None) -> pd.DataFrame:
    """Match tradebook fills (zerodha.read_tradebook) to the session's planned orders.

    A fill matches a planned order with the same symbol and side, traded on or after the
    session date. `charges_total` (from the contract note) is split over the fills by
    value. Returns what was matched and anything left over on either side."""
    con = _con(path)
    planned = pd.read_sql_query("SELECT * FROM orders WHERE session = ? AND fill_price IS NULL",
                                con, params=(session,))
    con.close()
    f = fills[pd.to_datetime(fills["trade_date"]) >= pd.Timestamp(session)].copy()
    total_value = f["value"].sum()
    rows = []
    for _, o in planned.iterrows():
        m = f[(f["symbol"] == o["symbol"]) & (f["side"] == o["side"])]
        if m.empty:
            rows.append((o["id"], o["symbol"], o["side"], o["qty"], 0, None, "not filled"))
            continue
        qty, value = m["qty"].sum(), m["value"].sum()
        ch = charges_total * value / total_value if charges_total and total_value else None
        log_fill(int(o["id"]), value / qty, int(qty), ch, path=path,
                 fill_date=str(min(m["trade_date"])))
        status = "filled" if qty == o["qty"] else f"partly filled ({int(qty)} of {o['qty']})"
        rows.append((o["id"], o["symbol"], o["side"], o["qty"], int(qty), value / qty, status))
        f = f.drop(m.index)
    for _, x in f.iterrows():
        rows.append((None, x["symbol"], x["side"], None, int(x["qty"]), x["vwap"],
                     "NOT PLANNED: a trade the script did not ask for"))
    return pd.DataFrame(rows, columns=["order_id", "symbol", "side", "planned_qty", "filled_qty",
                                       "fill_price", "status"])


def expected_holdings(before: dict[str, int], fills: pd.DataFrame) -> dict[str, int]:
    out = dict(before)
    for _, x in fills.iterrows():
        q = int(x["qty"]) * (1 if x["side"] == "buy" else -1)
        out[x["symbol"]] = out.get(x["symbol"], 0) + q
    return {s: q for s, q in out.items() if q != 0}


def reconcile(expected: dict[str, int], actual: dict[str, int]) -> pd.DataFrame:
    """Rows where what you should hold differs from what the broker shows."""
    syms = sorted(set(expected) | set(actual))
    rows = [(s, expected.get(s, 0), actual.get(s, 0)) for s in syms
            if expected.get(s, 0) != actual.get(s, 0)]
    return pd.DataFrame(rows, columns=["symbol", "expected", "broker"])


def clear_session(day: str, path: Path | None = None, mode: str | None = None) -> None:
    """Remove a session's unfilled planned orders and its equity snapshot (one mode)."""
    con = _con(path)
    if mode:
        con.execute("DELETE FROM orders WHERE session = ? AND mode = ? AND fill_price IS NULL",
                    (day, mode))
        con.execute("DELETE FROM equity WHERE date = ? AND source = ?", (day, mode))
    else:
        con.execute("DELETE FROM orders WHERE session = ? AND fill_price IS NULL", (day,))
        con.execute("DELETE FROM equity WHERE date = ?", (day,))
    con.commit()
    con.close()
