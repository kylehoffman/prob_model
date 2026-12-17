"""Archived candidate attrition. Only aggregate counts of SIP comparisons leave memory."""
import argparse
import re
import io
from html import unescape
from contextlib import redirect_stdout
from datetime import date
from functools import lru_cache
from pathlib import Path
import pandas as pd
from boards import archive, annotate, ids, name
from class_facts import base
from cover_check import cover
from pilot import mcal, ROOT, CACHE, get
from sources import daily

HERE=Path(__file__).parent
SEVEN=set('NET CHWY DELL APP VG MSTR CBRS'.split())
FLOOR=10_000_000_000

@lru_cache(None)
def titles(acc):
    body=(CACHE/(acc+'.htm')).read_text(errors='replace')
    by_ctx={}
    for tag,val in re.findall(r'<ix:nonnumeric([^>]+)>(.*?)</ix:nonnumeric>',body,re.I|re.S):
        attrs=dict(re.findall(r'([\w:-]+)="([^"]+)"',tag.lower()))
        key=attrs.get('name')
        if key in ('dei:tradingsymbol','dei:security12btitle'):
            by_ctx.setdefault(attrs['contextref'],{})[key]=unescape(re.sub('<[^>]*>','',val)).strip()
    return {v['dei:tradingsymbol'].replace('.','-'):v.get('dei:security12btitle','') for v in by_ctx.values() if 'dei:tradingsymbol' in v}

@lru_cache(None)
def details(sym,cik,day):
    f=get(f'https://data.sec.gov/submissions/CIK{cik:010d}.json',False)['filings']['recent']
    rows=[(d,form,acc) for d,form,acc in zip(f['filingDate'],f['form'],f['accessionNumber']) if d<day]
    choices=[(d,acc) for d,form,acc in rows if form in ('10-Q','10-K')]
    if not choices or (date.fromisoformat(day)-date.fromisoformat(max(choices)[0])).days>180:
        foreign=any(form in ('6-K','20-F','40-F') and (date.fromisoformat(day)-date.fromisoformat(d)).days<=365 for d,form,_ in rows)
        return ('foreign_forms' if foreign else 'no_recent_report',0,0)
    acc=max(choices)[1]
    try:
        with redirect_stdout(io.StringIO()):
            facts=cover(sym,cik,day,False)
    except (ValueError,AttributeError,KeyError):
        return 'parse',0,0
    if (not facts or len({d for d,m,v in facts})!=1 or len({m for d,m,v in facts})!=len(facts)
        or any(len(m)!=1 or v<0 or not 0<(date.fromisoformat(day)-date.fromisoformat(d)).days<=180 for d,m,v in facts)):
        return 'other_cover',0,0
    title=titles(acc).get(name(sym),'')
    match=re.search(r'\bclass\s+([A-Z])\b',title,re.I)
    cls=match[1].upper() if match else '?'
    traded=[v for d,m,v in facts if m[0].endswith(('CommonClass'+cls+'Member','CapitalClass'+cls+'Member'))]
    if title=='Common Stock':
        traded=[v for d,m,v in facts if m==('us-gaap:CommonStockMember',)]
    return 'classes',traded[0] if len(traded)==1 else 0,sum(v for d,m,v in facts) if sym in SEVEN else 0

def inputs(r,lookup):
    if r.listing!='Stock': return r.listing,0,0
    cik=lookup.get(name(r.symbol))
    if not cik:return 'no_id',0,0
    row=base(cik,r.refresh)
    if row:return 'simple',row['val'],0
    return details(r.symbol,cik,r.refresh)

def flags(a):
    keys=['day','symbol']
    for col,file in [('touch','first_touch'),('proxy','close_entry')]:
        b=pd.read_csv(ROOT/f'prob_model/task3/data/{file}_rows.csv',keep_default_na=False).rename(columns={'date':'day'})
        if col=='proxy':
            b=b[b.complete_features & b.y_both_stop.ne('')]
        ix=pd.MultiIndex.from_frame(b[keys])
        a[col]=pd.MultiIndex.from_frame(a[keys]).isin(ix)
        assert a[col].sum()==len(b)==(836 if col=='touch' else 808)
    return a

def run(fetch):
    a=flags(annotate(archive()))
    lookup=ids()
    a[['reason','units','pooled']]=[inputs(r,lookup) for r in a.itertuples()]
    print(a.groupby('reason').symbol.agg(['size','nunique']))
    for k,g in a.groupby('reason'):
        if k not in ('simple','ETF','foreign_forms'): print(k,sorted(g.loc[g.units==0,'symbol'].unique()))
    if not fetch:return
    for d,g in a.groupby('refresh'):
        price_day=mcal.prior_session(mcal.prior_session(date.fromisoformat(d))).isoformat()
        syms=g.loc[(g.units>0)|(g.pooled>0),'symbol'].unique()
        if not len(syms):continue
        bars=daily(sorted(s.replace('/','.') for s in syms),price_day,price_day,price_day)
        for s in syms:
            rows=bars.get(s.replace('/','.'),[])
            if len(rows)==1 and rows[0]['t'][:10]==price_day and rows[0]['v']>0 and rows[0]['c']>0:
                a.loc[g.index[g.symbol==s],'price']=rows[0]['c']
    assert a.loc[(a.units>0)|(a.pooled>0),'price'].notna().all(), 'Incomplete SIP sample'
    simple=a.reason.eq('simple')
    meets=(a.units*a.price)>=FLOOR
    seven=(a.pooled*a.price)>=FLOOR
    a['simple']=simple & meets
    a['seven']=a.simple | seven
    a['traded']=meets
    a['combined']=meets | seven

    print('floor disagreement',a.loc[simple & ~meets,'symbol'].value_counts())
    print('class only',a.loc[meets & ~simple,'symbol'].value_counts().to_dict())
    print('seven only',a.loc[seven & ~meets,'symbol'].value_counts().to_dict())
    for c in ['simple','seven','traded','combined']:
        g=a.groupby('day')[c].agg(['size','sum'])
        losses=g['size']-g['sum']
        print(c,a[c].sum(),a[a[c]].symbol.nunique(),a.groupby('symbol')[c].nunique().gt(1).sum(),losses.gt(0).sum(),g['sum'].eq(0).sum(),losses.median(),losses.idxmax(),losses.max(),a.loc[a[c],['touch','proxy']].sum().tolist())
    print(a.loc[~a.combined & a.reason.eq('classes'),'symbol'].value_counts())
    print(a.loc[a.day.isin(['2026-10-23','2026-11-13','2026-12-04','2026-12-11']),['simple','seven','traded','combined']].sum())
    print(pd.crosstab(a.reason,a.combined))
    print(a[~a.combined].symbol.value_counts().head(15))
    for key in ['day','symbol']:
        g=a.groupby(key).agg(candidates=('symbol','size'),simple=('simple','sum'),seven=('seven','sum'),traded=('traded','sum'),combined=('combined','sum'))
        g['lost_combined']=g.candidates-g.combined
        if key=='symbol':g['source']=a.groupby(key).reason.apply(lambda x:'|'.join(sorted(set(x))))
        g.to_csv(HERE/f'coverage_by_{key}.csv')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--fetch',action='store_true')
    run(parser.parse_args().fetch)
