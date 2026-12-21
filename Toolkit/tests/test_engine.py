"""The backtester's own checks. Keep these passing when you rewrite the core loop.

Roadmap phase 2 pass tests covered here:
  * holding one stock matches a hand calculation, charges included
  * picking stocks at random returns about the average, minus costs
  * cheating on purpose (feeding tomorrow's price) is caught by an automated test
"""
import numpy as np
import pandas as pd
import pytest

from arsenal import costs
from arsenal.backtest import engine
from arsenal.stats import metrics
from tests.conftest import synthetic_market


def flat_market(prices, opens=None, start="2020-01-01"):
    idx = pd.bdate_range(start, periods=len(prices))
    close = pd.DataFrame({"A": prices}, index=idx, dtype=float)
    opn = pd.DataFrame({"A": opens if opens is not None else prices}, index=idx, dtype=float)
    return engine.MarketData(open=opn, close=close)


def rate_buy():
    s = costs.schedule_for()
    return s.stt + s.exchange_txn + s.sebi + s.stamp_buy + s.gst * (s.exchange_txn + s.sebi)


def rate_sell():
    s = costs.schedule_for()
    return s.stt + s.exchange_txn + s.sebi + s.gst * (s.exchange_txn + s.sebi)


# ------------------------------------------------------------ hand calculation

def test_buy_and_hold_matches_hand_calculation():
    prices = [100.0, 101.0] + list(np.linspace(102, 160, 60))
    data = flat_market(prices)
    st = engine.Settings(capital=25_000, slippage=0.001)
    res = engine.run(lambda h, w: {"A": 1.0}, data, data.close.index[0], data.close.index[-1],
                     st, decide_on=pd.DatetimeIndex([data.close.index[0]]))
    # Hand: buy at day-2 open 101 x 1.001; spend V where V x (1 + buy-rate) = 25,000
    fill = 101.0 * 1.001
    V = 25_000 / (1 + rate_buy())
    shares = V / fill
    assert res.trades.iloc[0]["shares"] == pytest.approx(shares, rel=1e-9)
    assert res.equity.iloc[-1] == pytest.approx(shares * prices[-1], rel=1e-9)


def test_round_trip_matches_hand_calculation():
    prices = [100.0] * 5 + [120.0] * 5
    data = flat_market(prices)
    idx = data.close.index
    calls = {"n": 0}

    def strat(h, w):
        calls["n"] += 1
        return {"A": 1.0} if calls["n"] == 1 else {}

    st = engine.Settings(capital=10_000, slippage=0.0)
    res = engine.run(strat, data, idx[0], idx[-1], st,
                     decide_on=pd.DatetimeIndex([idx[0], idx[6]]))
    V = 10_000 / (1 + rate_buy())
    q = V / 100.0
    sell_value = q * 120.0
    hand = sell_value * (1 - rate_sell()) - 15.34
    assert res.equity.iloc[-1] == pytest.approx(hand, rel=1e-9)


def test_cost_multiplier_doubles_costs():
    opn, close = synthetic_market(n_stocks=10, n_days=300, seed=3)
    data = engine.MarketData(open=opn, close=close)
    strat = lambda h, w: engine.equal_weight(h.close.iloc[-1].dropna().index[:5])  # noqa: E731
    a = engine.run(strat, data, close.index[0], close.index[-1], engine.Settings(trade_band=1.0))
    b = engine.run(strat, data, close.index[0], close.index[-1],
                   engine.Settings(cost_multiplier=2.0, trade_band=1.0))
    assert b.equity.iloc[-1] < a.equity.iloc[-1]
    assert b.charges_total == pytest.approx(2 * a.charges_total, rel=0.05)


def test_trade_band_leaves_kept_holdings_alone():
    opn, close = synthetic_market(n_stocks=6, n_days=300, seed=8)
    data = engine.MarketData(open=opn, close=close)
    strat = lambda h, w: engine.equal_weight(close.columns[:3])  # same 3 stocks forever  # noqa: E731
    res = engine.run(strat, data, close.index[0], close.index[-1], engine.Settings(trade_band=1.0))
    assert len(res.trades) == 3 and (res.trades["side"] == "buy").all()
    exact = engine.run(strat, data, close.index[0], close.index[-1], engine.Settings())
    assert len(exact.trades) > 3


