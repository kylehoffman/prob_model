"""Obtain N-PORT series reports by exact SEC series ID. Never match on CIK alone."""
from reference_checks import get, funds, batch, sub, link, doc
import xml.etree.ElementTree as ET

def series():
    mf=get('https://www.sec.gov/files/company_tickers_mf.json',False)
    result={s:(c,i,k) for c,i,k,s in mf['data'] if s in funds}
    # Exact-name SEC N-PORT discovery, absent in the ticker file. Class still unresolved.
    result.setdefault('BAI',(1761055,'S000086268',None))
    return result

def search(i,fetch=False):
    url=f'https://efts.sec.gov/LATEST/search-index?q=%22{i}%22&forms=NPORT-P&dateRange=custom&startdt=2026-02-01&enddt=2026-12-15'
    data=get(url,fetch)
    assert not data['timed_out'] and data['hits']['total']['value']==len(data['hits']['hits'])
    return {h['_id'].split(':')[0] for h in data['hits']['hits']}

def reports(s,fetch=False):
    c,i,k=series()[s]
    hits=search(i,fetch)
    return [r for r in sub(c).itertuples() if r.accessionNumber in hits and r.form=='NPORT-P']

def read(s,r,fetch=False):
    c,i,k=series()[s]
    url=link(c,r.accessionNumber,'primary_doc.xml')
    root=ET.fromstring(doc(url,fetch))
    assert root.findtext('.//{*}seriesId')==i
    assert root.findtext('.//{*}repPdDate')==r.reportDate
    return root.findtext('.//{*}seriesName'),float(root.findtext('.//{*}netAssets')),url

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('--fetch',action='store_true',required=True)
    p.parse_args()
    from boards import archive,annotate
    a=annotate(archive())
    batch(search,[(i,True) for c,i,k in series().values()])
    selected={}
    for s in series():
        rows=reports(s)
        print(s,len(rows))
        for day in a.loc[a.symbol==s,'refresh'].unique():
            valid=[r for r in rows if r.filingDate<day]
            if valid:
                r=max(valid,key=lambda r:r.reportDate)
                selected[r.accessionNumber]=(s,r,True)
    batch(read,list(selected.values()))
