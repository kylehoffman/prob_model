"""Populate the isolated SEC cache for the archived candidates only."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from boards import annotate, archive, ids, name
from pilot import shares, get, known
from datetime import date
import time
from sources import roster


def collect(ciks,submissions=False):
    def read(cik):
        if submissions:
            return get(f'https://data.sec.gov/submissions/CIK{cik:010d}.json',True)
        return shares(cik,True)
    pending=[]
    with ThreadPoolExecutor(max_workers=3) as pool:
        for cik in ciks:
            try:
                if submissions:
                    get(f'https://data.sec.gov/submissions/CIK{cik:010d}.json',False)
                else:
                    shares(cik,False)
                continue
            except SystemExit:
                pass
            time.sleep(.33)
            pending.append(pool.submit(read,cik))
            if len(pending)>3:
                pending[-4].result()
        for p in pending:
            p.result()
    print('new queries',len(pending))

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--fetch',choices=['facts','rosters','missing'],required=True)
    arg=parser.parse_args().fetch
    a=archive()
    lookup=ids()
    if arg=='rosters':
        for day in ['2026-07-22','2026-08-03','2026-08-17','2026-09-10','2026-09-24','2026-10-08','2026-11-02','2026-11-20','2026-12-15']:
            print(day,len(roster(day,True)))
    else:
        ciks=sorted({lookup[name(s)] for s in a.symbol if name(s) in lookup})
        if arg=='facts':
            collect(ciks)
        else:
            missing=set()
            for r in annotate(a).itertuples():
                c=lookup.get(name(r.symbol))
                if not c: continue
                row=known(shares(c,False),r.refresh)
                if not row or (date.fromisoformat(r.refresh)-date.fromisoformat(row['end'])).days>180:
                    missing.add(c)
            collect(sorted(missing),True)
