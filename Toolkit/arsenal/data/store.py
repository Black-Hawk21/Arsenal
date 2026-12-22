"""The local price database (roadmap: "a local database of daily prices ... SQLite").

Built from:
  * EOD2 daily CSVs (BennyThadikaran/eod2_data): NSE OHLCV since 1995, prices adjusted
    for splits and bonuses, volumes NOT adjusted.
  * Delisted stocks recovered from eod2_data's git history (files EOD2 deleted after a
    year of inactivity, May 2023 onward).
  * Corporate actions from eod2_utils (splits, bonuses, dividends).

Tables
  instruments(symbol, isin, kind, source, first_date, last_date, n_rows, delisted)
  prices  (a VIEW over the compact table px) with columns
         symbol, date, open, high, low, close, volume, adj_volume, traded_value, dividend,
         series_code (0 EQ, 1 BE, 2 BZ ...)
      close, open, high, low : EOD2 split/bonus-adjusted prices
      volume                 : raw shares traded that day
      adj_volume             : volume in today's share units (volume x later split factors)
      traded_value           : rupees traded = close x adj_volume
      dividend               : cash dividend going ex that day, in adjusted rupees
  actions(symbol, ex_date, subject, factor, dividend_rs, dividend_pct)
  meta(key, value)

Readers go through `load_panel`, which enforces the hold-out lock.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

from .. import config
from ..backtest import holdout
from . import actions as act

PRICE_COLS = ["open", "high", "low", "close", "volume", "adj_volume", "traded_value",
              "dividend", "series_code"]


def _kind(symbol_file: str, isin: str | None) -> str:
    if " " in symbol_file:
        return "index"
    if symbol_file.endswith("_sme"):
        return "sme"
    if isin is None:
        return "unknown"
    if isin.startswith(config.EQUITY_ISIN_PREFIXES):
        return "equity"
    if isin.startswith("INF"):
        return "etf"
    return "other"


def discover(eod2_daily: Path, history_dir: Path | None, isin_map_path: Path) -> pd.DataFrame:
    """List every CSV with its symbol, ISIN, kind and where it came from."""
    m = json.loads(Path(isin_map_path).read_text())
    s2i = {k.lower(): v for k, v in m["sym2isin"].items()}
    rows = []
    current = {p.stem for p in Path(eod2_daily).glob("*.csv")}
    for p in sorted(Path(eod2_daily).glob("*.csv")):
        rows.append((p.stem, p, "eod2"))
    if history_dir is not None:
        for p in sorted(Path(history_dir).glob("*.csv")):
            if p.stem not in current:  # a symbol that is back in today's data wins
                rows.append((p.stem, p, "eod2_git_history"))
    out = []
    for stem, path, source in rows:
        isin = s2i.get(stem)
        kind = _kind(stem, isin)
        symbol = stem.upper() if kind != "index" else stem.upper()
        out.append({"symbol": symbol, "file": str(path), "isin": isin, "kind": kind,
                    "source": source})
    return pd.DataFrame(out)


def _read_csv(path: str) -> pd.DataFrame:
    df = pd.read_csv(path)
    df.columns = [c.strip().lower() for c in df.columns]
    df = df.rename(columns={"date": "date"})
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df = df.dropna(subset=["date"]).drop_duplicates("date", keep="last").sort_values("date")
    for c in ("open", "high", "low", "close", "volume"):
        if c not in df.columns:
            df[c] = np.nan
        df[c] = pd.to_numeric(df[c], errors="coerce")
    if "series" not in df.columns:
        df["series"] = None
    return df[["date", "open", "high", "low", "close", "volume", "series"]]


SERIES_CODES = {"EQ": 0, "BE": 1, "BZ": 2, "SM": 3, "ST": 4, "BL": 5, "IL": 6}
CODE_SERIES = {v: k for k, v in SERIES_CODES.items()}

SCHEMA = """
PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF;
CREATE TABLE instruments(sid INTEGER PRIMARY KEY, symbol TEXT UNIQUE, isin TEXT, kind TEXT,
    source TEXT, first_date TEXT, last_date TEXT, n_rows INTEGER, delisted INTEGER);
-- Compact storage: d = yyyymmdd, prices in paise, f = later split/bonus factor (NULL = 1)
CREATE TABLE px(sid INTEGER, d INTEGER, o INTEGER, h INTEGER, l INTEGER, c INTEGER,
    v INTEGER, f REAL, s INTEGER, PRIMARY KEY(sid, d)) WITHOUT ROWID;
