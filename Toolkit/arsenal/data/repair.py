"""Repair splits and bonuses that EOD2 never adjusted (mostly before 2011).

Why: the eod2_utils corporate-actions table has gaps before 2011, so some old splits were
never applied. Example: ITC closes Rs 643 on 20 Sep 2005 and Rs 47 on 21 Sep 2005 (its
10:1 split plus 1:2 bonus), with volume up about 30x. Left alone, a backtest sees a 93%
loss that never happened.

Rule for an automatic repair (all must hold):
  * one-day move of -47% or worse (or +90% or better for a consolidation)
  * the move matches a standard ratio k (2, 2.5, 3, 4, 5, 6, 8, 10, 15, 20, 25, 50, 100)
    within 10%, and clearly better than the next standard ratio
  * the new price level holds: median close of the next 5 sessions x k is within
    0.80-1.25 of the previous close
  * volume changes by about k: median volume of the next 20 sessions / previous 20 is
    between k/3 and 3k
  * no trading gap over 10 days, no scheme/demerger/amalgamation/capital reduction within
    10 days, no rights issue or dividend of 20%+ of the price within 10 days, no
    split/bonus recorded within 10 days, prices at least Rs 2 on both sides,
    and the median stock that day did not fall more than 5%
The repair divides all earlier prices by k and multiplies their volume factor by k, which
is exactly what EOD2 does for recorded splits. Every repair is stored in the `repairs`
table so it can be undone or checked by hand.

Moves that match smaller ratios (1.25-1.5, i.e. bonuses 1:4, 1:3, 1:2) look too much
like real 20%-circuit falls to repair automatically; they are listed as "flag".
"""
from __future__ import annotations

import re
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

NICE = np.array([1.25, 4 / 3, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10, 15, 20, 25, 50, 100])
FV_RE = re.compile(r"r[se]\.?\s*(\d+(?:\.\d+)?)\s*(?:/-)?\s*(?:per\s*share\s*)?to\s*r[se]\.?\s*"
                   r"(\d+(?:\.\d+)?)", re.I)
SCHEME_WORDS = ("demerg", "scheme", "arrangement", "amalgam", "capital reduction",
                "reduction of capital", "merger")


