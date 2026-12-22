"""The monthly trading session, end to end.

    1. data: the database must be up to date (scripts/update_data.py), and no stock you
       hold or are about to buy may show an unexplained 20%+ move on the last day
    2. ranking: the same momentum code the backtests use, on today's top-200 universe
    3. orders: sells for dropouts, equal-amount buys for empty slots, whole shares,
       limit prices on NSE ticks
    4. limits: the roadmap's limits table; any violation blocks the session
    5. outputs in sessions/<date>/: orders.csv, ranking.csv, session.md, and basket.html
       (one-click Kite baskets) when there is an api_key and nothing is blocked
    6. records: the planned orders and an equity snapshot go into data/trade_record.db

Settings that rarely change live in data/live_settings.json (created on first run).
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path

import pandas as pd

from .. import config
from ..data import store, universe
from ..strategy import momentum as mom
from ..trading import limits, orders, record
from . import basket

SETTINGS_FILE = config.DATA_DIR / "live_settings.json"
SESSIONS_DIR = config.ROOT / "sessions"
LIVE_REASON = "live session: ranking and order list only (no backtest returns)"


@dataclass
class LiveSettings:
    kite_api_key: str = ""            # from developers.kite.trade (not secret; secret stays in env)
    n_hold: int = 10
    exit_rank: int = 30
    money_cap: float = 25_000.0
    worst_backtest_fall: float = 0.46  # from reports/momentum_insample: 95th pct 1-yr fall
    stop_multiple: float = 1.0         # stop level = multiple x worst_backtest_fall
    limit_offset: float = 0.005
    max_data_age_days: int = 5
    variety: str = "regular"           # or "amo": place in the evening, fills at next open
    broker: str = "zerodha"

    @classmethod
    def load(cls) -> "LiveSettings":
        if SETTINGS_FILE.exists():
            d = json.loads(SETTINGS_FILE.read_text())
            return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})
        s = cls()
        s.save()
        return s

    def save(self) -> None:
        SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
        SETTINGS_FILE.write_text(json.dumps(asdict(self), indent=2))


@dataclass
class SessionResult:
    day: str
    orders: pd.DataFrame
    ranking: pd.Series
    blocked: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    equity: float = 0.0
    fall_from_peak: float = 0.0
    last_close: dict = field(default_factory=dict)
    out_dir: Path | None = None


def open_lookup(symbol: str, day) -> float | None:
    """That day's open from the database (run update_data.py after the trade day)."""
    try:
        x = store.load_ohlcv(symbol, str(day), str(day), unlock_holdout=LIVE_REASON)
        return float(x["open"].iloc[0]) if len(x) else None
    except Exception:
        return None


def _last_market_day() -> pd.Timestamp:
    con = store.connect()
    d = dict(con.execute("SELECT key, value FROM meta").fetchall())["last_market_day"]
    con.close()
    return pd.Timestamp(d)


