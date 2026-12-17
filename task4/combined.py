"""Point-in-time feasibility checks. Diagnostic matches do not authorize training."""
from collections import Counter
from datetime import date
from pathlib import Path
import argparse
import pandas as pd
from pilot import ROOT, get, known, shares, reference_universe, CFG, mcal
from sources import roster, daily, alpha


def norm(s):
    return s.replace("/", "-")


def board(tag):
    return pd.read_csv(ROOT/f"output/scan_2026{tag}.csv",index_col="symbol",
                       keep_default_na=False,na_values=[""])


def listings(day,fetch):
    df=pd.DataFrame(roster(day,fetch))
    duplicate=df.symbol.duplicated(keep=False)
    print(day,"rows",len(df),"duplicate symbols",df[duplicate].symbol.nunique(),
          "ambiguous names",int((df.groupby("symbol").name.nunique()>1).sum()))
    return df.loc[~duplicate & df.exchange.isin(["NASDAQ","NYSE","NYSE ARCA"])].set_index("symbol")


def estimate(sym,day,listed,ids,prices,fetch):
    code=norm(sym)
    if code not in listed.index:
        return "absent",None
    if listed.at[code,"assetType"]!="Stock":
        return "fund",None
    if code not in ids:
        return "no CIK",None
    r=known(shares(ids[code],fetch),day)
    if not r:
        return "no shares",None
    if (date.fromisoformat(day)-date.fromisoformat(r["end"])).days>180:
        return "stale",None
    p=prices.get(sym.replace("/","."),[])
    if len(p)!=1 or p[0]["v"] <= 0 or p[0]["c"] <= 0:
        return "no price",None
    return "estimate",r["val"]*p[0]["c"]


def run(fetch):
    ids={r[2]:r[0] for r in get("https://www.sec.gov/files/company_tickers_exchange.json",fetch)["data"]}
    ref=board("1211_0852")
    flags=reference_universe()
    prev=board("1210_0852")
    near=ref.loc[~flags.is_etf.reindex(ref.index)].nsmallest(25,"market_cap").index.tolist()
    removed=sorted(prev.index.difference(ref.index))
    for day,tag in [("2026-12-11","1211_0852"),("2026-12-04","1204_0852"),("2026-11-13","1113_0849"),("2026-10-23","1023_0852")]:
        b=board(tag)
        ls=listings(day,fetch)
        matches=[s for s in b.index if norm(s) in ls.index]
        candidates=b.index[b.passes_all==True].tolist()
        print("matched board",len(matches),len(b),"missing",sorted(set(b.index)-set(matches)),
              "candidate matches",sum(norm(s) in ls.index for s in candidates),len(candidates))
        if day=='2026-12-11':
            print("ETF differences",[s for s in matches if (ls.at[norm(s),'assetType']=='ETF')!=flags.at[s,'is_etf']])
        groups={"near":near,"removed":removed,"candidates":candidates}
        symbols=sorted(set(near+removed+candidates))
        pricing=mcal.trading_sessions(mcal.prior_session(date.fromisoformat(day)),2,include_half_days=True)[0].isoformat()
        if not fetch:
            continue
        prices=daily([s.replace("/",".") for s in symbols],pricing,pricing,pricing)
        print("raw SIP",pricing,len(prices),len(symbols))
        for label,names in groups.items():
            status=Counter()
            wrong=[]
            errors=[]
            eligible=[]
            for sym in names:
                reason,cap=estimate(sym,day,ls,ids,prices,fetch)
                status[reason]+=1
                if cap is None:
                    continue
                if (cap>=CFG.universe.market_cap_min)!=(sym in b.index):
                    wrong.append(sym)
                if sym in b.index:
                    errors.append(abs(cap/b.at[sym,"market_cap"]-1))
                if cap>=CFG.universe.market_cap_min:
                    eligible.append(sym)
            print(label,len(names),dict(status),"wrong",wrong,"within 1bp",sum(e<.0001 for e in errors),len(errors),
                  "above",len(eligible))
    for day in ["2016-01-05","2020-08-31","2022-06-08","2022-06-10","2022-10-20","2022-11-02"]:
        ls=listings(day,fetch)
        names=["AAPL","FB","META","TWTR","SNDK"]
        if fetch:
            bars=daily(names,day,day,day)
            print("roster", [s for s in names if s in ls.index],"SIP positive volume",sorted(s for s,v in bars.items() if v and v[0]["v"]>0))
    if fetch:
        for day in ["2016-01-05","2016-03-01","2018-06-15","2020-08-31","2022-06-08"]:
            names=["AAPL","MSFT","JNJ","TTC","SCI","TWTR"]
            ls=listings(day,fetch)
            pricing=mcal.trading_sessions(mcal.prior_session(date.fromisoformat(day)),2,include_half_days=True)[0].isoformat()
            prices=daily(names,pricing,pricing,pricing)
            print("earlier controls",day,pricing,[(s,estimate(s,day,ls,ids,prices,fetch)[0]) for s in names])


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--fetch",action="store_true")
    run(ap.parse_args().fetch)
