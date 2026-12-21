"""Roadmap phase 3 checks for the momentum strategy, IN-SAMPLE ONLY (to 2022-12-31).

    python scripts/run_momentum_insample.py

Writes reports/momentum_insample/. Every run goes into data/trial_log.db. The hold-out
(2023 onward) is not read. Takes about five minutes.
"""
from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
warnings.filterwarnings("ignore", category=RuntimeWarning)

import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from arsenal import config  # noqa: E402
from arsenal.backtest import engine, triallog, validate  # noqa: E402
from arsenal.backtest.holdout import last_insample_day  # noqa: E402
from arsenal.data import store, universe  # noqa: E402
from arsenal.stats import bootstrap, metrics, overfitting  # noqa: E402
from arsenal.strategy import momentum as mom  # noqa: E402

OUT = config.REPORTS_DIR / "momentum_insample"
OUT.mkdir(parents=True, exist_ok=True)
IN_END = last_insample_day()
START = "2006-01-01"
WHY = "roadmap phase 3 pre-registered check (in-sample only)"


def fmt(st: dict) -> dict:
    keys = ["cagr", "ann_vol", "sharpe", "max_drawdown", "turnover"]
    return {k: (f"{st[k]:.1%}" if k in ("cagr", "ann_vol", "max_drawdown", "turnover")
                else f"{st[k]:.2f}") for k in keys if k in st}


