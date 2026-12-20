"""Independent tape, acquisition and causal key simulation. Integer ns, exact prices."""
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal
from random import Random

from prob_model.task2.core import Bar, Event
from prob_model.task2.inputs import MIN, S, prior
from prob_model.priority11.baseline import (NYSE, RAW, CheckedBaseline, Source, checked_engine,
                                            publish, start_ns)
from prob_model.priority11.labels import fake_path
from prob_model.priority11.model.fields import current_features
from prob_model.priority11.model.data import cutoff
from prob_model.priority11.model.policy import declare

MS = S // 1000


def stream(seed, day, security, name):
    return Random(f"{seed}/{day}/{security}/{name}")


def volume_source(process, seed, security):
    return Source(security, "h1-replay", "generated-raw-v1", RAW, NYSE, f"h1-v1/{process}/{seed}")


def volumes(process, seed, day, security):
    rng = stream(seed, day, security, "volume")
    halt = rng.randint(15, 59) if rng.random() < .03 else 60
    high = rng.random() < .5
    start = start_ns(day)
    result = []
    for j in range(60):
        if j >= 5:
            high = rng.random() < .5
        count = (rng.randint(1800, 2400) if high else rng.randint(400, 800)) if j < halt else 0
        result.append((start + j*MIN, count))
    return publish(volume_source(process, seed, security), day, start + 60*MIN + S, result)


def tape_for(process, seed, day, past, security):
    records = tuple(past[d][security] for d in prior(day))
    history = CheckedBaseline(day, records)
    return generate_tape(process, seed, day, security, history, past[day][security]), history


@dataclass(frozen=True)
class Print:
    at: int
    price: Decimal
    size: int


@dataclass(frozen=True)
class Tape:
    start: int
    atr: Decimal
    prints: tuple
    truth: dict  # at -> (side, excursion count), for audit only


