"""Hold-out lock (Arnott, Harvey & Markowitz 2019, roadmap phase 3).

Any request for data on or after config.HOLDOUT_START raises HoldoutLocked. To look,
pass a reason; the unlock is written to the trial log so the look is counted. The
roadmap allows one look, at the end of phase 3.
"""
from __future__ import annotations

import pandas as pd

from .. import config


class HoldoutLocked(RuntimeError):
    pass


def check(end, unlock_reason: str | None = None) -> None:
    if pd.Timestamp(end) < pd.Timestamp(config.HOLDOUT_START):
        return
    if not unlock_reason:
        raise HoldoutLocked(
            f"Requested data up to {pd.Timestamp(end).date()}, but everything from "
            f"{config.HOLDOUT_START} is the hold-out. Pass unlock_holdout='<reason>' to "
            "look; the look is logged and counts as your one look.")
    from . import triallog
    triallog.log_holdout_unlock(str(pd.Timestamp(end).date()), unlock_reason)


def last_insample_day() -> str:
    return (pd.Timestamp(config.HOLDOUT_START) - pd.Timedelta(days=1)).strftime("%Y-%m-%d")
