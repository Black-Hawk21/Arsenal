"""Monthly point-in-time universe update. Run on the 1st-3rd of each month (IST):

    python update_monthly.py

Steps
 1. niftyindices.com: refresh the press-release listing, download + parse every new release (changes effective last
    month and announced upcoming ones).
 2. niftyindices.com sectoral page: detect sectoral indices that are not tracked yet.
 3. Download today's official constituent CSV for every tracked NSE index (raw/current/<INDEX>_<date>.csv).
 4. Forward check: last month's official list + logged changes effective since then must equal today's official list.
 5. SENSEX: BSE does not publish a stable machine-readable constituent file this updater can fetch, so announced SENSEX events in
    manual/sensex_events.csv are applied to manual/sensex_current.csv when they fall due, and the report reminds you to
    confirm the BSE notice list. Add new BSE notices to manual/sensex_events.csv.
 6. Rebuild everything (build.py) and re-run validation, count and partition checks.
 7. Write updates/YYYY-MM.md. Exit 0 = clean; 1 = any mismatch / item needing manual action (details in the report).
Options: --as-of YYYY-MM-DD (default today), --offline (skip downloads, use files on disk).
"""
import argparse, csv, glob, json, os, re, subprocess, sys
from datetime import date, timedelta
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
from universe_config import IDX  # noqa: E402

UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36'
NI = 'https://www.niftyindices.com'

def curl(url, out, timeout=60):
    tmp = out + '.part'
    r = subprocess.run(['curl', '-s', '-L', '-m', str(timeout), '-A', UA, '-o', tmp, '-w', '%{http_code}', url], capture_output=True, text=True)
    ok = r.stdout.strip() == '200' and os.path.exists(tmp) and os.path.getsize(tmp) > 0
    if ok: os.replace(tmp, out)
    elif os.path.exists(tmp): os.remove(tmp)
    return ok