def generate_tape(process, seed, day, security, history, today):
    if process not in ("null", "signal", "harm"):
        raise ValueError(process)
    expected = volume_source(process, seed, security)
    if (today.source != expected or today.day != day or history.source != expected
            or history.anchor != day):
        raise ValueError("wrong tape volume source")
    start = cutoff(str(day)) - 60*MIN
    rng = stream(seed, day, security, "price")
    atr = Decimal(rng.choice((1, 2, 4, 6)))
    activity = rng.choice((.035, .09))
    price = Decimal(150)
    unit = atr / 100
    prints, truth = [], {}
    side = count = 0
    for j, (_, volume) in enumerate(today.minutes):
        if not volume:
            break
        if j == 5:
            hi = max(p.price for p in prints)
            lo = min(p.price for p in prints)
            high = 15*sum(p.size for p in prints) >= sum(history.totals)
        for offset, size in ((2, volume//2), (32, volume-volume//2)):
            at = start + j*MIN + offset*S
            if j < 5:
                price += unit * rng.choice((-1, 1)) * rng.randint(1, 5)
            elif rng.random() < activity:
                step, up = 12, .5
                if process != "null":
                    step = rng.choice((10, 12, 14))
                    reverse = process == "harm" and count > 1
                    up += .30 * side * (1 if high != reverse else -1)
                price += unit * (step if rng.random() < up else -step)
            prints.append(Print(at, price, size))
            if j >= 5:
                zone = 1 if price >= hi else -1 if price <= lo else 0
                if zone and zone != side:
                    count += 1
                side = zone
                truth[at] = side, count
    return Tape(start, atr, tuple(prints), truth)


def bars(tape):
    """Yield minute, open, and the engine's HLCV payload from the same prints."""
    minutes = {}
    for p in tape.prints:
        minutes.setdefault((p.at-tape.start)//MIN, []).append(p)
    for j, group in minutes.items():
        prices = [p.price for p in group]
        yield j, prices[0], Bar(max(prices), min(prices), prices[-1], sum(p.size for p in group))


def receipts(tape, rng):
    events = [Event("trade", p.at, p.at+rng.randint(40, 650)*MS, (p.price,))
              for p in tape.prints]
    for j, _, bar in bars(tape):
        at = tape.start + j*MIN
        events.append(Event("bar", at, at+MIN+rng.randint(100, 850)*MS, bar))
    return sorted(events, key=lambda e: e.received)


def source(process, seed, session, security):
    pins = declare(f"h1-v1/{process}/{seed}", price_basis="generated-raw-v1",
                   label_feed="h1-final-clock", eligibility_policy="all-prints-v1",
                   predictor_feed="h1-replay", serving_feed="h1-receipts",
                   predictor_adapter="h1-current-v2")
    return dict(session=session, security_id=security, **pins)


def acquire(pins, tape, rng):
    """Separate source schedule. A label-feed gap is not a predictor-feed gap."""
    start = tape.start
    begin, end = start+5*MIN, start+60*MIN
    fault = rng.randrange(100)
    cut = start + rng.randint(10, 54)*MIN
    windows = [(begin, end)]
    if fault < 2:
        windows = [(begin, cut)]
        if fault == 1:
            windows.append((cut+MIN, end))
    trades = [[p.at, str(p.price)] for p in tape.prints
              if any(a <= p.at < b for a, b in windows)]
    path = fake_path(pins, trades, windows)
    if fault == 1:
        path["gaps"] = [[cut, cut+MIN-1]]
    return path


@dataclass(frozen=True)
class Policy:
    watch: int
    delay: int
    another: bool
    bursts: tuple

    @classmethod
    def draw(cls, process, rng):
        watch = rng.choices((1, 2, 3), (74, 22, 4))[0]
        delay = rng.choices((0, 1, 3), (7, 2, 1))[0]
        another = process != "null" and rng.random() < .08
        bursts = tuple((rng.randint(80, 450), rng.random() < .35) for _ in range(2))
        return cls(watch, delay, another, bursts)


@dataclass(frozen=True)
class Diagnostic:
    number: int | None
    same_side: int | None
    ordinal: int
    repeat: bool | None
    skipped: bool | None
    age_ms: int
    lag_ms: int
    atr: int
    watermark: int


class History:
    """Track only observable transitions. Loss of order is sticky for counting."""
    def __init__(self):
        self.side = self.count = self.offset = 0
        self.by_side = Counter()
        self.starts, self.returns, self.flips = [], [], 0
        self.known = True

    def update(self, engine):
        self.known &= engine.history_known()
        if not self.known:
            return
        side, at = engine.side, engine.last.at
        if side and side != self.side:
            self.count += 1
            self.by_side[side] += 1
            self.flips += int(bool(self.side))
            self.starts.append(at)
            self.offset = 0
        elif side:
            self.offset += 1
        elif self.side:
            self.returns.append(at)
        self.side = side


def observe(start, atr, history, events, pins, policy, counts):
    """The fixed spacing leaves every burst before the next receipt."""
    engine = checked_engine(start, atr, history, pins)
    path = History()
    requests, diagnostics, visited = [], {}, set()
    end = start+60*MIN
    watermark = 0
    attempted_unknown = False
    for event in events:
        engine.receive(event)
        watermark += 1
        if event.kind != "trade" or event.at < start+5*MIN:
            continue
        path.update(engine)
        if not engine.side:
            continue
        index = path.count - policy.watch
        if not path.known:
            if attempted_unknown or engine.invalid or engine.ambiguous:
                continue
            attempted_unknown, index = True, 0
            counts["unknown_history_bursts"] += 1
        elif index == 0 and path.offset == policy.delay:
            counts["delayed_bursts" if policy.delay else "immediate_bursts"] += 1
        elif index == 1 and policy.another and path.offset == 0:
            counts["additional_bursts"] += 1
        else:
            continue
        delay, again = policy.bursts[index]
        for ms in ((delay, delay+300) if again else (delay,)):
            t = event.received + ms*MS
            uid = f"{pins['session']}/{pins['security_id']}/{t}"
            counts["attempts"] += 1
            state = engine.press(t, uid)
            if state.status != "ok" or state.vector is None:
                reason = state.status if state.status != "ok" else "missing_vector"
                counts["suppressed/"+reason] += 1
                continue
            last = engine.last
            requests.append(dict(**pins, request_id=uid, t_ns=t, cutoff_ns=end,
                                 side=state.side, entry=str(last.value[0]), atr=str(atr),
                                 features=current_features(engine, state, t)))
            number = path.count if state.history_known else None
            diagnostics[uid] = Diagnostic(
                number, path.by_side[state.side] if number else None, len(requests),
                number in visited if number else None,
                number > 1 and 1 not in visited if number else None,
                (t-last.at)//MS, (last.received-last.at)//MS, int(atr), watermark)
            visited.add(number)
    counts["accepted"] += len(requests)
    counts["no_press_days"] += int(not requests)
    return requests, diagnostics, path
