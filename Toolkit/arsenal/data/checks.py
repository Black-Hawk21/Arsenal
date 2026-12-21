"""Automatic data checks.

1. stylized_facts: Cont (2001), "Empirical properties of asset returns: stylized facts
   and statistical issues" (repo: 02 Data engineering/010). Nine of his eleven facts can
   be tested on daily data; facts 5 (intermittency) and 11 (asymmetry in time scales)
   are left out. The tracker's pass test for the data phase: "your data shows Cont's
   stylized facts".
2. data_quality: OHLC consistency, non-positive prices, jumps over 20% classified
   against corporate actions, whether each split/bonus was applied, long gaps.
3. spot_check_sheet: prices around recent splits/bonuses for you to compare with your
   broker's chart (roadmap phase 1 pass test).

The quality checks read every date, hold-out included, because they look for broken
data, not for strategy returns. Each such read is logged as a hold-out unlock with the
reason "data-quality checks".
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from . import store

DQ_REASON = "data-quality checks only (no strategy returns computed)"


# ------------------------------------------------------------------ stylized facts

def acf(x: np.ndarray, lags: int) -> np.ndarray:
    x = np.asarray(x, dtype=float)
    x = x[~np.isnan(x)]
    x = x - x.mean()
    d = (x * x).sum()
    return np.array([(x[k:] * x[:-k]).sum() / d for k in range(1, lags + 1)])


def hill_tail_index(r: np.ndarray, tail_frac: float = 0.05) -> float:
    """Hill estimator of the tail index of |r| using the largest `tail_frac` share."""
    a = np.sort(np.abs(r[~np.isnan(r)]))[::-1]
    k = max(int(len(a) * tail_frac), 10)
    if len(a) <= k + 1 or a[k] <= 0:
        return np.nan
    return 1.0 / np.mean(np.log(a[:k] / a[k]))


def _agg(r: pd.Series, n: int) -> np.ndarray:
    v = r.dropna().to_numpy()
    m = len(v) // n
    return v[: m * n].reshape(m, n).sum(axis=1)


def stylized_facts(log_ret: pd.Series, volume: pd.Series | None = None,
                   garch: bool = True) -> pd.DataFrame:
    """Test Cont's facts on one daily log-return series. Returns one row per fact."""
    r = log_ret.dropna()
    x = r.to_numpy()
    rows = []

    a = acf(x, 10)
    rows.append(("1 Absence of autocorrelation", "mean |acf(r)|, lags 1-10",
                 np.mean(np.abs(a)), "< 0.10", np.mean(np.abs(a)) < 0.10))

    kurt = stats.kurtosis(x)
    alpha = hill_tail_index(x)
    rows.append(("2 Heavy tails", "excess kurtosis; Hill tail index",
                 f"{kurt:.1f}; {alpha:.2f}", "kurtosis > 1 and 2 < index < 5",
                 bool(kurt > 1 and 2 < alpha < 5)))

    q01, q99 = np.quantile(x, [0.01, 0.99])
    rows.append(("3 Gain/loss asymmetry", "skewness; |1% quantile| / 99% quantile",
                 f"{stats.skew(x):.2f}; {abs(q01) / q99:.2f}",
                 "skew < 0 or ratio > 1 (stocks often fail: informational)",
                 bool(stats.skew(x) < 0 or abs(q01) / q99 > 1)))

    k1, k5, k21 = stats.kurtosis(x), stats.kurtosis(_agg(r, 5)), stats.kurtosis(_agg(r, 21))
    rows.append(("4 Aggregational Gaussianity", "excess kurtosis daily > weekly > monthly",
                 f"{k1:.1f} > {k5:.1f} > {k21:.1f}", "falls with horizon",
                 bool(k1 > k5 and k1 > k21)))

    aa = acf(np.abs(x), 20)
    rows.append(("6 Volatility clustering", "mean acf(|r|), lags 1-20",
                 aa.mean(), "> 0.10 and all 20 lags > 0",
                 bool(aa.mean() > 0.10 and (aa > 0).all())))

    if garch and len(x) > 500:
        try:
            from arch import arch_model
            res = arch_model(x * 100, vol="GARCH", p=1, q=1, mean="Constant",
                             dist="normal").fit(disp="off")
            z = res.std_resid[~np.isnan(res.std_resid)]
            kz = stats.kurtosis(z)
            rows.append(("7 Conditional heavy tails", "excess kurtosis of GARCH(1,1) residuals",
                         f"{kz:.1f} (raw {kurt:.1f})", "> 0 but below raw kurtosis",
                         bool(0 < kz < kurt)))
        except Exception as e:  # pragma: no cover
            rows.append(("7 Conditional heavy tails", "GARCH failed", str(e)[:40], "", False))

    lags = np.arange(1, 101)
    aa100 = acf(np.abs(x), 100)
    # Fit only lags whose autocorrelation is above the noise band 2/sqrt(n); including
    # lags that are pure noise drags the slope up.
    ok = aa100 > 2 / np.sqrt(len(x))
    if ok.sum() > 10:
        beta = -np.polyfit(np.log(lags[ok]), np.log(aa100[ok]), 1)[0]
    else:
        beta = np.nan
    rows.append(("8 Slow decay of acf(|r|)", "power-law exponent beta, significant lags of 1-100",
                 beta, "0.2-0.4 in Cont; pass if 0.1-0.6", bool(0.1 <= beta <= 0.6)))

    lev = [np.corrcoef(x[:-k], np.abs(x[k:]))[0, 1] for k in range(1, 11)]
    rows.append(("9 Leverage effect", "mean corr(r_t, |r_t+k|), k 1-10",
                 np.mean(lev), "< 0 (strongest for indices)", bool(np.mean(lev) < 0)))

    if volume is not None:
        v = np.log(volume.reindex(r.index).replace(0, np.nan))
        v = v - v.rolling(60, min_periods=20).mean()  # detrend: volume grows over decades
        m = v.notna()
        c = np.corrcoef(v[m], np.abs(r[m]))[0, 1] if m.sum() > 100 else np.nan
        rows.append(("10 Volume/volatility correlation", "corr(detrended log volume, |r|)",
                     c, "> 0", bool(c > 0)))

    df = pd.DataFrame(rows, columns=["fact", "statistic", "value", "expected", "pass"])
    df["value"] = [f"{v:.3f}" if isinstance(v, float) else v for v in df["value"]]
    return df


