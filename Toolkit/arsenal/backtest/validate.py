"""Roadmap phase 3 pass tests, as code.

  * costs doubled          -> robustness(..., cost_multiplier=2)
  * every setting +/- 25%  -> robustness grid
  * random picks           -> random_picks: many random portfolios vs the universe average
  * replica of an index    -> tracking(): daily-return correlation and tracking error
Every run is written to the trial log, because each one is a version you looked at.
"""
from __future__ import annotations

from dataclasses import replace

import numpy as np
import pandas as pd

from ..stats import metrics
from . import engine, triallog


def run_logged(name: str, strategy, data: engine.MarketData, start, end,
               settings: engine.Settings, params: dict, reason: str, freq: str = "M",
               **kw) -> tuple[engine.Result, dict]:
    res = engine.run(strategy, data, start, end, settings, freq, **kw)
    stats = metrics.summary(res.equity, turnover=res.turnover())
    stats["charges"] = res.charges_total
    stats["slippage"] = res.slippage_total
    stats["dividends"] = res.dividends_total
    allp = {**params, **{k: v for k, v in settings.__dict__.items()}, "freq": freq}
    triallog.log_trial(name, allp, str(pd.Timestamp(start).date()), str(pd.Timestamp(end).date()),
                       stats, reason=reason)
    return res, stats


def perturbations(params, fields: list[str], pct: float = 0.25) -> list[tuple[str, object]]:
    """Each numeric field moved -pct and +pct, one at a time."""
    out = []
    for f in fields:
        v = getattr(params, f)
        for sgn in (-1, 1):
            nv = v * (1 + sgn * pct)
            nv = int(round(nv)) if isinstance(v, int) else nv
            out.append((f"{f} {'-' if sgn < 0 else '+'}{int(pct * 100)}% ({v}->{nv})",
                        replace(params, **{f: nv})))
    return out


def tracking(a: pd.Series, b: pd.Series, ppy: int = 248) -> dict:
    """Compare two equity / index series over their common dates."""
    x = pd.concat([a, b], axis=1, join="inner").dropna()
    ra, rb = x.iloc[:, 0].pct_change().dropna(), x.iloc[:, 1].pct_change().dropna()
    te = (ra - rb).std() * np.sqrt(ppy)
    yrs = (x.index[-1] - x.index[0]).days / 365.25
    return {"start": str(x.index[0].date()), "end": str(x.index[-1].date()),
            "corr_daily": float(ra.corr(rb)), "tracking_error_ann": float(te),
            "cagr_a": float((x.iloc[-1, 0] / x.iloc[0, 0]) ** (1 / yrs) - 1),
            "cagr_b": float((x.iloc[-1, 1] / x.iloc[0, 1]) ** (1 / yrs) - 1)}


def random_picks(universe_long: pd.DataFrame, data: engine.MarketData, start, end,
                 settings: engine.Settings, n_pick: int = 10, runs: int = 50,
                 seed: int = 0) -> pd.DataFrame:
    """Random n_pick stocks from each month's universe, equal weight, monthly.
    Each seed is run twice: with no costs and with `settings`' costs."""
    from ..data.universe import members_on
    free = engine.Settings(**{**settings.__dict__, "cost_multiplier": 0.0})
    out = []
    for k in range(runs):
        row = {"run": k}
        for label, st in (("no_costs", free), ("costs", settings)):
            rng = np.random.default_rng(seed + k)

            def strat(h, w, rng=rng):
                m = [s for s in members_on(universe_long, h.date) if s in h.close.columns]
                return engine.equal_weight(rng.choice(m, min(n_pick, len(m)), replace=False))

            res = engine.run(strat, data, start, end, st)
            row[f"cagr_{label}"] = metrics.cagr(res.equity)
            if label == "costs":
                row["costs_paid"] = res.charges_total + res.slippage_total
        out.append(row)
    return pd.DataFrame(out)
