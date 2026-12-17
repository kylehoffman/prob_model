"""Limited inline filing diagnostic for seven known issuers. No generic class aggregation."""
import argparse
import re
from html import unescape
from pathlib import Path
from pilot import CACHE, get, ssl, certifi, Request, urlopen, pd, UA, time
from combined import board, listings, daily, norm


def cover(sym,cik,day,fetch):
    filings=pd.DataFrame(get(f'https://data.sec.gov/submissions/CIK{cik:010d}.json',fetch)['filings']['recent'])
    rows=filings.loc[(filings.filingDate<day)&filings.form.isin(['10-Q','10-K'])]
    row=rows.sort_values("filingDate").iloc[-1]
    url=f"https://www.sec.gov/Archives/edgar/data/{cik}/{row.accessionNumber.replace('-','')}/{row.primaryDocument}"
    path=CACHE/(row.accessionNumber+".htm")
    if not path.exists():
        if not fetch:
            raise FileNotFoundError(path.name)
        time.sleep(.5)
        with urlopen(Request(url,headers={"User-Agent":UA}),timeout=40,context=ssl.create_default_context(cafile=certifi.where())) as r:
            content=r.read()
        path.write_bytes(content)
    body=path.read_text(errors="replace")
    facts=[]
    for tag,value in re.findall(r'<ix:nonfraction([^>]*EntityCommonStockSharesOutstanding[^>]*)>(.*?)</ix:nonfraction>',body,re.I|re.S):
        attrs={k.lower():v for k,v in re.findall(r'([\w:-]+)="([^"]+)"',tag)}
        ctx=re.search(r'<xbrli:context\b[^>]*id="'+re.escape(attrs['contextref'])+r'"[^>]*>(.*?)</xbrli:context>',body,re.I|re.S).group(1)
        members=re.findall(r'<xbrldi:explicitMember[^>]*>(.*?)</xbrldi:explicitMember>',ctx,re.I)
        stamp=re.search(r'<xbrli:instant>(.*?)</xbrli:instant>',ctx,re.I).group(1)
        raw=unescape(re.sub('<[^>]*>','',value)).replace(',','').strip()
        if attrs.get('format')=='ixt:fixed-zero' or (attrs.get('format')=='ixt-sec:numwordsen' and raw.lower() in ('no','nil')):
            raw='0'
        value=int(raw) * 10**int(attrs.get("scale",0))
        facts.append((stamp,tuple(members),value))
    print(sym,row.filingDate,url,facts)
    return facts


def run(fetch):
    ids={r[2]:r[0] for r in get("https://www.sec.gov/files/company_tickers_exchange.json",fetch)["data"]}
    for tag,day,price_day,names in [('1211_0852','2026-12-11','2026-12-09',['NET','CHWY','DELL','APP','VG']),('1204_0852','2026-12-04','2026-12-02',['MSTR']),('1113_0849','2026-11-13','2026-11-11',['CBRS'])]:
        ref=board(tag)
        ls=listings(day,fetch)
        prices=daily(names,price_day,price_day,price_day) if fetch else {}
        for sym in names:
            assert sym in ls.index and ref.at[sym,'passes_all']
            facts=cover(sym,ids[sym],day,fetch)
            if fetch and facts and len({f[0] for f in facts})==1 and len({f[1] for f in facts})==len(facts):
                est=sum(f[2] for f in facts)*prices[sym][0]['c']
                print(sym,"equal-price sensitivity only, above floor",est>=1e10,"delta %",round(100*(est/ref.at[sym,'market_cap']-1),4))

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--fetch",action="store_true")
    run(ap.parse_args().fetch)