def main():
    lines = ["# Momentum, in-sample checks (2006 to 2022)", "",
             "Hold-out (2023 onward) untouched. Every run below is in data/trial_log.db.", ""]
    uf = config.REPORTS_DIR / "universe_top200_monthly_insample.csv"
    uni = pd.read_csv(uf, parse_dates=["date"]) if uf.exists() else \
        universe.build_monthly_universe("2005-01-01", IN_END)
    syms = sorted(uni.symbol.unique())
    print(f"{len(syms)} symbols ever in the universe")
    o = store.load_panel("open", "2004-01-01", IN_END, symbols=syms)
    c = store.load_panel("close", "2004-01-01", IN_END, symbols=syms)
    dv = store.load_panel("dividend", "2004-01-01", IN_END, symbols=syms)
    inst = store.instruments(kind="equity").set_index("symbol")
    last_trade = pd.to_datetime(inst["last_date"]).reindex(c.columns)
    data = engine.MarketData(open=o, close=c, dividend=dv, last_trade=last_trade)
    p0 = mom.MomentumParams()
    # Roadmap rules: buy equal amounts, never trim or top up a stock you keep.
    st0 = engine.Settings(trade_band=1.0)

    # 1. look-ahead check on the score itself
    sample = pd.DatetimeIndex(uni.date.unique())[24::20]
    bad = engine.check_no_lookahead(mom.score_signal(p0, uni), data, sample)
    lines += ["## 1. Look-ahead check on the score", "",
              f"Score recomputed on data cut at {len(sample)} dates and compared with the full "
              f"run: **{'PASS' if not bad else 'FAIL ' + str(bad)}**.", ""]

    # 2. the default run
    print("default run ...")
    res0, s0 = validate.run_logged("momentum", mom.make_strategy(p0, uni), data, START, IN_END,
                                   st0, p0.as_dict(), WHY + ": default rules")
    res0.equity.to_csv(OUT / "equity_default.csv")
    res0.trades.to_csv(OUT / "trades_default.csv", index=False)
    res0.targets.to_csv(OUT / "holdings_default.csv", index=False)
    ew, sew = validate.run_logged("equal_weight_universe",
                                  lambda h, w: engine.equal_weight(
                                      [s for s in universe.members_on(uni, h.date)
                                       if s in h.close.columns]),
                                  data, START, IN_END, engine.Settings(cost_multiplier=0.0),
                                  {}, "benchmark: top-200 equal weight, no costs")
    n200 = store.load_panel("close", "2012-01-01", IN_END, symbols=["NIFTY 200"], kind="index")
    rows = [("Momentum top 10, exit below 30 (Rs 25,000, Zerodha, 0.1% slippage, no trims)", fmt(s0)),
            ("Top-200 universe, equal weight, no costs", fmt(sew))]
    if not n200.empty:
        n200 = n200.iloc[:, 0]
        sub = res0.equity[res0.equity.index >= n200.index[0]]
        ns = metrics.summary(n200.reindex(sub.index).ffill().dropna())
        ms = metrics.summary(sub)
        rows.append((f"Momentum, {sub.index[0].date()} on", fmt(ms)))
        rows.append(("NIFTY 200 price index (no dividends), same dates", fmt(ns)))
    tbl = pd.DataFrame([dict(name=n, **v) for n, v in rows])
    why = engine.too_good_to_be_true(res0)
    dl = engine.delay_test(mom.make_strategy(p0, uni), data, START, IN_END, st0)
    lines += ["## 2. Default rules", "", tbl.to_markdown(index=False), "",
              f"Charges paid: Rs {res0.charges_total:,.0f}; slippage: Rs {res0.slippage_total:,.0f};"
              f" dividends received: Rs {res0.dividends_total:,.0f}; trades: {len(res0.trades)}; "
              f"delisted while held: {len(res0.events)}.", "",
              f"Too-good-to-be-true flags: {why or 'none'}. One-day-delay test: Sharpe "
              f"{dl['sharpe']:.2f} -> {dl['sharpe_delayed']:.2f} "
              f"({'SUSPICIOUS' if dl['suspicious'] else 'normal'}).", ""]

    # 3. luck: bootstrap and Sharpe error bars
    r0 = res0.returns
    lo, hi = bootstrap.sharpe_interval(r0, reps=1000)
    dd = bootstrap.drawdown_distribution(r0, reps=1000)
    dd1y = bootstrap.drawdown_distribution(r0, horizon_days=config.TRADING_DAYS_PER_YEAR,
                                           reps=2000)
    yrs = len(r0) / config.TRADING_DAYS_PER_YEAR
    lines += ["## 3. How much is luck", "",
              f"- Sharpe {s0['sharpe']:.2f}; 90% stationary-bootstrap band {lo:.2f} to {hi:.2f}.",
              f"- IID standard error (Lo 2002) over {yrs:.1f} years: "
              f"{overfitting.sharpe_standard_error_iid(s0['sharpe'], yrs):.2f}.",
              f"- PSR (probability true Sharpe > 0): {overfitting.psr(r0):.3f}. "
              "Deflated Sharpe needs at least 5 logged trials and the papers to verify it.",
              f"- Worst fall in this backtest: {s0['max_drawdown']:.1%}. Bootstrap worst fall "
              f"over the same length: median {dd.median():.1%}, 95th percentile "
              f"{dd.quantile(0.95):.1%}.",
              f"- Roadmap stop rule (1.5 x worst backtest fall) gives "
              f"{1.5 * abs(s0['max_drawdown']):.0%}, which is unusable: the 2008 crash is in the "
              "sample. A usable alternative from the same data: the 95th percentile of the "
              f"worst fall within any one year of resampled returns is {dd1y.quantile(0.95):.0%}; "
              f"the 99th is {dd1y.quantile(0.99):.0%}. Decide your stop level in the "
              "strategy note before trading, not after a fall.", "",
              "Caveat: in-sample data still misses stocks delisted before 2022 (see "
              "README), so these numbers are biased up.", ""]

    # 4. robustness: costs doubled and +/-25% on each setting
    print("robustness ...")
    rob = []
    _, s = validate.run_logged("momentum", mom.make_strategy(p0, uni), data, START, IN_END,
                               engine.Settings(cost_multiplier=2.0, trade_band=1.0), p0.as_dict(),
                               WHY + ": costs doubled")
    rob.append(("costs doubled", s))
    for label, p in validate.perturbations(p0, ["n_hold", "exit_rank", "lookback_short",
                                                "lookback_long", "vol_window"]):
        if p.exit_rank < p.n_hold:
            continue
        _, s = validate.run_logged("momentum", mom.make_strategy(p, uni), data, START, IN_END,
                                   st0, p.as_dict(), WHY + ": " + label)
        rob.append((label, s))
    rt = pd.DataFrame([dict(change=l, **fmt(s)) for l, s in [("none (default)", s0)] + rob])
    beat = sum(1 for _, s in rob if s["cagr"] > sew["cagr"])
    lines += ["## 4. Robustness (roadmap: costs doubled; each setting moved 25%)", "",
              rt.to_markdown(index=False), "",
              f"{beat} of {len(rob)} variants beat the no-cost equal-weight universe on CAGR.", ""]

    # 5. random picks
    print("random picks ...")
    rp = validate.random_picks(uni, data, START, IN_END, st0, n_pick=10, runs=30)
    rp.to_csv(OUT / "random_picks.csv", index=False)
    se = rp.cagr_no_costs.std(ddof=1) / np.sqrt(len(rp))
    lines += ["## 5. Random picks (roadmap phase 2 test on real data)", "",
              "30 runs: 10 random stocks from each month's top 200, equal weight, a fresh "
              "draw every month. Each run done with no costs and with all costs.", "",
              f"- Universe equal weight, no costs: CAGR {sew['cagr']:.1%}",
              f"- Random picks, no costs: mean CAGR {rp.cagr_no_costs.mean():.1%} "
              f"(standard error {se:.1%}). Should be close to the line above: "
              f"**{'PASS' if abs(rp.cagr_no_costs.mean() - sew['cagr']) < max(3 * se, 0.02) else 'CHECK'}**",
              f"- Random picks, all costs (Rs 25,000, Zerodha): mean CAGR {rp.cagr_costs.mean():.1%}"
              f" (5th-95th pct {rp.cagr_costs.quantile(.05):.1%} to {rp.cagr_costs.quantile(.95):.1%})",
              f"- So costs take {rp.cagr_no_costs.mean() - rp.cagr_costs.mean():.1%} a year off a "
              "strategy that replaces most of its 10 stocks every month. On Rs 2,500 positions "
              "the fixed Rs 15.34 DP fee alone is 0.6% per sale. This is the roadmap's 'trade "
              "as little as you can' in numbers.", "",
              f"Momentum default (CAGR {s0['cagr']:.1%}) beats "
              f"{(rp.cagr_costs < s0['cagr']).mean():.0%} of the costed random runs.", ""]

    # 6. replica of Nifty200 Momentum 30
    print("replica ...")
    idx_m = store.load_panel("close", "2020-01-01", IN_END, symbols=["NIFTY200 MOMENTUM 30"],
                             kind="index")
    if not idx_m.empty:
        idx_m = idx_m.iloc[:, 0].dropna()
        p30 = mom.MomentumParams(n_hold=30, exit_rank=30)
        data_nodiv = engine.MarketData(open=o, close=c, dividend=None, last_trade=last_trade)
        rep, srep = validate.run_logged(
            "replica_nifty200_momentum30", mom.make_strategy(p30, uni), data_nodiv,
            "2019-11-01", IN_END,
            engine.Settings(capital=10_000_000, slippage=0.0, cost_multiplier=0.0,
                            execution_lag=21),
            p30.as_dict(), "code check: replica of the published index, price only",
            freq="SA")
        tr = validate.tracking(rep.equity, idx_m)
        pd.concat([rep.equity.rename("replica"), idx_m.rename("index")], axis=1).to_csv(
            OUT / "replica_vs_index.csv")
        lines += ["## 6. 30-stock replica vs NIFTY200 MOMENTUM 30 (code check)", "",
                  "Semi-annual: scored at the end of May and November, traded about 21 sessions "
                  "later (NSE's effective dates are in June and December). Equal weight (NSE "
                  "weights by free-float market cap x score; that data is not available here). "
                  "Price returns only, no costs. Universe: top 200 by traded value, not the "
                  "Nifty 200.", "",
                  pd.DataFrame([tr]).to_markdown(index=False), "",
                  "Roadmap pass test: the replica 'moves closely' with the index. Daily "
                  f"correlation {tr['corr_daily']:.2f}.", ""]

    # chart
    fig, ax = plt.subplots(figsize=(9, 4.5))
    (res0.equity / res0.equity.iloc[0]).plot(ax=ax, label="Momentum top 10 (all costs)")
    (ew.equity / ew.equity.iloc[0]).plot(ax=ax, label="Top-200 equal weight (no costs)")
    ax.set_yscale("log")
    ax.set_title("In-sample growth of Rs 1, 2006 to 2022 (log scale)")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUT / "equity_insample.png", dpi=110)
    lines += ["![equity](equity_insample.png)", "",
              f"Trials logged so far for 'momentum': {triallog.n_trials('momentum')}."]
    (OUT / "README.md").write_text("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
