"""Write <group>/coverage.md from build_report.json (called at the end of build.py)."""
import json, os, sys
from datetime import date, timedelta
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from universe_config import IDX, ROOT, LAUNCH_SOURCE, SECTORAL_ALSO_IN_BROAD

D = date.fromisoformat
def month_ends(a, b):
    out, y, m = [], a.year, a.month
    while True:
        nxt = date(y + (m == 12), 1 if m == 12 else m + 1, 1); me = nxt - timedelta(days=1)
        if me > b: break
        out.append(me); y, m = nxt.year, nxt.month
    return out
def ranges(months):
    """compress a sorted list of month-end dates into 'YYYY-MM..YYYY-MM' ranges"""
    out, cur = [], None
    for m in months:
        if cur and (m.year * 12 + m.month) - (cur[1].year * 12 + cur[1].month) == 1: cur[1] = m
        else:
            if cur: out.append(cur)
            cur = [m, m]
    if cur: out.append(cur)
    return ', '.join(f"{a:%Y-%m}" + (f"..{b:%Y-%m}" if b != a else '') for a, b in out)

def points(r):
    """dates at which the reconstruction equals an official list exactly."""
    P = {D(r['end'])}  # anchor: today's official list
    for v in r['validation_rows']:
        if v['result'] in ('MATCH', 'MATCH_TIMING'): P.add(D(v['date']))
        elif v['result'] == 'STALE_FILE_MATCH' and v.get('stale_matches_state_from'): P.add(D(v['stale_matches_state_from']))
    return sorted(P)

def month_status(r):
    start, end = D(r['start']), D(r['end'])
    P = points(r)
    gaps, ok = [], []
    for me in month_ends(start, end) + ([end] if end not in month_ends(start, end) else []):
        ms = max(start, me.replace(day=1))
        # month is verified when an exact official match exists at/before the start of the month and at/after its end
        if any(p <= ms for p in P) and any(p >= me for p in P): ok.append(me)
        else: gaps.append(me)
    return ok, gaps, P

def write(report, as_of):
    for group in ('broad', 'sectoral'):
        keys = [k for k, v in IDX.items() if v['group'] == group and k in report]
        L = [f"# Coverage - {group} indices", '',
             f"Built {date.today()} (IST), anchored on official constituent lists as of {as_of}.", '',
             'A month is **verified** when the reconstruction exactly reproduces an official constituent file dated at or before the start of the month AND one dated at or after its end '
             '(the rollback between two exact matches passed through that month with no inconsistencies and exact counts). '
             'Today\'s official list is always one such point. Months outside such brackets are listed as **gaps**: membership there comes from the dated press-release change log only '
             '(no archived official list to confirm it). A temporary membership that starts and ends between two archived lists would not be caught by this test.', '',
             'Validation results per archived file: MATCH (exact on capture date), MATCH_TIMING (exact within +/-3 days of capture: file published ahead of / after the effective date), '
             'STALE_FILE_MATCH (the archived file equals an earlier reconstructed state exactly, i.e. the website had not refreshed that file; it confirms that earlier state), DIFF (unexplained mismatch).', '',
             '| Index | Covered from | to | Start count | Count now | Change events (past) | Upcoming | Archived files: result | Count check | Gap months |',
             '|---|---|---|---|---|---|---|---|---|---|']
        details = []
        for k in keys:
            r = report[k]
            ok, gaps, P = month_status(r)
            val = ', '.join(f"{n} {x}" for x, n in sorted(r['validation'].items())) or 'none archived'
            cc = 'pass' if not r['count_fail'] else f"FAIL ({len(r['count_fail'])})"
            if IDX[k].get('nominal') is None and k not in ('NIFTYBANK', 'NIFTYPHARMA'): cc = 'n/a (no fixed-count rule; count moves only via dated PR events)'
            L.append(f"| {IDX[k]['name']} | {r['start']} | {r['end']} | {r['start_count']} | {r['anchor_count']} | {r['events']} | {r['upcoming']} | {val} | {cc} | {ranges(gaps) or 'none'} |")
            d = [f"## {IDX[k]['name']} (`{k}`)", '']
            if k in LAUNCH_SOURCE: d.append(f"- Launched after 1 Jan 2015: history starts at launch, {r['start']} (source: {LAUNCH_SOURCE[k]}).")
            if k == 'SENSEX':
                d.append('- Source: BSE / Asia Index notices (bseindices.com, bseindia.com media releases); a few early events are taken from secondary sources (noted per row in changes/SENSEX.csv). '
                         'No archived official SENSEX constituent files exist, so SENSEX is count-checked (30 + demerger dummies + DVR) but not snapshot-verified; all months before the anchor are therefore listed as gaps.')
            d.append(f"- Anchor: `{r['anchor_file']}` ({r['anchor_count']} lines).")
            d.append(f"- Exact-match points: {', '.join(str(p) for p in P)}")
            if r['count_changes']:
                d.append('- Count history (date: members, of which extra dummy/DVR lines): ' + '; '.join(f"{a}: {n}" + (f" ({x} extra)" if x else '') for a, n, x in r['count_changes']))
            if r['issues']: d.append(f"- Rollback inconsistencies: {len(r['issues'])}: " + '; '.join(f"{i['date']} {i['type']} {i['symbol']}" for i in r['issues'][:20]))
            for v in r['validation_rows']:
                if v['result'] in ('DIFF',):
                    d.append(f"- DIFF {v['date']}: in archived file only: {v['in_snapshot_not_reconstructed']}; reconstructed only: {v['in_reconstructed_not_snapshot']}")
                if v['result'] == 'STALE_FILE_MATCH':
                    d.append(f"- Archived file captured {v['date']} still showed the list in force from {v['stale_matches_state_from']} (file not refreshed by the website); counted as confirming that state.")
            if r['upcoming_events']:
                d.append('- Announced, not yet effective (not applied): ' + '; '.join(f"{u['effective_date']} {u['action']} {u['symbol']}" for u in r['upcoming_events']))
            d.append(f"- Gap months: {ranges(gaps) or 'none'}")
            details += d + ['']
        if group == 'sectoral':
            L += ['', 'Nifty Bank, Nifty Financial Services and Nifty IT are also listed on the NSE sectoral page; they are maintained once, under `broad/`.']
        if group == 'broad' and '_partition' in report:
            L += ['', f"Partition checks (Nifty 100 = Nifty 50 + Nifty Next 50 on every change date since 2015; Nifty 500 = Nifty 100 + Midcap 150 + Smallcap 250 since 1 Apr 2016, excluding the Tata Motors DVR "
                      f"which was an additional security in parent indices only): {len(report['_partition'])} failures (details in validation/partition_checks.csv)."]
        L += ['', '---', ''] + details
        open(f'{ROOT}/{group}/coverage.md', 'w').write('\n'.join(L))

if __name__ == '__main__':
    rep = json.load(open(f'{ROOT}/build_report.json'))
    write(rep, max(v['end'] for k, v in rep.items() if not k.startswith('_')))
