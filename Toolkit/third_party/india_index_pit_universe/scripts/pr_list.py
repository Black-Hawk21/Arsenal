import re,csv,html,os
from datetime import datetime
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
t=open(f'{ROOT}/raw/pr_listing.html',encoding='utf-8',errors='ignore').read()
rows=[]
for m in re.finditer(r'data-date="([^"]+)".*?href=\'([^\']+)\'[^>]*>(.*?)</a>',t,re.S):
    d=datetime.strptime(m.group(1).strip(),'%b %d, %Y').date()
    rows.append((d.isoformat(),m.group(2).split('/')[-1],html.unescape(re.sub(r'\s+',' ',m.group(3))).strip()))
IRR=re.compile(r'fixed income|bharat bond|g-sec|gsec|sdl|t-bill|treasury|\bipo\b|sme emerge|debt|bond|rate index|1d rate|overnight|money market|aaa|corporate bond|liquid|gilt|psu bond|cpse bond|target maturity',re.I)
REL=re.compile(r'replac|inclu|exclu|change|review|corporate (action|adjust)|launch|name|delist|suspen|merger|demerg|scheme|reconstitut|revision|indices|index',re.I)
KEEP=re.compile(r'corporate|exclusion of|replacements? in (nifty )?indices|demerg|merger|suspen',re.I)
sel=[r for r in rows if r[0]>='2014-06-01' and (KEEP.search(r[2]) or not IRR.search(r[2])) and REL.search(r[2])]
w=csv.writer(open(f'{ROOT}/raw/press_list.csv','w',newline='')); w.writerow(['date','pdf','title']); w.writerows(rows)
w=csv.writer(open(f'{ROOT}/raw/press_selected.csv','w',newline='')); w.writerow(['date','pdf','title']); w.writerows(sel)
print(len(rows),len(sel))
