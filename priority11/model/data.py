"""Strict shared JSON boundary and indexed, availability-filtered session blocks."""
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from functools import lru_cache
from math import isfinite
import re
from typing import TYPE_CHECKING
from zoneinfo import ZoneInfo

import numpy as np

from .fields import Features
from .policy import Binding, PINS, common_policy, verify_source
from .settings import CLASSES, FIELDS, header

if TYPE_CHECKING:
    from prob_model.priority11.baseline import BaselineEvidence

NS = 10**9
TO_CLOSE = 19800*NS  # 10:30 to 16:00 on a fictional full session
ET = ZoneInfo("America/New_York")
REQUEST = {"request_id", "session", "security_id", "t_ns", "cutoff_ns",
           "side", "entry", "atr", "features"}
LABEL = {"request_id", "outcome", "reason", "hit_ns"}


@lru_cache(None)
def cutoff(day):
    if not isinstance(day, str) or date.fromisoformat(day).isoformat() != day:
        raise ValueError("invalid session")
    return int(datetime.fromisoformat(day + "T10:30").replace(tzinfo=ET).timestamp()) * NS


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def vector(meta, values):
    if meta != header():
        raise ValueError("incompatible schema, feature order or classes")
    if (type(values) is not dict or Features._fields != FIELDS
            or values.keys() != set(FIELDS) or any(type(k) is not str for k in values)):
        raise ValueError("expected exactly eight named current features")
    values = Features(**values)
    if any(type(v) not in (int, float) or abs(v) > 3.4e38 or not isfinite(v)
           for v in values):
        raise ValueError("invalid features")
    left, side, width, _, opening, minute, change, extension = values
    if (not 0 < left <= 3300 or side not in (-1, 1) or width <= 0
            or opening <= 0 or minute < 0 or change > minute or extension < 0):
        raise ValueError("feature outside domain")
    return values


@dataclass(frozen=True)
class Row:
    uid: str
    session: str
    security: str
    t: int
    end: int
    x: Features
    y: int | None
    reason: str | None
    available: int | None
    policy: Binding | None = None
    baseline_evidence: "BaselineEvidence | None" = None  # generated replay audit only, never part of x

    @property
    def key(self):
        return self.session, self.security


def _unique(items, fields):
    result = {}
    for item in items:
        if isinstance(item, dict) and "policy_token" in fields and not PINS <= item.keys():
            raise ValueError("missing request policy metadata")
        if not isinstance(item, dict) or item.keys() != fields or not nonempty(item["request_id"]):
            raise ValueError("invalid object or ID")
        uid = item["request_id"]
        if uid in result:
            raise ValueError(f"duplicate or conflicting ID: {uid}")
        result[uid] = item
    return result


def join(meta, requests, labels, *, available_ns=None, baselines=None):
    """Join distinct IDs only. Receipt watermarks are separate from shared labels."""
    if meta != header():
        raise ValueError("incompatible batch")
    req, lab = _unique(requests, REQUEST | PINS), _unique(labels, LABEL)
    if req.keys() != lab.keys() or (available_ns is not None and req.keys() != available_ns.keys()):
        raise ValueError("unpaired IDs")
    if baselines is not None:
        from prob_model.priority11.baseline import BaselineEvidence
        if req.keys() != baselines.keys():
            raise ValueError("unpaired baseline IDs")
    rows = []
    for uid, r in req.items():
        binding = verify_source(r)
        label = lab[uid]
        x = vector(meta, r["features"])
        t, end = r["t_ns"], r["cutoff_ns"]
        if (not nonempty(r["security_id"]) or not nonempty(r["session"])
                or type(t) != int or type(end) != int
                or end != cutoff(r["session"]) or not end - 3300*NS <= t < end
                or x[0] != (end-t)/NS or type(r["side"]) != int or r["side"] != x[1]):
            raise ValueError("invalid identity, time, duration or side")
        for value in (r["entry"], r["atr"]):
            if (not isinstance(value, str) or not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", value)
                    or Decimal(value) <= 0):
                raise ValueError("expected positive decimal string")
        outcome, reason, hit = label["outcome"], label["reason"], label["hit_ns"]
        if outcome is None:
            if not nonempty(reason):
                raise ValueError("missing unknown reason")
            y = None
        else:
            if outcome not in CLASSES or reason is not None:
                raise ValueError("invalid known label")
            y = CLASSES.index(outcome)
        if y in (0, 1):
            if type(hit) != int or not t < hit < end:
                raise ValueError("invalid hit")
        elif hit is not None:
            raise ValueError("unexpected hit")
        ready = None if available_ns is None else available_ns[uid]
        if ready is not None and (type(ready) != int or ready < (hit or (end if y == 2 else t))):
            raise ValueError("label available before observation")
        history = None
        if baselines is not None:
            history = baselines[uid]
            if type(history) is not BaselineEvidence:
                raise ValueError("invalid baseline evidence")
            history.check(r)
        rows.append(Row(uid, r["session"], r["security_id"], t, end, x, y, reason, ready,
                        binding, history))
    common_policy(rows)
    return tuple(sorted(rows, key=lambda r: (r.t, r.uid)))


