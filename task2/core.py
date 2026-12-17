"""One per-symbol causal transducer. All timestamps are integer UTC nanoseconds."""
from collections import Counter, deque
from dataclasses import dataclass, replace
from decimal import Decimal

from .inputs import MIN, S
from .volume import Volume, ratio


@dataclass(frozen=True, slots=True)
class Event:
    kind: str
    at: int                  # market time (start for bars)
    received: int            # observed locally OR simulated by adapter
    value: object = None
    mono: int | None = None  # local monotonic ns, absent in simulations


@dataclass(frozen=True, slots=True)
class Bar:
    high: Decimal
    low: Decimal
    close: Decimal
    volume: int


@dataclass(frozen=True, slots=True)
class Crossing:
    side: int
    number: int
    at: int
    received: int


@dataclass(frozen=True, slots=True)
class State:
    status: str
    side: int = 0
    count: int = 0
    opposite: bool = False
    age: float | None = None
    extension: float | None = None
    spread: float | None = None
    vwap: float | None = None
    quote_age: float | None = None
    volume: Volume = Volume()
    vector: tuple | None = None


@dataclass(frozen=True, slots=True)
class CurrentState:
    """No excursion fields, even when a complete path is available."""
    status: str
    history_known: bool
    side: int = 0
    extension: float | None = None
    spread: float | None = None
    vwap: float | None = None
    quote_age: float | None = None
    volume: Volume = Volume()
    vector: tuple | None = None
    missing: tuple = ()


@dataclass
class Clock:
    now: int

    def advance(self, ns):
        if ns < self.now:
            raise ValueError("receipt clock reversed")
        self.now = ns


