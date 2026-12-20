"""Feature-only boundary. Reconstruct the expected M5 publication independently."""
from collections import Counter
from dataclasses import asdict
from datetime import date
from decimal import Decimal
from functools import lru_cache
import re

from prob_model.task2.inputs import S, prior
from prob_model.priority11.baseline import BaselineEvidence
from prob_model.priority11.h1 import morning
from prob_model.priority11.h1.replay import NAMES
from prob_model.priority11.m3.replay import Press, Suppressed
from prob_model.priority11.model.data import REQUEST, cutoff, vector
from prob_model.priority11.model.policy import PINS, canonical, local, verify_source
from prob_model.priority11.model.settings import header
from .plan import PROCESS, SEED, SNAPSHOT, require, sha


@lru_cache(512)
def daily(day, name):
    return morning.volumes(PROCESS, SEED, day, name)


@lru_cache(128)
def history(stamp, name):
    day = date.fromisoformat(stamp)
    return BaselineEvidence(day, tuple(daily(d, name) for d in prior(day)))


def encode(evidence):
    return dict(anchor=str(evidence.anchor), source=asdict(evidence.source),
                revisions=[[str(day), ns, digest] for day, ns, digest in evidence.revisions],
                digest=evidence.digest)


def checked(requests, baselines=None):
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
                and end-3300*S <= t < end and x[0] == (end-t)/S
                and type(r["side"]) is int and x[1] == r["side"]
                and uid == f"{stamp}/{name}/{t}", "wrong request binding")
        for v in (r["entry"], r["atr"]):
            require(type(v) is str and re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", v)
                    and Decimal(v) > 0, "invalid decimal")
        # Every shared (security, source date) must match the same trusted daily
        # revision, even across adjacent anchors or a development/tail boundary.
        proof = history(stamp, name)
        proof.check(r)
        require(canonical(baselines[uid]) == canonical(encode(proof)), "M5 revision mismatch")
        result[uid] = proof
    return result


def admit(features, slots):
    require(features.keys() == {"requests", "baselines", "diagnostics", "stale", "sessions"},
            "invalid feature store")
    batch = features["requests"]
    proofs = checked(batch, features["baselines"])
    require(proofs.keys() == features["diagnostics"].keys(), "diagnostic ID mismatch")
    active = {s["day"] for s in slots if s["status"] == "scheduled"}
    rows = []
    for r in batch:
        uid = r["request_id"]
        require(r["session"] in active, "unregistered day")
        diag = morning.Diagnostic(**features["diagnostics"][uid])
        rows.append(Press(uid, r["session"], r["security_id"], r["t_ns"], r["cutoff_ns"],
                          r["entry"], r["atr"], vector(header(), r["features"]), diag, verify_source(r),
                          proofs[uid]))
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
