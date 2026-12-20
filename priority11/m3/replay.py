"""Reproduce H1 development, then freeze a label-free diagnostic batch."""
from collections import Counter
from dataclasses import dataclass, asdict
from datetime import date
from hashlib import sha256
import json

import numpy as np

from prob_model.task2.inputs import prior, S
from prob_model.priority11.baseline import BaselineEvidence
from prob_model.priority11.h1 import morning as h1
from prob_model.priority11.h1.replay import Audit, NAMES, dates, session
from prob_model.priority11.model.data import Calendar, vector
from prob_model.priority11.model.maths import probabilities
from prob_model.priority11.model.pipeline import develop, size_temperature
from prob_model.priority11.model.fields import Features
from prob_model.priority11.model.policy import Binding, verify_source
from prob_model.priority11.model.settings import FINAL, FOLDS, MIN_TEMP, PREFIX, SLOTS, header

SEED = 63001
PROCESS = "harm"


def fingerprint(value):
    return sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def mornings(days):
    past = {}
    for stamp in days:
        day = date.fromisoformat(stamp)
        past = {d: past[d] if d in past else {s: h1.volumes(PROCESS, SEED, d, s) for s in NAMES}
                for d in (*prior(day), day)}
        yield day, past


def development():
    """Same H1 embargo calendar. Never pass a tail request to develop."""
    gaps = {s.stop for f in FOLDS for s in (f["fit"], f["temp"])}
    gaps.add(FINAL["temp"].start - 1)
    last = FINAL["evaluate"].start - 1
    days, rows, audit = [], [], Audit()
    schedule = dates()

    def extend(stop, extra):
        while len(days) < stop:
            day, early = next(schedule)
            if not early or len(days) not in gaps | {last + extra}:
                days.append(str(day))

    def simulate(batch):
        for day, past in mornings(batch):
            rows.extend(session(PROCESS, SEED, day, past, audit)[0])

    extend(PREFIX, 0)
    simulate(days)
    ct, _, _ = size_temperature(Calendar(days, rows).block(range(PREFIX)))
    extra = ct - MIN_TEMP
    extend(SLOTS + extra, extra)
    simulate(days[PREFIX:last + extra + 1])
    lock = develop(Calendar(days, rows), grid=True)
    return lock, days, audit.labels.hexdigest()


@dataclass(frozen=True)
class Press:
    uid: str
    session: str
    security: str
    t: int
    end: int
    entry: str
    atr: str
    x: Features
    diag: h1.Diagnostic
    policy: Binding
    baseline_evidence: BaselineEvidence | None = None

    def __post_init__(self):
        if type(self.x) is not Features:
            raise ValueError("unverified press feature order")

    @property
    def key(self):
        return self.session, self.security

    def request(self):
        return dict(session=self.session, security_id=self.security, **self.policy.pins(), request_id=self.uid,
                    t_ns=self.t, cutoff_ns=self.end, entry=self.entry, atr=self.atr,
                    side=int(self.x.side), features=self.x._asdict())


@dataclass(frozen=True)
class Suppressed:
    uid: str
    key: tuple
    number: int | None
    ordinal: int
    reason: str


@dataclass(frozen=True)
class Inputs:
    """Inference only. No y, availability, label status or fabricated Block."""
    span: range
    days: tuple
    rows: tuple

    @property
    def x(self):
        return np.asarray([r.x for r in self.rows], dtype=float)


def tape_for(day, past, name):
    return h1.tape_for(PROCESS, SEED, day, past, name)


def stale_attempts(day, name, feed, policy, history, requests):
    """Recover unreported H1 stale IDs from the two scheduled bursts.

    Verify every fresh key against observe. This fixture has ordered receipts,
    no ambiguous current states, no other suppression causes and no input gaps.
    """
    if not history.known:
        raise ValueError("cannot reconstruct a missing attempt history")
    prints = [e for e in feed if e.kind == "trade"]
    positions = {e.at: i for i, e in enumerate(prints)}
    accepted = []
    for i in range(1 + int(policy.another)):
        number = policy.watch + i
        if number > len(history.starts):
            continue
        start = history.starts[number-1]
        j = positions[start] + (0 if i else policy.delay)
        if j >= len(prints):
            continue
        event = prints[j]
        if (any(start < r <= event.at for r in history.returns)
                or number < len(history.starts) and history.starts[number] <= event.at):
            continue
        delay, again = policy.bursts[i]
        for ms in (delay, delay+300) if again else (delay,):
            t = event.received + ms*h1.MS
            uid = f"{day}/{name}/{t}"
            if t - event.at > S:
                yield Suppressed(uid, (str(day), name), number, len(accepted)+1, "stale")
            else:
                accepted.append(uid)
    if accepted != [r["request_id"] for r in requests]:
        raise AssertionError("attempt reconstruction disagrees with H1")


def observe(days):
    counts, rows, stale = Counter(), [], []
    for day, past in mornings(days):
        for name in NAMES:
            tape, base = tape_for(day, past, name)
            pins = h1.source(PROCESS, SEED, str(day), name)
            feed = h1.receipts(tape, h1.stream(SEED, day, name, "latency"))
            policy = h1.Policy.draw(PROCESS, h1.stream(SEED, day, name, "decision"))
            batch, meta, path = h1.observe(tape.start, tape.atr, base, feed, pins, policy, counts)
            stale.extend(stale_attempts(day, name, feed, policy, path, batch))
            for r in batch:
                uid = r["request_id"]
                rows.append(Press(uid, str(day), name, r["t_ns"], r["cutoff_ns"],
                                  r["entry"], r["atr"], vector(header(), r["features"]), meta[uid],
                                  verify_source(r), base.evidence))
    if (len(rows) + len(stale) != counts["attempts"] or len(stale) != counts["suppressed/stale"]
            or len({r.uid for r in rows + stale}) != counts["attempts"]):
        raise AssertionError("attempt accounting")
    return tuple(sorted(rows, key=lambda r: (r.t, r.uid))), tuple(stale)


@dataclass(frozen=True)
class Pair:
    press: Press
    locked: tuple
    baseline: tuple


def predict(lock, batch):
    if (lock.scale.model_sha != lock.base.sha or batch.days != lock.tail_days
            or batch.span != lock.tail or len(batch.days) != 480):
        raise ValueError("wrong lock or schedule")
    p = probabilities(lock.base.logits(batch), lock.scale.temperature)
    b = lock.baseline.predict(batch.x)
    return p, b


def freeze(lock, rows):
    if (len({r.uid for r in rows}) != len(rows)
            or not {r.session for r in rows} <= set(lock.tail_days)):
        raise ValueError("duplicate or unindexed press")
    p, b = predict(lock, Inputs(lock.tail, lock.tail_days, rows))
    pairs = tuple(Pair(r, tuple(a), tuple(c)) for r, a, c in zip(rows, p, b, strict=True))
    # Keep the registered feature/diagnostic digest independent of transport metadata.
    features = [{k: v for k, v in asdict(r).items() if k not in ("policy", "baseline_evidence")}
                for r in rows]
    return pairs, fingerprint(features), fingerprint([p.tolist(), b.tolist()])
