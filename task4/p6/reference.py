"""Bounded GETs and local audit log. Neither credentials nor request URLs are logged."""
from collections import Counter, defaultdict
import csv
from datetime import timedelta
import json
import sys
import time
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request

from common import HERE, ROOT, digest, encode, now, require, save
from estimate import parse_roster, price_day, roster, symbol
from filings import lookup

sys.path.insert(0, str(ROOT/"prob_model"))
from probe_alpaca import client, credentials

KEY = ROOT/"prob_model/key.txt"
PRIOR = HERE.parent/"data"
BASE = PRIOR/"av/LISTING_STATUS-2026-12-11-active.txt"
MAP = PRIOR/"sec"/(digest(b"https://www.sec.gov/files/company_tickers_exchange.json")+".json")
LIMIT = {"av": 3, "sec": 320, "alpaca": 12}
DELAY = {"av": 2, "sec": .55, "alpaca": 1.1}
EVENTS = ("reverse_split,forward_split,unit_split,stock_dividend,spin_off,cash_merger,"
          "stock_merger,stock_and_cash_merger,redemption,name_change,worthless_removal,rights_distribution")


class Cache:
    def __init__(self, folder, fetch, block=0):
        self.folder, self.fetch = folder, fetch
        folder.mkdir(parents=True, exist_ok=True)
        self.log = folder/("requests.jsonl" if not block else f"extension-{block:04d}.jsonl")
        self.start = time.monotonic()
        history = [json.loads(x) for x in self.log.read_text().splitlines()] if self.log.exists() else []
        self.count = Counter(x["source"] for x in history if x["status"] == "attempt")
        self.size = sum(x.get("bytes", 0) for x in history if x["status"] == "received")
        self.hits = Counter()
        self.refs = {}
        self.opener = client()

    def record(self, **data):
        with self.log.open("ab") as out:
            out.write(encode(dict(time=now().isoformat(), **data)))

    def request(self, source, url, params=None):
        params = params or {}
        query = dict(source=source, endpoint=url.split("?")[0].split("://")[1], params=params)
        key = digest(encode(query))
        path = self.folder/key
        meta = self.folder/(key+".json")
        if meta.exists():
            info = json.loads(meta.read_bytes())
            raw = path.read_bytes()
            require(digest(raw) == info["sha256"] and info["query"] == query, "cache mismatch")
            self.hits[source] += 1
            self.record(source=source, key=key, status="hit")
        else:
            require(self.fetch, "reference unavailable offline, rerun prepare --fetch outside pilot hours")
            require(now().hour >= 12, "fetch only after noon ET, once live pilot quota is idle")
            require(self.size < 2**30, "reference payload limit reached")
            require(self.count[source] < LIMIT[source], source+" request budget exhausted")
            require(time.monotonic()-self.start < 1800, "30 minute retrieval limit reached")
            headers, secret = {}, ""
            if source == "av":
                field, _, secret = KEY.read_text().splitlines()[2].partition(":")
                secret = secret.strip()
                require(field.strip() == "ALPHA" and secret, "missing roster credentials")
                params = dict(params, apikey=secret)
            elif source == "alpaca":
                headers = credentials(KEY)
            else:
                headers = {"User-Agent": "orbScanner/0.1 private research (point-in-time universe feasibility)"}
            time.sleep(DELAY[source])
            self.count[source] += 1
            self.record(source=source, key=key, status="attempt")
            try:
                req = Request(url+("?" + urlencode(params) if params else ""), headers=headers)
                with self.opener.open(req, timeout=40) as resp:
                    raw = resp.read(min(2**30-self.size, 64*2**20)+1)
                require(len(raw) <= min(2**30-self.size, 64*2**20), "payload limit")
                if source == "av":
                    require(secret.encode() not in raw and len(parse_roster(raw)) > 5000,
                            "unusable roster response")
                elif source == "alpaca":
                    require(all(v.encode() not in raw for v in headers.values()), "credential echo")
                    packet = json.loads(raw)
                    require(not packet.get("next_page_token") and
                            ("bars" if url.endswith("bars") else "corporate_actions") in packet,
                            "partial provider response")
                elif url.endswith(".json"):
                    json.loads(raw)
            except HTTPError as error:
                self.record(source=source, key=key, status=error.code)
                if error.code != 404 or source != "sec":
                    raise RuntimeError(f"{source} HTTP {error.code}, stopped") from None
                raw = b""
            except Exception as error:
                self.record(source=source, key=key, status=type(error).__name__)
                raise RuntimeError(f"{source} request failed validation or transport, stopped") from None
            self.size += len(raw)
            info = dict(source=source, query=query, time=now().isoformat(),
                        bytes=len(raw), sha256=digest(raw))
            save(path, raw)
            save(meta, encode(info))
            self.record(source=source, key=key, status="received", bytes=len(raw))
        self.refs[key] = info
        return raw

    def sec(self, url, html=False):
        raw = self.request("sec", url)
        return raw.decode(errors="replace") if html else json.loads(raw or b"{}")

    def stats(self):
        return dict(attempts=dict(self.count), hits_this_run=dict(self.hits),
                    payload_bytes=self.size, runtime_s=round(time.monotonic()-self.start, 3))


