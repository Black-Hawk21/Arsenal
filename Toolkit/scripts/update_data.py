"""Bring the database up to date. Run after market close on your session day.

One-time setup of EOD2 (its own folder, its own Python environment is safest because it
pins older pandas versions):
    git clone --recurse-submodules https://github.com/BennyThadikaran/eod2.git
    cd eod2 && python -m venv .venv && .venv/Scripts/pip install -r requirements.txt
    (Linux/Mac: .venv/bin/pip)

Then each time:
    python scripts/update_data.py --eod2 ../eod2 --eod2-python ../eod2/.venv/Scripts/python.exe

Steps: EOD2 sync from NSE -> copy into data/raw/eod2_mirror (never deletes) ->
[--refresh-actions: new corporate actions from NSE via jugaad-data] -> rebuild
data/arsenal.db -> repair unrecorded splits -> print freshness.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

from arsenal.data import pipeline, store  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--eod2", required=True, help="the eod2 repo folder (has src/init.py)")
    ap.add_argument("--eod2-python", default=None, help="Python of EOD2's environment")
    ap.add_argument("--skip-sync", action="store_true", help="use EOD2's data as it is")
    ap.add_argument("--refresh-actions", action="store_true")
    a = ap.parse_args()
    eod2 = Path(a.eod2)
    if not a.skip_sync:
        print("EOD2 sync ...")
        if pipeline.sync_eod2(eod2, a.eod2_python) != 0:
            sys.exit("EOD2 sync failed: see eod2/src/error.log. Nothing rebuilt.")
    print("mirror ...", pipeline.mirror(eod2 / "src" / "eod2_data"))
    if a.refresh_actions:
        print("corporate actions ...", pipeline.refresh_actions(), "rows")
    print("rebuild (about 3 minutes) ...")
    s = pipeline.rebuild(pipeline.MIRROR)
    print({k: s[k] for k in ("files", "rows", "repairs")})
    con = store.connect()
    last = dict(con.execute("SELECT key, value FROM meta").fetchall())["last_market_day"]
    con.close()
    age = (pd.Timestamp.today().normalize() - pd.Timestamp(last)).days
    print(f"Data through {last} ({age} days ago).")
    print("Optional full report: python scripts/run_data_checks.py")


if __name__ == "__main__":
    main()
