"""P4/P5. Count incremental passes only on previously uncovered rows."""
import argparse
from datetime import date
from functools import lru_cache
import pandas as pd
from boards import archive, annotate
from reference_checks import HERE, foreign, funds, mapping, sub, concept, doc, plain, link
from fund_series import reports, read, series
from actions_check import actions
from pilot import shares, mcal
from sources import daily
from coverage72 import FLOOR, flags

TRUSTS = {'GLDM','GLD','SLV','IBIT','IAU'}
EXPERIMENTAL = {'includes_treasury','issued','class_A_issued'}
manual = pd.read_csv(HERE/'unit_evidence.csv',dtype={'accession':str})

@lru_cache(None)
def filings(s):
    return {r.accessionNumber.replace('-',''):r for r in sub(mapping[s]).itertuples()}

def eligible(period, filed, day):
    return period <= filed < day and 0 < (date.fromisoformat(day)-date.fromisoformat(period)).days <= 180

def select(s,day):
    if s in series():
        options=[r for r in reports(s) if eligible(r.reportDate,r.filingDate,day)]
        if not options: return None
        r=max(options,key=lambda r:(r.reportDate,r.filingDate))
        title,val,url=read(s,r)
        return ('net_assets',r.reportDate,r.filingDate,val,url)
    rows=[]
    if s in TRUSTS or s in ('ARM','BABA'):
        facts=shares(mapping[s],False) if s in TRUSTS else concept(mapping[s],'us-gaap','CommonStockSharesOutstanding')
        for f in facts:
            if not eligible(f['end'],f['filed'],day) or f['val']<=0:continue
            if f['form'] not in (('10-K','10-Q') if s in TRUSTS else ('20-F','6-K')):continue
            r=filings(s)[f['accn'].replace('-','')]
            assert f['filed']==r.filingDate
            url=link(mapping[s],r.accessionNumber,r.primaryDocument)
            rows.append(('trust' if s in TRUSTS else 'outstanding',f['end'],r.filingDate,f['val']/(8 if s=='BABA' else 1),url))
    for f in manual[manual.symbol==s].itertuples():
        r=filings(s)[f.accession]
        if eligible(f.period,r.filingDate,day):
            assert r.form=='6-K'
            url=link(mapping[s],f.accession,f.file)
            rows.append((f.basis,f.period,r.filingDate,f.units*f.scale/f.ratio,url))
    if not rows:return None
    result=max(rows,key=lambda x:x[1:3])
    assert len({x[3] for x in rows if x[1:3]==result[1:3]})==1
    return result

def validate(fetch=False):
    for f in manual.itertuples():
        url=link(mapping[f.symbol],f.accession,f.file)
        assert f'{f.units:,}' in plain(doc(url,fetch)),url

def panel():
    a=flags(annotate(archive()))
    a=a[a.symbol.isin(foreign+funds)].copy()
    assert len(a)==229
    lookup={k:select(*k) for k in set(zip(a.symbol,a.refresh))}
    a[['basis','period','filed','value','url']]=[lookup[k] or ('unverified','','',0,'') for k in zip(a.symbol,a.refresh)]
    a['route']='foreign'
    a.loc[a.basis.isin(EXPERIMENTAL),'route']='issued_proxy'
    a.loc[a.basis=='trust','route']='trust'
    a.loc[a.basis=='net_assets','route']='net_assets'
    a.loc[a.basis=='unverified','route']='unverified'
    return a

def run(fetch):
    validate()
    a=panel()
    print(a.groupby('route').size())
    if not fetch:return
    unit=a.route.isin(['foreign','issued_proxy','trust'])
    affected=set()
    for events in actions().values():
        for e in events:
            affected.update(v for k,v in e.items() if 'symbol' in k)
    assert not set(a.loc[unit,'symbol']) & affected
    a['est']=a.value.astype(float)
    for d,g in a[unit].groupby('refresh'):
        day=mcal.prior_session(mcal.prior_session(date.fromisoformat(d))).isoformat()
        bars=daily(sorted(g.symbol.unique()),day,day,day)
        for s,idx in g.groupby('symbol').groups.items():
            b,=bars[s]
            assert b['t'][:10]==day and b['v']>0 and b['c']>0
            a.loc[idx,'est']*=b['c']
    a['passed']=a.est>=FLOOR
    a['error']=(a.est/a.market_cap-1).abs()
    for route,g in a.groupby('route'):
        print(route,len(g),g.passed.sum(),g.loc[g.passed,['touch','proxy']].sum().tolist())
        if route!='unverified':
            print('median/p95 error',g.error.quantile([.5,.95]).round(4).tolist(), 'failed',g[~g.passed].symbol.tolist())
            print(g.groupby('symbol').error.median().round(3).to_dict())
    a.groupby(['symbol','route']).agg(candidates=('symbol','size'),passes=('passed','sum')).to_csv(HERE/'incremental_coverage.csv')
    a[a.route!='unverified'][['symbol','basis','refresh','period','filed','url']].drop_duplicates().sort_values(['symbol','refresh']).to_csv(HERE/'filing_sources.csv',index=False)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--fetch',action='store_true')
    run(p.parse_args().fetch)