def directory():
    result = defaultdict(set)
    for cik, _, sym, _ in json.loads(MAP.read_bytes())["data"]:
        if sym:
            result[symbol(sym)].add(int(cik))
    return result


def evidence(rows, sec, day):
    ids = directory()
    with (HERE.parent/"unit_evidence.csv").open() as f:
        manual = list(csv.DictReader(f))
    facts = {}
    for r in rows:
        if r["reason"] == "pending":
            try:
                f = lookup(r, ids, manual, sec, day)
            except (KeyError, IndexError, TypeError, OverflowError):
                f = {"reason": "unsupported_filing"}
            facts[r["symbol"]] = f
    return facts


def event_flags(packet, batch, start, end):
    flags = {s: [] for s in batch}
    if not isinstance(packet.get("corporate_actions"), dict):
        return {s: None for s in batch}
    for kind, events in packet["corporate_actions"].items():
        for event in events:
            names = {symbol(v) for k, v in event.items() if "symbol" in k and isinstance(v, str)}
            dates = [v for k, v in event.items() if k in ("ex_date", "effective_date", "process_date") and v]
            if dates and all(d < start or d > end for d in dates):
                continue
            # A response with no identifiable counterpart cannot clear a whole batch.
            for s in names.intersection(batch) or batch:
                flags[s].append({"type": kind, "dates": dates})
    return flags


def prepare(cache, day, block=0):
    raw = cache.request("av", "https://www.alphavantage.co/query",
                        dict(function="LISTING_STATUS", date=day.isoformat(), state="active"))
    rows, missing = roster(parse_roster(raw), parse_roster(BASE.read_bytes()), day, block)
    require(any(r["reason"] == "pending" for r in rows), "no listings in this block")
    facts = evidence(rows, cache.sec, day)
    todo = sorted(s for s, f in facts.items() if "units" in f)
    bars, events = {}, {}
    lag = price_day(day).isoformat()
    start, end = (day-timedelta(days=180)).isoformat(), day.isoformat()
    for i in range(0, len(todo), 50):
        batch = todo[i:i+50]
        names = ",".join(batch)
        packet = json.loads(cache.request("alpaca", "https://data.alpaca.markets/v1/corporate-actions",
                          dict(symbols=names, start=start, end=end, types=EVENTS, limit=1000)))
        events.update(event_flags(packet, batch, start, end))
        packet = json.loads(cache.request("alpaca", "https://data.alpaca.markets/v2/stocks/bars",
                           dict(symbols=names, timeframe="1Day", adjustment="raw", feed="sip",
                                asof=lag, start=lag, end=lag, limit=10000)))
        bars.update({s: (packet["bars"] or {}).get(s, []) for s in batch})
    return dict(day=end, price_day=lag, block=block, rows=rows, disappeared=missing,
                facts=facts, bars=bars, events=events, references=cache.refs)