def detect(close: pd.DataFrame, volume: pd.DataFrame, actions: pd.DataFrame,
           min_move: float = 0.20) -> pd.DataFrame:
    act = actions.copy()
    act["ex_date"] = pd.to_datetime(act["ex_date"])
    by_sym = {s: g for s, g in act.groupby("symbol")}
    mkt = (close / close.shift(1) - 1).median(axis=1)
    rows = []
    for s in close.columns:
        cs = close[s].dropna()
        if len(cs) < 30:
            continue
        vs = volume[s].reindex(cs.index)
        r = cs / cs.shift(1) - 1
        gap = pd.Series(cs.index, index=cs.index).diff().dt.days
        ev = by_sym.get(s)
        for d in r.index[(r < -min_move) | (r > 0.5)]:
            i = cs.index.get_loc(d)
            if i < 20 or i + 20 > len(cs):
                continue
            ret = r.iloc[i]
            if not np.isfinite(ret) or ret <= -0.999 or cs.iloc[i - 1] <= 0:
                continue
            k_obs = 1 / (1 + ret)
            split = k_obs > 1
            kk = k_obs if split else 1 / k_obs
            devs = np.abs(np.log(NICE / kk))
            order = np.argsort(devs)
            nice, dev, dev2 = float(NICE[order[0]]), float(devs[order[0]]), float(devs[order[1]])
            lvl = cs.iloc[i:i + 5].median() / cs.iloc[i - 1] * (nice if split else 1 / nice)
            vb, va = vs.iloc[i - 20:i].median(), vs.iloc[i:i + 20].median()
            vr = va / vb if vb and vb > 0 else np.nan
            vexp = nice if split else 1 / nice
            vol_ok = bool(vr == vr and vexp / 3 < vr < vexp * 3)
            lvl_ok = bool(0.80 < lvl < 1.25)
            reasons = []
            if dev > 0.10:
                reasons.append("ratio not standard")
            if dev2 - dev < 0.06:
                reasons.append("two standard ratios fit")
            if gap.iloc[i] > 10:
                reasons.append("trading gap")
            if min(cs.iloc[i - 1], cs.iloc[i]) < 2:
                reasons.append("price below Rs 2")
            if mkt.get(d, 0) < -0.05:
                reasons.append("market-wide fall")
            subj = ""
            if ev is not None:
                near = ev[(ev["ex_date"] - d).abs() <= pd.Timedelta(days=10)]
                subj = "; ".join(near["subject"].astype(str))
                low = subj.lower()
                if any(w in low for w in SCHEME_WORDS):
                    reasons.append("scheme/demerger nearby")
                if near["factor"].notna().any():
                    reasons.append("recorded split/bonus nearby")
                if "right" in low:
                    reasons.append("rights issue nearby")
                if (near["dividend_rs"].fillna(0) >= 0.2 * cs.iloc[i - 1]).any():
                    reasons.append("large dividend nearby")
            if not vol_ok:
                reasons.append("volume did not change by ~k")
            if not lvl_ok:
                reasons.append("new level did not hold")
            # A face-value change written in a nearby subject ("Rs 10 to Re 1") that EOD2's
            # parser skipped: trust its ratio if it is within 25% of the observed move.
            fv = FV_RE.search(subj) if subj else None
            note = ""
            if fv and float(fv.group(2)) > 0:
                k_fv = float(fv.group(1)) / float(fv.group(2))
                if k_fv > 1 and split and abs(np.log(k_fv / kk)) < 0.25:
                    nice, note = k_fv, "factor from action subject"
                    reasons = [x for x in reasons if x not in
                               ("ratio not standard", "two standard ratios fit")]
            if not reasons:
                decision = "repair" if nice >= 2 else "flag"
            elif set(reasons) <= {"ratio not standard", "two standard ratios fit"} and dev < 0.2:
                decision = "flag"
            else:
                decision = "ignore"
            rows.append({"symbol": s, "date": d, "return": round(ret, 4),
                         "factor": nice if split else 1 / nice, "ratio_dev": round(dev, 3),
                         "level_check": round(lvl, 3), "volume_ratio": round(vr, 2),
                         "decision": decision, "why_not": "; ".join(reasons),
                         "actions_near": subj[:120], "note": note})
    out = pd.DataFrame(rows)
    return out


def apply(db_path: Path, repairs: pd.DataFrame) -> int:
    """Apply decision == 'repair' rows to the px table and record them."""
    rep = repairs[repairs["decision"] == "repair"]
    con = sqlite3.connect(str(db_path))
    con.execute("""CREATE TABLE IF NOT EXISTS repairs(symbol TEXT, date TEXT, factor REAL,
                   return_before REAL, volume_ratio REAL, note TEXT)""")
    n = 0
    for _, r in rep.iterrows():
        sid = con.execute("SELECT sid FROM instruments WHERE symbol = ?", (r["symbol"],)).fetchone()
        if not sid:
            continue
        d = int(pd.Timestamp(r["date"]).strftime("%Y%m%d"))
        k = float(r["factor"])
        con.execute(
            "UPDATE px SET o = CAST(ROUND(o / ?) AS INTEGER), h = CAST(ROUND(h / ?) AS INTEGER), "
            "l = CAST(ROUND(l / ?) AS INTEGER), c = CAST(ROUND(c / ?) AS INTEGER), "
            "f = COALESCE(f, 1.0) * ? WHERE sid = ? AND d < ?",
            (k, k, k, k, k, sid[0], d))
        con.execute("UPDATE dividends SET amount = amount / ? WHERE sid = ? AND d < ?",
                    (k, sid[0], d))
        con.execute("INSERT INTO repairs VALUES (?,?,?,?,?,?)",
                    (r["symbol"], pd.Timestamp(r["date"]).strftime("%Y-%m-%d"), k,
                     r["return"], r["volume_ratio"],
                     "auto: unrecorded split/bonus" + (f" ({r['note']})" if r.get("note") else "")))
        n += 1
    con.commit()
    con.close()
    return n