def run(holdings: dict[str, int], cash: float, mode: str = "live", deposits: float = 0.0,
        settings: LiveSettings | None = None, today: date | None = None,
        write: bool = True) -> SessionResult:
    st = settings or LiveSettings.load()
    today = pd.Timestamp(today or date.today())
    day = _last_market_day()
    blocked, warns = [], []
    age = (today - day).days
    if age > st.max_data_age_days:
        blocked.append(f"[data check] latest data is {day.date()}, {age} days old: run "
                       "scripts/update_data.py first")

    start = (day - pd.Timedelta(days=640)).strftime("%Y-%m-%d")
    end = day.strftime("%Y-%m-%d")
    tv = store.load_panel("traded_value", start, end, unlock_holdout=LIVE_REASON)
    sc = store.load_panel("series_code", start, end, unlock_holdout=LIVE_REASON)
    uni = universe.top_by_traded_value(tv, sc, n=200, rank_dates=pd.DatetimeIndex([day]))
    members = uni.sort_values("rank")["symbol"].tolist()
    syms = sorted(set(members) | set(holdings))
    close = store.load_panel("close", start, end, symbols=syms, unlock_holdout=LIVE_REASON)
    missing = [s for s in holdings if s not in close.columns]
    if missing:
        blocked.append(f"[holdings] not in the database: {missing} (symbol renamed? check)")
    series = sc.iloc[-1].dropna().astype(int).to_dict() if len(sc) else {}

    p = mom.MomentumParams(n_hold=st.n_hold, exit_rank=st.exit_rank)
    held = {s: q for s, q in holdings.items() if s in close.columns}
    o, ranking = orders.order_list(close, members, held, cash, p, offset=st.limit_offset,
                                   broker=st.broker, series=series)
    last = close.iloc[-1]
    hv = {s: q * float(last.get(s, 0) or 0) for s, q in held.items()}
    equity = cash + sum(hv.values())

    # data check on what we hold and what we are about to trade
    watch = sorted(set(held) | set(o["symbol"]))
    con = store.connect()
    acts = pd.read_sql_query("SELECT symbol FROM actions WHERE ex_date = ?", con,
                             params=(end,))
    con.close()
    dq = limits.check_data(close[watch].iloc[-1], close[watch].iloc[-2], day, day,
                           known_actions=set(acts["symbol"]))
    blocked += [str(v) for v in dq]

    # fall from peak, using the performance index (deposits stripped out)
    hist = record.equity_history(source=mode)
    if len(hist):
        hist = hist[hist["date"] != day]
    if len(hist):
        prev_e, prev_i = hist["equity"].iloc[-1], hist["index"].iloc[-1]
        base = prev_e + deposits
        idx_now = prev_i * (equity / base if base > 0 else 1.0)
        peak = max(hist["index"].max(), idx_now)
        fall = 1 - idx_now / peak
    else:
        fall = 0.0
    lim = limits.Limits(money_cap=st.money_cap, n_hold=st.n_hold,
                        max_position_frac=1 / st.n_hold, max_limit_offset=0.01,
                        worst_backtest_fall=st.worst_backtest_fall,
                        stop_multiple=st.stop_multiple)
    vio = limits.check_orders(o, last_price={k: float(v) for k, v in last.dropna().items()},
                              universe=set(members), signal_list=set(ranking.index[: 3 * st.n_hold]),
                              equity=equity, cash=cash, peak_equity=equity / (1 - fall) if fall < 1 else equity,
                              held_value=hv, lim=lim)
    blocked += [str(v) for v in vio]
    if deposits > 0 and len(hist) and fall > 0:
        warns.append("Money added while below the peak: the roadmap says never top up after "
                     "a loss.")
    if equity > st.money_cap * 1.5 and deposits > 0:
        warns.append(f"Equity Rs {equity:,.0f} is well above the money cap Rs {st.money_cap:,.0f}.")

    res = SessionResult(str(day.date()), o, ranking, blocked, warns, equity, fall,
                        {k: float(v) for k, v in last.dropna().items()})
    if write:
        res.out_dir = _write(res, st, mode, cash, hv, deposits, members)
    return res


def _write(res: SessionResult, st: LiveSettings, mode: str, cash: float, hv: dict,
           deposits: float, members: list) -> Path:
    out = SESSIONS_DIR / res.day
    out.mkdir(parents=True, exist_ok=True)
    res.orders.to_csv(out / "orders.csv", index=False)
    res.ranking.rename("score").to_frame().assign(rank=range(1, len(res.ranking) + 1)).to_csv(
        out / "ranking.csv")
    lines = [f"# Session {res.day} ({mode})", "",
             f"Equity Rs {res.equity:,.0f} (cash Rs {cash:,.0f}, holdings Rs {sum(hv.values()):,.0f}); "
             f"fall from peak {res.fall_from_peak:.1%}.", ""]
    if res.blocked:
        lines += ["## BLOCKED: no orders go out", ""] + [f"- {b}" for b in res.blocked] + [""]
    if res.warnings:
        lines += ["## Warnings", ""] + [f"- {w}" for w in res.warnings] + [""]
    lines += ["## Orders", "", res.orders.to_markdown(index=False) if len(res.orders) else "None.", "",
              "## Top 15", "", res.ranking.head(15).round(3).to_frame("score").to_markdown(), ""]
    record.clear_session(res.day, mode=mode)   # re-running a session replaces its records
    if not res.blocked and len(res.orders):
        record.log_planned(res.day, res.orders, res.last_close, mode=mode)
        if st.kite_api_key:
            notes = [f"Session {res.day}, {mode}. Equity Rs {res.equity:,.0f}."]
            (out / "basket.html").write_text(basket.basket_html(res.orders, st.kite_api_key, res.day,
                                                               notes, st.variety))
            lines += ["Open basket.html in your browser to send the baskets to Kite.", ""]
        else:
            lines += ["No kite_api_key in data/live_settings.json: place the orders from "
                      "orders.csv by hand, or add the key for one-click baskets.", ""]
    record.log_equity(res.day, res.equity, cash, sum(hv.values()), deposits, source=mode)
    (out / "session.md").write_text("\n".join(lines))
    return out
