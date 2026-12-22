"""Corporate actions: splits, bonuses and dividends.

Source: the corporate-actions database shipped with eod2_utils
(third_party/eod2_utils_actions/main.db, GPL-3, BennyThadikaran). The split and bonus
regular expressions and keyword rules below are copied from eod2_utils
`actions/make_adjustments.py`, so the factors match the ones EOD2 used to adjust its
prices. Dividend parsing is new.

A factor f means one old share became f shares on the ex-date, so prices before the
ex-date were divided by f and volumes before it must be multiplied by f.
"""
from __future__ import annotations

import re
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

IST = timezone(timedelta(hours=5, minutes=30))

# --- copied from eod2_utils/src/actions/make_adjustments.py -------------------------
SPLIT_RE = re.compile(r"(\d+\.?\d*)[\/\- a-z\.]+(\d+\.?\d*)")
BONUS_RE = re.compile(r"(\d+) ?: ?(\d+)")
# ------------------------------------------------------------------------------------

AMOUNT_RE = re.compile(r"\b(?:rs|re|inr)\b\.?\s*[-:]?\s*(\d+(?:\.\d+)?)", re.I)
PERCENT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*%")


def _split_factor(subject: str) -> float | None:
    s = subject.lower()
    if "consolidation" in s:
        i = s.index("consolidation")
    elif "spl" in s and ("split" in s or "splt" in s or "div" not in s):
        i = s.index("spl")
    else:
        return None
    m = SPLIT_RE.search(s[i:])
    if not m:
        return None
    old, new = float(m.group(1)), float(m.group(2))
    if old <= 0 or new <= 0:
        return None
    return old / new


def _bonus_factor(subject: str) -> float | None:
    s = subject.lower()
    if "bon" not in s:
        return None
    if any(k in s for k in ("deb", "pref", "ncrps ", "dvr")):
        return None
    i = s.index("bon")
    m = BONUS_RE.search(s[i:])
    if not m:
        return None
    a, b = int(m.group(1)), int(m.group(2))
    if b == 0:
        return None
    return 1 + a / b


def _dividend(subject: str) -> tuple[float | None, float | None]:
    """Return (rupees per share, percent of face value). One of them is usually None.

    Only the parts of the subject that talk about a dividend are read, so the rupee
    figures in "Face Value Split - From Rs 10 To Rs 2" are not taken for a dividend.
    """
    s = subject.lower()
    if "div" not in s:
        return None, None
    parts = re.split(r"/|&|\+|\band\b|,", s)
    rupees, pct = 0.0, 0.0
    found_rs = found_pct = False
    carry = False  # "Div-Int Re 2.5+Spl Re 2.5": the part after '+' is a special dividend
    for p in parts:
        is_div = "div" in p or (carry and "spl" in p and "split" not in p)
        if "split" in p or "face value" in p or "bonus" in p:
            is_div = False
        if not is_div:
            carry = False
            continue
        carry = True
        amts = AMOUNT_RE.findall(p)
        if amts:
            rupees += sum(float(a) for a in amts)
            found_rs = True
        else:
            ps = PERCENT_RE.findall(p)
            if ps:
                pct += sum(float(x) for x in ps)
                found_pct = True
    return (rupees if found_rs else None), (pct if found_pct else None)


def classify(subject: str) -> dict:
    """Read one action subject. Returns kind and its numbers."""
    split = _split_factor(subject)
    bonus = _bonus_factor(subject)
    div_rs, div_pct = _dividend(subject)
    return {"split_factor": split, "bonus_factor": bonus,
            "dividend_rs": div_rs, "dividend_pct": div_pct}


def _row(name: str, subject: str, d) -> dict:
    c = classify(subject or "")
    factor = 1.0
    if c["split_factor"]:
        factor *= c["split_factor"]
    if c["bonus_factor"]:
        factor *= c["bonus_factor"]
    return {"symbol": str(name).upper(), "ex_date": pd.Timestamp(d), "subject": subject,
            "factor": factor if factor != 1.0 else None,
            "dividend_rs": c["dividend_rs"], "dividend_pct": c["dividend_pct"]}


def load_actions(db_path: Path, extra_csv: Path | None = None) -> pd.DataFrame:
    """All actions as one table: symbol, ex_date, subject and the parsed numbers.

    `factor` combines split and bonus (a "Bonus 1:1 / Split 10 to 2" line gives 2 x 5).
    extra_csv (symbol, ex_date, subject): newer actions, e.g. from
    scripts/update_data.py --refresh-actions; rows already in the database are ignored.
    """
    con = sqlite3.connect(str(db_path))
    rows = con.execute(
        "SELECT s.name, a.subject, a.exDate FROM Actions a JOIN Stocks s ON s.id = a.stock_id "
        "WHERE a.exDate IS NOT NULL"
    ).fetchall()
    con.close()
    out = [_row(n, subj, datetime.fromtimestamp(int(ex), tz=IST).date()) for n, subj, ex in rows]
    df = pd.DataFrame(out)
    if extra_csv is not None and Path(extra_csv).exists():
        x = pd.read_csv(extra_csv)
        from .external import parse_dates
        x["ex_date"] = parse_dates(x["ex_date"]).to_numpy()
        x = x.dropna(subset=["ex_date"])
        seen = set(zip(df["symbol"], df["ex_date"], df["subject"].str.lower()))
        add = [_row(r.symbol, r.subject, r.ex_date) for r in x.itertuples()
               if (str(r.symbol).upper(), r.ex_date, str(r.subject).lower()) not in seen]
        if add:
            df = pd.concat([df, pd.DataFrame(add)], ignore_index=True)
    return df.sort_values(["symbol", "ex_date"]).reset_index(drop=True)


def cumulative_factor_after(dates: pd.DatetimeIndex, events: pd.DataFrame) -> pd.Series:
    """For each date t: product of split/bonus factors with ex_date > t.

    Multiply a raw volume on day t by this to put it in today's share units.
    Divide a raw per-share amount (a dividend) on day t by it to match adjusted prices.
    """
    f = pd.Series(1.0, index=dates)
    ev = events.dropna(subset=["factor"])
    for ex, fac in zip(ev["ex_date"], ev["factor"]):
        f[dates < ex] *= fac
    return f
