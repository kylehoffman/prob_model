"""Validate append-only histories, then select separately for each decision."""
from collections import Counter
from dataclasses import dataclass

from prob_model.priority11.m3.evidence import Evidence
from prob_model.priority11.model.data import Block, join
from prob_model.priority11.model.settings import header
from .admission import StudyPress, replay
from .plan import require


@dataclass(frozen=True)
class Record:
    proven: bool
    through: int
    receipts: tuple


def validate(rows, outcomes):
    require(len(rows) == len(outcomes) and {r.uid for r in rows} == outcomes.keys(),
            "incomplete or extra outcomes")
    records, paths = {}, {}
    for r in rows:
        require(type(r) is StudyPress and replay(r) == r.observation_digest,
                "unverified observation at join")
        value = outcomes[r.uid]
        require(value.keys() == {"request", "through", "proven", "receipts"}
                and value["request"] == r.observation_digest, "wrong request commitment")
        through, proven = value["through"], value["proven"]
        require(type(through) is int and through >= r.end and type(proven) is bool
                and paths.setdefault(r.key, (through, proven)) == (through, proven),
                "conflicting path evidence")
        versions = []
        for ns, payload in value["receipts"]:
            e = Evidence(**payload)
            require(e.uid == r.uid and type(ns) is int and ns >= through
                    and (not versions or ns > versions[-1][0])
                    and type(e.full) is bool and (e.y is None or type(e.y) is int)
                    and (e.reason is None if e.y is not None else
                         isinstance(e.reason, str) and e.reason.strip())
                    and (e.hit is None or type(e.hit) is int and r.t < e.hit < r.end),
                    "invalid, swapped or conflicting revision")
            versions.append((ns, e))
        require(versions, "missing receipt evidence")
        records[r.uid] = Record(proven, through, tuple(versions))
    return records


def asof(row, record, cutoff, boundary):
    """Conservative unknowns for sensitivity, never relabel a prior fit."""
    observed = [(ns, e) for ns, e in record.receipts if ns < cutoff]
    if record.through >= boundary:
        reason = "overlap"
    elif not record.proven:
        reason = "unprovable"
    elif not observed or record.through >= cutoff:
        reason = "unavailable"
    else:
        ns, e = observed[-1]
        return ns, e
    return None, Evidence(row.uid, None, reason, None, "TSU", False, "TSU")


def block(rows, records, slots, limit):
    span = range(*limit["span"])
    days = tuple(s["day"] for s in slots if s["i"] in span)
    require(len(days) == len(span) and limit["cutoff"] == next(
        s["close"] for s in slots if s["i"] == span.stop-1), "missing session or wrong cutoff")
    dates = set(days)
    selected = [r for r in rows if r.session in dates]
    receipts, evidence = {}, {}
    revisions = Counter()
    for r in selected:
        record = records[r.uid]
        ns, e = asof(r, record, limit["cutoff"], limit["boundary"])
        receipts[r.uid], evidence[r.uid] = ns, e
        revisions["ignored_at_or_after"] += sum(t >= limit["cutoff"] for t, _ in record.receipts)
        revisions["updated"] += int(ns is not None and ns != record.receipts[0][0])
    joined = join(header(), [r.request() for r in selected], [e.label() for e in evidence.values()],
                  available_ns=receipts, baselines={r.uid: r.baseline_evidence for r in selected})
    excluded = Counter(r.reason for r in joined if r.y is None)
    known = tuple(r for r in joined if r.y is not None)
    require(len(known)+sum(excluded.values()) == len(selected), "purge accounting")
    return Block(span, days, known, dict(excluded)), evidence, dict(revisions)
