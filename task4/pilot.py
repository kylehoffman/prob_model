"""Phase 0 diagnostics. Today's SEC identifier mapping is a lookup aid only."""
from datetime import date
from pathlib import Path
import argparse
import hashlib
import json
import ssl
import time
from urllib.request import Request, urlopen
from urllib.error import HTTPError

import certifi
import pandas as pd
import yaml
from orb_scanner import mcal, screen
from orb_scanner.config import Config
from orb_scanner.metrics.volatility import atr

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "prob_model/task4/data/sec"
CONFIG = ROOT / "config/default.yaml"
CFG = Config.model_validate(yaml.safe_load(CONFIG.read_text()))
UA = "orbScanner/0.1 private research (point-in-time universe feasibility)"
DAYS = ["10_0852", "11_0852", "14_0843", "15_0850", "16_0850"]


def get(url, fetch):
    path = CACHE / (hashlib.sha256(url.encode()).hexdigest() + ".json")
    if path.exists():
        return json.loads(path.read_bytes())
    if not fetch:
        raise SystemExit("Missing SEC cache. Use --fetch to populate.")
    time.sleep(.45)
    try:
        req = Request(url, headers={"User-Agent": UA})
        with urlopen(req, timeout=30, context=ssl.create_default_context(cafile=certifi.where())) as r:
            data = json.load(r)
    except HTTPError as exc:
        if exc.code != 404:
            raise
        data = {}
    CACHE.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data))
    return data


def shares(cik, fetch):
    url = f"https://data.sec.gov/api/xbrl/companyconcept/CIK{cik:010d}/dei/EntityCommonStockSharesOutstanding.json"
    return get(url, fetch).get("units", {}).get("shares", [])


def known(rows, day):
    # Exclude the full filing date. No same-day release-time assumptions.
    valid = [r for r in rows if r["filed"] < day and r["end"] < day
             and r["form"] in ("10-K","10-Q","10-K/A","10-Q/A") and r["val"] > 0]
    if not valid:
        return None
    key = max((r["end"],r["filed"]) for r in valid)
    match = [r for r in valid if (r["end"],r["filed"]) == key]
    if len({r["val"] for r in match}) != 1:
        return None
    return match[0]


def daily(symbol, day):
    p = ROOT / "data/cache/schwab/daily_bars" / (symbol + ".parquet")
    if not p.exists():
        return None
    rows = pd.read_parquet(p)
    return rows.loc[rows.ts.dt.date == day, "close"].item() if (rows.ts.dt.date == day).sum()==1 else None


def replay(day):
    d = pd.read_csv(ROOT / f"output/scan_202612{day}.csv", index_col="symbol", keep_default_na=False, na_values=[""])
    assert d.index.is_unique
    q = d[["quote_last","quote_prior_close","quote_volume"]].reset_index()
    q.columns = ["symbol","last_price","prior_close","total_volume"]
    c = screen.coarse_screen(q,CFG)
    f = screen.fine_screen(d.loc[c.passes_coarse,["gap_pct","gap_pct_abs","rvol","adv","pm_volume","pm_dollar_volume","atr","atr_pct","last_pm_price"]],CFG)
    mismatch = set(f.index[f.passes_all]) ^ set(d.index[d.passes_all == True])
    print(day,len(d),sum(c.passes_coarse),sum(f.passes_all),int((c.passes_coarse!=d.passes_coarse).sum()),len(mismatch))
    return d


def reference_universe():
    # Isolate the dated lookup from the scanner's rotating cache. Keep only flags.
    path = CACHE.parent / "flags_20261211.csv"
    if not path.exists():
        u = pd.read_parquet(ROOT/"data/cache/universe_schwab_c76989a6.parquet").set_index("symbol")
        if set(u.built_at) != {"2026-12-11"}:
            raise SystemExit("Missing archived December 11 instrument flags")
        path.parent.mkdir(parents=True,exist_ok=True)
        u["adr_hint"] = u.description.str.contains(r"\bADR\b")
        u[["built_at","is_etf","adr_hint"]].to_csv(path)
    return pd.read_csv(path,index_col="symbol",keep_default_na=False)


def main(fetch):
    print("config",hashlib.sha256(CONFIG.read_bytes()).hexdigest())
    before, ref, same, after, _ = map(replay,DAYS)
    print("cap changes", [(len(a.index.difference(b.index)),len(b.index.difference(a.index)),
           int(a.market_cap.ne(b.market_cap.reindex(a.index)).sum())) for a,b in [(before,ref),(ref,same),(same,after)]])
    u = reference_universe()
    if set(u.built_at) != {"2026-12-11"} or set(u.index)!=set(ref.index):
        raise SystemExit("December 11 universe cache rotated. Do not use a different vintage.")
    print("funds",int(u.is_etf.sum()), "ADR descriptions",int(u.adr_hint.sum()))
    # Purposefully stress both sides of cutoff, no extrapolation to the entire universe.
    active = ref.loc[~u.is_etf.reindex(ref.index)].nsmallest(25,"market_cap").index.tolist()
    removed = sorted(before.index.difference(ref.index))
    lookup = get("https://www.sec.gov/files/company_tickers_exchange.json",fetch)
    tickers = {r[2]: r[0] for r in lookup["data"]}
    print("symbol archived_group reported_cap_B estimate_B relative_pct asof filed")
    summary = []
    for sym in active + removed:
        cik = tickers.get(sym.replace("/","-"))
        row = known(shares(cik,fetch),"2026-12-11") if cik else None
        px = ref.at[sym,"quote_prior_close"] if sym in ref.index else daily(sym,date(2026,12,10))
        if not row or not px or pd.isna(px):
            print(sym,"unresolved",bool(cik),bool(row),bool(px))
            continue
        estimate = px * row["val"]
        actual = ref.at[sym,"market_cap"] if sym in ref.index else float("nan")
        err = estimate/actual-1
        print(sym,sym in active,round(actual/1e9,3),round(estimate/1e9,3),round(err*100,2),row["end"],row["filed"])
        summary.append((sym in active,estimate>=CFG.universe.market_cap_min,abs(err)))
    s = pd.DataFrame(summary,columns=["active","pass","error"])
    print(s.groupby("active").agg({"pass":["size","sum"],"error":"median"}))
    if fetch:
        for cik in (1326801, 1418091):
            shares(cik, True)  # Rename and delisting fixtures.
    apple = shares(320193,fetch)
    print("Apple split fixture",[(t,known(apple,t)["val"],known(apple,t)["filed"]) for t in ("2020-08-28","2020-09-01","2020-11-03")])
    # Recompute ATR from cached historical bars without touching scanner state.
    days = mcal.trading_sessions(date(2026,12,10),25)
    deltas = []
    for sym in ref.index[ref.passes_all==True]:
        if "/" in sym:
            continue
        path = ROOT/"data/cache/schwab/daily_bars"/(sym+".parquet")
        if not path.exists():
            continue
        d = pd.read_parquet(path)
        d = d[d.ts.dt.date.isin(days)]
        if len(d)==25:
            deltas.append(abs(atr(d,14).at[sym,"atr"] - ref.at[sym,"atr"]))
    print("ATR matches",sum(v<1e-8 for v in deltas),len(deltas))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--fetch",action="store_true")
    main(parser.parse_args().fetch)
