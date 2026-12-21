"""Run this on YOUR laptop: it reaches NSE, which the machine that built this toolkit
could not. NOT TESTED there for that reason; if NSE changes its pages, fix the call
here, not the rest of the toolkit.

    pip install jugaad-data
    python scripts/fetch_on_laptop.py

Downloads total-return (dividends included) history for the benchmarks the roadmap asks
for, into data/external/:
  * NIFTY 200 TRI                 - the hold-out benchmark ("beats the Nifty 200 with
                                    dividends included")
  * NIFTY200 MOMENTUM 30 TRI      - for the replica test, back to 2005 (NSE back-filled it)
  * NIFTY 50 TRI
The database only has price indices (no dividends) from EOD2, and only from 2012.

Also do by hand (free, needs a browser):
  * IIM Ahmedabad's Indian Fama-French-Momentum factor library: download the daily
    factor file into data/external/iima_factors.csv (tracker paper 013, Agarwalla et al.).
"""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "external"
OUT.mkdir(parents=True, exist_ok=True)

INDICES = ["NIFTY 200", "NIFTY200 MOMENTUM 30", "NIFTY 50"]


def main():
    try:
        from jugaad_data.nse import index_tri_raw
    except ImportError:
        sys.exit("pip install jugaad-data first")
    import pandas as pd
    for name in INDICES:
        print(f"downloading {name} TRI ...")
        rows = index_tri_raw(name, name, date(2005, 1, 1), date.today())
        df = pd.DataFrame(rows)
        f = OUT / f"{name.replace(' ', '_').lower()}_tri.csv"
        df.to_csv(f, index=False)
        print(f"  {len(df)} rows -> {f}  columns: {list(df.columns)}")


if __name__ == "__main__":
    main()