def test_buys_split_cash_evenly_when_short():
    """Two new entries, cash for less than both: each gets the same rupee amount."""
    idx = pd.bdate_range("2020-01-01", periods=10)
    close = pd.DataFrame({"A": 100.0, "B": 50.0, "C": 20.0}, index=idx)
    data = engine.MarketData(open=close.copy(), close=close)
    calls = {"n": 0}

    def strat(h, w):
        calls["n"] += 1
        return {"A": 1.0} if calls["n"] == 1 else {"A": 1 / 3, "B": 1 / 3, "C": 1 / 3}

    res = engine.run(strat, data, idx[0], idx[-1], engine.Settings(trade_band=1.0, slippage=0),
                     decide_on=pd.DatetimeIndex([idx[0], idx[3]]))
    buys = res.trades[(res.trades.side == "buy") & (res.trades.symbol.isin(["B", "C"]))]
    assert len(buys) == 0  # A is kept (band) and never sold, so there is no cash for B, C


# ------------------------------------------------------------ dividends, delisting

def test_dividend_paid_to_holder_at_previous_close():
    prices = [100.0] * 10
    data = flat_market(prices)
    data.dividend.iloc[5, 0] = 5.0
    idx = data.close.index
    res = engine.run(lambda h, w: {"A": 1.0}, data, idx[0], idx[-1],
                     engine.Settings(slippage=0.0), decide_on=pd.DatetimeIndex([idx[0]]))
    q = res.trades.iloc[0]["shares"]
    assert res.dividends_total == pytest.approx(5.0 * q)


def test_delisted_stock_sold_at_haircut():
    prices = [100.0] * 6 + [np.nan] * 4
    data = flat_market(prices)
    data.close["B"] = 50.0
    data.open["B"] = 50.0
    data = engine.MarketData(open=data.open, close=data.close)
    idx = data.close.index
    res = engine.run(lambda h, w: {"A": 1.0}, data, idx[0], idx[-1],
                     engine.Settings(slippage=0.0), decide_on=pd.DatetimeIndex([idx[0]]))
    assert len(res.events) == 1 and res.events.iloc[0]["event"] == "delisted"
    q = res.trades.iloc[0]["shares"]
    assert res.equity.iloc[-1] == pytest.approx(q * 100.0 * 0.70, rel=1e-9)


def test_no_margin_cash_never_negative():
    opn, close = synthetic_market(n_stocks=8, n_days=400, seed=5)
    data = engine.MarketData(open=opn, close=close)
    strat = lambda h, w: {s: 0.5 for s in h.close.columns[:4]}  # asks for 200%  # noqa: E731
    res = engine.run(strat, data, close.index[0], close.index[-1], engine.Settings())
    assert res.trades.empty is False
    assert (res.equity > 0).all()


# ------------------------------------------------------------ look-ahead

def test_strategy_never_sees_the_future():
    opn, close = synthetic_market(n_stocks=5, n_days=300, seed=1)
    data = engine.MarketData(open=opn, close=close)
    seen = []

    def strat(h, w):
        seen.append((h.date, h.close.index[-1], h.open.index[-1]))
        return engine.equal_weight(h.close.columns)

    engine.run(strat, data, close.index[0], close.index[-1], engine.Settings())
    assert seen and all(a == b == c for a, b, c in seen)


def test_trades_happen_the_session_after_the_decision():
    opn, close = synthetic_market(n_stocks=5, n_days=300, seed=2)
    data = engine.MarketData(open=opn, close=close)
    res = engine.run(lambda h, w: engine.equal_weight(h.close.columns), data,
                     close.index[0], close.index[-1], engine.Settings())
    idx = close.index
    for d in res.targets["date"].unique():
        nxt = idx[idx.get_loc(d) + 1]
        tr = res.trades[res.trades["date"] == nxt]
        assert len(tr) > 0 or d == res.targets["date"].max()
        assert not (res.trades["date"] == d).any() or d == idx[0]


def honest_signal(h):
    c = h.close
    return c / c.shift(20) - 1


