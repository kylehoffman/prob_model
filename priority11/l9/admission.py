"""Feature-only boundary for registered M5 publications and current receipts."""
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import date
from decimal import Decimal
from functools import lru_cache
import re

from prob_model.task2.inputs import S, prior
from prob_model.priority11.baseline import CheckedBaseline
from prob_model.priority11.h1 import morning
from prob_model.priority11.h1.replay import NAMES
from prob_model.priority11.m3.replay import Press, Suppressed
from prob_model.priority11.model.data import REQUEST, cutoff, vector
from prob_model.priority11.model.policy import PINS, canonical, local, verify_source
from prob_model.priority11.model.settings import header
from .observations import binding, collect, compare, registered
from .plan import PROCESS, SEED, SNAPSHOT, STANDARD, START, STORE, TWIN, calendar, require, sha


@dataclass(frozen=True, kw_only=True)
class StudyPress(Press):
    profile: str
    observation_digest: str


@lru_cache(512)
def daily(day, name):
    return morning.volumes(PROCESS, SEED, day, name)


@lru_cache(128)
def history(stamp, name):
    day = date.fromisoformat(stamp)
    return CheckedBaseline(day, tuple(daily(d, name) for d in prior(day)))


def encode(evidence):
    return dict(anchor=str(evidence.anchor), source=asdict(evidence.source),
                revisions=[[str(day), ns, digest] for day, ns, digest in evidence.revisions],
                digest=evidence.digest)


def checked(requests, baselines=None):
    """M5 history checks only. Study entry always goes through admit."""
    ids = [r["request_id"] for r in requests]
    require(type(baselines) is dict and len(set(ids)) == len(ids)
            and set(ids) == baselines.keys(), "missing, duplicate or extra M5 IDs")
    expected = local(SNAPSHOT)
    result = {}
    for r in requests:
        uid, stamp, name = r["request_id"], r["session"], r["security_id"]
        require(r.keys() == REQUEST | PINS and verify_source(r) == expected
                and name in NAMES, "unregistered replay")
        t, end = r["t_ns"], r["cutoff_ns"]
        x = vector(header(), r["features"])
        require(type(t) is int and type(end) is int and end == cutoff(stamp)
                and end-3300*S <= t < end and x.seconds_left == (end-t)/S
                and type(r["side"]) is type(x.side) is int and x.side == r["side"]
                and uid == f"{stamp}/{name}/{t}", "wrong request binding")
        for v in (r["entry"], r["atr"]):
            require(type(v) is str and re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", v)
                    and Decimal(v) > 0, "invalid decimal")
        # Every shared (security, source date) must match the same trusted daily
        # revision, even across adjacent anchors or a development/tail boundary.
        proof = history(stamp, name).evidence
        proof.check(r)
        require(canonical(baselines[uid]) == canonical(encode(proof)), "M5 revision mismatch")
        result[uid] = proof
    return result


def replay(row, pool=None):
    """Recheck the dated stream independently of transported observations or labels."""
    base = history(row.session, row.security)
    require(row.baseline_evidence == base.evidence, "wrong M5 window")
    atr, key, bars = registered(base, row.t, row.entry, row.profile)
    require(row.atr == atr and type(row.diag.watermark) is int
            and row.diag.watermark == key["watermark"] and row.diag.atr == int(atr)
            and row.diag.age_ms == (row.t-key["trade_ns"])//morning.MS
            and row.diag.lag_ms == (key["received_ns"]-key["trade_ns"])//morning.MS,
            "wrong scan or receipt watermark")
    if pool is not None:
        collect(pool, base, atr, row.uid, key, bars)
    compare(row.x, base, atr, key, bars)
    return binding(row.profile, row.request(), base.evidence.digest, key, bars)


def admit(features, slots, *, profile=STANDARD):
    require(profile == STANDARD or (profile == TWIN and
            slots == calendar(8)["slots"][START:]), "unregistered predictor source")
    require(features.keys() == {"version", "profile", "requests", "baselines", "diagnostics",
                                "stale", "sessions", "current", "bindings"}
            and features["version"] == STORE and features["profile"] == profile,
            "invalid feature store")
    batch = features["requests"]
    active = {s["day"] for s in slots if s["status"] == "scheduled"}
    require(all(r.get("session") in active for r in batch), "unregistered day")
    proofs = checked(batch, features["baselines"])
    require(type(features["bindings"]) is dict and
            proofs.keys() == features["diagnostics"].keys() == features["bindings"].keys(),
            "diagnostic or observation ID mismatch")
    rows, expected = [], {}
    for r in batch:
        uid = r["request_id"]
        diag = morning.Diagnostic(**features["diagnostics"][uid])
        row = StudyPress(uid, r["session"], r["security_id"], r["t_ns"], r["cutoff_ns"],
                         r["entry"], r["atr"], vector(header(), r["features"]), diag,
                         verify_source(r), proofs[uid], profile=profile,
                         observation_digest=features["bindings"][uid])
        require(replay(row, expected) == row.observation_digest, "wrong observation commitment")
        rows.append(row)
    # Canonical bytes distinguish booleans, floats and integers, and reject
    # extra/future observations as well as missing, borrowed or revised ones.
    require(canonical(features["current"]) == canonical(expected), "current source mismatch")
    stale = tuple(Suppressed(**dict(s, key=tuple(s["key"]))) for s in features["stale"])
    require(all(s.key[0] in active and s.key[1] in NAMES and s.reason == "stale"
                for s in stale) and len(set(proofs).union(s.uid for s in stale))
            == len(rows)+len(stale), "invalid attempts")
    counts = Counter([r.session for r in rows]+[s.key[0] for s in stale])
    require(features["sessions"] == [[s["day"], s["status"], counts[s["day"]]] for s in slots],
            "missing scheduled session audit")
    return tuple(sorted(rows, key=lambda p: (p.t, p.uid))), stale


def commitment(rows, stale):
    return dict(ids=sha([r.uid for r in rows]), paired=len(rows), suppressed=len(stale),
                stale_ids=sha([s.uid for s in stale]), ticker_days=len({r.key for r in rows}),
                sessions=len({r.session for r in rows}))
