"""Offline plumbing check against December 11. No pricing or historical accuracy claim."""
from collections import Counter
from datetime import date
import json
import time

from benchmark import read_pair, replay
from common import DATA, digest, require
from estimate import parse_roster, price_day, roster
from reference import BASE, PRIOR, evidence


def rehearse():
    stats = Counter()

    def sec(url, html=False):
        path = PRIOR/"sec"/(digest(url.encode())+".json")
        if html:
            acc, file = url.split("/")[-2:]
            path = PRIOR/"sec"/("ref-"+acc+"-"+file)
            if not path.exists():
                path = PRIOR/"sec"/(acc[:10]+"-"+acc[10:12]+"-"+acc[12:]+".htm")
        if not path.exists():
            stats["misses"] += 1
            return None
        stats["hits"] += 1
        raw = path.read_bytes()
        stats["bytes_read"] += len(raw)
        return raw.decode(errors="replace") if html else json.loads(raw)

    day = date(2026, 12, 11)
    original = parse_roster(BASE.read_bytes())
    rows, _ = roster(original, original, day)
    facts = evidence(rows, sec, day)
    # No previous board is consulted by the reference path above.
    parquet = (DATA/"rehearsal/universe_schwab_c76989a6.parquet").read_bytes()
    scan = (DATA/"rehearsal/scan_20261211_0852.csv").read_bytes()
    built, u, d = read_pair(parquet, scan)
    require(built == day, "prior fixture rotated")
    return dict(day=str(day), price_day=str(price_day(day)), roster=len(rows),
                listing_reasons=Counter(r["reason"] for r in rows), selected=len(facts),
                facts=Counter(f.get("reason", f.get("basis")) for f in facts.values()),
                sec=stats, requests=0, universe=len(u), replay=replay(d),
                universe_sha256=digest(parquet), scan_sha256=digest(scan))


if __name__ == "__main__":
    start = time.monotonic()
    print(json.dumps(rehearse(), indent=2, sort_keys=True))
    print(f"Elapsed {time.monotonic()-start:.3f}s")
