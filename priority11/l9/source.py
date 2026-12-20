"""Trusted synthetic source. Only this stage observes both streams together."""
from collections import Counter
from dataclasses import asdict
from datetime import date

from prob_model.task2.inputs import S, prior
from prob_model.priority11.baseline import CheckedBaseline
from prob_model.priority11.h1 import morning as h1
from prob_model.priority11.h1.replay import NAMES
from prob_model.priority11.m3.evidence import Evidence, read
from prob_model.priority11.m3.replay import stale_attempts
from .admission import checked, daily, encode
from .plan import PROCESS, SEED, require, sha


def versions(r, evidence, stress):
    """Synthetic delays apply to whole paths and do not depend on label or scores."""
    end = r["cutoff_ns"]
    ordinary = end+S
    value = dict(through=end, proven=True, receipts=[[ordinary, asdict(evidence)]])
    if stress:
        limit, boundary = stress
        k = NAMES.index(r["security_id"])
        if k < 3:
            value["receipts"][0][0] = limit+k-1
        elif k == 3:
            value["proven"] = False
        elif k == 4:
            value["through"] = boundary
            value["receipts"][0][0] = boundary+1
        elif k in (5, 6):
            pending = Evidence(evidence.uid, None, "pending", None, "TSU", False, "TSU")
            value["receipts"] = [[ordinary, asdict(pending)],
                                 [limit+(1 if k == 5 else -1), asdict(evidence)]]
    return dict(request=sha(r), **value)


def generate(slots, limits):
    features = dict(requests=[], baselines={}, diagnostics={}, stale=[], sessions=[])
    outcomes = {}
    stress = {i: (b["cutoff"], b["boundary"]) for b in limits.values()
              for i in range(b["span"][1]-3, b["span"][1])}
    for slot in slots:
        stamp = slot["day"]
        day = date.fromisoformat(stamp)
        counts = Counter()
        for name in NAMES if slot["status"] == "scheduled" else ():
            base = CheckedBaseline(day, tuple(daily(d, name) for d in prior(day)))
            tape = h1.generate_tape(PROCESS, SEED, day, name, base, daily(day, name))
            pins = h1.source(PROCESS, SEED, stamp, name)
            feed = h1.receipts(tape, h1.stream(SEED, day, name, "latency"))
            policy = h1.Policy.draw(PROCESS, h1.stream(SEED, day, name, "decision"))
            batch, diag, path = h1.observe(tape.start, tape.atr, base, feed, pins, policy, counts)
            features["stale"].extend(asdict(s) for s in stale_attempts(day, name, feed, policy, path, batch))
            if not batch:
                continue
            proofs = dict.fromkeys(diag, encode(base.evidence))
            for r in batch:
                base.evidence.check(r)
            features["requests"].extend(batch)
            features["diagnostics"].update({u: asdict(d) for u, d in diag.items()})
            features["baselines"].update(proofs)
            acquired = h1.acquire(pins, tape, h1.stream(SEED, day, name, "acquisition"))
            evidence, _ = read(batch, acquired)
            for r in batch:
                uid = r["request_id"]
                outcomes[uid] = versions(r, evidence[uid], stress.get(slot["i"]))
        features["sessions"].append([stamp, slot["status"], counts["attempts"]])
    checked(features["requests"], features["baselines"])
    require(outcomes.keys() == features["baselines"].keys(), "incomplete source")
    return features, outcomes