def stylized_facts_panel(log_ret: pd.DataFrame, volume: pd.DataFrame | None = None,
                         min_obs: int = 750) -> pd.DataFrame:
    """Share of stocks passing each fact (GARCH skipped for speed)."""
    out = []
    for s in log_ret.columns:
        r = log_ret[s].dropna()
        if len(r) < min_obs:
            continue
        v = volume[s] if volume is not None and s in volume else None
        t = stylized_facts(r, v, garch=False)
        t["symbol"] = s
        out.append(t[["symbol", "fact", "pass"]])
    if not out:
        return pd.DataFrame()
    allf = pd.concat(out)
    return (allf.groupby("fact")["pass"].agg(["mean", "count"])
            .rename(columns={"mean": "share_passing", "count": "stocks"}))


# ------------------------------------------------------------------ data quality

def _equity_panels(start="1995-01-01", end="2100-01-01", db_path=None):
    kw = dict(db_path=db_path, unlock_holdout=DQ_REASON)
    end = min(pd.Timestamp(end), pd.Timestamp.today()).strftime("%Y-%m-%d")
    return {f: store.load_panel(f, start, end, **kw) for f in ("open", "high", "low", "close")}


def ohlc_violations(p: dict) -> pd.DataFrame:
    o, h, l, c = p["open"], p["high"], p["low"], p["close"]
    tol = 0.051  # EOD2 rounds adjusted prices to 0.05
    bad = ((l > o + tol) | (l > c + tol) | (h < o - tol) | (h < c - tol) | (l > h + tol))
    nonpos = (c <= 0) | (o <= 0)
    s = bad.stack()
    n = nonpos.stack()
    return pd.DataFrame({"ohlc_inconsistent": s[s].groupby(level=1).size(),
                         "nonpositive": n[n].groupby(level=1).size()}).fillna(0).astype(int)


def jumps(close: pd.DataFrame, actions: pd.DataFrame, threshold: float = 0.20) -> pd.DataFrame:
    """Close-to-close moves beyond +/-threshold, each labelled with a likely cause.

    Labels: unapplied split/bonus, demerger (EOD2 does not adjust these), rights issue,
    after a trading gap (suspension or relisting), circuit-limit move (~20%), price below
    Rs 2 (tick rounding), or other (may be real: check it).
    """
    rows = []
    act = actions.copy()
    act["ex_date"] = pd.to_datetime(act["ex_date"])
    by_sym = {s: g for s, g in act.groupby("symbol")}
    for s in close.columns:
        c = close[s].dropna()
        if len(c) < 2:
            continue
        r = c / c.shift(1) - 1
        gapdays = pd.Series(c.index, index=c.index).diff().dt.days
        hit = r[r.abs() > threshold]
        ev = by_sym.get(s)
        for d, ret in hit.items():
            label, subject = "other", ""
            prev = c.index[c.index.get_loc(d) - 1]
            if ev is not None:
                near = ev[(ev["ex_date"] > prev) & (ev["ex_date"] <= d)]
                if len(near):
                    subject = "; ".join(near["subject"].astype(str))
                    f = near["factor"].dropna().prod() if near["factor"].notna().any() else None
                    if f and abs(np.log1p(ret) + np.log(f)) < 0.15:
                        label = "unapplied split/bonus"
                    elif "demerg" in subject.lower() or "arrangement" in subject.lower():
                        label = "demerger / scheme (not adjusted)"
                    elif "right" in subject.lower():
                        label = "rights issue (not adjusted)"
            if label == "other" and gapdays.loc[d] > 10:
                label = "after trading gap"
            elif label == "other" and 0.195 < abs(ret) <= 0.2051:
                label = "circuit-limit move (~20%)"
            elif label == "other" and min(c.loc[prev], c.loc[d]) < 2:
                label = "price below Rs 2 (tick rounding)"
            rows.append((s, d.date(), round(ret, 4), int(gapdays.loc[d]), label, subject[:80]))
    return pd.DataFrame(rows, columns=["symbol", "date", "return", "days_since_prev_close",
                                       "label", "action_subject"])


