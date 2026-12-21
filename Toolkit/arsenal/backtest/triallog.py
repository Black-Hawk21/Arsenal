"""Trial log: every version of every strategy you run, kept forever.

Why: Bailey et al. (2014) "Pseudo-mathematics" and the Deflated Sharpe Ratio (Bailey &
Lopez de Prado 2014) both need N, the number of things you tried. People undercount N.
This table counts it for you. `n_trials(strategy)` is the N to feed the deflated Sharpe.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path

from .. import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS trials(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT, strategy TEXT, params TEXT, start TEXT, end TEXT,
    sharpe REAL, cagr REAL, max_drawdown REAL, turnover REAL, n_days INTEGER,
    reason TEXT, notes TEXT);
CREATE TABLE IF NOT EXISTS holdout_unlocks(
    id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, end_requested TEXT, reason TEXT);
"""


def _con(path: Path | None = None) -> sqlite3.Connection:
    p = Path(path or config.TRIAL_LOG_PATH)
    p.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(p))
    con.executescript(SCHEMA)
    return con


def log_trial(strategy: str, params: dict, start: str, end: str, stats: dict,
              reason: str = "", notes: str = "", path: Path | None = None) -> int:
    con = _con(path)
    cur = con.execute(
        "INSERT INTO trials(ts, strategy, params, start, end, sharpe, cagr, max_drawdown, "
        "turnover, n_days, reason, notes) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        (datetime.now().isoformat(timespec="seconds"), strategy,
         json.dumps(params, sort_keys=True, default=str), start, end,
         stats.get("sharpe"), stats.get("cagr"), stats.get("max_drawdown"),
         stats.get("turnover"), stats.get("n_days"), reason, notes))
    con.commit()
    tid = cur.lastrowid
    con.close()
    return tid


def log_holdout_unlock(end_requested: str, reason: str, path: Path | None = None) -> None:
    con = _con(path)
    con.execute("INSERT INTO holdout_unlocks(ts, end_requested, reason) VALUES (?,?,?)",
                (datetime.now().isoformat(timespec="seconds"), end_requested, reason))
    con.commit()
    con.close()


def n_trials(strategy: str | None = None, path: Path | None = None) -> int:
    con = _con(path)
    if strategy:
        n = con.execute("SELECT COUNT(*) FROM trials WHERE strategy = ?", (strategy,)).fetchone()[0]
    else:
        n = con.execute("SELECT COUNT(*) FROM trials").fetchone()[0]
    con.close()
    return n


def trials(path: Path | None = None):
    import pandas as pd
    con = _con(path)
    df = pd.read_sql_query("SELECT * FROM trials ORDER BY id", con)
    con.close()
    return df


def holdout_unlocks(path: Path | None = None):
    import pandas as pd
    con = _con(path)
    df = pd.read_sql_query("SELECT * FROM holdout_unlocks ORDER BY id", con)
    con.close()
    return df