def weights(rows):
    counts = Counter(r.key for r in rows)
    return np.array([1 / counts[r.key] for r in rows])


def support(rows):
    counts = Counter(r.y for r in rows)
    return dict(known=len(rows), ticker_days=len({r.key for r in rows}),
                class_rows=[counts[k] for k in range(3)],
                resolved=sum(r.y != 2 for r in rows),
                resolved_days=len({r.key for r in rows if r.y != 2}),
                class_days=[len({r.key for r in rows if r.y == k}) for k in range(3)],
                class_sessions=[len({r.session for r in rows if r.y == k}) for k in range(3)])


@dataclass(frozen=True)
class Block:
    span: range
    days: tuple
    rows: tuple
    exclusions: dict

    def __post_init__(self):
        common_policy(self.rows)
        days = set(self.days)
        if (not days or len(self.span) != len(days) or self.span.step != 1
                or tuple(sorted(days)) != self.days):
            raise ValueError("invalid block dates")
        asof = cutoff(self.days[-1]) + TO_CLOSE
        seen = set()
        previous = None
        for r in self.rows:
            if (type(r.x) is not Features or r.session not in days or r.end != cutoff(r.session)
                    or not r.end - 3300*NS <= r.t < r.end or r.y not in (0, 1, 2)
                    or r.available is None or max(r.available, r.end) >= asof
                    or r.uid in seen or previous is not None and (r.t, r.uid) < previous):
                raise ValueError("contaminated or unordered block")
            seen.add(r.uid)
            previous = r.t, r.uid

    @property
    def x(self):
        return np.asarray([r.x for r in self.rows], dtype=float).reshape(-1, len(FIELDS))

    @property
    def y(self):
        return np.asarray([r.y for r in self.rows], dtype=int)

    def before(self, other):
        if self.rows and other.rows and common_policy(self.rows) != common_policy(other.rows):
            raise ValueError("incompatible batch policy")
        if (self.span.stop >= other.span.start or self.days[-1] >= other.days[0]
                or {r.uid for r in self.rows}.intersection(r.uid for r in other.rows)):
            raise ValueError("overlap or missing embargo")


class Calendar:
    def __init__(self, days, rows):
        self.days = tuple(days)
        if not self.days or tuple(sorted(set(self.days))) != self.days:
            raise ValueError("invalid session manifest")
        self.by_day = {d: [] for d in self.days}
        seen = set()
        ordered = sorted(rows, key=lambda row: (row.t, row.uid))
        common_policy(ordered)
        for r in ordered:
            if r.uid in seen or r.session not in self.by_day or r.end != cutoff(r.session):
                raise ValueError("duplicate or unindexed request")
            self.by_day[r.session].append(r)
            seen.add(r.uid)

    def block(self, span):
        if span.step != 1 or not 0 <= span.start < span.stop <= len(self.days):
            raise ValueError("insufficient scheduled sessions")
        days = self.days[span.start:span.stop]
        # Freeze at 16:00 ET on the last fictional full day, before the embargo.
        asof = cutoff(days[-1]) + TO_CLOSE
        rows, excluded = [], Counter()
        for day in days:
            for r in self.by_day[day]:
                if r.y is None:
                    excluded["unknown/" + r.reason] += 1
                elif r.available is None or r.available >= asof or r.end >= asof:
                    excluded["unavailable"] += 1
                else:
                    rows.append(r)
        return Block(span, days, tuple(rows), dict(excluded))