def split_application(close: pd.DataFrame, actions: pd.DataFrame) -> pd.DataFrame:
    """For every split/bonus inside a stock's data, was the price history adjusted?"""
    rows = []
    act = actions.dropna(subset=["factor"]).copy()
    act["ex_date"] = pd.to_datetime(act["ex_date"])
    act = act[(act["factor"] - 1).abs() > 0.05]
    for s, g in act.groupby("symbol"):
        if s not in close.columns:
            continue
        c = close[s].dropna()
        for ex, f, subj in zip(g["ex_date"], g["factor"], g["subject"]):
            pos = c.index.searchsorted(ex)
            if pos == 0 or pos >= len(c) or (c.index[pos] - ex).days > 7:
                continue
            ret = c.iloc[pos] / c.iloc[pos - 1] - 1
            # Unapplied means the observed move is close to the move the factor implies
            # (within a third of it). A 1:10 bonus implies -9%, so a +3% day is fine.
            unapplied = abs(np.log1p(ret) + np.log(f)) < abs(np.log(f)) / 3
            rows.append((s, ex.date(), round(f, 4), round(ret, 4),
                         "NOT APPLIED" if unapplied else "ok", subj[:80]))
    return pd.DataFrame(rows, columns=["symbol", "ex_date", "factor", "return_on_ex",
                                       "status", "subject"])


def long_gaps(close: pd.DataFrame, min_days: int = 30) -> pd.DataFrame:
    rows = []
    for s in close.columns:
        idx = close[s].dropna().index
        if len(idx) < 2:
            continue
        g = pd.Series(idx[1:] - idx[:-1], index=idx[1:]).dt.days
        for d, n in g[g >= min_days].items():
            rows.append((s, (d - pd.Timedelta(days=int(n))).date(), d.date(), int(n)))
    return pd.DataFrame(rows, columns=["symbol", "last_before", "first_after", "calendar_days"])


def coarse_price_flags(close: pd.DataFrame, max_price: float = 2.0) -> pd.DataFrame:
    """EOD2 rounds adjusted prices to Rs 0.05. Below about Rs 2 that rounding alone moves
    daily returns by 2.5% or more, so early history of heavily split stocks is noisy."""
    m = (close < max_price) & close.notna()
    n = m.sum()
    n = n[n > 0]
    first = close.where(m).apply(lambda col: col.first_valid_index())
    last = close.where(m).apply(lambda col: col.last_valid_index())
    return pd.DataFrame({"days_below": n, "first": first[n.index], "last": last[n.index]})


def spot_check_sheet(close: pd.DataFrame, actions: pd.DataFrame, n: int = 10,
                     since: str = "2021-01-01") -> pd.DataFrame:
    """Ten recent splits/bonuses in liquid stocks: closes from two days before to two
    days after the ex-date. Compare these with your broker's (adjusted) chart."""
    act = actions.dropna(subset=["factor"]).copy()
    act["ex_date"] = pd.to_datetime(act["ex_date"])
    act = act[(act["ex_date"] >= since) & ((act["factor"] - 1).abs() > 0.05)]
    act = act[act["symbol"].isin(close.columns)]
    liq = close.notna().sum()
    act = act.assign(n=act["symbol"].map(liq)).sort_values(["n", "ex_date"], ascending=False)
    act = act.drop_duplicates("symbol").head(n)
    rows = []
    for s, ex, f, subj in zip(act["symbol"], act["ex_date"], act["factor"], act["subject"]):
        c = close[s].dropna()
        pos = c.index.searchsorted(ex)
        for k in range(max(pos - 2, 0), min(pos + 3, len(c))):
            rows.append((s, subj[:60], ex.date(), c.index[k].date(), c.iloc[k],
                         "ex-date" if k == pos else ""))
    return pd.DataFrame(rows, columns=["symbol", "action", "ex_date", "date", "adjusted_close",
                                       "note"])
