"""Backtest the momentum strategy on bt (pmorissette/bt) with OpenAlgo's Indian charges.

    python scripts/backtest.py --reason "baseline, roadmap rules"
    python scripts/backtest.py --n-hold 5 --exit-rank 20 --reason "fewer stocks for Rs 25k"
    python scripts/backtest.py --start 2023-01-01 --end 2026-12-18 \
        --unlock-holdout "phase 3 final hold-out test" --reason "the one look"

--reason is required: the roadmap's "write the reason before the code". Every run is
written to the trial log. Ends after 2022 need --unlock-holdout (logged).
Writes reports/backtests/<date-time>/: equity.csv, transactions.csv, summary.md.
"""
from __future__ import annotations

import argparse
import sys
import warnings
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
warnings.filterwarnings("ignore")

import pandas as pd  # noqa: E402

from arsenal import config  # noqa: E402
from arsenal.backtest import holdout, triallog  # noqa: E402
from arsenal.data import external, store, universe  # noqa: E402
from arsenal.engines import bt_engine as be  # noqa: E402
from arsenal.stats import bootstrap, metrics, overfitting  # noqa: E402
from arsenal.strategy import momentum as mom  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reason", required=True)
    ap.add_argument("--start", default="2006-01-01")
    ap.add_argument("--end", default=holdout.last_insample_day())
    ap.add_argument("--unlock-holdout", default=None)
    ap.add_argument("--n-hold", type=int, default=10)
    ap.add_argument("--exit-rank", type=int, default=30)
    ap.add_argument("--lookback-short", type=int, default=126)
    ap.add_argument("--lookback-long", type=int, default=252)
    ap.add_argument("--vol-window", type=int, default=252)
    ap.add_argument("--skip-recent", type=int, default=0)
    ap.add_argument("--capital", type=float, default=25_000)
    ap.add_argument("--slippage", type=float, default=0.001)
    ap.add_argument("--cost-multiplier", type=float, default=1.0)
    a = ap.parse_args()
    holdout.check(a.end, unlock_reason=a.unlock_holdout)
    p = mom.MomentumParams(n_hold=a.n_hold, exit_rank=a.exit_rank, lookback_short=a.lookback_short,
                           lookback_long=a.lookback_long, vol_window=a.vol_window,
                           skip_recent=a.skip_recent)
    st = be.BtSettings(capital=a.capital, slippage=a.slippage, cost_multiplier=a.cost_multiplier)
    warm = (pd.Timestamp(a.start) - pd.Timedelta(days=700)).strftime("%Y-%m-%d")
    uf = config.REPORTS_DIR / "universe_top200_monthly_insample.csv"
    if uf.exists() and pd.Timestamp(a.end) <= pd.Timestamp(holdout.last_insample_day()):
        uni = pd.read_csv(uf, parse_dates=["date"])
    else:
        uni = universe.build_monthly_universe(warm, a.end, unlock_holdout=a.unlock_holdout)
    syms = sorted(uni.symbol.unique())
    kw = dict(symbols=syms, unlock_holdout=a.unlock_holdout)
    o = store.load_panel("open", warm, a.end, **kw)
    c = store.load_panel("close", warm, a.end, **kw)
    dv = store.load_panel("dividend", warm, a.end, **kw)
    inst = store.instruments(kind="equity").set_index("symbol")
    lt = pd.to_datetime(inst["last_date"]).reindex(c.columns)
    _, d = be.run_momentum(o, c, dv, lt, uni, a.start, a.end, p, st)
    eq = d["equity"]
    s = metrics.summary(eq)
    tx = d["transactions"]
    s["transactions"] = len(tx)
    tid = triallog.log_trial("momentum_bt", {**p.as_dict(), **st.__dict__}, a.start, a.end, s,
                             reason=a.reason)
    out = config.REPORTS_DIR / "backtests" / datetime.now().strftime("%Y%m%d-%H%M%S")
    out.mkdir(parents=True, exist_ok=True)
    eq.to_csv(out / "equity.csv")
    tx.to_csv(out / "transactions.csv")
    rows = [("Strategy", s)]
    tri = external.load_tri("NIFTY 200")
    bench = "NIFTY 200 TRI"
    if tri.empty:
        tri = store.load_panel("close", warm, a.end, symbols=["NIFTY 200"], kind="index",
                               unlock_holdout=a.unlock_holdout).iloc[:, 0]
        bench = "NIFTY 200 price index (no dividends: run fetch_on_laptop.py for the TRI)"
    b = tri.reindex(eq.index).ffill().dropna()
    if len(b) > 250:
        rows.append((bench, metrics.summary(b)))
        sub = eq.reindex(b.index)
        rows.append(("Strategy, same dates", metrics.summary(sub)))
    r = eq.pct_change().dropna()
    lo, hi = bootstrap.sharpe_interval(r, reps=500)
    n = triallog.n_trials("momentum_bt")
    lines = [f"# Backtest {out.name}", "", f"Reason: {a.reason}", "",
             f"Rules: {p.as_dict()}", f"Costs: {st.__dict__}", "",
             pd.DataFrame([{"series": k, **{m: v[m] for m in ("start", "end", "cagr", "ann_vol",
                                                             "sharpe", "max_drawdown")}}
                           for k, v in rows]).to_markdown(index=False, floatfmt=".3f"), "",
             f"Sharpe 90% bootstrap band: {lo:.2f} to {hi:.2f}. PSR(>0): {overfitting.psr(r):.3f}.",
             f"Transactions: {len(tx)}. Trial #{tid}; momentum_bt trials so far: {n}.",
             "Each trial you run makes the best one look better than it is: see the trial log."]
    (out / "summary.md").write_text("\n".join(lines))
    print("\n".join(lines))
    print(f"\n{out}")


if __name__ == "__main__":
    main()
