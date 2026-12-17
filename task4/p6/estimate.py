"""Pure listing and valuation rules. No scanner results or file access."""
from collections import Counter, defaultdict
import csv
from datetime import date
from decimal import Decimal
import hashlib
import io
import math
import re

from orb_scanner import mcal
from orb_scanner.universe import NON_COMMON_PATTERNS, _is_class_share_or_plain

FLOOR = 10_000_000_000
TRUSTS = {"GLD": 1222333, "GLDM": 1618181, "SLV": 1330568, "IBIT": 1980994,
          "IAU": 1278680, "PHYS": 1477049, "PSLV": 1494728}
FOREIGN = {"ARM": 1973239, "BABA": 1577552, "GFI": 1172724, "KGC": 701818,
           "B": 756894, "NBIS": 1513845}
REVIEWED = TRUSTS | FOREIGN
RATIOS = {"ARM": 1, "GFI": 1, "BABA": 8}


def symbol(raw):
    return re.sub(r"^([A-Z]+)[/-]([ABC])$", r"\1.\2", raw.strip().upper())


def price_day(day):
    return mcal.prior_session(mcal.prior_session(day))


def parse_roster(raw):
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")), strict=True)
    if reader.fieldnames != "symbol name exchange assetType ipoDate delistingDate status".split():
        raise ValueError("unexpected listing schema")
    rows = list(reader)
    if not rows or any(None in r or None in r.values() for r in rows):
        raise ValueError("empty or malformed active roster")
    return rows


def episode(r):
    return r["ipoDate"], r["name"].strip().upper(), r["exchange"], r["assetType"]


def classify(r, day, lag, n, prior):
    s, name = symbol(r["symbol"]), r["name"].upper()
    if not s or not name.strip():
        return "unknown", "missing_identity"
    if n != 1 or len(prior) > 1:
        return "unknown", "duplicate"
    try:
        ipo = date.fromisoformat(r["ipoDate"])
        end = r["delistingDate"].lower()
        if end not in ("", "null") and date.fromisoformat(end) <= day:
            return "excluded", "delisted"
    except ValueError:
        return "unknown", "invalid_dates"
    if prior and episode(r) != prior[0]:
        return "unknown", "episode_changed"
    if r["status"].lower() != "active" or ipo > day:
        return "unknown", "status_conflict"
    if r["exchange"] not in ("NASDAQ", "NYSE", "NYSE ARCA", "ARCA"):
        if r["exchange"] in ("BATS", "NYSE MKT", "AMEX", "IEXG"):
            return "excluded", "venue"
        return "unknown", "unmapped_venue"
    if not _is_class_share_or_plain(s) or re.search(r"-(?:U|W|WS|R|P(?:-\w+)?)$", s):
        return "excluded", "issue_suffix"
    if not re.fullmatch(r"[A-Z]+(?:\.[ABC])?", s):
        return "unknown", "unresolved_symbol"
    if re.search(r"\bTEST (?:ISSUE|STOCK|SECURITY)\b", name):
        return "excluded", "test_issue"
    if r["assetType"] != "ETF" and re.search(NON_COMMON_PATTERNS, name):
        if re.search(r"\b(?:WARRANTS?|PREFERRED|PFD|DEBENTURES?|UNITS|RIGHTS)\b", name):
            return "excluded", "issue_description"
        if s not in REVIEWED:
            return "unknown", "ambiguous_description"
    if ipo > lag:
        return "unknown", "ipo_after_price"
    if r["assetType"] not in ("Stock", "ETF") or (s in REVIEWED and
            (r["assetType"] == "ETF") != (s in TRUSTS)):
        return "unknown", "instrument_conflict"
    return "unknown", "pending"


def roster(rows, baseline, day, block=0):
    counts = Counter(symbol(r["symbol"]) for r in rows)
    prior = defaultdict(list)
    for r in baseline:
        prior[symbol(r["symbol"])].append(episode(r))
    lag, output = price_day(day), []
    for i, r in enumerate(rows, 1):
        s = symbol(r["symbol"])
        state, reason = classify(r, day, lag, counts[s], prior.get(s, []))
        kind = ("trust" if s in TRUSTS else "ADR" if s in RATIOS else
                "foreign" if s in FOREIGN else r["assetType"])
        output.append(dict(row=i, raw=r["symbol"], symbol=s, name=r["name"],
                           venue=r["exchange"].replace("NYSE ARCA", "ARCA"),
                           ipo=r["ipoDate"], end=r["delistingDate"], kind=kind,
                           new_listing_key=s not in prior, state=state, reason=reason,
                           eligible=reason == "pending"))
    order = sorted((r["symbol"] for r in output if r["eligible"] and r["kind"] == "Stock"),
                   key=lambda s: hashlib.sha256(s.encode()).digest())
    selected = set(order[128*block:128*(block+1)])
    if not block:
        selected.update(REVIEWED)
    for r in output:
        if r["eligible"] and r["symbol"] not in selected:
            r["reason"] = "fund_units_unknown" if r["kind"] == "ETF" else "budget"
    return output, sorted(prior.keys() - counts.keys())


def fresh(period, filed, day):
    measured = date.fromisoformat(period)
    return measured <= date.fromisoformat(filed) < day and 1 <= (day - measured).days <= 180


def choose(facts, day):
    valid = [f for f in facts if fresh(f["period"], f["filed"], day)]
    if not valid:
        return {"reason": "stale_or_missing_units"}
    latest = max((f["period"], f["filed"]) for f in valid)
    top = [f for f in valid if (f["period"], f["filed"]) == latest]
    if len({(f["units"], f["basis"], f["ratio"]) for f in top}) != 1:
        return {"reason": "conflicting_units"}
    return top[0]


def value(row, facts, bars, events, day, lag):
    """Only a dated, compatible, priced and event-checked fact can decide membership."""
    if row["reason"] != "pending":
        return row
    s = row["symbol"]
    f = facts.get(s, {"reason": "unprocessed"})
    result = row | f
    if "reason" in f:
        return result
    def unknown(why):
        return result | {"state": "unknown", "reason": why}

    if not fresh(f["period"], f["filed"], day):
        return unknown("stale_or_missing_units")
    if f["basis"] not in ("common", "class", "trust", "foreign", "in_issue"):
        return unknown("weak_basis")
    if f["ratio"] != RATIOS.get(s, 1) or f["units"] <= 0:
        return unknown("incompatible_units")
    if events.get(s) is None:
        return unknown("event_history_missing")
    if events[s]:
        return unknown("event_quarantine")
    records = bars.get(s) or []
    if len(records) != 1:
        return unknown("missing_or_duplicate_price")
    b = records[0]
    if str(b.get("t"))[:10] != lag.isoformat() or not all(
            isinstance(b.get(k), (int, float)) and math.isfinite(b[k]) and b[k] > 0 for k in ("v", "c")):
        return unknown("invalid_price")
    cap = Decimal(str(b["c"])) * Decimal(str(f["units"])) / f["ratio"]
    result.update(cap=float(cap), lower_bound=f["basis"] == "class")
    if cap >= FLOOR:
        return result | {"state": "included", "reason": "clears_floor"}
    if result["lower_bound"]:
        return unknown("class_below_floor")
    return result | {"state": "excluded", "reason": "below_floor"}


def predict(inputs):
    day = date.fromisoformat(inputs["day"])
    lag = price_day(day)
    return [value(r, inputs["facts"], inputs["bars"], inputs["events"], day, lag)
            for r in inputs["rows"]]
