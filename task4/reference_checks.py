"""Bounded SEC reference diagnostics for the two uncovered cohorts."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import time
from boards import ids, get
import pandas as pd
HERE=Path(__file__).parent
summary=pd.read_csv(HERE/'coverage_by_symbol.csv',keep_default_na=False).set_index('symbol')
foreign=summary.index[summary.source=='foreign_forms'].tolist()
funds=summary.index[summary.source=='ETF'].tolist()
mapping=ids()

def sub(cik,fetch=False):
    return pd.DataFrame(get(f'https://data.sec.gov/submissions/CIK{cik:010d}.json',fetch)['filings']['recent'])

def concept(cik,tax,tag,fetch=False):
    return get(f'https://data.sec.gov/api/xbrl/companyconcept/CIK{cik:010d}/{tax}/{tag}.json',fetch).get('units',{}).get('shares',[])

def batch(fn,tasks):
    with ThreadPoolExecutor(max_workers=3) as pool:
        pending=[]
        for task in tasks:
            time.sleep(.35)
            pending.append(pool.submit(fn,*task))
        for job in pending:job.result()

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('--fetch',action='store_true',required=True)
    p.parse_args()
    mf=get('https://www.sec.gov/files/company_tickers_mf.json',True)
    print(mf['fields'],[x for x in mf['data'] if x[-1] in funds])
    batch(sub,[(c,True) for c in set(x[0] for x in mf['data'] if x[-1] in funds)])
    batch(concept,[(mapping[s],tax,tag,True) for s in foreign+['PHYS','PSLV'] for tax,tag in [('ifrs-full','NumberOfSharesOutstanding'),('us-gaap','CommonStockSharesOutstanding')]])

from pilot import CACHE, Request, urlopen, ssl, certifi, UA
import re,html

def doc(url,fetch=False):
    path=CACHE/('ref-'+url.split('/')[-2]+'-'+url.split('/')[-1])
    if not path.exists():
        if not fetch:raise FileNotFoundError(path)
        with urlopen(Request(url,headers={'User-Agent':UA}),timeout=45,context=ssl.create_default_context(cafile=certifi.where())) as r:
            path.write_bytes(r.read())
    return path.read_text(errors='replace')

def link(cik,acc,file):
    return f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc.replace('-','')}/{file}"

def plain(raw):
    return ' '.join(html.unescape(re.sub('<[^>]+>',' ',raw)).split())