CREATE TABLE dividends(sid INTEGER, d INTEGER, amount REAL, PRIMARY KEY(sid, d)) WITHOUT ROWID;
CREATE TABLE actions(symbol TEXT, ex_date TEXT, subject TEXT, factor REAL,
    dividend_rs REAL, dividend_pct REAL);
CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT);
-- Friendly view: the columns described in the module docstring
CREATE VIEW prices AS
SELECT i.symbol AS symbol,
       substr(p.d, 1, 4) || '-' || substr(p.d, 5, 2) || '-' || substr(p.d, 7, 2) AS date,
       p.o / 100.0 AS open, p.h / 100.0 AS high, p.l / 100.0 AS low, p.c / 100.0 AS close,
       p.v AS volume, p.v * COALESCE(p.f, 1.0) AS adj_volume,
       p.c / 100.0 * p.v * COALESCE(p.f, 1.0) AS traded_value,
       COALESCE(dv.amount, 0.0) AS dividend, p.s AS series_code
FROM px p JOIN instruments i ON i.sid = p.sid
LEFT JOIN dividends dv ON dv.sid = p.sid AND dv.d = p.d;
"""


def _paise(x: pd.Series) -> list:
    return [None if (v != v) else int(round(v * 100)) for v in x.to_numpy(dtype=float)]


def build(out_db: Path, eod2_root: Path, history_dir: Path | None, actions_db: Path,
          kinds=("equity", "index"), verbose: bool = True,
          actions_extra: Path | None = None) -> dict:
    """Build the SQLite store from scratch. Returns a summary dict."""
    out_db = Path(out_db)
    out_db.parent.mkdir(parents=True, exist_ok=True)
    if out_db.exists():
        out_db.unlink()
    files = discover(Path(eod2_root) / "daily", history_dir,
                     Path(eod2_root) / "isin_symbol_map.json")
    files = files[files["kind"].isin(kinds)].reset_index(drop=True)
    actions = act.load_actions(actions_db, actions_extra)
    by_sym = {s: g for s, g in actions.groupby("symbol")}

    con = sqlite3.connect(str(out_db))
    con.executescript(SCHEMA)
    last_market_day = None
    summary = {"files": 0, "rows": 0, "kinds": {}, "dividends_applied": 0,
               "dividends_percent_only_skipped": 0}
    instruments = []
    for sid, r in files.iterrows():
        df = _read_csv(r["file"])
        if df.empty:
            continue
        n = len(df)
        cum = np.ones(n)
        div_rows = []
        ev = by_sym.get(r["symbol"]) if r["kind"] == "equity" else None
        if ev is not None and len(ev):
            idx = pd.DatetimeIndex(df["date"])
            cum = act.cumulative_factor_after(idx, ev).to_numpy()
            summary["dividends_percent_only_skipped"] += int(
                (ev["dividend_pct"].notna() & ev["dividend_rs"].isna()).sum())
            divs = ev.dropna(subset=["dividend_rs"])
            acc: dict[int, float] = {}
            for ex, amt in zip(divs["ex_date"], divs["dividend_rs"]):
                pos = idx.searchsorted(ex)  # first trading day on/after the ex-date
                if pos < n and (idx[pos] - ex).days <= 7:
                    acc[pos] = acc.get(pos, 0.0) + amt / cum[pos]
                    summary["dividends_applied"] += 1
            div_rows = [(sid, int(idx[p].strftime("%Y%m%d")), a) for p, a in acc.items()]
        d = df["date"].dt.strftime("%Y%m%d").astype(int).tolist()
        vol = [None if (v != v) else int(v) for v in df["volume"].to_numpy(dtype=float)]
        f = [None if c == 1.0 else float(c) for c in cum]
        s = [SERIES_CODES.get(str(x).strip().upper()) if isinstance(x, str) else None
             for x in df["series"]]
        con.executemany("INSERT INTO px VALUES (?,?,?,?,?,?,?,?,?)",
                        zip([sid] * n, d, _paise(df["open"]), _paise(df["high"]),
                            _paise(df["low"]), _paise(df["close"]), vol, f, s))
        if div_rows:
            con.executemany("INSERT INTO dividends VALUES (?,?,?)", div_rows)
        first, last = df["date"].iloc[0].strftime("%Y-%m-%d"), df["date"].iloc[-1].strftime("%Y-%m-%d")
        instruments.append((sid, r["symbol"], r["isin"], r["kind"], r["source"], first, last, n))
        summary["files"] += 1
        summary["rows"] += n
        summary["kinds"][r["kind"]] = summary["kinds"].get(r["kind"], 0) + 1
        if r["kind"] == "equity" and (last_market_day is None or last > last_market_day):
            last_market_day = last
        if verbose and sid % 500 == 0:
            print(f"  {sid}/{len(files)} {r['symbol']}")
    cutoff = (pd.Timestamp(last_market_day) - pd.Timedelta(days=30)).strftime("%Y-%m-%d")
    con.executemany("INSERT INTO instruments VALUES (?,?,?,?,?,?,?,?,?)",
                    [(*t, int(t[3] == "equity" and t[6] < cutoff)) for t in instruments])
    a = actions.copy()
    a["ex_date"] = a["ex_date"].dt.strftime("%Y-%m-%d")
    cols = ["symbol", "ex_date", "subject", "factor", "dividend_rs", "dividend_pct"]
    con.executemany("INSERT INTO actions VALUES (?,?,?,?,?,?)",
                    a[cols].astype(object).where(a[cols].notna(), None).itertuples(
                        index=False, name=None))
    meta = {"built_from": "eod2_data (git HEAD) + eod2_data git history + eod2_utils actions",
            "last_market_day": last_market_day, "holdout_start": config.HOLDOUT_START,
            "summary": json.dumps(summary)}
    con.executemany("INSERT INTO meta VALUES (?,?)", list(meta.items()))
    con.commit()
    con.execute("VACUUM")
    con.close()
    return summary


# ---------------------------------------------------------------- readers

def connect(db_path: Path | None = None) -> sqlite3.Connection:
    return sqlite3.connect(str(db_path or config.DB_PATH))


def instruments(db_path: Path | None = None, kind: str | None = None) -> pd.DataFrame:
    con = connect(db_path)
    q = "SELECT * FROM instruments" + (" WHERE kind = ?" if kind else "")
    df = pd.read_sql_query(q, con, params=(kind,) if kind else None)
    con.close()
    return df


def load_panel(field: str, start: str, end: str, symbols=None, kind: str = "equity",
               db_path: Path | None = None, unlock_holdout: str | None = None) -> pd.DataFrame:
    """Wide table: rows = trading dates, columns = symbols, values = `field`.

    `end` past the hold-out start raises HoldoutLocked unless `unlock_holdout` gives a
    reason; the reason is written to the trial log.
    """
    holdout.check(end, unlock_reason=unlock_holdout)
    expr = {
        "open": "p.o / 100.0", "high": "p.h / 100.0", "low": "p.l / 100.0",
        "close": "p.c / 100.0", "volume": "p.v",
        "adj_volume": "p.v * COALESCE(p.f, 1.0)",
        "traded_value": "p.c / 100.0 * p.v * COALESCE(p.f, 1.0)",
        "dividend": "COALESCE(dv.amount, 0.0)",
        "series_code": "p.s",
    }
    if field not in expr:
        raise ValueError(f"field must be one of {list(expr)}")
    d0 = int(pd.Timestamp(start).strftime("%Y%m%d"))
    d1 = int(pd.Timestamp(end).strftime("%Y%m%d"))
    con = connect(db_path)
    params: list = [d0, d1]
    join = "LEFT JOIN dividends dv ON dv.sid = p.sid AND dv.d = p.d " if field == "dividend" else ""
    q = (f"SELECT p.d, i.symbol, {expr[field]} AS v FROM px p "
         f"JOIN instruments i ON i.sid = p.sid {join}WHERE p.d >= ? AND p.d <= ?")
    if kind:
        q += " AND i.kind = ?"
        params.append(kind)
    if symbols is not None:
        symbols = list(symbols)
        q += f" AND i.symbol IN ({','.join('?' * len(symbols))})"
        params += symbols
    df = pd.read_sql_query(q, con, params=params)
    con.close()
    wide = df.pivot(index="d", columns="symbol", values="v")
    wide.index = pd.to_datetime(wide.index.astype(str), format="%Y%m%d")
    wide.columns.name = None
    return wide.sort_index().astype(float)


def load_ohlcv(symbol: str, start: str = "1990-01-01", end: str | None = None,
               db_path: Path | None = None, unlock_holdout: str | None = None) -> pd.DataFrame:
    end = end or (pd.Timestamp(config.HOLDOUT_START) - pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    holdout.check(end, unlock_reason=unlock_holdout)
    con = connect(db_path)
    df = pd.read_sql_query(
        "SELECT * FROM prices WHERE symbol = ? AND date >= ? AND date <= ? ORDER BY date",
        con, params=(symbol, start, end))
    con.close()
    df["date"] = pd.to_datetime(df["date"])
    return df.set_index("date")
