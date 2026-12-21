"""Enumerate and download Wayback Machine snapshots of constituent CSVs for every index in the registry.
Output: raw/wayback/<KEY>/<timestamp>.csv (one file per unique digest; index.csv lists every capture timestamp+digest)."""
import sys, os, csv, time, subprocess, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from universe_config import IDX, ROOT
HOSTS = ['niftyindices.com/IndexConstituent/', 'nseindia.com/content/indices/', 'www1.nseindia.com/content/indices/', 'archives.nseindia.com/content/indices/']
def get(url, tries=6, timeout=90):
    for i in range(tries):
        r = subprocess.run(['curl', '-s', '-m', str(timeout), '-w', '\n%{http_code}', url], capture_output=True)
        body, _, code = r.stdout.rpartition(b'\n')
        if code == b'200' and b'<html' not in body[:300].lower(): return body
        if code == b'404': return None
        time.sleep(5 * (i + 1))
    return None
keys = sys.argv[1:] or list(IDX)
for k in keys:
    v = IDX[k]
    if not v.get('csv'): continue
    d = f'{ROOT}/raw/wayback/{k}'; os.makedirs(d, exist_ok=True)
    idxf = f'{d}/index.csv'
    caps = {}
    for fn in [v['csv']] + v['legacy']:
        for h in HOSTS:
            if h.startswith('niftyindices') and fn.startswith('ind_cnx'): continue
            b = get(f'https://web.archive.org/cdx/search/cdx?url={h}{fn}&filter=statuscode:200&fl=timestamp,original,digest')
            if b is None: print(k, fn, h, 'CDX-FAIL', flush=True); continue
            for line in b.decode(errors='ignore').splitlines():
                p = line.split()
                if len(p) == 3: caps[p[0]] = (p[1], p[2])
            time.sleep(1)
    seen = {}
    rows = []
    for ts in sorted(caps):
        orig, dg = caps[ts]
        out = f'{d}/{ts}.csv'
        if dg not in seen:
            if not os.path.exists(out):
                b = get(f'https://web.archive.org/web/{ts}id_/{orig}')
                if b is None: print(k, ts, 'DL-FAIL', flush=True); continue
                open(out, 'wb').write(b); time.sleep(1)
            seen[dg] = ts
        rows.append((ts, orig, dg, seen[dg]))
    with open(idxf, 'w', newline='') as fh:
        w = csv.writer(fh); w.writerow(['timestamp', 'original', 'digest', 'content_file_ts']); w.writerows(rows)
    print(k, 'captures', len(rows), 'unique', len(seen), flush=True)
