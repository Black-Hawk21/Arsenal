"""Charges must reproduce the roadmap's table 'Cost of buying and then selling one stock'
(Solo quant roadmap 6 month, page 11-12), to the rupee."""
import pytest

from arsenal import costs

ROADMAP = [  # position size, Groww, Zerodha
    (2_500, 41, 21),
    (5_000, 47, 26),
    (10_000, 69, 38),
    (25_000, 126, 71),
]


@pytest.mark.parametrize("value,groww,zerodha", ROADMAP)
def test_round_trip_matches_roadmap(value, groww, zerodha):
    assert round(costs.round_trip(value, "zerodha")) == zerodha
    assert round(costs.round_trip(value, "groww")) == groww


def test_components_zerodha_10k():
    b = costs.order_charges("buy", 10_000, "zerodha")
    s = costs.order_charges("sell", 10_000, "zerodha")
    assert b.brokerage == 0 and s.brokerage == 0
    assert b.stt == pytest.approx(10.0) and s.stt == pytest.approx(10.0)
    assert b.stamp == pytest.approx(1.5) and s.stamp == 0
    assert b.dp == 0 and s.dp == pytest.approx(15.34)
    assert b.gst == pytest.approx(0.18 * (0.307 + 0.01))


def test_groww_brokerage_min_and_max():
    assert costs.order_charges("buy", 1_000, "groww").brokerage == 5.0      # 0.1% = 1 -> min 5
    assert costs.order_charges("buy", 50_000, "groww").brokerage == 20.0    # 0.1% = 50 -> max 20
    assert costs.order_charges("buy", 10_000, "groww").brokerage == pytest.approx(10.0)


def test_dp_once_per_stock_per_day():
    first = costs.order_charges("sell", 5_000, "zerodha")
    second = costs.order_charges("sell", 5_000, "zerodha", dp=False)
    assert first.total - second.total == pytest.approx(15.34)


def test_monthly_swap_cost_roadmap_claim():
    """Roadmap: Rs 25,000 in five stocks, swapping one a month costs about 1.3% a year at
    Zerodha and 2.2% at Groww (before slippage)."""
    pos = 5_000
    z = 12 * costs.round_trip(pos, "zerodha") / 25_000
    g = 12 * costs.round_trip(pos, "groww") / 25_000
    assert z == pytest.approx(0.013, abs=0.001)
    assert g == pytest.approx(0.022, abs=0.001)
