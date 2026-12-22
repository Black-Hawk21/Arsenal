"""Tracker phase 2 test: "your factor returns correlate closely with a published library".

    python scripts/factor_check.py --iima data/external/iima_factors_monthly.csv

Builds a monthly momentum factor (WML) from the database: each month-end, rank the
top-500 universe on the return from 12 months ago to 1 month ago, go long the top 30%
and short the bottom 30%, equal weight, hold one month, dividends included. Correlates
it with IIMA's WML over the in-sample months they share. Expect a high but not perfect
correlation: IIMA uses all listed firms with size breakpoints; this uses the 500 most
traded.
"""
from __future__ import annotations

import argparse
import sys
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
warnings.filterwarnings("ignore")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from arsenal.backtest.holdout import last_insample_day  # noqa: E402
from arsenal.data import external, store, universe  # noqa: E402


def our_wml(start="2005-01-01", end=None, n=500) -> pd.Series:
    end = end or last_insample_day()
    uni = universe.build_monthly_universe(start, end, n=n)
    syms = sorted(uni.symbol.unique())
    warm = (pd.Timestamp(start) - pd.Timedelta(days=420)).strftime("%Y-%m-%d")
    c = store.load_panel("close", warm, end, symbols=syms)
    dv = store.load_panel("dividend", warm, end, symbols=syms)
    tr = (c * (1 + (dv / c.shift(1)).fillna(0)).cumprod()).ffill()
    me = universe.month_ends(tr.index)
    m = tr.loc[me]
    mom = m.shift(1) / m.shift(12) - 1          # 12-1 month momentum at each month-end
    nxt = m.shift(-1) / m - 1                    # next month's return
    out = {}
    for d in me[12:-1]:
        mem = [s for s in universe.members_on(uni, d) if s in m.columns]
        x = mom.loc[d, mem].dropna()
        if len(x) < 50:
            continue
        k = int(len(x) * 0.3)
        hi, lo = x.nlargest(k).index, x.nsmallest(k).index
        out[me[me.get_loc(d) + 1]] = nxt.loc[d, hi].mean() - nxt.loc[d, lo].mean()
    return pd.Series(out, name="our_WML")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--iima", required=True)
    a = ap.parse_args()
    f = external.load_iima(a.iima)
    col = external.wml_column(f)
    iw = f[col]
    if iw.index.to_series().diff().dt.days.median() < 20:      # daily file: compound to months
        iw = (1 + iw / (100 if iw.abs().mean() > 0.05 else 1)).groupby(iw.index.to_period("M")).prod() - 1
        iw.index = iw.index.to_timestamp("M")
    iw.index = iw.index + pd.offsets.MonthEnd(0)
    ours = our_wml()
    ours.index = ours.index + pd.offsets.MonthEnd(0)
    j = pd.concat([ours, iw.rename("IIMA_WML")], axis=1, join="inner").dropna()
    corr = j.corr().iloc[0, 1]
    print(f"Months compared: {len(j)} ({j.index[0].date()} to {j.index[-1].date()})")
    print(f"Correlation of monthly WML: {corr:.2f}")
    print("Pass (tracker): close correlation; 0.7+ is reasonable given the different universes.")
    out = ROOT / "reports" / "factor_check.csv"
    j.to_csv(out)
    print(out)


if __name__ == "__main__":
    main()
