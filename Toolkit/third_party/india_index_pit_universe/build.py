"""Build point-in-time constituent histories for every index in universe_config.IDX.

Method: anchor on the official constituent list as of AS_OF (today), then walk the dated change
log (NSE Indices press releases / BSE index notices) backwards to each index's start date.
Every archived official constituent file (Wayback Machine) is then compared with the
reconstruction on its capture date.

Outputs (per group folder broad/ or sectoral/):
  changes/<INDEX>.csv     effective_date, action, symbol, current_symbol, isin, company, source_url_or_file, notes
  snapshots/<INDEX>.csv + .parquet   month-end membership (date, symbol as traded then, current_symbol, isin, is_dummy)
  validation/<INDEX>.csv  one row per archived snapshot compared
  coverage.md             per-index date range, events, validation, counts, gaps
Shared: symbol_map.csv, build_report.json
Run from the repo root:  python build.py [--as-of YYYY-MM-DD]
A full rebuild needs a local raw/ source cache (press releases, official lists,
Wayback captures and NSE reference files). That cache is not in this repository.
"""
import sys, os, csv, glob, json, re, argparse
from datetime import date, datetime, timedelta
from collections import defaultdict, Counter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from universe_config import IDX, ROOT, SECTORAL_ALSO_IN_BROAD, LAUNCH_SOURCE
import pandas as pd

PRU = 'https://www.niftyindices.com/Press_Release/'
D = lambda s: date.fromisoformat(s) if isinstance(s, str) else s

# ---------------------------------------------------------------- symbol renames (date aware)
def load_renames():
    R = []
    for r in csv.DictReader(open(f'{ROOT}/raw/nse/symbolchange.csv', encoding='utf-8', errors='ignore')):
        try:
            o, n = r['OLD SYMBOL'].strip(), r['NEW SYMBOL'].strip()
            d = datetime.strptime(r['EFFECTIVE DATE'].strip(), '%d-%b-%Y').date()
        except Exception:
            continue
        if o and n and o != n: R.append((o, n, d, 'NSE symbolchange.csv', r['NAME OF THE COMPANY'].strip()))
    # renames missing from symbolchange.csv: same ISIN traded under a new symbol in the bhavcopy archive
    known = {(o, n) for o, n, *_ in R}
    sp = pd.read_csv(f'{ROOT}/raw/nse/bhav_symbol_isin_spans.csv', parse_dates=['first', 'last'])
    for isin, g in sp.groupby('isin'):
        g = g.groupby('symbol').agg(first=('first', 'min'), last=('last', 'max')).sort_values('first').reset_index()
        for i in range(1, len(g)):
            o, n = g.loc[i - 1, 'symbol'], g.loc[i, 'symbol']
            if o != n and (o, n) not in known and g.loc[i, 'first'] > g.loc[i - 1, 'first']:
                R.append((o, n, g.loc[i, 'first'].date(), f'NSE bhavcopy (same ISIN {isin})', '')); known.add((o, n))
    # demerger dummies -> listed symbol (rename on listing date, or exclusion date if never listed)
    spans = pd.read_csv(f'{ROOT}/raw/nse/bhav_symbol_isin_spans.csv', parse_dates=['first', 'last'])
    first = spans.groupby('symbol')['first'].min().dt.date.to_dict()
    for r in csv.DictReader(open(f'{ROOT}/manual/dummies.csv')):
        if r['final_symbol'] != r['dummy']:
            d = first.get(r['final_symbol']) or D(r['remove_effective'] or r['add_effective'])
            R.append((r['dummy'], r['final_symbol'], d, 'manual/dummies.csv (listing date from bhavcopy)', r['notes']))
    for r in csv.DictReader(open(f'{ROOT}/manual/manual_renames.csv')) if os.path.exists(f'{ROOT}/manual/manual_renames.csv') else []:
        R.append((r['old'], r['new'], D(r['date']), r['source'], r['notes']))
    return R
