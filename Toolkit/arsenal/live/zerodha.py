"""Reading your Zerodha account.

Files (always work, no API):
  * holdings  - Kite web > Holdings > download (CSV), or Console > Portfolio > Holdings >
                download (XLSX/CSV)
  * tradebook - Console > Reports > Tradebook > download (CSV)
The parsers look for the columns by name, so small layout changes do not break them.

API (optional): the free Kite Connect Personal plan reads holdings, funds and today's
trades. Uses Zerodha's official client `kiteconnect` (PyPI) unchanged. Not tested here:
the build machine has no Zerodha account. NSE's retail-algo rules make a static IP
mandatory for API access; if Zerodha refuses your API calls for that reason, use files.
This module never places orders; the Kite basket does that with your confirmation.
"""
from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

import pandas as pd

from .. import config
from ..data.external import parse_dates

SUFFIX = re.compile(r"-(BE|BZ|BL|IL|SM|ST|EQ)$", re.I)
TOKEN_FILE = config.DATA_DIR / "kite_session.json"


def nse_symbol(s: str) -> str:
    """'TATAMOTORS-BE' -> 'TATAMOTORS'."""
    return SUFFIX.sub("", str(s).strip().upper())


def read_ragged(path) -> pd.DataFrame:
    """Any CSV or Excel file as a grid of cells, whatever note lines sit above the table."""
    p = Path(path)
    if p.suffix.lower() in (".xlsx", ".xls"):
        return pd.read_excel(p, header=None)
    import csv
    with open(p, newline="", encoding="utf-8-sig", errors="replace") as fh:
        rows = list(csv.reader(fh))
    width = max((len(r) for r in rows), default=0)
    return pd.DataFrame([r + [None] * (width - len(r)) for r in rows])


_read_any = read_ragged


def _find_header(raw: pd.DataFrame, must: list[list[str]]) -> pd.DataFrame:
    """Use the first row that contains a column for every group of keywords."""
    for i in range(min(len(raw), 40)):
        cells = [str(x).strip().lower() for x in raw.iloc[i].tolist()]
        if all(any(any(k in c for k in group) for c in cells) for group in must):
            df = raw.iloc[i + 1:].copy()
            df.columns = [str(x).strip() for x in raw.iloc[i].tolist()]
            return df.dropna(how="all")
    raise ValueError(f"could not find a header row with columns like {must}")


def _col(df: pd.DataFrame, *keys: str, exclude: tuple = ()) -> str:
    for k in keys:
        for c in df.columns:
            lc = c.lower()
            if k in lc and not any(x in lc for x in exclude):
                return c
    raise KeyError(f"no column like {keys} in {list(df.columns)}")


def _num(x) -> float:
    return float(str(x).replace(",", "").strip() or 0)


def read_holdings(path) -> dict[str, int]:
    """symbol -> whole shares, from a Kite or Console holdings download.

    Shares bought yesterday (T1, not yet settled) show in Kite's download; Console's may
    leave them out. Use Kite's download on a session day."""
    raw = _read_any(path)
    df = _find_header(raw, [["instrument", "symbol"], ["qty", "quantity"]])
    sym = _col(df, "instrument", "tradingsymbol", "symbol")
    qty = _col(df, "quantity available", "qty", "quantity",
               exclude=("discrepant", "pledged", "long term", "t1"))
    out: dict[str, int] = {}
    for s, q in zip(df[sym], df[qty]):
        if pd.isna(s) or str(s).strip() == "" or str(s).lower() == "nan":
            continue
        try:
            n = int(round(_num(q)))
        except ValueError:
            continue
        if n:
            out[nse_symbol(s)] = out.get(nse_symbol(s), 0) + n
    return out


def read_tradebook(path) -> pd.DataFrame:
    """Console tradebook -> one row per (trade_date, symbol, side): total qty and VWAP."""
    raw = _read_any(path)
    df = _find_header(raw, [["symbol"], ["trade_type", "trade type", "type"], ["quantity", "qty"],
                            ["price"]])
    sym = _col(df, "symbol")
    side = _col(df, "trade_type", "trade type", "type")
    qty = _col(df, "quantity", "qty")
    px = _col(df, "price")
    dt = _col(df, "trade_date", "trade date", "date")
    t = pd.DataFrame({
        "trade_date": parse_dates(df[dt].to_numpy()).dt.date.to_numpy(),
        "symbol": [nse_symbol(s) for s in df[sym]],
        "side": df[side].str.strip().str.lower(),
        "qty": [_num(x) for x in df[qty]],
        "price": [_num(x) for x in df[px]],
    }).dropna(subset=["trade_date"])
    t["value"] = t["qty"] * t["price"]
    g = t.groupby(["trade_date", "symbol", "side"], as_index=False)[["qty", "value"]].sum()
    g["vwap"] = g["value"] / g["qty"]
    return g


class KiteReader:
    """Read-only Kite Connect (Personal, free). Daily login: Zerodha expires every API
    session before the next trading day.

        r = KiteReader(api_key, api_secret)
        print(r.login_url())         # open, log in, copy request_token from the redirect
        r.start_session(request_token)
        r.holdings(); r.cash(); r.trades()
    """

    def __init__(self, api_key: str, api_secret: str | None = None):
        from kiteconnect import KiteConnect
        self.kite = KiteConnect(api_key=api_key)
        self.api_secret = api_secret
        if TOKEN_FILE.exists():
            s = json.loads(TOKEN_FILE.read_text())
            if s.get("date") == str(date.today()) and s.get("api_key") == api_key:
                self.kite.set_access_token(s["access_token"])

    def login_url(self) -> str:
        return self.kite.login_url()

    def start_session(self, request_token: str) -> None:
        d = self.kite.generate_session(request_token, api_secret=self.api_secret)
        self.kite.set_access_token(d["access_token"])
        TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True)
        TOKEN_FILE.write_text(json.dumps({"date": str(date.today()), "api_key": self.kite.api_key,
                                          "access_token": d["access_token"]}))

    def holdings(self) -> dict[str, int]:
        out = {}
        for h in self.kite.holdings():
            q = int(h.get("quantity", 0)) + int(h.get("t1_quantity", 0))
            if q:
                out[nse_symbol(h["tradingsymbol"])] = q
        return out

    def cash(self) -> float:
        m = self.kite.margins("equity")
        return float(m["available"].get("live_balance", m.get("net", 0.0)))

    def trades(self) -> pd.DataFrame:
        t = pd.DataFrame(self.kite.trades())
        if t.empty:
            return t
        t["trade_date"] = pd.to_datetime(t["fill_timestamp"]).dt.date
        t["symbol"] = t["tradingsymbol"].map(nse_symbol)
        t["side"] = t["transaction_type"].str.lower()
        t["value"] = t["quantity"] * t["average_price"]
        g = t.groupby(["trade_date", "symbol", "side"], as_index=False).agg(
            qty=("quantity", "sum"), value=("value", "sum"))
        g["vwap"] = g["value"] / g["qty"]
        return g
