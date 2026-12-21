import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from arsenal import config  # noqa: E402


@pytest.fixture(autouse=True)
def _private_logs(tmp_path, monkeypatch):
    """Tests never write to your real trial log or trade record."""
    monkeypatch.setattr(config, "TRIAL_LOG_PATH", tmp_path / "trial_log.db")
    monkeypatch.setattr(config, "TRADE_RECORD_PATH", tmp_path / "trade_record.db")


def synthetic_market(n_stocks=20, n_days=800, seed=0, drift=0.0, vol=0.02,
                     start="2010-01-01"):
    """Random-walk prices. Open = previous close x small noise."""
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range(start, periods=n_days)
    r = rng.normal(drift, vol, size=(n_days, n_stocks))
    close = pd.DataFrame(100 * np.exp(np.cumsum(r, axis=0)), index=idx,
                         columns=[f"S{i:02d}" for i in range(n_stocks)])
    opn = close.shift(1) * np.exp(rng.normal(0, 0.002, size=close.shape))
    opn.iloc[0] = close.iloc[0]
    return opn, close


HAS_DB = config.DB_PATH.exists()
needs_db = pytest.mark.skipif(not HAS_DB, reason="data/arsenal.db not built")
