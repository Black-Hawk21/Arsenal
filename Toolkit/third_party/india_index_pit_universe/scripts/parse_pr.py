"""Parse NSE Indices press releases (raw/pr/*.txt, pdftotext -layout or OCR) into index change events.
Writes raw/parsed_events.csv and raw/parse_report.csv."""
import sys, re, csv, os, glob
from datetime import datetime, date
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from universe_config import IDX, ROOT
ALIAS = {}
for k, v in IDX.items():
    for a in v['aliases']: ALIAS[a] = k
def norm(s):
    s = s.lower().replace('®', '').replace('s&p', '').replace('’', "'")
    s = re.sub(r'\bindex\b|\bindices\b', '', s)
    s = re.sub(r'[\s:]+', '', s)
    return s.strip('.-')
MONTHS = 'January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec'
DPAT = rf'((?:{MONTHS})\.?\s*\d{{1,2}}(?:st|nd|rd|th)?\s*,?\s*\d{{4}}|\d{{1,2}}(?:st|nd|rd|th)?[\s\-]+(?:{MONTHS})[\s\-,]+\d{{4}})'
def pdate(s):
    s = re.sub(r'(\d)(st|nd|rd|th)', r'\1', s).replace(',', ' ').replace('-', ' ').replace('.', ' '); s = re.sub(r'\bSept\b', 'Sep', s)
    s = re.sub(r'\s+', ' ', s).strip()
    for f in ('%B %d %Y', '%b %d %Y', '%d %B %Y', '%d %b %Y'):
        try: return datetime.strptime(s, f).date()
        except ValueError: pass
    return None
def eff_date(title, txt):
    flat = re.sub(r'\s+', ' ', txt)
    m = re.search(rf'(?:w\.?\s?e\.?\s?f\.?|effective from|with effect from)\s*{DPAT}', title, re.I)
    if m and pdate(m.group(1)): return pdate(m.group(1))
    pat = rf'effective\s+(?:from|on)?\s*(?:the\s+)?(?:close\s+of\s+(?:trading\s+)?(?:hours\s+)?on\s+)?{DPAT}'
    ms = [x for x in re.finditer(pat, flat, re.I) if pdate(x.group(1))]
    if ms:
        dec = [x for x in ms if re.search(r'decided|shall become|will become|changes shall|replacement', flat[max(0, x.start()-400):x.start()], re.I)]
        return pdate((dec or ms)[-1 if dec else 0].group(1))
    for pat2 in [rf'w\.?\s?e\.?\s?f\.?\s*{DPAT}', rf'with effect from\s*{DPAT}']:
        m = re.search(pat2, flat, re.I)
        if m and pdate(m.group(1)): return pdate(m.group(1))
    return None