RENAMES = load_renames()
ROUT, RIN = defaultdict(list), defaultdict(list)
for o, n, d, s, c in RENAMES: ROUT[o].append((d, n)); RIN[n].append((d, o))
def to_current(sym, d):
    """symbol as traded on date d -> latest symbol (follows renames that happen after d)."""
    sym = sym.strip(); seen = 0
    while seen < 20:
        c = [(rd, n) for rd, n in ROUT.get(sym, []) if rd > d]
        if not c: return sym
        rd, n = min(c); sym, d = n, rd; seen += 1
    return sym
def as_of(cur, d):
    """latest symbol -> symbol as traded on date d."""
    sym, bound, seen = cur, date.max, 0
    while seen < 20:
        c = [(rd, o) for rd, o in RIN.get(sym, []) if d < rd <= bound]
        if not c: return sym
        rd, o = max(c); sym, bound = o, rd; seen += 1
    return sym

# ---------------------------------------------------------------- ISIN lookup (bhavcopy spans + current lists)
SP = pd.read_csv(f'{ROOT}/raw/nse/bhav_symbol_isin_spans.csv', parse_dates=['first', 'last'])
SPD = defaultdict(list)
for _r in SP.itertuples(): SPD[_r.symbol].append((_r.first.date(), _r.last.date(), _r.isin))
CURISIN = {}
for _f in glob.glob(f'{ROOT}/raw/current/*.csv'):
    for _r in csv.DictReader(open(_f, encoding='utf-8', errors='ignore')):
        if _r.get('Symbol') and _r.get('ISIN Code'): CURISIN[_r['Symbol'].strip()] = _r['ISIN Code'].strip()
_cache = {}
def isin_on(sym, d):
    k = (sym, d)
    if k in _cache: return _cache[k]
    s = SPD.get(sym)
    if not s: v = CURISIN.get(sym, '')
    else:
        hit = [i for a, b, i in s if a <= d <= b]
        v = hit[0] if hit else min(s, key=lambda x: min(abs((x[0] - d).days), abs((x[1] - d).days)))[2]
    _cache[k] = v; return v

