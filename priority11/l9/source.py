"""Trusted synthetic source. Only this stage observes both streams together."""
from collections import Counter
from dataclasses import asdict, replace
from datetime import date

from prob_model.task2.inputs import S, prior
from prob_model.priority11.baseline import CheckedBaseline
from prob_model.priority11.h1 import morning as h1
from prob_model.priority11.h1.replay import NAMES
from prob_model.priority11.m3.evidence import Evidence, read
from prob_model.priority11.m3.replay import stale_attempts
from .admission import admit, daily, encode
from .observations import binding, capture, collect
from .plan import PROCESS, SEED, STANDARD, STORE, multiplier, require


def versions(r, evidence, stress, digest):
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
    return dict(request=digest, **value)


def generate(slots, limits, *, profile=STANDARD):
    features = dict(version=STORE, profile=profile, current={}, bindings={},
                    requests=[], baselines={}, diagnostics={}, stale=[], sessions=[])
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
            # Fixture only. Hold the price process (including its opening-volume
            # branch), trade clock and acquisition tape fixed. Replay the engine
            # on the independently declared predictor sizes, including VWAP.
            scale = multiplier(profile, stamp)
            if scale != 1:
                feed = [replace(e, value=replace(e.value, volume=e.value.volume*scale))
                        if e.kind == "bar" else e for e in feed]
            policy = h1.Policy.draw(PROCESS, h1.stream(SEED, day, name, "decision"))
            batch, diag, path = h1.observe(tape.start, tape.atr, base, feed, pins, policy, counts)
            features["stale"].extend(asdict(s) for s in stale_attempts(day, name, feed, policy, path, batch))
            if not batch:
                continue
            proofs = dict.fromkeys(diag, encode(base.evidence))
            for r in batch:
                uid = r["request_id"]
                key, bars = capture(feed, tape.start, r["t_ns"])
                collect(features["current"], base, str(tape.atr), uid, key, bars)
                features["bindings"][uid] = binding(profile, r, base.evidence.digest, key, bars)
            features["requests"].extend(batch)
            features["diagnostics"].update({u: asdict(d) for u, d in diag.items()})
            features["baselines"].update(proofs)
            acquired = h1.acquire(pins, tape, h1.stream(SEED, day, name, "acquisition"))
            evidence, _ = read(batch, acquired)
            for r in batch:
                uid = r["request_id"]
                outcomes[uid] = versions(r, evidence[uid], stress.get(slot["i"]),
                                         features["bindings"][uid])
        features["sessions"].append([stamp, slot["status"], counts["attempts"]])
    admit(features, slots, profile=profile)
    require(outcomes.keys() == features["baselines"].keys(), "incomplete source")
    return features, outcomes


def sealed_inputs(slots, limit, profile, publish):
    """The trusted source deposits outcomes separately. Return only their digest."""
    features, outcomes = generate(slots, {"tail": limit}, profile=profile)
    return features, publish(outcomes)
