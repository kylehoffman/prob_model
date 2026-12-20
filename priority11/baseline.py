"""Immutable first-hour observations for generated replays only.

The generator publishes one dated revision as a unit. Every slot has a
UTC start and either an observed share count (including zero) or None.
A new download is never evidence of an earlier publication.
"""
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from functools import lru_cache
from hashlib import sha256
import json
from zoneinfo import ZoneInfo

from prob_model.task2.core import Engine
from prob_model.task2.inputs import MIN, S, prior
from prob_model.task2.volume import Baseline, total
from prob_model.priority11.model.policy import canonical, verify_source

NYSE = "NYSE-including-half-days-v1"
LEGACY = "11c-fictional-weekdays-v1"
RAW = "unadjusted-shares-v1"


@lru_cache(None)
def sessions(anchor, calendar):
    if calendar == NYSE:
        return prior(anchor)
    if calendar != LEGACY or anchor.weekday() >= 5:
        raise ValueError("invalid synthetic calendar or anchor")
    # Only 11C. Its schedule deliberately includes weekday exchange holidays.
    days = []
    while len(days) < 15:
        anchor -= timedelta(days=1)
        if anchor.weekday() < 5:
            days.append(anchor)
    return tuple(reversed(days))


@lru_cache(None)
def start_ns(day):
    # Independent of the observation adapter's 10:30 cutoff calculation.
    return int(datetime.combine(day, time(9, 30), ZoneInfo("America/New_York")).timestamp()) * S


@dataclass(frozen=True, slots=True)
class Source:
    security: str
    feed: str
    price_basis: str
    volume_basis: str
    calendar: str
    snapshot: str

    def __post_init__(self):
        if any(type(v) is not str or not v.strip() for v in self.identity()):
            raise ValueError("invalid historical source")

    def identity(self):
        return (self.security, self.feed, self.price_basis, self.volume_basis,
                self.calendar, self.snapshot)


def _volume(value):
    if value is not None and (type(value) is not int or not 0 <= value < 2**63):
        raise ValueError("invalid share count")


@dataclass(frozen=True, slots=True)
class Daily:
    source: Source
    day: date
    available_ns: int
    minutes: tuple[tuple[int, int | None], ...]
    digest: str

    def __post_init__(self):
        if (type(self.source) is not Source or type(self.day) is not date
                or type(self.available_ns) is not int or type(self.minutes) is not tuple
                or len(self.minutes) != 60):
            raise ValueError("invalid daily evidence")
        start = start_ns(self.day)
        if self.available_ns < start + 60*MIN:
            raise ValueError("revision predates minute completion")
        for j, point in enumerate(self.minutes):
            if (type(point) is not tuple or len(point) != 2 or type(point[0]) is not int
                    or point[0] != start + j*MIN):
                raise ValueError("missing or misaligned minute evidence")
            _volume(point[1])
        if type(self.digest) is not str or self.digest != _digest(
                self.source, self.day, self.available_ns, self.minutes):
            raise ValueError("changed source evidence")


def _digest(source, day, available_ns, minutes):
    return sha256(canonical([source.identity(), day.isoformat(), available_ns, minutes])).hexdigest()


def publish(source, day, available_ns, minutes):
    """Trusted synthetic source boundary, before any rolling-window selection."""
    points = tuple((ns, v) for ns, v in minutes)
    return Daily(source, day, available_ns, points, _digest(source, day, available_ns, points))


@dataclass(frozen=True, slots=True, init=False)
class BaselineEvidence:
    """Compact press audit. Daily digests commit to the exact minute observations."""
    anchor: date
    source: Source
    revisions: tuple[tuple[date, int, str], ...]
    digest: str

    def __init__(self, anchor, records):
        if (type(anchor) is not date or type(records) is not tuple
                or len(records) != 15 or any(type(r) is not Daily for r in records)):
            raise ValueError("expected 15 immutable daily records")
        source = records[0].source
        if tuple(r.day for r in records) != sessions(anchor, source.calendar):
            raise ValueError("misdated baseline")
        start = start_ns(anchor)
        for r in records:
            if r.source != source or r.available_ns > start:
                raise ValueError("mixed source or unavailable revision at open")
        revisions = tuple((r.day, r.available_ns, r.digest) for r in records)
        identity = [anchor.isoformat(), [r.digest for r in records]]
        object.__setattr__(self, "anchor", anchor)
        object.__setattr__(self, "source", source)
        object.__setattr__(self, "revisions", revisions)
        object.__setattr__(self, "digest", sha256(canonical(identity)).hexdigest())

    def check(self, pins):
        binding = verify_source(pins)
        calendar, volume_basis = _rules(binding.payload)
        expected = Source(pins.get("security_id"), pins["predictor_feed"], pins["price_basis"],
                          volume_basis, calendar, pins["snapshot_id"])
        if (self.source != expected or type(pins.get("session")) is not str
                or self.anchor.isoformat() != pins["session"]):
            raise ValueError("baseline does not match observation")


@dataclass(frozen=True, slots=True)
class CheckedBaseline:
    anchor: date
    records: tuple[Daily, ...]
    values: tuple = field(init=False, repr=False)
    totals: tuple = field(init=False)
    evidence: BaselineEvidence = field(init=False)

    def __post_init__(self):
        evidence = BaselineEvidence(self.anchor, self.records)
        # No externally supplied denominator arrays or cached rolling results.
        rows = [tuple(v for _, v in r.minutes) for r in self.records]
        totals = tuple(total(dict(enumerate(row[:5])), previous=True) for row in rows)
        object.__setattr__(self, "values", tuple(zip(*rows, strict=True)))
        object.__setattr__(self, "totals", totals)
        object.__setattr__(self, "evidence", evidence)

    @property
    def source(self):
        return self.records[0].source

    @property
    def dates(self):
        return tuple(r.day for r in self.records)

    def at(self, current, m):
        if 4 <= m < 60:
            for j in (*range(5), *range(m-3, m+1)):
                _volume(current.get(j))
        # Reuse Task 2 arithmetic over immutable columns, including its
        # dependency-specific treatment of missing and zero denominators.
        return Baseline.at(self, current, m)


@lru_cache(None)
def _rules(payload):
    policy = json.loads(payload)
    if "baseline" not in policy:
        raise ValueError("no historical baseline for direct draws")
    return policy["calendar"]["baseline"], policy["baseline"]["volume_basis"]


def checked_engine(start, atr, history, pins):
    """Independently bind the actual observation clock and registered request."""
    if (type(history) is not CheckedBaseline or type(start) is not int
            or start != start_ns(history.anchor)):
        raise ValueError("baseline does not match observation")
    history.evidence.check(pins)
    return Engine(start, atr, history, current=True)
