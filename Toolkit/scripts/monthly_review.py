"""Monthly review of live trading (roadmap phase 4-5: "monthly reviews comparing live
results with the backtest", "measured costs at or below what the backtest assumed").

    python scripts/monthly_review.py

Reads data/trade_record.db. Writes reports/live_review.md:
  * performance index (deposits stripped out), fall from peak vs your stop level
  * costs: actual vs what the backtest assumed, order by order and in total
  * the same rules replayed on bt over your live period, from your first session's
    equity: the gap between live and replay is execution, discipline and luck
  * NIFTY 200 TRI over the same dates when data/external has it
"""
from __future__ import annotations

import sys
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
warnings.filterwarnings("ignore")

import pandas as pd  # noqa: E402

from arsenal import config  # noqa: E402
from arsenal.data import external, store, universe  # noqa: E402
from arsenal.engines import bt_engine as be  # noqa: E402
from arsenal.live.session import LIVE_REASON, LiveSettings, open_lookup  # noqa: E402
from arsenal.strategy import momentum as mom  # noqa: E402
from arsenal.trading import record  # noqa: E402


def main():
    st = LiveSettings.load()
    src = "live" if not record.equity_history(source="live").empty else "paper"
    live = record.equity_history(source=src)
    if live.empty:
        sys.exit("No sessions recorded yet.")
    peak, fall = record.peak_and_fall(source=src)
    stop = st.stop_multiple * st.worst_backtest_fall
    lines = [f"# Review of the {src} account", "",
             f"Sessions: {len(live)} ({live['date'].min().date()} to {live['date'].max().date()}).",
             f"Performance since start: {live['index'].iloc[-1] / live['index'].iloc[0] - 1:+.1%}; "
             f"fall from peak {fall:.1%} (stop level {stop:.0%}: "
             f"{'STOP BUYING' if fall >= stop else 'ok'}).", ""]
    rep = record.shortfall_report(open_lookup=open_lookup)
    rep = rep[rep["mode"] == src] if len(rep) else rep
    known = rep[rep["open_price"].notna()] if len(rep) else rep
    if len(known):
        lines += ["## Costs vs backtest assumption", "",
                  f"Actual Rs {known.actual_rs.sum():,.2f} vs assumed Rs {known.backtest_assumed_rs.sum():,.2f} "
                  f"over {len(known)} fills; {known.within_assumption.astype(bool).mean():.0%} of fills "
                  "within the assumption.",
                  f"Average slippage from the open: {known.slippage_vs_open_pct.mean():+.3%} per fill "
                  "(backtest assumes +0.10%).",
                  f"Average shortfall from the decision close (includes the overnight move): "
                  f"{known.price_shortfall_pct.mean():+.3%}.", ""]
        if rep["charges_actual"].notna().any():
            g = rep["charges_gap_rs"].dropna()
            lines += [f"Contract-note charges minus model: Rs {g.sum():+,.2f} in total "
                      f"(roadmap pass: within a few rupees).", ""]
    if len(live) >= 2:
        start, end = live["date"].min(), live["date"].max()
        warm = (start - pd.Timedelta(days=700)).strftime("%Y-%m-%d")
        e = end.strftime("%Y-%m-%d")
        uni = universe.build_monthly_universe(warm, e, unlock_holdout=LIVE_REASON)
        syms = sorted(uni.symbol.unique())
        kw = dict(symbols=syms, unlock_holdout=LIVE_REASON)
        o, c, dv = (store.load_panel(f, warm, e, **kw) for f in ("open", "close", "dividend"))
        lt = pd.to_datetime(store.instruments(kind="equity").set_index("symbol")["last_date"]).reindex(c.columns)
        p = mom.MomentumParams(n_hold=st.n_hold, exit_rank=st.exit_rank)
        _, d = be.run_momentum(o, c, dv, lt, uni, start, e, p,
                               be.BtSettings(capital=float(live["equity"].iloc[0])))
        rep_eq = d["equity"]
        replay = rep_eq.iloc[-1] / rep_eq.iloc[0] - 1
        mine = live["index"].iloc[-1] / live["index"].iloc[0] - 1
        lines += ["## Live vs backtest replay (same rules, same dates)", "",
                  f"Live {mine:+.1%}, replay {replay:+.1%}, gap {mine - replay:+.1%}.",
                  "A gap beyond a few percent a year: check skipped orders, fills, timing.", ""]
        tri = external.load_tri("NIFTY 200")
        if not tri.empty:
            b = tri[(tri.index >= start) & (tri.index <= end)]
            if len(b) > 1:
                lines += [f"NIFTY 200 TRI over the same dates: {b.iloc[-1] / b.iloc[0] - 1:+.1%}.", ""]
    out = config.REPORTS_DIR / "live_review.md"
    out.write_text("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