# ---------------------------------------------------------------- events
def load_events(as_of_date):
    meta = {r['pdf']: r for r in csv.DictReader(open(f'{ROOT}/raw/press_list.csv'))}
    man = list(csv.DictReader(open(f'{ROOT}/manual/manual_events.csv')))
    drop_pdf = {r['source'] for r in man if r['op'] == 'drop_pdf'}
    drop_ev = {(r['effective_date'], r['index'], r['action'], r['symbol']) for r in man if r['op'] == 'drop_event'}
    pdf_date = {r['source']: D(r['effective_date']) for r in man if r['op'] == 'set_pdf_date'}
    manual_pdfs = {os.path.basename(r['source']) for r in man if r['op'] == 'add_event' and 'image-only' in r['notes']}
    ev = []
    for r in csv.DictReader(open(f'{ROOT}/raw/parsed_events.csv')):
        if r['method'] != 'section-parse' or r['pdf'] in drop_pdf or r['pdf'] in manual_pdfs: continue
        if r['index'] not in IDX or not r['effective_date']: continue
        if (r['effective_date'], r['index'], r['action'], r['symbol']) in drop_ev: continue
        ev.append(dict(eff=pdf_date.get(r['pdf'], D(r['effective_date'])), ann=D(r['announced']) if r['announced'] else D(r['effective_date']), index=r['index'], action=r['action'],
                       symbol=r['symbol'], company=r['company'], src=PRU + r['pdf'], notes=r['title'], kind='review/replacement'))
    for r in man:
        if r['op'] != 'add_event': continue
        ev.append(dict(eff=D(r['effective_date']), ann=D(r['effective_date']) - timedelta(days=7), index=r['index'], action=r['action'], symbol=r['symbol'],
                       company=r['company'], src=r['source'], notes=r['notes'], kind='manual'))
    # demerger dummies (index lists parsed from the corporate-action and exclusion press releases)
    lists = defaultdict(set)
    for r in csv.DictReader(open(f'{ROOT}/raw/parsed_events.csv')):
        if r['method'] == 'indexlist-parse' and r['index'] in IDX: lists[r['pdf']].add(r['index'])
    for r in csv.DictReader(open(f'{ROOT}/manual/dummies.csv')):
        add_ix = lists.get(r['add_pdf'], set())
        for ix in sorted(add_ix):
            ev.append(dict(eff=D(r['add_effective']), ann=D(r['add_effective']) - timedelta(days=5), index=ix, action='add', symbol=r['dummy'], company=r['notes'],
                           src=PRU + r['add_pdf'], notes=f"demerger dummy {r['dummy']} included at zero price", kind='dummy-add'))
        if r['remove_pdf']:
            rem_ix = lists.get(r['remove_pdf'], set()) & add_ix
            if r['remove_only_indices']: rem_ix &= set(r['remove_only_indices'].split())
            for ix in sorted(rem_ix):
                ev.append(dict(eff=D(r['remove_effective']), ann=D(r['remove_effective']) - timedelta(days=2), index=ix, action='remove', symbol=r['final_symbol'], company=r['notes'],
                               src=PRU + r['remove_pdf'], notes='spun-off entity excluded after listing', kind='dummy-remove'))
    for r in csv.DictReader(open(f'{ROOT}/manual/sensex_events.csv')):
        ev.append(dict(eff=D(r['effective_date']), ann=D(r['effective_date']) - timedelta(days=20), index='SENSEX', action=r['action'], symbol=r['symbol'],
                       company=r['company'], src=r['source'], notes=r['notes'], kind='bse-notice', bse_code=r['bse_code']))
    for e in ev:
        e['cur'] = to_current(e['symbol'], min(e['ann'], e['eff']))
    # a change brought forward by a later press release (e.g. a suspension replacement that pre-empts the
    # semi-annual review) also appears in the review list: keep only the earliest occurrence when no
    # opposite event on the same stock sits in between.
    ev.sort(key=lambda e: (e['eff'], e['index'], e['action'], e['cur']))
    last = {}
    keep = []
    for e in ev:
        k = (e['index'], e['cur'])
        prev = last.get(k)
        if prev and prev['action'] == e['action'] and prev['eff'] < e['eff'] <= prev['eff'] + timedelta(days=75) and e['ann'] <= prev['ann']:
            prev['notes'] += f" | also listed in {e['src'].rsplit('/', 1)[-1]} for {e['eff']} (redundant, ignored)"
            continue
        if not (prev and prev['eff'] == e['eff'] and prev['action'] == e['action']):
            last[k] = e
        keep.append(e)
    ev = keep
    # de-duplicate identical events (same PR parsed twice, page-break repeats)
    seen, out = set(), []
    for e in sorted(ev, key=lambda e: (e['eff'], e['index'], e['action'], e['cur'])):
        k = (e['eff'], e['index'], e['action'], e['cur'])
        if k in seen: continue
        seen.add(k); out.append(e)
    return out

# ---------------------------------------------------------------- anchors
def load_anchor(key, as_of_date):
    if key == 'SENSEX':
        rows = list(csv.DictReader(open(f'{ROOT}/manual/sensex_current.csv')))
        return {to_current(r['symbol'], as_of_date): r for r in rows}, f'{ROOT}/manual/sensex_current.csv'
    fs = sorted(glob.glob(f'{ROOT}/raw/current/{key}_*.csv'))
    fs = [f for f in fs if os.path.basename(f)[len(key) + 1:len(key) + 11] <= str(as_of_date)]
    f = fs[-1]
    rows = [r for r in csv.DictReader(open(f, encoding='utf-8', errors='ignore')) if r.get('Symbol')]
    d = D(os.path.basename(f)[len(key) + 1:len(key) + 11])
    return {to_current(r['Symbol'].strip(), d): r for r in rows}, f

def read_snapshot(f):
    rows = list(csv.DictReader(open(f, encoding='utf-8', errors='ignore')))
    if not rows: return None
    k = next((c for c in rows[0] if c and c.strip().lower() == 'symbol'), None)
    if not k: return None
    return [r[k].strip() for r in rows if r.get(k) and r[k].strip()]

