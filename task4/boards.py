"""Candidate attrition audit on original archived membership."""
from datetime import date
import pandas as pd
from pilot import ROOT, get
from sources import roster

def archive():
    rows=[]
    for p in sorted((ROOT/"data/cache/bars").glob('bars_*.csv')):
        ds=p.stem.split('_')[1]
        scans=sorted((ROOT/'output').glob(f'scan_{ds}_????.csv'))
        if not '20260722' <= ds <= '20261215' or not scans or scans[0].stem[-4:]>='0920':
            continue
        d=pd.read_csv(scans[0],keep_default_na=False,na_values=[''])
        assert d.symbol.is_unique
        rows.append(d.loc[d.passes_all==True,['symbol','market_cap','quote_prior_close']].assign(day=date.fromisoformat(ds).isoformat(),scan=scans[0].name))
    a=pd.concat(rows,ignore_index=True)
    assert (len(rows),a.day.nunique(),len(a),a.symbol.nunique())==(72,72,886,297)
    return a

def ids():
    return {r[2]:r[0] for r in get("https://www.sec.gov/files/company_tickers_exchange.json",False)['data']}

def name(s):
    return s.replace('/','-')

def annotate(a):
    # First available board on which the archived cap is observed unchanged.
    vintage={}
    roster_days=['2026-'+d for d in '07-22 08-03 08-17 09-10 09-24 10-08 10-23 11-02 11-13 11-20 12-04 12-11 12-15'.split()]
    frames={d:pd.DataFrame(roster(d)) for d in roster_days}
    by_date={d:{r['symbol']:r for r in f.to_dict('records')} for d,f in frames.items()}
    duplicates={d:set(f.loc[f.symbol.duplicated(False),'symbol']) for d,f in frames.items()}
    out=[]
    for scan,g in a.groupby('scan',sort=True):
        board=pd.read_csv(ROOT/'output'/scan,keep_default_na=False,na_values=[''],usecols=['symbol','market_cap'])
        day=g.day.iloc[0]
        vintage={r.symbol:(r.market_cap,vintage[r.symbol][1] if r.symbol in vintage and vintage[r.symbol][0]==r.market_cap else day) for r in board.itertuples()}
        for row in g.itertuples(index=False):
            refresh=vintage[row.symbol][1]
            rd=max(d for d in roster_days if d<=refresh)
            sym=name(row.symbol)
            record=by_date[rd].get(sym,{})
            state='ambiguous' if sym in duplicates[rd] else ('absent' if not record else ('venue' if record['exchange'] not in ['NYSE','NASDAQ','NYSE ARCA'] else record['assetType']))
            out.append(dict(**row._asdict(),refresh=refresh,roster_day=rd,listing=state,description=record.get('name','')))
    return pd.DataFrame(out)
