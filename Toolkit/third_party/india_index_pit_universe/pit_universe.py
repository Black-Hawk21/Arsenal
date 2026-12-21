"""Point-in-time index membership (survivorship-bias free), NSE broad + sectoral indices and BSE SENSEX.

    from pit_universe import members, history, indices
    members('NIFTY50', '2018-06-15')            # -> sorted list of tickers as traded on that date
    members('NIFTY50', '2018-06-15', symbols='current')   # same stocks under today's tickers
    history('NIFTYBANK')                         # month-end membership DataFrame (date, symbol, current_symbol, isin, ...)
    history('NIFTYBANK', kind='changes')         # dated add/remove log with sources
    history('NIFTYBANK', kind='spells')          # exact membership spells (start inclusive, end exclusive)

Index keys: see indices(); names such as 'NIFTY 50', 'nifty-bank', 'Nifty Midcap 150' are also accepted.
Semantics: a change with effective_date E applies from the trading session of E (i.e. after the close of the previous session).
Dates before an index's coverage start raise ValueError (no back-filling); dates after the last build use the latest
membership and emit a warning.
"""
import os, re, sys, warnings
from datetime import date
import pandas as pd

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
from universe_config import IDX  # noqa: E402

_cache = {}

def indices(group=None):
    """list of index keys (optionally only 'broad' or 'sectoral')."""
    return [k for k, v in IDX.items() if group is None or v['group'] == group]

def _key(index):
    if index in IDX: return index
    n = re.sub(r'[^a-z0-9&]', '', str(index).lower())
    for k, v in IDX.items():
        if n in {re.sub(r'[^a-z0-9&]', '', x.lower()) for x in [k, v['name']] + v.get('aliases', [])}: return k
    raise KeyError(f'unknown index {index!r}; choose from {indices()}')

def _load(key, kind):
    k = (key, kind)
    if k not in _cache:
        g = IDX[key]['group']
        if kind == 'snapshots':
            f = f'{ROOT}/{g}/snapshots/{key}.parquet'
            df = pd.read_parquet(f) if os.path.exists(f) else pd.read_csv(f[:-8] + '.csv', parse_dates=['date'])
        elif kind == 'spells':
            df = pd.read_csv(f'{ROOT}/{g}/intervals/{key}.csv', parse_dates=['start', 'end'])
        else:
            df = pd.read_csv(f'{ROOT}/{g}/changes/{key}.csv', parse_dates=['effective_date'])
        _cache[k] = df
    return _cache[k]

def _renames():
    if 'ren' not in _cache:
        r = pd.read_csv(f'{ROOT}/symbol_renames.csv', parse_dates=['effective_date'])
        _cache['ren'] = r
    return _cache['ren']

def symbol_on(current_symbol, d):
    """today's ticker -> ticker as traded on date d (follows NSE symbol changes backwards)."""
    d = pd.Timestamp(d); r = _renames(); sym, bound = current_symbol, pd.Timestamp.max
    for _ in range(20):
        c = r[(r.new_symbol == sym) & (r.effective_date > d) & (r.effective_date <= bound)]
        if c.empty: return sym
        row = c.sort_values('effective_date').iloc[-1]; sym, bound = row.old_symbol, row.effective_date
    return sym

def coverage(index):
    """(start, end) of the reconstructed history."""
    key = _key(index); sp = _load(key, 'spells'); snaps = _load(key, 'snapshots')
    return pd.Timestamp(IDX[key]['start']).date(), snaps['date'].max().date()

def members(index, d, symbols='asof'):
    """constituents of `index` in force on date `d` (str, date or Timestamp).
    symbols='asof' (default): tickers as traded on that date; 'current': today's tickers for the same companies."""
    key = _key(index); t = pd.Timestamp(d).normalize()
    start, end = coverage(key)
    if t.date() < start: raise ValueError(f'{key}: history starts {start} (launch or coverage start); no members before that')
    if t.date() > end: warnings.warn(f'{key}: built up to {end}; returning membership as of {end}. Run update_monthly.py.')
    sp = _load(key, 'spells')
    m = sp[(sp.start <= t) & (sp.end.isna() | (sp.end > t))]
    cur = sorted(m.current_symbol)
    return cur if symbols == 'current' else sorted(symbol_on(c, t) for c in cur)

def history(index, kind='monthly'):
    """kind='monthly' -> month-end membership DataFrame (date, symbol, current_symbol, isin, company, is_extra);
    kind='changes' -> dated add/remove events with sources; kind='spells' -> membership spells."""
    key = _key(index)
    return _load(key, {'monthly': 'snapshots', 'changes': 'changes', 'spells': 'spells'}[kind]).copy()

if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser(description='print point-in-time index members')
    ap.add_argument('index'); ap.add_argument('date'); ap.add_argument('--current', action='store_true')
    a = ap.parse_args()
    m = members(a.index, a.date, 'current' if a.current else 'asof')
    print(len(m)); print(' '.join(m))