# ---------------------------------------------------------------- reconstruction
def reconstruct(key, ev, as_of_date):
    start = D(IDX[key]['start'])
    # for indices live before 2015 walk back a further 6 months so that late-2014 archived lists can confirm the 1 Jan 2015 state
    ext = start - timedelta(days=183) if start <= date(2015, 1, 1) else start
    anchor, anchor_file = load_anchor(key, as_of_date)
    E = [e for e in ev if e['index'] == key]
    past_all = [e for e in E if ext < e['eff'] <= as_of_date]
    upcoming = [e for e in E if e['eff'] > as_of_date]
    by = defaultdict(list)
    for e in past_all: by[e['eff']].append(e)
    S = set(anchor); states = []  # (d, state_before_d, state_after_d)
    issues = []
    for d in sorted(by, reverse=True):
        A = {e['cur'] for e in by[d] if e['action'] == 'add'}
        R = {e['cur'] for e in by[d] if e['action'] == 'remove'}
        for x in sorted(A - S - R): issues.append(dict(date=str(d), type='added-but-not-member-after', symbol=x))
        for x in sorted((R & S) - A): issues.append(dict(date=str(d), type='removed-but-still-member-after', symbol=x))
        before = (S - A) | R
        states.append((d, frozenset(before), frozenset(S)))
        S = before
    states.sort()
    rec = dict(anchor=anchor, anchor_file=anchor_file, events=E, past=[e for e in past_all if e['eff'] > start], upcoming=upcoming, states=states,
               ext_start=ext, issues=issues, start=start)
    rec['start_state'] = frozenset(members(rec, start))
    return rec

def members(rec, t):
    """membership in force on trading date t (all changes with effective_date <= t applied)."""
    for d, before, after in rec['states']:
        if d > t: return set(before)
    return set(rec['states'][-1][2]) if rec['states'] else set(rec['anchor'])

# ---------------------------------------------------------------- validation against archived lists
def validate(key, rec):
    out = []
    idxf = f'{ROOT}/raw/wayback/{key}/index.csv'
    if not os.path.exists(idxf): return out
    for r in csv.DictReader(open(idxf)):
        f = f"{ROOT}/raw/wayback/{key}/{r['content_file_ts']}.csv"
        if not os.path.exists(f): continue
        syms = read_snapshot(f)
        if not syms: continue
        ts = datetime.strptime(r['timestamp'][:14], '%Y%m%d%H%M%S') + timedelta(hours=5, minutes=30)  # UTC -> IST
        d = ts.date()
        if d < rec['ext_start']: continue
        snap = {to_current(s, d - timedelta(days=10)) for s in syms}  # files can lag a symbol change by a few days
        best = None
        for lag in (0, 1, -1, 2, 3):  # file published the evening before / a few days around the effective date
            m = members(rec, d + timedelta(days=lag))
            miss, extra = snap - m, m - snap
            if best is None or len(miss) + len(extra) < best[1]: best = (lag, len(miss) + len(extra), miss, extra, len(m))
            if not miss and not extra: break
        lag, ndiff, miss, extra, nm = best
        res = 'MATCH' if ndiff == 0 and lag == 0 else ('MATCH_TIMING' if ndiff == 0 else 'DIFF')
        stale = ''
        if res == 'DIFF':  # legacy URLs kept serving an old file: does it equal an earlier reconstructed state exactly?
            cands = [(rec['ext_start'], frozenset(members(rec, rec['ext_start'])))] + [(dd, after) for dd, b, after in rec['states']]
            hits = [str(dd) for dd, st in cands if dd <= d and set(st) in (snap, {to_current(x, dd) for x in syms})]
            if hits: res, stale = 'STALE_FILE_MATCH', hits[-1]
        out.append(dict(index=key, capture_ist=ts.strftime('%Y-%m-%d %H:%M'), date=str(d), url=r['original'], snapshot_count=len(snap), reconstructed_count=nm,
                        result=res, date_shift_days=lag, in_snapshot_not_reconstructed=' '.join(sorted(miss)), in_reconstructed_not_snapshot=' '.join(sorted(extra)), stale_matches_state_from=stale))
    return out