def run(cmd):
    r = subprocess.run([sys.executable] + cmd, capture_output=True, text=True, cwd=ROOT)
    return r.returncode, r.stdout + r.stderr

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--as-of', default=str(date.today())); ap.add_argument('--offline', action='store_true')
    a = ap.parse_args(); AS_OF = date.fromisoformat(a.as_of)
    first = AS_OF.replace(day=1); last_month_end = first - timedelta(days=1); last_month_start = last_month_end.replace(day=1)
    label = f'{last_month_end:%Y-%m}'
    problems, notes, rep = [], [], []
    H = lambda s: rep.append(s)

    # ---- 1. press releases
    new_prs = []
    if not a.offline:
        if curl(f'{NI}/press-release', f'{ROOT}/raw/pr_listing.html'):
            run(['scripts/pr_list.py'])
        else: problems.append('could not download the niftyindices.com press-release listing')
    for r in csv.DictReader(open(f'{ROOT}/raw/press_selected.csv')):
        pdf = f"{ROOT}/raw/pr/{r['pdf']}"; txt = pdf[:-4] + '.txt'
        if os.path.exists(txt): continue
        if a.offline: continue
        if curl(f"{NI}/Press_Release/{r['pdf']}", pdf):
            subprocess.run(['pdftotext', '-layout', pdf, txt])
            body = open(txt, errors='ignore').read() if os.path.exists(txt) else ''
            if len(body.strip()) < 200:  # image-only release: OCR
                subprocess.run(f"pdftoppm -r 200 -png '{pdf}' /tmp/ocrpg && for f in /tmp/ocrpg*.png; do tesseract $f - --psm 6; done > '{txt}' 2>/dev/null; rm -f /tmp/ocrpg*.png", shell=True)
                notes.append(f"{r['pdf']} is image-only and was OCR'd: check its events by eye and add them to manual/manual_events.csv if any are missing")
                problems.append(f"image-only press release {r['pdf']} needs a manual check")
            new_prs.append(r)
        else: problems.append(f"could not download {r['pdf']}")
    code, out = run(['scripts/parse_pr.py'])
    if code: problems.append('parse_pr.py failed: ' + out[-500:])

    # ---- 2. new sectoral indices
    known = {l.split()[0] for l in open(f'{ROOT}/raw/sect_csvlinks.txt') if l.strip()}
    if not a.offline and curl(f'{NI}/indices/equity/sectoral-indices', f'{ROOT}/raw/sectoral.html'):
        slugs = set(re.findall(r'/indices/equity/sectoral-indices/([a-z0-9\-]+)', open(f'{ROOT}/raw/sectoral.html', errors='ignore').read()))
        new = sorted(s for s in slugs - known if s.replace('--', '-') not in {k.replace('--', '-') for k in known})
        if new:
            problems.append('new sectoral index on the NSE page, not yet tracked: ' + ', '.join(new) +
                            ' -> add it to universe_config.IDX (csv file name, aliases, launch date) and raw/sect_csvlinks.txt, then rerun')
    elif not a.offline: problems.append('could not download the sectoral-indices page')

    # ---- 3. today's official lists
    fetched = []
    for k, v in IDX.items():
        if not v.get('csv'): continue
        out = f"{ROOT}/raw/current/{k}_{AS_OF}.csv"
        if os.path.exists(out) or a.offline: fetched.append(k); continue
        if curl(f"{NI}/IndexConstituent/{v['csv']}", out): fetched.append(k)
        else: problems.append(f'could not download the official list for {k} ({v["csv"]})')

    # ---- 5. SENSEX: apply announced events that fell due
    sx_asof = date.fromisoformat(open(f'{ROOT}/manual/sensex_current.asof').read().strip())
    sx = list(csv.DictReader(open(f'{ROOT}/manual/sensex_current.csv')))
    due = [r for r in csv.DictReader(open(f'{ROOT}/manual/sensex_events.csv')) if sx_asof < date.fromisoformat(r['effective_date']) <= AS_OF]
    have = {r['symbol'] for r in sx}
    for r in sorted(due, key=lambda r: (r['effective_date'], r['action'] != 'remove')):
        if r['action'] == 'remove' and r['symbol'] in have: sx = [x for x in sx if x['symbol'] != r['symbol']]; have.discard(r['symbol'])
        elif r['action'] == 'add' and r['symbol'] not in have: sx.append(dict(symbol=r['symbol'], bse_code=r['bse_code'], company=r['company'])); have.add(r['symbol'])
        else: problems.append(f"SENSEX event {r['effective_date']} {r['action']} {r['symbol']} does not fit the current list")
    if due:
        w = csv.DictWriter(open(f'{ROOT}/manual/sensex_current.csv', 'w', newline=''), ['symbol', 'bse_code', 'company']); w.writeheader(); w.writerows(sorted(sx, key=lambda x: x['symbol']))
    open(f'{ROOT}/manual/sensex_current.asof', 'w').write(str(AS_OF))
    if len(sx) != 30: problems.append(f'SENSEX list has {len(sx)} lines (expected 30 unless a demerger dummy is carried) - check BSE notices')
    notes.append('SENSEX: BSE does not publish a stable machine-readable constituent file this updater can fetch. Applied '
                 f'{len(due)} announced SENSEX event(s) due by {AS_OF}. Please confirm on bseindices.com notices that no other SENSEX change was announced, '
                 'and add any new notice to manual/sensex_events.csv.')

    # ---- 4. forward check (previous official list + logged events == today's official list)
    import build  # loads renames, ISIN spans and helpers
    ev = build.load_events(AS_OF)
    fwd = {}
    for k in fetched:
        files = sorted(f for f in glob.glob(f'{ROOT}/raw/current/{k}_*.csv') if os.path.basename(f)[len(k) + 1:len(k) + 11] < str(AS_OF))
        if not files: continue
        pf = files[-1]; pd_ = date.fromisoformat(os.path.basename(pf)[len(k) + 1:len(k) + 11])
        read = lambda f, d: {build.to_current(r['Symbol'].strip(), d) for r in csv.DictReader(open(f, encoding='utf-8', errors='ignore')) if r.get('Symbol')}
        S = read(pf, pd_); applied = []
        for e in sorted([e for e in ev if e['index'] == k and pd_ < e['eff'] <= AS_OF], key=lambda e: (e['eff'], e['action'] != 'remove')):
            (S.discard if e['action'] == 'remove' else S.add)(e['cur']); applied.append(e)
        today = read(f'{ROOT}/raw/current/{k}_{AS_OF}.csv', AS_OF)
        S = {build.to_current(x, pd_) for x in S}
        fwd[k] = dict(prev=str(pd_), applied=applied, missing=sorted(today - S), extra=sorted(S - today))
        if today != S:
            problems.append(f"{k}: official list on {AS_OF} differs from {pd_} list + logged changes. In official list only: {' '.join(sorted(today - S)) or '-'}; "
                            f"expected but missing: {' '.join(sorted(S - today)) or '-'}. Find the press release (or demerger dummy listing) that explains it, "
                            'add it to manual/manual_events.csv or manual/dummies.csv, and rerun.')

    # new demerger dummies not in manual/dummies.csv
    dm = {r['dummy'] for r in csv.DictReader(open(f'{ROOT}/manual/dummies.csv'))}
    for r in csv.DictReader(open(f'{ROOT}/raw/parsed_events.csv')):
        for d in filter(None, (r.get('dummy') or '').split('|')):
            if d not in dm:
                problems.append(f"new demerger dummy {d} in {r['pdf']}: add a row to manual/dummies.csv (final symbol, dates)"); dm.add(d)

    # ---- 6. rebuild
    code, out = run(['build.py', '--as-of', str(AS_OF)])
    if code: problems.append('build.py failed: ' + out[-800:])
    rp = json.load(open(f'{ROOT}/build_report.json'))
    for k, r in rp.items():
        if k.startswith('_'): continue
        if r['issues']: problems.append(f"{k}: {len(r['issues'])} rollback inconsistencies, e.g. {r['issues'][:3]}")
        if r['count_fail']: problems.append(f"{k}: count check failed on {len(r['count_fail'])} dates, e.g. {r['count_fail'][:2]}")
        diffs = [v for v in r['validation_rows'] if v['result'] == 'DIFF']
        if diffs: problems.append(f"{k}: {len(diffs)} archived list(s) differ from the reconstruction")
    if rp.get('_partition'): problems.append(f"partition check failed on {len(rp['_partition'])} dates (broad/validation/partition_checks.csv)")

    # ---- 7. report
    H(f'# Point-in-time universe update for {label} (run {AS_OF})'); H('')
    H(f"**Status: {'MISMATCH / ACTION NEEDED' if problems else 'OK'}**"); H('')
    H(f'## Changes effective {last_month_start} to {AS_OF}'); H('')
    eff = [(k, e) for k in rp if not k.startswith('_') for e in [] ]
    rows = []
    for k, r in rp.items():
        if k.startswith('_'): continue
        g = IDX[k]['group']
        for x in csv.DictReader(open(f'{ROOT}/{g}/changes/{k}.csv')):
            d = date.fromisoformat(x['effective_date'])
            if last_month_start <= d <= AS_OF: rows.append((x['effective_date'], k, x['action'], x['symbol'], x['source_url_or_file'].rsplit('/', 1)[-1]))
    if rows:
        H('| Effective | Index | Action | Symbol | Source |'); H('|---|---|---|---|---|')
        for t in sorted(rows): H('| ' + ' | '.join(t) + ' |')
    else: H('No constituent changes in this window.')
    H(''); H(f'## Announced, effective after {AS_OF} (not applied yet)'); H('')
    up = [(u['effective_date'], k, u['action'], u['symbol'], u['source'].rsplit('/', 1)[-1]) for k, r in rp.items() if not k.startswith('_') for u in r.get('upcoming_events', [])]
    if up:
        H('| Effective | Index | Action | Symbol | Source |'); H('|---|---|---|---|---|')
        for t in sorted(up): H('| ' + ' | '.join(t) + ' |')
    else: H('None announced.')
    H(''); H('## Checks against official lists'); H('')
    for k, f in fwd.items():
        H(f"- {k}: {f['prev']} list + {len(f['applied'])} logged change(s) -> " + ('matches today\'s official list' if not (f['missing'] or f['extra']) else f"MISMATCH (official only: {' '.join(f['missing']) or '-'}; expected but missing: {' '.join(f['extra']) or '-'})"))
    if not fwd: H('- No earlier official list on disk to compare with (first run).')
    H(''); H(f"New press releases downloaded: {len(new_prs)}" + (': ' + ', '.join(f"{r['date']} {r['title']}" for r in new_prs) if new_prs else ''))
    H(''); H('## Problems'); H('')
    H('\n'.join(f'- {p}' for p in problems) if problems else '- none')
    H(''); H('## Notes'); H('')
    H('\n'.join(f'- {n}' for n in notes))
    os.makedirs(f'{ROOT}/updates', exist_ok=True)
    out = f'{ROOT}/updates/{label}.md'
    open(out, 'w').write('\n'.join(rep) + '\n')
    print(out); print('MISMATCH' if problems else 'OK')
    for p in problems: print(' -', p)
    sys.exit(1 if problems else 0)

if __name__ == '__main__':
    main()
