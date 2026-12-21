"""Checks against the real database (skipped if data/arsenal.db is not built)."""
import numpy as np
import pandas as pd
import pytest

from arsenal.data import checks, store, universe
from tests.conftest import needs_db

pytestmark = needs_db
DQ = checks.DQ_REASON


def test_itc_2005_split_repaired():
    x = store.load_ohlcv("ITC", "2005-09-15", "2005-09-27")
    r = x["close"].pct_change().dropna()
    assert r.abs().max() < 0.15   # raw data showed -92.7% on 21 Sep 2005


def test_reliance_2024_bonus_adjusted():
    x = store.load_ohlcv("RELIANCE", "2024-10-21", "2024-10-31", unlock_holdout=DQ)
    assert x["close"].pct_change().abs().max() < 0.05
    # volume before the 1:1 bonus is doubled into today's share units
    assert x.loc["2024-10-25", "adj_volume"] == pytest.approx(2 * x.loc["2024-10-25", "volume"])


def test_dividends_present():
    x = store.load_ohlcv("ITC", "2015-01-01", "2022-12-31")
    assert (x["dividend"] > 0).sum() >= 8   # ITC pays every year


def test_delisted_stocks_are_kept():
    inst = store.instruments(kind="equity")
    assert inst["delisted"].sum() > 100
    assert (inst["source"] == "eod2_git_history").sum() > 100


def test_universe_is_point_in_time():
    """Ranking on a past month-end must not change when later data is removed."""
    full = universe.build_monthly_universe("2014-01-01", "2016-12-31", n=200)
    d = sorted(full["date"].unique())[12]
    cut = universe.build_monthly_universe("2014-01-01", str(pd.Timestamp(d).date()), n=200)
    a = full[full.date == d].sort_values("rank").symbol.tolist()
    b = cut[cut.date == d].sort_values("rank").symbol.tolist()
    assert a == b and len(a) == 200


def test_index_series_present():
    for name in ("NIFTY 50", "NIFTY 200", "NIFTY200 MOMENTUM 30", "NIFTY 1D RATE INDEX"):
        x = store.load_panel("close", "2021-01-01", "2022-12-31", symbols=[name], kind="index")
        assert not x.empty, name


def test_stylized_facts_nifty50():
    c = store.load_panel("close", "2012-01-01", "2022-12-31", symbols=["NIFTY 50"], kind="index")
    r = np.log(c.iloc[:, 0]).diff()
    sf = checks.stylized_facts(r, garch=False)
    assert sf["pass"].sum() >= len(sf) - 1