# ---------------------------------------------------------------- main
def month_ends(start, end):
    out, y, m = [], start.year, start.month
    while True:
        nxt = date(y + (m == 12), 1 if m == 12 else m + 1, 1)
        me = nxt - timedelta(days=1)
        if me > end: break
        if me >= start: out.append(me)
        y, m = nxt.year, nxt.month
    return out

NOMINAL_SCHEDULE = {  # verified count changes (source in parentheses)
    'NIFTYBANK': [('2015-01-01', 12), ('2025-12-31', 14)],          # ind_prs01122025: 12 -> 14 for SEBI F&O eligibility
    'NIFTYFINSERV': [('2015-01-01', 15), ('2018-04-02', 20)],       # ind_prs21022018: 15 -> 20
    'NIFTYIT': [('2015-01-01', 20), ('2015-05-29', 10)],            # ind_prs20042015: 20 -> 10
    'NIFTYPHARMA': [('2015-01-01', 10), ('2021-09-30', 20)],        # ind_prs23082021: 10 -> 20
}
def nominal_on(key, t):
    sch = NOMINAL_SCHEDULE.get(key)
    if sch: return [n for d, n in sch if D(d) <= t][-1]
    n = IDX[key].get('nominal')
    if key in ('NIFTYMIDCAP150', 'NIFTYSMALLCAP250') or n: return n
    return None

def extra_windows(rec):
    """(symbol, start, end) windows in which a symbol is carried in addition to the nominal count:
    demerger dummies / spun-off entities (zero-price inclusions) and the Tata Motors DVR additional security."""
    W = []
    E = sorted(rec['events'], key=lambda e: e['eff'])
    for e in E:
        if e['action'] != 'add': continue
        if not (e['kind'] == 'dummy-add' or 'dummy' in e['notes'].lower() or e['cur'] == 'TATAMTRDVR' or 'DVR' in e['company']): continue
        end = next((x['eff'] for x in E if x['action'] == 'remove' and x['cur'] == e['cur'] and x['eff'] > e['eff']), date.max)
        W.append((e['cur'], e['eff'], end))
    return W
def extras_on(W, mem, t):
    return {s for s, a, b in W if a <= t < b and s in mem}

def spells(rec, as_of_date):
    """membership spells (symbol, start, end_exclusive) from the reconstructed states."""
    pts = [(rec['start'], set(rec['start_state']))] + [(d, set(after)) for d, b, after in rec['states'] if d > rec['start']]
    open_, out = {}, []
    for d, st in pts:
        for s_ in st - set(open_): open_[s_] = d
        for s_ in set(open_) - st: out.append((s_, open_.pop(s_), d))
    for s_, a in open_.items(): out.append((s_, a, None))
    return out

