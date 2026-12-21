import sys, glob, re, csv, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
meta = {r['pdf']: r for r in csv.DictReader(open(f'{ROOT}/raw/press_list.csv'))}
sel = {r['pdf'] for r in csv.DictReader(open(f'{ROOT}/raw/press_selected.csv'))}
for sym in sys.argv[1:]:
    print('#####', sym)
    for f in sorted(glob.glob(f'{ROOT}/raw/pr/*.txt')):
        t = open(f, errors='ignore').read()
        if re.search(r'(?<![A-Z0-9])' + re.escape(sym) + r'(?![A-Z0-9])', t):
            pdf = os.path.basename(f)[:-4] + '.pdf'
            m = meta.get(pdf, {})
            print('  ', m.get('date'), pdf, m.get('title', '')[:90])
