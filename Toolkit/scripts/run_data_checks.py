"""Run every data check and write reports/data_checks/.

    python scripts/run_data_checks.py

Takes about two minutes. Re-run after every data update.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from arsenal import config  # noqa: E402
from arsenal.backtest.holdout import last_insample_day  # noqa: E402
from arsenal.data import checks, liquidity, store, universe  # noqa: E402

OUT = config.REPORTS_DIR / "data_checks"
OUT.mkdir(parents=True, exist_ok=True)
IN_END = last_insample_day()


def md_table(df: pd.DataFrame, index=False) -> str:
    return df.to_markdown(index=index) if hasattr(df, "to_markdown") else df.to_string()


def main():
    lines = ["# Data checks", ""]
    con = store.connect()
    meta = dict(con.execute("SELECT key, value FROM meta").fetchall())
    actions = pd.read_sql_query("SELECT * FROM actions", con)
    inst = pd.read_sql_query("SELECT * FROM instruments", con)
    con.close()
    eq = inst[inst.kind == "equity"]
    lines += [f"Data through **{meta['last_market_day']}**. Hold-out starts "
              f"**{config.HOLDOUT_START}**.", "",
              f"- Equities: {len(eq)} ({int(eq.delisted.sum())} no longer trading, "
              f"{int((eq.source == 'eod2_git_history').sum())} recovered from eod2_data git history)",
              f"- Indices: {int((inst.kind == 'index').sum())}",
              f"- Price rows: {int(eq.n_rows.sum()) + int(inst[inst.kind=='index'].n_rows.sum()):,}",
              ""]

    # ---- quality checks over all dates
    print("loading panels ...")
    p = checks._equity_panels()
    close = p["close"]
    print("ohlc ...")
    v = checks.ohlc_violations(p)
    v.to_csv(OUT / "ohlc_violations.csv")
    print("splits ...")
    sa = checks.split_application(close, actions)
    sa.to_csv(OUT / "split_application.csv", index=False)
    print("jumps ...")
    j = checks.jumps(close, actions)
    j.to_csv(OUT / "jumps_over_20pct.csv", index=False)
    print("gaps ...")
    g = checks.long_gaps(close)
    g.to_csv(OUT / "long_gaps.csv", index=False)
    cp = checks.coarse_price_flags(close)
    cp.to_csv(OUT / "coarse_prices_below_rs2.csv")
    sc = checks.spot_check_sheet(close, actions)
    sc.to_csv(OUT / "broker_spot_check_sheet.csv", index=False)

    lines += ["## Data quality (all dates)", "",
              f"- OHLC inconsistent rows: {int(v.ohlc_inconsistent.sum())} in "
              f"{int((v.ohlc_inconsistent > 0).sum())} stocks; non-positive prices: "
              f"{int(v.nonpositive.sum())}",
              f"- Splits/bonuses checked: {len(sa)}; **not applied: "
              f"{int((sa.status == 'NOT APPLIED').sum())}** (see split_application.csv)",
              f"- Daily moves beyond 20%: {len(j)}", ""]
    if len(j):
        lines += [md_table(j.label.value_counts().rename("count").to_frame(), index=True), ""]
    lines += [f"- Trading gaps of 30+ calendar days: {len(g)} in {g.symbol.nunique()} stocks",
              f"- Stocks with adjusted closes below Rs 2 (rounding noise): {len(cp)}",
              "- Broker spot-check sheet: broker_spot_check_sheet.csv (10 recent splits/bonuses).",
              "  Roadmap phase 1 test: compare these closes with your broker's chart.", ""]

    # ---- stylized facts (in-sample only)
    print("stylized facts ...")
    lines += ["## Cont (2001) stylized facts, in-sample data only", ""]
    for name in ("NIFTY 50", "NIFTY 200"):
        c = store.load_panel("close", "2005-01-01", IN_END, symbols=[name], kind="index")[name]
        vol = store.load_panel("volume", "2005-01-01", IN_END, symbols=[name], kind="index")[name]
        r = np.log(c).diff()
        sf = checks.stylized_facts(r, vol)
        sf.to_csv(OUT / f"stylized_facts_{name.replace(' ', '').lower()}.csv", index=False)
        lines += [f"### {name} ({r.dropna().index[0].date()} to {r.index[-1].date()})", "",
                  md_table(sf), ""]

    print("universe ...")
    uni = universe.build_monthly_universe("2005-01-01", IN_END, n=200)
    uni.to_csv(config.REPORTS_DIR / "universe_top200_monthly_insample.csv", index=False)
    syms = sorted(uni.symbol.unique())
    lc = store.load_panel("close", "2005-01-01", IN_END, symbols=syms)
    lv = store.load_panel("adj_volume", "2005-01-01", IN_END, symbols=syms)
    # Each stock's returns only while it was in the universe, to keep illiquid years out
    inu = pd.DataFrame(False, index=lc.index, columns=lc.columns)
    for d, grp in uni.groupby("date"):
        nxt = uni.date[uni.date > d].min()
        rows = (inu.index > d) & ((inu.index <= nxt) if pd.notna(nxt) else True)
        inu.loc[rows, grp.symbol.tolist()] = True
    lr = np.log(lc).diff().where(inu)
    panel = checks.stylized_facts_panel(lr, lv)
    panel.to_csv(OUT / "stylized_facts_top200_stocks.csv")
    lines += [f"### Stocks: share passing, top-200 universe 2005 to {IN_END} "
              f"({panel['stocks'].max()} stocks with 3+ years in the universe)", "",
              md_table(panel.reset_index()), "",
              "Fact 3 (gain/loss asymmetry) often fails for single stocks, whose daily "
              "returns are usually right-skewed; Cont states it for indices.", ""]

    print("liquidity ...")
    last = uni[uni.date == uni.date.max()].symbol.tolist()
    s0 = (pd.Timestamp(IN_END) - pd.Timedelta(days=365)).strftime("%Y-%m-%d")
    o, h, l, c = (store.load_panel(f, s0, IN_END, symbols=last) for f in
                  ("open", "high", "low", "close"))
    tv = store.load_panel("traded_value", s0, IN_END, symbols=last)
    sp = liquidity.spreads_from_panels(o, h, l, c)
    sps = liquidity.spreads_from_panels(o, h, l, c, sign=True).add_suffix("_signed")
    am = liquidity.amihud(c, tv)
    liq = sp.join(sps).join(am).join(tv.median().rename("median_traded_value_rs"))
    liq = liq.join(uni[uni.date == uni.date.max()].set_index("symbol")["rank"])
    liq.sort_values("rank").to_csv(config.REPORTS_DIR / "liquidity_top200_2022.csv")
    q = liq[["spread_edge", "spread_cs", "spread_edge_signed", "spread_cs_signed"]].describe(
        percentiles=[.1, .25, .5, .75, .9])
    neg = (liq[["spread_edge_signed", "spread_cs_signed"]] < 0).mean()
    lines += ["## Spread estimates (EDGE and Corwin-Schultz), top 200 at end of 2022", "",
              "Full-window estimate over the last in-sample year. 0.004 = 0.4% spread.", "",
              md_table((q * 1).round(4).reset_index()), "",
              f"Signed estimates are negative for {neg.iloc[0]:.0%} (EDGE) and "
              f"{neg.iloc[1]:.0%} (CS) of stocks: large-cap spreads are too small for "
              "daily-bar estimators to measure stock by stock, so the unsigned per-stock "
              "numbers are biased up. Use the cross-sectional MEAN of the signed estimates "
              f"as the group's typical spread: EDGE {liq.spread_edge_signed.mean():.2%}, "
              f"CS {liq.spread_cs_signed.mean():.2%}. Slippage on a patient limit order is "
              "about half of that per side. The backtester default (0.10% per side) is "
              "deliberately above it.", "",
              "Detail: reports/liquidity_top200_2022.csv", ""]
    (OUT / "README.md").write_text("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