def write_symbol_map(ev, AS_OF):
    """symbol_map.csv: one row per (ticker, ISIN) trading span of every stock that was ever in a tracked index,
    mapped to its current (or last) ticker, with the corporate event that ended the span."""
    # renames: keep the plain list too
    with open(f'{ROOT}/symbol_renames.csv', 'w', newline='') as fh:
        w = csv.writer(fh); w.writerow(['old_symbol', 'new_symbol', 'effective_date', 'type', 'company_or_note', 'source'])
        for o, n, d, s_, c in sorted(RENAMES, key=lambda x: (x[2], x[0])):
            w.writerow([o, n, d, 'demerger dummy -> listed symbol' if o.startswith('DUMMY') else 'symbol change', c, s_])
    cur_syms = set()
    for g in ('broad', 'sectoral'):
        for f in glob.glob(f'{ROOT}/{g}/intervals/*.csv'):
            cur_syms |= set(pd.read_csv(f)['current_symbol'])
    last_bhav = max(b for v in SPD.values() for a, b, i in v)
    deli = {}
    for r in csv.DictReader(open(f'{ROOT}/raw/nse/delisted.csv', encoding='utf-8', errors='ignore')):
        deli[r['Symbol'].strip()] = (r['Delisted Date'].strip(), (r['Type of Delisting'] or '').strip())
    texts = {}
    def prtext(src):
        f = f"{ROOT}/raw/pr/{src.rsplit('/', 1)[-1].replace('.pdf', '.txt')}"
        if f not in texts: texts[f] = re.sub(r'\s+', ' ', open(f, errors='ignore').read()) if os.path.exists(f) else ''
        return texts[f]
    last_remove = {}
    for e in sorted(ev, key=lambda e: (e['eff'], 'niftyindices' in e['src'])):
        if e['action'] == 'remove' and ('niftyindices' in e['src'] or e['cur'] not in last_remove): last_remove[e['cur']] = e
    MERG = {r['symbol']: r for r in csv.DictReader(open(f'{ROOT}/manual/mergers.csv'))}
    rows = []
    for c in sorted(cur_syms):
        chain, x = [c], c
        while RIN.get(x):
            x = max(RIN[x])[1]; chain.append(x)
        for sym in reversed(chain):
            spans = SPD.get(sym) or [(None, None, CURISIN.get(sym, ''))]
            for a, b, isin in sorted(spans, key=lambda t: (t[0] or date.min)):
                nxt = min([(d, n) for d, n in ROUT.get(sym, []) if b is None or d >= b - timedelta(days=10)] or [(None, None)])
                later_same = any((a2 or date.min) > (a or date.min) for a2, b2, i2 in spans)
                if later_same and not sym.startswith('DUMMY'):
                    et, ed, succ, src = 'ISIN change (same ticker continues)', b, sym, 'NSE bhavcopy ISIN continuity'
                elif sym.startswith('DUMMY'):
                    et, ed, succ, src = 'demerger dummy (zero-price placeholder)', nxt[0], nxt[1] or '', 'manual/dummies.csv'
                elif nxt[1]:
                    et, ed, succ, src = 'symbol change', nxt[0], nxt[1], 'NSE symbolchange.csv / bhavcopy ISIN continuity'
                elif sym in MERG:
                    mr = MERG[sym]; et, ed, succ, src = f"merged into {mr['successor']}", mr['effective_date'], mr['successor'], f"manual/mergers.csv ({mr['notes']})"
                elif b is not None and b >= last_bhav - timedelta(days=7):
                    et, ed, succ, src = 'listed (trading)', '', '', 'NSE bhavcopy'
                elif b is None:
                    et, ed, succ, src = 'listed (no bhavcopy history)', '', '', 'official constituent list'
                else:
                    et, ed, succ, src = 'stopped trading (reason not stated in index notices)', b, '', 'NSE bhavcopy last trade date'
                    if False: pass
                    if sym in deli: et, src = f"delisted ({deli[sym][1] or 'type not given'}, NSE date {deli[sym][0]})", 'NSE delisted.csv'
                    lr = last_remove.get(c)
                    if lr:
                        t = prtext(lr['src']); nm = (lr['company'] or '').split(' Ltd')[0].split(' Limited')[0][:25]
                        k = t.find(nm) if nm else -1
                        win = t[max(0, k - 400):k + 600].lower() if k >= 0 else ''
                        m2 = re.search(r'amalgamation of ([^.;]{3,80}?) (?:with|into) ([^.;(]{3,80})', t[max(0, k - 400):k + 600], re.I) if k >= 0 else None
                        if 'amalgamation' in win or 'merger' in win and 'demerger' not in win:
                            et = 'merged / amalgamated (per index exclusion notice; see source for the acquirer)'
                        elif 'suspen' in win: et = 'suspended'
                        elif 'delist' in win: et = 'delisted'
                        elif 'demerger' in win: et = 'demerger-related exclusion (stock continued to trade until last trade date)'
                        elif 'insolvency' in win or 'ibc' in win or 'resolution' in win: et = 'insolvency / resolution'
                        src = lr['src'] + ' ; NSE bhavcopy last trade date'
                rows.append(dict(isin=isin, symbol=sym, first_traded=a or '', last_traded=b or '', current_or_last_symbol=c, event_type=et,
                                 event_date=ed or '', successor=succ, source=src))
    pd.DataFrame(rows).drop_duplicates().to_csv(f'{ROOT}/symbol_map.csv', index=False)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--as-of', default=str(date.today())); ap.add_argument('--only', nargs='*')
    a = ap.parse_args(); AS_OF = D(a.as_of)
    ev = load_events(AS_OF)
    report, recs = {}, {}
    keys = a.only or list(IDX)
    for key in keys:
        v = IDX[key]; G = f"{ROOT}/{v['group']}"
        for sub in ('changes', 'snapshots', 'validation', 'intervals'): os.makedirs(f'{G}/{sub}', exist_ok=True)
        rec = reconstruct(key, ev, AS_OF); recs[key] = rec
        W = extra_windows(rec)
        # ---- changes file
        rows = []
        for e in sorted(rec['past'] + rec['upcoming'], key=lambda e: (e['eff'], e['action'] != 'remove', e['cur'])):
            rows.append(dict(effective_date=str(e['eff']), action=e['action'], symbol=e['symbol'], current_symbol=e['cur'],
                             isin=isin_on(e['cur'] if e['symbol'].startswith('DUMMY') else e['symbol'], e['eff']),
                             company=e['company'], source_url_or_file=e['src'], notes=(e['notes'] + (' [UPCOMING - not applied]' if e['eff'] > AS_OF else '')).strip(),
                             event_kind=e['kind'], bse_code=e.get('bse_code', '')))
        pd.DataFrame(rows, columns=['effective_date', 'action', 'symbol', 'current_symbol', 'isin', 'company', 'source_url_or_file', 'notes', 'event_kind', 'bse_code']).to_csv(f'{G}/changes/{key}.csv', index=False)
        names = {}
        for c, r in rec['anchor'].items(): names[c] = r.get('Company Name') or r.get('company', '')
        for e in rec['events']: names.setdefault(e['cur'], e['company'])
        # ---- membership spells (exact, daily precision)
        sp = []
        for c, s0, s1 in sorted(spells(rec, AS_OF), key=lambda x: (x[1], x[0])):
            sp.append(dict(current_symbol=c, symbol_at_entry=as_of(c, s0), start=s0, end=s1 or '', company=names.get(c, ''),
                           start_is_index_start=(s0 == rec['start'])))
        pd.DataFrame(sp).to_csv(f'{G}/intervals/{key}.csv', index=False)
        # ---- month-end snapshots (+ the as-of date)
        snaps, cnt_rows = [], []
        dates = month_ends(rec['start'], AS_OF)
        if not dates or dates[-1] != AS_OF: dates.append(AS_OF)
        for me in dates:
            mem = members(rec, me); ex = extras_on(W, mem, me)
            for c in sorted(mem):
                s_ = as_of(c, me)
                snaps.append(dict(date=me, symbol=s_, current_symbol=c, isin=isin_on(s_, me), company=names.get(c, ''), is_extra=c in ex))
        sdf = pd.DataFrame(snaps)
        sdf.to_csv(f'{G}/snapshots/{key}.csv', index=False)
        sdf.assign(date=pd.to_datetime(sdf['date'])).to_parquet(f'{G}/snapshots/{key}.parquet', index=False)
        # ---- count check on every change date and month-end
        cdates = sorted({rec['start']} | {d for d, *_ in rec['states'] if d > rec['start']} | set(dates))
        count_fail, count_series = [], []
        for t in cdates:
            mem = members(rec, t); ex = extras_on(W, mem, t); nom = nominal_on(key, t)
            count_series.append((str(t), len(mem), len(ex)))
            if nom is not None and len(mem) - len(ex) != nom:
                count_fail.append(dict(date=str(t), members=len(mem), extras=' '.join(sorted(ex)), nominal=nom))
        # ---- validation against archived official files
        val = validate(key, rec)
        pd.DataFrame(val).to_csv(f'{G}/validation/{key}.csv', index=False)
        report[key] = dict(group=v['group'], name=v['name'], start=str(rec['start']), end=str(AS_OF), anchor_file=os.path.relpath(rec['anchor_file'], ROOT),
                           anchor_count=len(rec['anchor']), start_count=len(rec['start_state']), events=len(rec['past']), upcoming=len(rec['upcoming']),
                           upcoming_events=[dict(effective_date=str(e['eff']), action=e['action'], symbol=e['cur'], source=e['src']) for e in rec['upcoming']],
                           event_dates=len([1 for d, *_ in rec['states'] if d > rec['start']]), issues=rec['issues'], count_fail=count_fail,
                           count_changes=[(d, n, x) for i, (d, n, x) in enumerate(count_series) if i == 0 or (n, x) != count_series[i - 1][1:]],
                           validation=dict(Counter(x['result'] for x in val)), validation_rows=val)
        print(f"{key:18s} start={rec['start']} n0={len(rec['start_state']):4d} now={len(rec['anchor']):4d} events={len(rec['past']):5d} issues={len(rec['issues']):3d} countfail={len(count_fail):3d} val={dict(Counter(x['result'] for x in val))}", flush=True)
    # ---- partition checks (Nifty 100 = Nifty 50 + Next 50; Nifty 500 = Nifty 100 + Midcap 150 + Smallcap 250 since 1 Apr 2016)
    part = []
    if all(k in recs for k in ('NIFTY50', 'NIFTYNEXT50', 'NIFTY100', 'NIFTY500', 'NIFTYMIDCAP150', 'NIFTYSMALLCAP250')):
        R = recs
        ds = sorted({d for k in R for d, *_ in R[k]['states']} | set(month_ends(date(2015, 1, 1), AS_OF)) | {AS_OF})
        for t in ds:
            if t < date(2015, 1, 1) or t > AS_OF: continue
            X = {'TATAMTRDVR'}  # DVR was an additional security in parent indices only (validated against official files)
            n50, nn50, n100 = members(R['NIFTY50'], t) - X, members(R['NIFTYNEXT50'], t) - X, members(R['NIFTY100'], t) - X
            if (n50 | nn50) != n100 or (n50 & nn50):
                part.append(dict(date=str(t), check='N100 = N50 + NN50', only_n100=' '.join(sorted(n100 - n50 - nn50)), only_parts=' '.join(sorted((n50 | nn50) - n100)), overlap=' '.join(sorted(n50 & nn50))))
            if t >= date(2016, 4, 1):
                n500, mc, sc = members(R['NIFTY500'], t) - X, members(R['NIFTYMIDCAP150'], t) - X, members(R['NIFTYSMALLCAP250'], t) - X
                if (n100 | mc | sc) != n500 or (mc & sc) or (n100 & mc) or (n100 & sc):
                    part.append(dict(date=str(t), check='N500 = N100 + MC150 + SC250', only_n500=' '.join(sorted(n500 - n100 - mc - sc)), only_parts=' '.join(sorted((n100 | mc | sc) - n500)),
                                     overlap=' '.join(sorted((mc & sc) | (n100 & mc) | (n100 & sc)))))
        pd.DataFrame(part).to_csv(f'{ROOT}/broad/validation/partition_checks.csv', index=False)
        print('partition check failures:', len(part))
    old = json.load(open(f'{ROOT}/build_report.json')) if (a.only and os.path.exists(f'{ROOT}/build_report.json')) else {}
    old.update(report); old['_partition'] = part
    json.dump(old, open(f'{ROOT}/build_report.json', 'w'), default=str, indent=1)
    import coverage as _cov
    _cov.write(json.load(open(f'{ROOT}/build_report.json')), str(AS_OF))
    write_symbol_map(ev, AS_OF)
    return report

if __name__ == '__main__':
    main()
