"""The production engine (bt + OpenAlgo costs) against the hand-checked draft engine and
the roadmap's cost table."""
import numpy as np
import pandas as pd
import pytest

from arsenal import costs
from arsenal.backtest import engine
from arsenal.engines import bt_engine as be
from arsenal.stats import metrics
from arsenal.strategy import momentum as mom
from tests.conftest import needs_db, synthetic_market


@pytest.mark.parametrize("value,zerodha", [(2_500, 21), (5_000, 26), (10_000, 38), (25_000, 71)])
def test_openalgo_costs_match_roadmap_table(value, zerodha):
    st = be.BtSettings(slippage=0.0)
    rt = be.charges("BUY", value, st) + be.charges("SELL", value, st)
    assert round(rt) == zerodha
    assert rt == pytest.approx(costs.round_trip(value, "zerodha"), abs=0.05)


def test_commission_sign_gives_side():
    st = be.BtSettings(slippage=0.0)
    com = be.make_commission(st)
    assert com(-10, 1000) - com(10, 1000) == pytest.approx(15.34 - 1.5, abs=0.02)  # DP vs stamp


def _monthly(eq):
    return eq.resample("ME").last().pct_change().dropna()


def _aligned(bt_equity):
    """bt values the book at each open, the draft at each close: the value at the next
    open is the comparable number to today's close."""
    return bt_equity.shift(-1).dropna()


def test_bt_agrees_with_draft_engine_on_synthetic_data():
    opn, close = synthetic_market(n_stocks=30, n_days=900, seed=21, drift=0.0004, vol=0.018)
    uni = pd.DataFrame([(d, s, 1, 1.0) for d in engine.decision_dates(close.index, close.index[0],
                                                                     close.index[-1])
                        for s in close.columns], columns=["date", "symbol", "rank", "median_traded_value"])
    p = mom.MomentumParams(n_hold=5, exit_rank=10, lookback_short=60, lookback_long=120, vol_window=120)
    lt = pd.Series(close.index[-1], index=close.columns)
    start = close.index[200]
    st = be.BtSettings(capital=1_000_000, integer_shares=False, cost_source="arsenal")
    _, d = be.run_momentum(opn, close, None, lt, uni, start, close.index[-1], p, st)
    draft = engine.run(mom.make_strategy(p, uni), engine.MarketData(open=opn, close=close, last_trade=lt),
                       start, close.index[-1], engine.Settings(capital=1_000_000, trade_band=1.0))
    a, b = _monthly(_aligned(d["equity"])), _monthly(draft.equity)
    j = pd.concat([a, b], axis=1, join="inner").dropna()
    assert j.corr().iloc[0, 1] > 0.99
    assert len(d["transactions"]) == len(draft.trades)
    assert abs(metrics.cagr(d["equity"]) - metrics.cagr(draft.equity)) < 0.015


@needs_db
def test_bt_agrees_with_draft_engine_on_real_data():
    from arsenal import config
    from arsenal.data import store
    uf = config.REPORTS_DIR / "universe_top200_monthly_insample.csv"
    draft_eq = config.REPORTS_DIR / "momentum_insample" / "equity_default.csv"
    if not uf.exists() or not draft_eq.exists():
        pytest.skip("in-sample reports not generated")
    uni = pd.read_csv(uf, parse_dates=["date"])
    syms = sorted(uni.symbol.unique())
    o, c, dv = (store.load_panel(f, "2004-01-01", "2022-12-31", symbols=syms)
                for f in ("open", "close", "dividend"))
    lt = pd.to_datetime(store.instruments(kind="equity").set_index("symbol")["last_date"]).reindex(c.columns)
    _, d = be.run_momentum(o, c, dv, lt, uni, "2006-01-01", "2022-12-30")
    draft = pd.read_csv(draft_eq, index_col=0, parse_dates=True).iloc[:, 0]
    j = pd.concat([_monthly(_aligned(d["equity"])), _monthly(draft)], axis=1, join="inner").dropna()
    assert j.corr().iloc[0, 1] > 0.97
    assert abs(metrics.cagr(d["equity"]) - metrics.cagr(draft)) < 0.02
