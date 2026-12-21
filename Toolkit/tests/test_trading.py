import numpy as np
import pandas as pd
import pytest

from arsenal.strategy import momentum as mom
from arsenal.trading import limits, orders, record


def market(n=40, days=400, seed=0):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2018-01-01", periods=days)
    drift = np.linspace(-0.001, 0.002, n)          # S39 trends up the most
    r = rng.normal(drift, 0.01, size=(days, n))
    return pd.DataFrame(100 * np.exp(np.cumsum(r, axis=0)), index=idx,
                        columns=[f"S{i:02d}" for i in range(n)])


def test_order_list_sells_dropouts_and_buys_top_ranked():
    close = market()
    members = list(close.columns)
    sc = orders.ranking(close, members, mom.MomentumParams())
    worst = sc.index[-1]
    best_new = [s for s in sc.index if s != worst][:3]
    o, _ = orders.order_list(close, members, {worst: 10}, cash=20_000,
                             p=mom.MomentumParams(n_hold=3, exit_rank=10))
    assert (o[o.side == "sell"].symbol == worst).all()
    assert set(o[o.side == "buy"].symbol) == set(best_new)
    assert (o.qty == o.qty.astype(int)).all()


def test_order_list_skips_shares_dearer_than_a_position():
    close = market()
    sc = orders.ranking(close, list(close.columns), mom.MomentumParams())
    top = sc.index[0]
    close.loc[:, top] *= 1000          # now one share costs more than a whole position
    o, _ = orders.order_list(close, list(close.columns), {}, cash=10_000,
                             p=mom.MomentumParams(n_hold=5))
    assert top not in set(o.symbol)
    assert len(o) == 5


def base_args(**kw):
    a = dict(last_price={"A": 100.0, "B": 200.0}, universe={"A", "B"}, signal_list={"A", "B"},
             equity=25_000, cash=25_000, peak_equity=25_000, held_value={})
    a.update(kw)
    return a


def test_limits_pass_clean_orders():
    o = pd.DataFrame([{"symbol": "A", "side": "buy", "qty": 25, "limit_price": 100.5}])
    assert limits.check_orders(o, **base_args()) == []


@pytest.mark.parametrize("order,rule", [
    ({"symbol": "A", "side": "buy", "qty": 25, "limit_price": 102.0}, "order price"),
    ({"symbol": "C", "side": "buy", "qty": 1, "limit_price": 100.0}, "no tips"),
    ({"symbol": "A", "side": "buy", "qty": 40, "limit_price": 100.0}, "size of one stock"),
    ({"symbol": "A", "side": "buy", "qty": 2.5, "limit_price": 100.0}, "whole shares"),
    ({"symbol": "A", "side": "buy", "qty": 25, "limit_price": None}, "limit orders only"),
])
def test_limits_block_bad_orders(order, rule):
    lp = {"A": 100.0, "B": 200.0, "C": 100.0}
    v = limits.check_orders(pd.DataFrame([order]), **base_args(last_price=lp))
    assert any(x.rule == rule for x in v), v


def test_limits_stop_buying_after_big_fall():
    o = pd.DataFrame([{"symbol": "A", "side": "buy", "qty": 10, "limit_price": 100.0}])
    lim = limits.Limits(worst_backtest_fall=0.30)          # stop at 45%
    v = limits.check_orders(o, **base_args(equity=13_000, cash=13_000, peak_equity=25_000), lim=lim)
    assert any(x.rule == "fall from peak" for x in v)


def test_no_margin_and_order_count():
    o = pd.DataFrame([{"symbol": "A", "side": "buy", "qty": 20, "limit_price": 100.0}] * 11)
    v = limits.check_orders(o, **base_args(cash=1_000))
    rules = {x.rule for x in v}
    assert "no margin" in rules and "orders per day" in rules


def test_kill_switch(monkeypatch, tmp_path):
    k = tmp_path / "KILL"
    k.write_text("stop")
    monkeypatch.setattr(limits, "KILL_SWITCH", k)
    o = pd.DataFrame([{"symbol": "A", "side": "buy", "qty": 1, "limit_price": 100.0}])
    assert any(x.rule == "kill switch" for x in limits.check_orders(o, **base_args()))


def test_data_check():
    a = pd.Series({"A": 100.0, "B": 100.0})
    b = pd.Series({"A": 101.0, "B": 50.0})
    v = limits.check_data(b, a, "2027-01-05", "2027-01-04")
    rules = [x.detail for x in v]
    assert any("expected" in d for d in rules) and any("unexplained" in d for d in rules)
    assert limits.check_data(b, a, "2027-01-05", "2027-01-05", known_actions={"B"}) == []


def test_top_up_rule():
    assert limits.top_up_allowed(26_000, 25_000)
    assert not limits.top_up_allowed(24_000, 25_000)


def test_trade_record_shortfall():
    o = pd.DataFrame([{"symbol": "A", "side": "buy", "qty": 10, "limit_price": 100.5, "reason": "t"}])
    ids = record.log_planned("2027-05", o, {"A": 100.0}, mode="paper")
    record.log_fill(ids[0], 100.3, 10, charges_actual=1.20)
    r = record.shortfall_report()
    assert r.iloc[0]["price_shortfall_rs"] == pytest.approx(3.0)
    assert r.iloc[0]["price_shortfall_pct"] == pytest.approx(0.003)