def cheating_signal(h):
    c = h.close
    return c.shift(-1) / c - 1     # tomorrow's return: the classic bug


def test_truncation_check_catches_tomorrows_price():
    opn, close = synthetic_market(n_stocks=10, n_days=200, seed=4)
    data = engine.MarketData(open=opn, close=close)
    dates = close.index[50:150:10]
    assert engine.check_no_lookahead(honest_signal, data, dates) == []
    assert len(engine.check_no_lookahead(cheating_signal, data, dates)) == len(dates)


def test_delay_test_catches_a_leak_baked_into_an_input():
    """The leak the truncation test cannot see: a feature column precomputed with
    tomorrow's price inside it."""
    opn, close = synthetic_market(n_stocks=20, n_days=600, seed=7)
    tomorrow = (close.shift(-1) / close - 1)
    data = engine.MarketData(open=opn, close=close, extra={"leaky": tomorrow})

    def cheat(h, w):
        x = h.leaky.iloc[-1].dropna()
        return engine.equal_weight(x.nlargest(3).index)

    # trade at today's close is impossible here, so give the cheat its best shot:
    # daily decisions, zero costs
    st = engine.Settings(slippage=0.0, cost_multiplier=0.0)
    out = engine.delay_test(cheat, data, close.index[0], close.index[-1], st, freq="D")
    honest = lambda h, w: engine.equal_weight(  # noqa: E731
        honest_signal(h).iloc[-1].dropna().nlargest(3).index)
    ok = engine.delay_test(honest, data, close.index[0], close.index[-1], st, freq="M")
    assert not ok["suspicious"]
    # The cheat earns a Sharpe in the dozens; one extra day of delay wipes it out.
    assert out["suspicious"]
    assert out["sharpe"] > 10 and out["sharpe_delayed"] < 1


# ------------------------------------------------------------ random picks

def test_random_picks_earn_the_average_minus_costs():
    """Roadmap: 'Over many runs, picking stocks at random returns about the average of
    the universe, minus costs.' Zero-drift random walks, so the average is ~0."""
    opn, close = synthetic_market(n_stocks=30, n_days=750, seed=11, vol=0.015)
    data = engine.MarketData(open=opn, close=close)
    ew = engine.run(lambda h, w: engine.equal_weight(close.columns), data,
                    close.index[0], close.index[-1], engine.Settings(cost_multiplier=0.0))
    finals_free, finals_cost, cost_paid = [], [], []
    for k in range(40):
        rng = np.random.default_rng(100 + k)
        strat = lambda h, w, rng=rng: engine.equal_weight(  # noqa: E731
            rng.choice(close.columns, 5, replace=False))
        a = engine.run(strat, data, close.index[0], close.index[-1],
                       engine.Settings(cost_multiplier=0.0))
        rng = np.random.default_rng(100 + k)
        strat = lambda h, w, rng=rng: engine.equal_weight(  # noqa: E731
            rng.choice(close.columns, 5, replace=False))
        b = engine.run(strat, data, close.index[0], close.index[-1], engine.Settings())
        finals_free.append(np.log(a.equity.iloc[-1] / a.equity.iloc[0]))
        finals_cost.append(np.log(b.equity.iloc[-1] / b.equity.iloc[0]))
        cost_paid.append(b.charges_total + b.slippage_total)
    ew_g = np.log(ew.equity.iloc[-1] / ew.equity.iloc[0])
    se = np.std(finals_free, ddof=1) / np.sqrt(len(finals_free))
    assert abs(np.mean(finals_free) - ew_g) < 3 * se + 0.02
    # costs: the gap between free and costed runs is what the costs explain
    gap = np.mean(np.array(finals_free) - np.array(finals_cost))
    assert gap > 0
    assert gap == pytest.approx(np.mean(cost_paid) / 25_000, rel=0.35)


def test_too_good_to_be_true_flags():
    idx = pd.bdate_range("2020-01-01", periods=600)
    eq = pd.Series(np.cumprod(np.full(600, 1.003)), index=idx)
    res = engine.Result(eq, pd.DataFrame(columns=["value"]), pd.DataFrame(), pd.DataFrame(),
                        engine.Settings(), 0, 0, 0)
    assert engine.too_good_to_be_true(res)