HDR = re.compile(r'^\s*(?:\(?\d{1,2}\)|\d{1,2}\.|\(?[a-zA-Z]\)|[A-Z]\.\d?\)?)?\s*((?:S&P\s+)?(?:CNX|NIFTY\w*|BANK\s+NIFTY)\b.{0,70}?)\s*$', re.I)
ROW = re.compile(r'^\s*\|?\s*\d{1,3}\s*\|?\s+(.+?)\s{2,}\|?\s*([A-Z0-9][A-Z0-9&\-\._]*)\s*\|?\s*$')
meta = {r['pdf']: r for r in csv.DictReader(open(f'{ROOT}/raw/press_list.csv'))}
events, report = [], []
for f in sorted(glob.glob(f'{ROOT}/raw/pr/*.txt')):
    pdf = os.path.basename(f)[:-4] + '.pdf'
    m = meta.get(pdf, {'date': '', 'title': ''})
    L = open(f, errors='ignore').read().splitlines()
    txt = '\n'.join(L)
    eff = eff_date(m['title'], txt)
    cur, act, n, hdrs = None, None, 0, set(); eff_sec = None
    prev = ''
    sec_events = []
    for li, l in enumerate(L):
        s = l.strip()
        h = HDR.match(l)
        cont = bool(re.search(r'\b(in|of|from|the|and|to|for|into|as)\s*$', prev, re.I)) or (len(prev) > 50 and not re.search(r'[:.]\s*$', prev))  # wrapped sentence, not a heading
        prev = s
        if h and not cont and not re.search(r'being|following|ltd|limited|\bco\b|index name|indices limited|press|the nifty|nifty indices|futures|options', s, re.I) and len(s) < 90:
            nm = norm(h.group(1))
            cur = ALIAS.get(nm); act = None; sec_events = []
            hdrs.add(nm); continue
        if re.match(r'^\s*[A-Z]\.\s', l):
            md = re.search(rf'(?:effective|w\.?\s?e\.?\s?f\.?)\s*(?:from|on)?\s*{DPAT}', l, re.I)
            if md and pdate(md.group(1)): eff_sec = pdate(md.group(1))
        if re.match(r'^\s*(\(?[A-Za-z]\)|[A-Z]\.|\(?\d{1,2}\)|[ivx]{1,4}\))\s+[A-Za-z]', l) and not ROW.match(l):
            cur, act = None, None; sec_events = []; continue  # an enumerated heading for something we don't track
        if cur is None: continue
        ll = s.lower()
        if 'applicable to' in ll and sec_events:
            j = L.index(l) if False else None
            tail = re.split(r'applicable to', s, flags=re.I)[1]
            nxt = L[li + 1].strip() if li + 1 < len(L) else ''
            if not re.search(r'\.\s*$', tail): tail += ' ' + nxt
            tail = re.sub(r'\b(index|indices)\b\.?', ',', tail, flags=re.I)
            for part in re.split(r',| and |&(?=\s*nifty)', tail, flags=re.I):
                k2 = ALIAS.get(norm(part))
                if k2 and k2 != cur:
                    for e in list(sec_events):
                        events.append({**e, 'index': k2, 'title': e['title'] + f' [also applicable to {IDX[k2]["name"]}]'})
                        n += 1
            continue
        r = ROW.match(l)
        if not r:
            if re.search(r'(being|are|is|will be|shall be)\s+excluded|excluded\s*:|exclusion', ll): act = 'remove'; continue
            if re.search(r'(being|are|is|will be|shall be)\s+included|included\s*:|inclusion', ll): act = 'add'; continue
        if act:
            if r and r.group(2) not in ('SYMBOL',):
                events.append(dict(effective_date=eff_sec or eff, index=cur, action=act, symbol=r.group(2), company=r.group(1).strip(' |'), pdf=pdf, announced=m['date'], title=m['title'], method='section-parse'))
                sec_events.append(events[-1])
                n += 1
    # single-index press releases with no heading: the index is named only in the opening paragraph
    if n == 0 and 'index name' not in txt.lower():
        tm = re.search(r'\b((?:CNX|NIFTY)[\w\s&/-]*?)\s+ind(?:ex|ices)\b', m['title'], re.I)
        hits = [ALIAS[norm(tm.group(1))]] if tm and norm(tm.group(1)) in ALIAS else []
        if len(hits) == 1:
            cur, act = hits[0], None
            for l in L:
                r = ROW.match(l); ll = l.strip().lower()
                if not r:
                    if re.search(r'(being|are|is|will be|shall be)\s+excluded|excluded\s*:', ll): act = 'remove'
                    elif re.search(r'(being|are|is|will be|shall be)\s+included|included\s*:', ll): act = 'add'
                    continue
                if act and r.group(2) not in ('SYMBOL',):
                    events.append(dict(effective_date=eff, index=cur, action=act, symbol=r.group(2), company=r.group(1).strip(' |'), pdf=pdf, announced=m['date'], title=m['title'], method='section-parse'))
                    n += 1
    # index-list format: a stock applied to a numbered list of index names
    lst = []
    if 'index name' in txt.lower():
        on = False
        for l in L:
            if re.search(r'index\s+name', l, re.I): on = True; continue
            if on:
                r = re.match(r'^\s*\d{1,3}\s+(.+?)\s*$', l)
                if r: lst.append(r.group(1))
                elif l.strip() and not re.match(r'^\s*sr\.?\s*no', l, re.I) and len(lst) and not re.search(r'index\s+name', l, re.I): on = False
    ilist = sorted({ALIAS[norm(x)] for x in lst if norm(x) in ALIAS})
    report.append(dict(pdf=pdf, announced=m['date'], title=m['title'], effective=eff, section_rows=n, indexlist_hits=' '.join(ilist), headers=' '.join(sorted(hdrs))[:300]))
    if ilist:
        t = m['title'].lower(); flat = re.sub(r'\s+', ' ', txt)
        dummy = re.findall(r'dummy\s+symbol\s*[“"\']?\s*([A-Z0-9&\-]+)', flat, re.I)
        syms = re.findall(r'\(([A-Z][A-Z0-9&\-]{1,19})\)', flat)
        dummy = list(dict.fromkeys(re.findall(r'\b(DUMMY[A-Z0-9]+)\b', flat)))
        syms = [x for x in syms if x not in ('NSE', 'BSE', 'IISL') and not x.startswith('DUMMY')]
        if 'exclu' in t: a = 'remove'
        elif 'corporate' in t or 'demerg' in t or dummy: a = 'add'
        else: a = '?'
        for ix in ilist:
            events.append(dict(effective_date=eff, index=ix, action=a, symbol='|'.join(dict.fromkeys(syms)) if a == 'remove' else (dummy[0] if dummy else '?'),
                               company='', pdf=pdf, announced=m['date'], title=m['title'], method='indexlist-parse', dummy='|'.join(dummy), parent='|'.join(dict.fromkeys(syms))))
cols = ['effective_date', 'index', 'action', 'symbol', 'company', 'pdf', 'announced', 'title', 'method', 'dummy', 'parent']
with open(f'{ROOT}/raw/parsed_events.csv', 'w', newline='') as fh:
    w = csv.DictWriter(fh, cols); w.writeheader(); [w.writerow({c: e.get(c, '') for c in cols}) for e in events]
with open(f'{ROOT}/raw/parse_report.csv', 'w', newline='') as fh:
    w = csv.DictWriter(fh, list(report[0])); w.writeheader(); w.writerows(report)
from collections import Counter
print(len(events), Counter(e['index'] for e in events))
print('no eff date:', [r['pdf'] for r in report if r['effective'] is None and (r['section_rows'] or r['indexlist_hits'])])
