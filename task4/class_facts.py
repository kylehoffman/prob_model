"""Use pre-scan class disclosures for a sensitivity only. No silent pooling."""
from concurrent.futures import ThreadPoolExecutor
from boards import archive, annotate, ids, name
from datetime import date
from cover_check import cover
import time
from pilot import CACHE, get, known, shares

def recent(row,day):
    return bool(row and 0<(date.fromisoformat(day)-date.fromisoformat(row["end"])).days<=180)

def base(cik,day):
    if not cik: return None
    row=known(shares(cik,False),day)
    return row if recent(row,day) else None

def missing_filings(df):
    seen=set()
    lookup=ids()
    for sym,day,listing in df[['symbol','refresh','listing']].drop_duplicates().itertuples(index=False):
        cik=lookup.get(name(sym))
        if not cik or listing!='Stock' or base(cik,day):continue
        filings=get(f'https://data.sec.gov/submissions/CIK{cik:010d}.json',False)['filings']['recent']
        choices=[(d,acc) for d,form,acc in zip(filings['filingDate'],filings['form'],filings['accessionNumber']) if d<day and form in ('10-Q','10-K')]
        if not choices: continue
        filed,acc=max(choices)
        if (date.fromisoformat(day)-date.fromisoformat(filed)).days>180 or acc in seen:continue
        seen.add(acc)
        if not (CACHE/(acc+'.htm')).exists():
            yield sym,cik,day

def download(sym,cik,day):
    try:
        cover(sym,cik,day,True)
    except (ValueError,AttributeError,KeyError) as error:
        print("Unparsed",sym,day,error)

def fetch():
    tasks=list(missing_filings(annotate(archive())))
    print('Selected domestic reports',len(tasks))
    with ThreadPoolExecutor(max_workers=2) as pool:
        pending=[]
        for task in tasks:
            time.sleep(.5)
            pending.append(pool.submit(download,*task))
            if len(pending)>2:pending[-3].result()
        for p in pending: p.result()

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--fetch',action='store_true',required=True)
    parser.parse_args()
    fetch()
