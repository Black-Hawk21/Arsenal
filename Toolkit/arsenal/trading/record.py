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
CREATE TABLE IF NOT EXISTS orders(
    id INTEGER PRIMARY KEY AUTOINCREMENT, session TEXT, mode TEXT, symbol TEXT, side TEXT,
    qty INTEGER, decision_price REAL, limit_price REAL, fill_price REAL, filled_qty INTEGER,
    charges_actual REAL, broker_order_id TEXT, reason TEXT, notes TEXT, logged_at TEXT);
"""


def _con(path: Path | None = None):
    p = Path(path or config.TRADE_RECORD_PATH)
    p.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(p))
    con.executescript(SCHEMA)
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
             broker_order_id: str = "", notes: str = "", path: Path | None = None) -> None:
    """After the order: what you actually got. charges_actual from the contract note."""
    con = _con(path)
    con.execute("UPDATE orders SET fill_price=?, filled_qty=?, charges_actual=?, broker_order_id=?,"
                " notes=? WHERE id=?",
                (fill_price, filled_qty, charges_actual, broker_order_id, notes, order_id))
    con.commit()
    con.close()


def orders(path: Path | None = None) -> pd.DataFrame:
    con = _con(path)
    df = pd.read_sql_query("SELECT * FROM orders ORDER BY id", con)
    con.close()
    return df


def shortfall_report(path: Path | None = None, broker: str = "zerodha",
                     assumed_slippage: float = 0.001) -> pd.DataFrame:
    """Per filled order: price shortfall vs the decision price, charges actual vs model,
    and whether the total came in under what the backtest assumed."""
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
    df["backtest_assumed_rs"] = value * assumed_slippage + df["charges_model"]
    df["actual_rs"] = df["price_shortfall_rs"] + df["charges_actual"].fillna(df["charges_model"])
    df["within_assumption"] = df["actual_rs"] <= df["backtest_assumed_rs"]
    return df[["session", "mode", "symbol", "side", "filled_qty", "decision_price", "limit_price",
               "fill_price", "price_shortfall_pct", "price_shortfall_rs", "charges_actual",
               "charges_model", "charges_gap_rs", "backtest_assumed_rs", "actual_rs",
               "within_assumption"]]
