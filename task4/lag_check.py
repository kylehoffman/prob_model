"""Exploratory close-date sensitivity, on distinct archived universe vintages."""
import argparse
from datetime import date, timedelta
import pandas as pd
from pilot import reference_universe, ROOT, CFG, get, shares, known, mcal


def main(fetch):
    directory = get("https://www.sec.gov/files/company_tickers_exchange.json", fetch)
    ids = {r[2]:r[0] for r in directory["data"]}
    def board(tag):
        return pd.read_csv(ROOT/f"output/scan_2026{tag}.csv", index_col="symbol")

    ref, previous = board("1211_0852"),board("1210_0852")
    u = reference_universe()
    assert set(u.built_at) == {"2026-12-11"} and set(u.index) == set(ref.index)
    selected = ref.loc[~u.is_etf.reindex(ref.index)].nsmallest(25,"market_cap").index.tolist()
    removed = sorted(previous.index.difference(ref.index))
    # Separate cross-section away from the cutoff, selected by rank in the dated board.
    extra = previous.sort_values("market_cap").iloc[100::50].index.tolist()
    extra = [s for s in extra if s not in selected+removed]
    print("Additional controls",extra)
    for tag in ["1211_0852","1204_0852","1113_0849","1215_0850"]:
        day = date.fromisoformat("2026"+tag[:4])
        d = board(tag)
        days = mcal.trading_sessions(mcal.prior_session(day),3,include_half_days=True)
        for cohort, names in [("near",selected),("removed",removed),("controls",extra)]:
            results = []
            for sym in names:
                cik = ids.get(sym.replace("/", "-"))
                if not cik:
                    continue
                row = known(shares(cik,fetch),day.isoformat())
                if not row or (day-date.fromisoformat(row["end"])).days>180:
                    continue
                p = ROOT / "data/cache/schwab/daily_bars" / (sym.replace("/","_")+".parquet")
                if not p.exists():
                    continue
                prices = pd.read_parquet(p)
                prices.index = prices.ts.dt.date
                if not set(days).issubset(prices.index):
                    continue
                for lag,ts in enumerate(reversed(days),1):
                    estimate = prices.at[ts,"close"] * row["val"]
                    actual = d.at[sym,"market_cap"] if sym in d.index else None
                    results.append(dict(symbol=sym, lag=lag,
                        error=abs(estimate/actual-1) if actual else None,
                        in_board=actual is not None,
                        predicted=estimate>=CFG.universe.market_cap_min))
            if not results:
                continue
            df = pd.DataFrame(results)
            for lag,g in df.groupby("lag"):
                error = g.error.dropna()
                print(day, cohort, lag, "coverage",len(g),"/",len(names),"included",int(g.in_board.sum()),
                      "membership differences",','.join(g.symbol[g.predicted!=g.in_board]) or "none",
                      "within 1bp",int((error<.0001).sum()),"median absolute %",round(error.median()*100,4) if len(error) else "-")

    # Search nine earlier sessions for likely stale price vintages. Diagnostic only.
    for tag in ["1215_0850","1211_0852","1204_0852","1113_0849","1106_0900","1030_0910","1023_0852"]:
        d = board(tag)
        day = date.fromisoformat("2026"+tag[:4])
        days = mcal.trading_sessions(mcal.prior_session(day),9,include_half_days=True)
        errors = {}
        for sym in sorted(set(selected+removed+extra) & set(d.index)):
            if sym not in ids:
                continue
            r = known(shares(ids[sym],fetch),day.isoformat())
            if not r or (day-date.fromisoformat(r["end"])).days>180:
                continue
            p=ROOT/f"data/cache/schwab/daily_bars/{sym}.parquet"
            if not p.exists():
                continue
            a=pd.read_parquet(p)
            a.index=a.ts.dt.date
            if set(days).issubset(a.index):
                errors[sym]=(a.close.reindex(days)*r["val"]/d.at[sym,"market_cap"]-1).abs()
        e=pd.DataFrame(errors)
        best=e.median(axis=1).idxmin()
        print("vintage",day,"best",best,"within 1bp",int((e.loc[best]<.0001).sum()),"of",len(errors))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--fetch",action="store_true")
    main(parser.parse_args().fetch)
