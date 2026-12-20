"""The calendar and admission policy are fixed before generating any requests."""
from datetime import date
from functools import cache
from hashlib import sha256
from importlib.metadata import distributions
import json
from pathlib import Path
import platform
import sys

import pandas_market_calendars as pmc

from prob_model.priority10 import power
from prob_model.task2.inputs import prior
from prob_model.priority11.h1.replay import NAMES
from prob_model.priority11.model.policy import ROOT, canonical, fingerprint, local
from prob_model.priority11.model.settings import GRID, MIN_TEMP, PREFIX, header

PROCESS, SEED = "harm", 91027
SNAPSHOT = f"h1-v1/{PROCESS}/{SEED}"
STORE = "l9-observations-v1"
STANDARD = "h1-original"
TWIN = "test-only-last-session-double-shares"
FIRST = "2032-06-07"
START = PREFIX + 3*82 + 2 + MIN_TEMP


def sha(value):
    return sha256(canonical(value)).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


@cache
def exchange():
    frame = pmc.get_calendar("NYSE").schedule("2029-01-01", "2038-12-31")
    return tuple((str(d.date()), int(a.timestamp())*10**9, int(b.timestamp())*10**9,
                  b.tz_convert("America/New_York").hour < 16)
                 for d, a, b in zip(frame.index, frame.market_open, frame.market_close, strict=True))


def expand(first, count, gaps):
    """Consume early closes outside logical time until a full embargo elapses."""
    stream = iter(exchange())
    row = next(r for r in stream if r[0] >= first)
    require(row[0] == first, "not an exchange session")
    result = []
    for i in range(count):
        extra = []
        if i in gaps:
            while row[3]:
                extra.append(list(row))
                row = next(stream)
        day, opening, close, early = row
        result.append(dict(i=i, day=day, open=opening, close=close, early=early,
                           embargo=i in gaps, extra=extra, status="scheduled"))
        row = next(stream)
    return result


def windows(n):
    folds, final = power.splits(START+n, n, MIN_TEMP)
    return {**{f"{role}{j}": span for j, fold in enumerate(folds, 1)
               for role, span in fold.items()}, "final": final["temp"], "tail": final["evaluate"]}


def calendar(n):
    spans = windows(n)
    gaps = {s.stop for k, s in spans.items() if k != "tail"}
    slots = expand(FIRST, START+n, gaps)
    for i in (19, START+1):
        slots[i]["status"] = "missing"
    for i in (32, START+3):
        slots[i]["status"] = "empty"
    limits = {}
    for name, s in spans.items():
        end = slots[s.stop-1]["close"]
        # A dependency reaching the first instant of the next block is disallowed.
        boundary = end if name == "tail" else slots[s.stop+1]["open"]
        limits[name] = dict(span=[s.start, s.stop], cutoff=end, boundary=boundary)
    return dict(warmup=list(map(str, prior(date.fromisoformat(FIRST)))), slots=slots,
                limits=limits, exposed=[slots[0]["day"]], pilot=[slots[1]["day"]])


def check_calendar(schedule, n):
    tail = {s["day"] for s in schedule["slots"][START:]}
    require(not tail.intersection(schedule["pilot"] + schedule["exposed"]), "exposed tail")
    require(canonical(schedule) == canonical(calendar(n)), "calendar, exclusion or embargo drift")


def build():
    sources = ["priority10/power.py", "priority10/PREREGISTRATION.md",
               "priority11/model/defaults.json", "priority11/model/requirements.txt",
               "L9_HOLDOUT_PRIMARY.md"]
    sources += [str(p.relative_to(ROOT)) for p in (ROOT/"priority11").rglob("*.py")]
    return dict(code={p: fingerprint(p) for p in sorted(sources)}, python=sys.version,
                system=[platform.system(), platform.release(), platform.machine()],
                packages={d.name: d.version for d in distributions()})


def multiplier(profile, stamp):
    if profile == STANDARD:
        return 1
    require(profile == TWIN, "unregistered predictor source")
    return 2 if stamp == calendar(8)["slots"][-1]["day"] else 1


def manifest(n=power.CAP, *, profile=STANDARD):
    require(type(n) is int and 4 <= n <= power.CAP, "invalid synthetic size")
    require(profile == STANDARD or (n == 8 and profile == TWIN), "unregistered predictor source")
    binding = local(SNAPSHOT)
    return dict(version="l9-generated-v2",
                run=f"L9-synthetic-{SEED}-{n}" + ("-twin" if profile == TWIN else ""),
                purpose="controls only" if n == power.CAP else "short test only",
                confirmation=False, n=n, calendar=calendar(n), **header(),
                generator=dict(process=PROCESS, seed=SEED, names=list(NAMES),
                               tail_predictor=profile, store=STORE,
                               current="first eligible bar through key inclusive, H1 latency stream, "
                                       "opening five and m-3..m, exact Task 2 replay"),
                policy=json.loads(binding.payload), token=binding.token, build=build(),
                settings=dict(grid=[list(k) for k in GRID], seed=power.SEED, cpu_threads=1,
                              defaults=json.loads((Path(__file__).parents[1]/"model/defaults.json").read_text()),
                              comparator="P10 time/side L2 C=1", calibration=MIN_TEMP),
                rules=dict(asof="last strictly before actual exchange close in UTC ns",
                           evaluation="all scheduled positions through fixed final close, no interim",
                           stress="last three sessions per block, names 00..06: -1/0/+1 ns, "
                                  "unproven, overlap, pending then +1/-1 ns",
                           safeguards="H1 required slices and M3 bounds, tipping and full-only vetoes",
                           revisions="ordered immutable receipts, no backfill, final close once",
                           exclusion="pilot and exposed development only, retain empty/missing slots",
                           embargo="early closes plus next full session",
                           stop="fixed N, no replacement, no interim, retire on failure or release",
                           approvals="synthetic only, no real study signatures"))


def verify(path, expected):
    data = path.read_bytes()
    require(sha256(data).hexdigest() == expected, "registration digest")
    value = json.loads(data)
    check_calendar(value["calendar"], value["n"])
    expected_plan = manifest(value["n"], profile=value["generator"].get("tail_predictor"))
    require(data == canonical(expected_plan), "registration or runtime drift")
    return value
