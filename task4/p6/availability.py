"""December 18 SEC interruption audit. Offline, independent, no benchmark reads."""
from collections import Counter
from datetime import date, datetime
import json
import os
import time

from common import DATA, ET, PLAN, digest, encode, pins, require, save, seal
from estimate import parse_roster, roster, predict, price_day
from reference import BASE, PRIOR, evidence

DAY = date(2026, 12, 18)
CACHE = DATA/"reference"/str(DAY)/"cache"
OUT = CACHE.parent/"availability"
AV = "897ee64d7e35c28949879f2444e0c721dd6148e15afa7f34506c4fffd402e5ca"
SUB = "d951d4a17668e81310047e0d5d14b5c69a53cc87700c96bc3a89cf7daa51fe96"
DENIED = "e27658c657389edc9a1377391f54f3e5bea21de4344d4887871e6bb6ef0d671f"


def primary(key):
    info = json.loads((CACHE/(key+".json")).read_bytes())
    raw = (CACHE/key).read_bytes()
    require(digest(encode(info["query"])) == key and digest(raw) == info["sha256"],
            "primary reference mismatch")
    return raw, info


class LocalSEC:
    """Replay Task 4's cache naming convention, with the one fresh submission first."""
    def __init__(self):
        self.used = {}
        self.missing = {}

    def __call__(self, url, html=False):
        query = dict(source="sec", endpoint=url.split("://")[1], params={})
        key = digest(encode(query))
        if key == SUB:
            raw, info = primary(key)
        else:
            path = PRIOR/"sec"/(digest(url.encode())+".json")
            if html:
                acc, file = url.split("/")[-2:]
                path = PRIOR/"sec"/("ref-"+acc+"-"+file)
                if not path.exists():
                    path = PRIOR/"sec"/(acc[:10]+"-"+acc[10:12]+"-"+acc[12:]+".htm")
            copy = OUT/"evidence"/key
            meta = OUT/"evidence"/(key+".json")
            if meta.exists():
                info = json.loads(meta.read_bytes())
                raw = copy.read_bytes()
                require(digest(raw) == info["sha256"] and query == info["query"], "copy mismatch")
            elif not path.is_file() or datetime.fromtimestamp(path.stat().st_mtime, ET).date() >= DAY:
                self.missing[key] = "denied_document" if key == DENIED else "not_cached"
                return None
            else:
                raw = path.read_bytes()
                info = dict(query=query, source="task4_local", bytes=len(raw), sha256=digest(raw),
                            local_mtime=datetime.fromtimestamp(path.stat().st_mtime, ET).isoformat())
                save(copy, raw)
                save(meta, encode(info))
        self.used[key] = info
        return raw.decode(errors="replace") if html else json.loads(raw)


def run():
    version = pins()
    raw, info = primary(AV)
    require(info["query"]["params"]["date"] == DAY.isoformat(), "wrong roster")
    rows, missing = roster(parse_roster(raw), parse_roster(BASE.read_bytes()), DAY)
    sec = LocalSEC()
    facts = evidence(rows, sec, DAY)
    require(DENIED in sec.missing and SUB in sec.used, "unexpected SEC interruption history")
    inputs = dict(day=str(DAY), price_day=str(price_day(DAY)), rows=rows, block=0, facts=facts,
                  disappeared=missing, events={}, bars={}, references={AV: info, **sec.used},
                  missing_sec=sec.missing, code=version, plan=PLAN,
                  purpose="offline availability only")
    decisions = predict(inputs)
    require(len(rows) == len(decisions) and not any(r["state"] == "included" for r in decisions),
            "offline audit cannot verify an inclusion")
    selected = [r for r in rows if r["reason"] == "pending"]
    require(len(selected) == len(facts), "selection mismatch")
    report = dict(rows=len(rows), eligible=sum(r["eligible"] for r in rows),
                  roster_reasons=Counter(r["reason"] for r in rows),
                  listing_states=Counter(r["state"] for r in decisions),
                  listing_reasons=Counter(r["reason"] for r in decisions),
                  new_keys=sum(r["new_listing_key"] for r in rows), disappeared=len(missing),
                  aliases=sum(r["raw"] != r["symbol"] for r in rows),
                  selected=len(selected), by_type={},
                  unit_checks=Counter(f.get("reason", f.get("basis")) for f in facts.values()),
                  sec_local_hits=len(sec.used)-1, sec_unavailable=Counter(sec.missing.values()),
                  sec_local_bytes=sum(m["bytes"] for k,m in sec.used.items() if k != SUB))
    for kind in sorted({r["kind"] for r in rows}):
        group = [r for r in rows if r["kind"] == kind]
        sample = [r for r in selected if r["kind"] == kind]
        report["by_type"][kind] = dict(rows=len(group), eligible=sum(r["eligible"] for r in group),
                                      selected=len(sample),
                                      units=sum("units" in facts[r["symbol"]] for r in sample))
    report["audit_inputs"] = seal(OUT, "availability_inputs", inputs)
    report["audit_rows"] = seal(OUT, "listing_status", decisions)
    print(json.dumps(report, indent=2))
    print("Offline summary SHA-256", seal(OUT, "availability_summary", report))


if __name__ == "__main__":
    os.umask(0o077)
    start = time.monotonic()
    run()
    print(f"Elapsed {time.monotonic()-start:.3f}s")
