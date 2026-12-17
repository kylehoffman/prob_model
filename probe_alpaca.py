"""Bounded SIP feasibility probe. No orders, data files, or account changes."""
import argparse
import csv
import datetime as dt
import json
import os
from pathlib import Path
import time
import ssl
import certifi
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, build_opener, HTTPSHandler, HTTPRedirectHandler
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
ROOT = Path(__file__).resolve().parents[1]
# Earlier years check history depth. December has local scanner overlap.
CASES = [("2016-01-05", "AAPL"), ("2020-03-03", "MSFT"),
         ("2022-11-28", "SPY"), ("2026-12-15", "BP,ORCL,NET")]
WINDOWS = [("bars", "07:00", "08:50"), ("bars", "09:30", "09:35"),
           ("trades", "09:35", "10:30"), ("quotes", "09:35", "10:30")]


def request_params(day, symbols, kind, start, end):
    def instant(hm):
        return dt.datetime.fromisoformat(day + "T" + hm).replace(tzinfo=ET)
    # Alpaca's inclusive end must not admit the next minute.
    params = dict(symbols=symbols, feed="sip", limit=10000, asof=day, sort="asc",
                  start=instant(start).isoformat(),
                  end=(instant(end) - dt.timedelta(microseconds=1)).isoformat())
    if kind == "bars":
        params.update(timeframe="1Min", adjustment="raw")
    return params


def compare(day, symbol, rows):
    path = ROOT / "data/cache/bars" / f"bars_{day.replace('-', '')}.csv"
    if not path.exists():
        return
    with path.open() as f:
        cached = {r["ts"][11:16]: r for r in csv.DictReader(f)
                  if r["symbol"] == symbol and "09:30" <= r["ts"][11:16] < "09:35"}
    incoming = {dt.datetime.fromisoformat(r["t"]).astimezone(ET).strftime("%H:%M"): r
                for r in rows}
    if len(rows) != 5 or len(cached) != 5 or cached.keys() != incoming.keys():
        print(symbol, "incomplete or misaligned OR")
        return
    high = max(r["h"] for r in rows) - max(float(r["high"]) for r in cached.values())
    low = min(r["l"] for r in rows) - min(float(r["low"]) for r in cached.values())
    volume = sum(r["v"] for r in rows) - sum(int(float(r["volume"])) for r in cached.values())
    print(symbol, "SIP minus scanner OR high, low, shares:", round(high, 6), round(low, 6), volume)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def client():
    return build_opener(NoRedirect(), HTTPSHandler(context=ssl.create_default_context(cafile=certifi.where())))


def credentials(path=None):
    if path:
        lines = path.read_text().splitlines()
        if len(lines) < 2 or not lines[0].startswith("SECRET:") or not lines[1].startswith("KEY:"):
            raise SystemExit("Unexpected credential file format.")
        secret, key = (line.partition(":")[2].strip() for line in lines[:2])
    else:
        key, secret = os.getenv("APCA_API_KEY_ID"), os.getenv("APCA_API_SECRET_KEY")
    if not key or not secret or not all(33 <= ord(c) <= 126 for c in key + secret):
        raise SystemExit("Missing or invalid Alpaca credentials.")
    return {"APCA-API-KEY-ID": key, "APCA-API-SECRET-KEY": secret}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true", help="perform up to 160 historical GETs")
    parser.add_argument("--key-file", type=Path)
    args = parser.parse_args()
    if args.fetch:
        headers = credentials(args.key_file)
        opener = client()
    for day, symbols in CASES:
        for kind, start, end in WINDOWS:
            params = request_params(day, symbols, kind, start, end)
            print(day, symbols, kind, start, end, flush=True)
            if not args.fetch:
                continue
            counts = dict.fromkeys(symbols.split(","), 0)
            size = 0
            begun = time.monotonic()
            for page in range(1, 11):
                time.sleep(0.4)
                url = f"https://data.alpaca.markets/v2/stocks/{kind}?" + urlencode(params)
                try:
                    with opener.open(Request(url, headers=headers), timeout=45) as response:
                        raw = response.read()
                except HTTPError as exc:
                    raise SystemExit(f"HTTP {exc.code} on {day} {kind}. Check entitlement and limits.") from None
                size += len(raw)
                data = json.loads(raw)
                block = data[kind] or {}
                for symbol in counts:
                    counts[symbol] += len(block.get(symbol, []))
                token = data.get("next_page_token")
                if not token:
                    break
                params["page_token"] = token
            print("rows", counts, "pages", page, "bytes", size,
                  "seconds", round(time.monotonic() - begun, 2),
                  "TRUNCATED, counts are lower bounds" if token else "complete pagination")
            if kind == "bars" and start == "09:30" and page == 1 and not token:
                for symbol in counts:
                    compare(day, symbol, block.get(symbol, []))


if __name__ == "__main__":
    main()