class Engine:
    def __init__(self, start, atr, baseline, fixed=False, *, current=False):
        self.clock = Clock(0)
        self.start, self.atr, self.baseline = start, atr, baseline
        self.risk = atr * Decimal('0.15')
        if not atr.is_finite() or atr <= 0:
            raise ValueError("invalid scan ATR")
        self.fixed, self.override = fixed, None
        self.current, self.path_lost = current, None
        self.edges = self.lock_time = None
        self.bars, self.volumes, self.available = {}, {}, {}
        self.pending = []
        self.quotes = {k: deque(maxlen=2) for k in ('bid', 'ask')}
        self.crossings, self.counts = [], Counter()
        self.side, self.last, self.ambiguous = 0, None, False
        self.invalid, self.stats = None, Counter()
        self.disruption = None
        self.requests = set()

    def fail(self, reason):
        self.invalid = self.invalid or (self.clock.now, reason)
        if reason != 'ambiguous_path' and self.disruption is None:
            self.disruption = self.clock.now
        self.stats[reason] += 1

    def receive(self, e):
        self.clock.advance(e.received)
        if e.received >= self.start + 60*MIN:
            return
        if e.kind in ('gap', 'disconnect', 'reset', 'reconnect'):
            self.fail(e.kind)
        elif e.kind == 'edges' and self.fixed:
            self.override = e.value
            self.lock()
        elif e.kind == 'bar':
            i, remainder = divmod(e.at - self.start, MIN)
            if not 0 <= i < 60:
                return
            b = e.value
            if (remainder or e.received < e.at + MIN or b.volume <= 0
                    or not 0 < b.low <= b.close <= b.high):
                self.stats['incomplete_bar'] += 1
                return
            if i in self.bars:
                self.stats['duplicate_bar' if b == self.bars[i] else 'ignored_revision'] += 1
                return
            self.bars[i], self.volumes[i] = b, b.volume
            self.available[i] = e.received
            self.lock()
        elif e.kind in self.quotes:
            q = self.quotes[e.kind]
            if e.at > e.received or (q and q[-1].at > e.at):
                self.stats['bad_quote_time'] += 1
                return
            if q and q[-1].at == e.at:
                q.pop()
            q.append(e)
        elif e.kind == 'trade':
            if e.at < self.start + 5*MIN:
                return
            if e.at > e.received or not e.value or min(e.value) <= 0:
                self.fail('invalid_trade')
            elif self.edges is None:
                self.pending.append(e)
            else:
                self.trade(e)
        else:
            raise ValueError("unknown event type")

    def lock(self):
        if self.edges or not all(i in self.bars for i in range(5)):
            return
        h = max(self.bars[i].high for i in range(5))
        l = min(self.bars[i].low for i in range(5))
        if h <= l or (self.fixed and not self.override):
            return
        self.edges = self.override if self.fixed else (h, l)
        self.lock_time = self.clock.now
        for e in self.pending:
            self.trade(e)
        self.pending.clear()

    def trade(self, e):
        if self.invalid:
            return
        if self.last and e.at < self.last.at:
            self.fail('out_of_order')
            return
        if self.current and self.last and e.at == self.last.at:
            # Separate unsequenced updates can share a source millisecond.
            # Fold only those already received, never rewrite a prior press.
            e = replace(e, value=tuple(dict.fromkeys((*self.last.value, *e.value))))
        h, l = self.edges
        # Unsequenced same-time SIP trades are one set, never price-sorted.
        zones = {1 if p >= h else -1 if p <= l else 0 for p in e.value}
        if len(zones) > 1:
            if not self.current:
                self.fail('ambiguous_path')
                return
            if self.path_lost is None:
                self.path_lost = self.clock.now
                self.stats['ambiguous_path'] += 1
            self.last, self.ambiguous, self.side = e, True, 0
            return
        self.ambiguous = len(set(e.value)) > 1
        self.last = e
        side = zones.pop()
        if not self.current and side and side != self.side:
            self.counts[side] += 1
            self.crossings.append(Crossing(side, self.counts[side], e.at, e.received))
        self.side = side

    def spread(self, t):
        sides = [next((e for e in reversed(q) if e.at < t), None) for q in self.quotes.values()]
        if None in sides:
            return None, None
        age = max(t-e.at for e in sides)/S
        bid, ask = (e.value for e in sides)
        if age > 2 or None in (bid, ask) or not 0 < bid < ask:
            return None, age
        return float((ask-bid)/self.risk), age

    def suppressed(self, status):
        if self.current:
            return CurrentState(status, self.history_known())
        return State(status)

    def history_known(self):
        return self.edges is not None and self.path_lost is None and self.invalid is None

    def missing_inputs(self, m, volume, vwap, spread, quote_age):
        if vwap is None:
            yield 'vwap', 'incomplete'
        if spread is None:
            yield 'spread', 'stale' if quote_age is not None and quote_age > 2 else 'unknown'
        for name, indices in [('opening', range(5)), ('minute', [m]), ('change', range(m-3, m+1))]:
            if getattr(volume, name) is None:
                if any(i not in self.volumes for i in indices):
                    yield name, 'incomplete'
                priors = ([self.baseline.totals] if name == 'opening'
                          else [self.baseline.values[i] for i in indices])
                if any(ratio(1, xs) is None for xs in priors):
                    yield name, 'missing_baseline'

    def press(self, t, request):
        self.clock.advance(t)
        if request in self.requests:
            return None
        self.requests.add(request)
        if not self.start + 5*MIN <= t < self.start + 60*MIN:
            return self.suppressed('outside_window')
        if self.invalid:
            return self.suppressed(self.invalid[1])
        if not self.edges:
            return self.suppressed('incomplete_or')
        if not self.last:
            return self.suppressed('no_trade')
        if t - self.last.at > S:
            return self.suppressed('stale')
        if self.current and self.ambiguous:
            return self.suppressed('ambiguous_price')
        if not self.side:
            return self.suppressed('inside')
        if self.ambiguous:
            return self.suppressed('ambiguous_price')
        d, p = self.side, self.last.value[0]
        h, l = self.edges
        m = (t-self.start)//MIN - 1
        vwap = None
        if all(j in self.bars for j in range(m+1)):
            bars = [self.bars[j] for j in range(m+1)]
            w = sum((b.high+b.low+b.close)*b.volume for b in bars) / (3*sum(b.volume for b in bars))
            vwap = float(d*(p-w)/self.atr)
        volume = self.baseline.at(self.volumes, m)
        spread, quote_age = self.spread(t)
        ext = float(d*(p-(h if d == 1 else l))/self.risk)
        vec = None
        if vwap is not None and volume.features() is not None:
            vec = ((self.start+60*MIN-t)/S, d, float((h-l)/self.atr), vwap,
                   *volume.features())
        if self.current:
            missing = tuple(self.missing_inputs(m, volume, vwap, spread, quote_age))
            return CurrentState('ok', self.history_known(), d, ext, spread, vwap, quote_age,
                                volume, (*vec, ext) if vec else None, missing)
        age = (t-self.crossings[-1].received)/S
        count, opposite = self.counts[d], bool(self.counts[-d])
        if vec:
            vec = (*vec, count, int(opposite), age, ext)
        return State('ok', d, count, opposite, age, ext, spread, vwap, quote_age, volume, vec)


def decisions(engine, events, genuine=()):
    """Stream in receipt order. At an exact tie dispatch received events first."""
    grid = ((engine.start + n*S, 'grid', n) for n in range(300, 3600))
    keys = sorted([*grid, *((t, 'genuine', rid) for t, rid in genuine)], key=lambda k: k[0])
    arrivals = iter(events)
    e = next(arrivals, None)
    for t, kind, rid in keys:
        if not engine.start <= t < engine.start + 60*MIN:
            continue
        while e and e.received <= t:
            engine.receive(e)
            e = next(arrivals, None)
        state = engine.press(t, (kind, rid))
        if state is not None:
            yield (t, kind, rid), state
    # Exhaust even a terminal page at the cutoff. Never score a truncated prefix.
    while e:
        if e.received < engine.start + 60*MIN:
            engine.receive(e)
        e = next(arrivals, None)


def replay(engine, events, genuine=()):
    return dict(decisions(engine, events, genuine))
