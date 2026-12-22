"""Data update pipeline: EOD2 sync -> never-delete mirror -> rebuild -> split repair.

EOD2 deletes a stock's file a year after it stops trading. The mirror keeps every file
and every ISIN mapping it has ever seen, so stocks that delist from now on stay in the
database: the survivorship gap stops growing.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import warnings
from pathlib import Path

import pandas as pd

from .. import config
from . import checks, repair, store

RAW = config.DATA_DIR / "raw"
MIRROR = RAW / "eod2_mirror"
DELISTED = RAW / "eod2_delisted"
ACTIONS_DB = config.ROOT / "third_party" / "eod2_utils_actions" / "main.db"
ACTIONS_EXTRA = RAW / "actions_extra.csv"


def sync_eod2(eod2_repo: Path, python: str | None = None) -> int:
    """Run EOD2's own daily sync (src/init.py) in its folder. Needs NSE access."""
    src = Path(eod2_repo) / "src"
    r = subprocess.run([python or sys.executable, "init.py"], cwd=src)
    return r.returncode


def mirror(eod2_data: Path, dest: Path = MIRROR) -> dict:
    """Copy new or changed CSVs; never delete. Merge the ISIN map (old entries kept)."""
    src_daily = Path(eod2_data) / "daily"
    dd = dest / "daily"
    dd.mkdir(parents=True, exist_ok=True)
    copied = 0
    for f in src_daily.glob("*.csv"):
        t = dd / f.name
        st = f.stat()
        if not t.exists() or t.stat().st_size != st.st_size or t.stat().st_mtime < st.st_mtime:
            shutil.copy2(f, t)
            copied += 1
    new_map = json.loads((Path(eod2_data) / "isin_symbol_map.json").read_text())
    mp = dest / "isin_symbol_map.json"
    if mp.exists():
        old = json.loads(mp.read_text())
        for k in ("sym2isin", "isin2hist"):
            merged = dict(old.get(k, {}))
            merged.update(new_map.get(k, {}))
            new_map[k] = merged
    mp.write_text(json.dumps(new_map))
    kept = len(list(dd.glob("*.csv"))) - len(list(src_daily.glob("*.csv")))
    return {"copied": copied, "kept_after_eod2_deleted": max(kept, 0)}


def refresh_actions(days: int = 400) -> int:
    """Fetch recent NSE corporate actions with jugaad-data into data/raw/actions_extra.csv.
    Needs NSE access (your laptop). Untested on the build machine."""
    from datetime import date, timedelta
    from jugaad_data.nse import NSELive
    recs = NSELive().corporate_actions(segment="equities",
                                       from_date=date.today() - timedelta(days=days),
                                       to_date=date.today())
    rows = [(r.get("symbol"), r.get("exDate"), r.get("subject")) for r in recs
            if r.get("exDate") not in (None, "-")]
    new = pd.DataFrame(rows, columns=["symbol", "ex_date", "subject"])
    if ACTIONS_EXTRA.exists():
        new = pd.concat([pd.read_csv(ACTIONS_EXTRA), new]).drop_duplicates()
    ACTIONS_EXTRA.parent.mkdir(parents=True, exist_ok=True)
    new.to_csv(ACTIONS_EXTRA, index=False)
    return len(new)


def rebuild(eod2_root: Path, out: Path = config.DB_PATH, history: Path = DELISTED,
            verbose: bool = False) -> dict:
    """Build the database from an eod2_data-shaped folder, then repair unrecorded splits."""
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    tmp = Path(out).with_suffix(".building.db")
    s = store.build(tmp, Path(eod2_root), Path(history), ACTIONS_DB, verbose=verbose,
                    actions_extra=ACTIONS_EXTRA)
    c = store.load_panel("close", "1990-01-01", "2100-01-01", db_path=tmp,
                         unlock_holdout=checks.DQ_REASON)
    v = store.load_panel("volume", "1990-01-01", "2100-01-01", db_path=tmp,
                         unlock_holdout=checks.DQ_REASON)
    con = store.connect(tmp)
    acts = pd.read_sql_query("SELECT * FROM actions", con)
    con.close()
    det = repair.detect(c, v, acts)
    outdir = config.REPORTS_DIR / "data_checks"
    outdir.mkdir(parents=True, exist_ok=True)
    det.sort_values(["decision", "symbol", "date"]).to_csv(outdir / "split_repair_candidates.csv",
                                                           index=False)
    s["repairs"] = repair.apply(tmp, det)
    con = store.connect(tmp)
    con.execute("VACUUM")
    con.close()
    tmp.replace(out)   # the old database stays usable until the new one is complete
    return s
