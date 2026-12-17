"""Phase 0. Aggregate-only coverage checks, no raw market data written."""
import argparse
import csv
import datetime as dt
import json
import statistics
import time
from collections import Counter
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request

import pandas as pd

from probe_alpaca import ROOT, ET, client, credentials, request_params


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--key-file", type=Path)
    parser.add_argument("--fetch", action="store_true", required=True)
    parser.add_argument("--years-only", action="store_true")
    parser.add_argument("--boards-only", action="store_true")
    args = parser.parse_args()
    headers = credentials(args.key_file)
    opener = client()
    limits = set()

    def get(day, syms, kind, left, right):
        params = request_params(day, syms, kind, left, right)
        time.sleep(0.39)
        url = "https://data.alpaca.markets/v2/stocks/" + kind + "?" + urlencode(params)
        try:
            with opener.open(Request(url, headers=headers), timeout=40) as resp:
                limits.add(resp.headers.get("X-RateLimit-Limit"))
                data = json.load(resp)
        except HTTPError as exc:
            raise SystemExit(f"HTTP {exc.code} on {day} {kind}") from None
        return data[kind] or {}, bool(data.get("next_page_token"))

    # Broad index ETF only, before the open and during the OR. No held-out labels.
    dates = ["2015-12-15"] + [f"{y}-06-15" if y not in (2019, 2024, 2025)
                              else f"{y}-06-17" for y in range(2016, 2027)]
    dates += ["2026-12-15"]
    for day in ([] if args.boards_only else dates):
        syms = "BP,ORCL,NET" if day == dates[-1] else "SPY"
        for kind, left, right in [("bars","07:00","08:50"), ("bars","09:30","09:35"),
                                  ("trades","09:34","09:34:10"), ("quotes","09:34","09:34:10")]:
            data, capped = get(day, syms, kind, left, right)
            stats = {}
            for sym in syms.split(","):
                rows = data.get(sym, [])
                stamps = pd.to_datetime([r["t"] for r in rows], utc=True, format="ISO8601")
                stats[sym] = (len(rows),int(stamps.duplicated().sum()), int((stamps[1:] < stamps[:-1]).sum()))
            print(day,kind,left,stats,"capped" if capped else "")

    if args.years_only:
        return
    counts = Counter()
    diffs = []
    for path in sorted((ROOT / "data/cache/bars").glob("bars_*.csv")):
        date = path.stem.split("_")[1]
        if not "20260722" <= date <= "20261215":
            continue
        scans = sorted((ROOT / "output").glob(f"scan_{date}_????.csv"))
        if not scans or scans[0].stem[-4:] >= "0920":
            continue
        with scans[0].open() as f:
            syms = [r["symbol"] for r in csv.DictReader(f) if r["passes_all"] == "True"]
        counts["boards"] += 1
        counts["requested"] += len(syms)
        if not syms:
            continue
        local = {s:[] for s in syms}
        with path.open() as f:
            for r in csv.DictReader(f):
                if r["symbol"] in local and "09:30" <= r["ts"][11:16] < "09:35":
                    local[r["symbol"]].append(r)
        remote, capped = get(dt.date.fromisoformat(date).isoformat(), ",".join(s.replace("/", ".") for s in syms),
                             "bars","09:30","09:35")
        if capped:
            raise SystemExit("Unexpected bar pagination")
        for s, old in local.items():
            new = remote.get(s.replace("/", "."), [])
            expected = {f"09:3{i}" for i in range(5)}
            if len(old)!=5 or {r["ts"][11:16] for r in old}!=expected or min(float(r["volume"]) for r in old)<=0:
                counts["invalid_local"] += 1
                continue
            if len(new)!=5 or {dt.datetime.fromisoformat(r["t"]).astimezone(ET).strftime("%H:%M") for r in new}!=expected:
                counts["invalid_remote"] += 1
                continue
            counts["matched"] += 1
            high = abs(max(r["h"] for r in new)-max(float(r["high"]) for r in old))
            low = abs(min(r["l"] for r in new)-min(float(r["low"]) for r in old))
            delta = max(high, low)
            counts["exact_edges"] += delta < 1e-8
            counts["within_cent"] += delta <= .01000001
            counts["over_5c"] += delta > .05000001
            vol = abs(sum(r["v"] for r in new)/sum(float(r["volume"]) for r in old)-1)
            diffs.append(vol)
            counts["volume_within_1pct"] += vol <= .01
    print(counts, "limits", limits)
    if diffs:
        print("absolute volume difference median and p95", statistics.median(diffs),
              statistics.quantiles(diffs,n=20,method="inclusive")[-1])


if __name__ == "__main__":
    main()
