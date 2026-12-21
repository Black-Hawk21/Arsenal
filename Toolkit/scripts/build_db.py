"""Build data/arsenal.db from EOD2 data, then repair unrecorded splits.

    git clone https://github.com/BennyThadikaran/eod2_data.git  ../eod2_data
    python scripts/build_db.py --eod2 ../eod2_data --history data/raw/eod2_delisted

--history is the folder of delisted-stock CSVs recovered from eod2_data's git history
(shipped in data/raw/eod2_delisted; scripts/recover_delisted.sh re-creates it).
"""
from __future__ import annotations

import argparse
import sys
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
warnings.filterwarnings("ignore", category=RuntimeWarning)

import pandas as pd  # noqa: E402

from arsenal import config  # noqa: E402
from arsenal.data import checks, repair, store  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--eod2", required=True, help="path to a clone of eod2_data")
    ap.add_argument("--history", default=str(ROOT / "data" / "raw" / "eod2_delisted"))
    ap.add_argument("--actions", default=str(ROOT / "third_party" / "eod2_utils_actions" / "main.db"))
    ap.add_argument("--out", default=str(config.DB_PATH))
    a = ap.parse_args()
    print("building ...")
    s = store.build(Path(a.out), Path(a.eod2), Path(a.history), Path(a.actions), verbose=False)
    print(s)
    print("detecting unrecorded splits ...")
    c = store.load_panel("close", "1990-01-01", "2100-01-01", db_path=a.out,
                         unlock_holdout=checks.DQ_REASON)
    v = store.load_panel("volume", "1990-01-01", "2100-01-01", db_path=a.out,
                         unlock_holdout=checks.DQ_REASON)
    con = store.connect(a.out)
    acts = pd.read_sql_query("SELECT * FROM actions", con)
    con.close()
    det = repair.detect(c, v, acts)
    out = config.REPORTS_DIR / "data_checks"
    out.mkdir(parents=True, exist_ok=True)
    det.sort_values(["decision", "symbol", "date"]).to_csv(out / "split_repair_candidates.csv",
                                                           index=False)
    n = repair.apply(Path(a.out), det)
    print(f"applied {n} repairs; candidates written to {out / 'split_repair_candidates.csv'}")
    con = store.connect(a.out)
    con.execute("VACUUM")
    con.close()


if __name__ == "__main__":
    main()
