"""Generated observations only. No provider, real board, or saved model."""
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal
from random import Random

from prob_model.task2.core import Bar, Event
from prob_model.task2.inputs import MIN, S
from prob_model.priority11.baseline import (LEGACY, RAW, CheckedBaseline, Source, checked_engine,
                                            publish, sessions, start_ns)
from prob_model.priority11.labels import fake_path, label_batch
from prob_model.priority11.labels.oracle import oracle_label
from prob_model.priority11.model.fields import current_features
from prob_model.priority11.model.data import Calendar, REQUEST, cutoff, join
from prob_model.priority11.model.policy import declare
from prob_model.priority11.model.settings import SLOTS, header

BASIS = "fictional-raw-v1"


def policy(covered=False):
    return declare("scheduled-v1" if covered else "short-v1",
                   price_basis=BASIS, label_feed="fictional-clock-v1",
                   eligibility_policy="all-generated-v1", predictor_feed="11c-replay",
                   serving_feed="11c-receipts", predictor_adapter="11c-legacy-v2")


def connect(requests, paths, receipts, *, covered=False, baselines=None):
    """Check the configured source before labeling. Preserve its pins through the join."""
    expected = policy(covered)
    for r in requests:
        if r.keys() != REQUEST | expected.keys() or any(r[k] != v for k, v in expected.items()):
            raise ValueError("unexpected request fields or price basis")
    for key, p in paths.items():
        if (key != (p.get("security_id"), p.get("session")) or "basis" in p
                or p.get("price_basis") != BASIS):
            raise ValueError("wrong path identity or price basis")
    # 11B checks full request equality before collapsing transport retries.
    labels = label_batch(requests, paths)
    unique = {r["request_id"]: r for r in requests}
    if {(r["security_id"], r["session"]) for r in unique.values()} != set(paths):
        raise ValueError("missing or extra security-day path")
    # Exercise the ID join rather than depending on label output order.
    return join(header(), unique.values(), reversed(labels), available_ns=receipts,
                baselines=baselines)


def baseline(session, security, *, covered=False):
    """Isolated legacy normalizers. Fictional weekdays, never NYSE history."""
    anchor = date.fromisoformat(session)
    source = Source(security, "11c-replay", BASIS, RAW, LEGACY,
                    "scheduled-v1" if covered else "short-v1")
    records = []
    for day in sessions(anchor, LEGACY):
        start = start_ns(day)
        records.append(publish(source, day, start + 60*MIN + S,
                               ((start + j*MIN, 1000) for j in range(60))))
    return CheckedBaseline(anchor, tuple(records))


def morning(session, security, rng, history=None, *, on_press=None, covered=False):
    """Two synthetic presses on one path, separated by a return inside the OR."""
    requests, path, _ = _simulate(session, security, rng, history, on_press, covered)
    return requests, path


def _simulate(session, security, rng, history, on_press, covered):
    end = cutoff(session)
    start = end - 60*MIN
    atr = Decimal(rng.randint(2, 6))
    source = dict(session=session, security_id=security, **policy(covered))
    if history is None:
        history = baseline(session, security, covered=covered)
    engine = checked_engine(start, atr, history, source)
    mid = Decimal(rng.randint(40, 150))
    width = Decimal(rng.randint(25, 120))/100
    side = rng.choice([-1, 1])
    minute = rng.randrange(5, 60)
    for j in range(minute):
        ns = start + j*MIN
        close = mid + Decimal(rng.randint(-20, 20))/100
        bar = Bar(mid+width, mid-width, close, rng.randint(200, 4000))
        engine.receive(Event("bar", ns, ns+MIN+S//10, bar))
    t = start + minute*MIN + rng.randint(2, 30)*S
    trades = []
    requests = []

    def observe(at, value):
        trades.append([at, str(value)])
        engine.receive(Event("trade", at, at+S//10, (value,)))

    for i, press in enumerate((t, t+10*S)):
        if i:
            observe(t+4*S, mid)
        entry = mid + side*(width + Decimal(rng.randint(0, 40))/100)
        observe(press-S//4, entry)
        uid = f"{session}/{security}/{i}"
        state = (engine.press(press, uid) if on_press is None else
                 on_press(engine, press, uid, source["policy_token"]))
        if state.status != "ok" or state.vector is None or state.side != side:
            raise ValueError("incomplete generated observation")
        requests.append(dict(request_id=uid, **source, t_ns=press, cutoff_ns=end, side=state.side,
                             entry=str(engine.last.value[0]), atr=str(atr), features=current_features(engine, state, press)))
    # Only now generate the suffix. Neither the engine nor the scorer receives it.
    if covered:
        # Separate wiring fixture. A scheduled print every 30s from +1s,
        # plus independent minute fences through cutoff, even in silence.
        level = entry + rng.choice((-2, 0, 2))
        for at in range(press + S, end, 30*S):
            trades.append([at, str(level)])
        until = end
    else:
        # Original 11C random draws and tape. The final simulator tick
        # includes the whole +12s timestamp, with no evidence after it.
        price = entry
        for j in range(1, 13):
            price += Decimal(rng.randint(-42, 42))/100
            trades.append([press+j*S, str(price)])
        until = press + 12*S + 1
    fault = rng.randrange(60)
    if fault == 1:
        trades.extend([[press+1, str(entry+3)], [press+1, str(entry-3)]])
        trades.sort(key=lambda pair: pair[0])
    elif fault == 2:
        trades = trades[:3]
        until = press + 1
    windows = [(t, until)]
    if fault == 0:
        windows = [(t, press+1), (press+3, until)]
    path = fake_path(source, trades, windows)
    if fault == 0:
        path["gaps"] = [[press+1, press+2]]
    return requests, path, until


def generate(n=SLOTS, *, covered=False):
    rng = Random(1103)
    days, rows = [], []
    counts = Counter()
    ordinal = [Counter(), Counter()]
    day = date(2040, 1, 1)
    while len(days) < n:
        day += timedelta(days=1)
        if day.weekday() >= 5:
            continue
        session = day.isoformat()
        days.append(session)
        if len(days) % 23 == 0:
            counts["empty_slots"] += 1
            continue
        requests, paths, receipts, checks = [], {}, {}, {}
        baselines = {}
        for i in range(8):
            security = f"fictional-{i}"
            history = baseline(session, security, covered=covered)
            pair, path, until = _simulate(session, security, rng, history, None, covered)
            requests.extend(pair)
            paths[security, session] = path
            trades = path["trades"]
            ordered = all(a[0] < b[0] for a, b in zip(trades, trades[1:]))
            for req in pair:
                uid = req["request_id"]
                baselines[uid] = history.evidence
                receipts[uid] = req["cutoff_ns"] + S
                if "gaps" not in path and ordered:
                    # Simulator schedule, independent of the proof under test.
                    checks[uid] = oracle_label(req, path, observed_end=until)
        # An exact retransmission must never get an extra training vote.
        requests.append(requests[0].copy())
        counts["retries"] += 1
        joined = connect(requests, paths, receipts, covered=covered, baselines=baselines)
        if len(joined) != 16:
            raise AssertionError("lost or duplicate requests")
        rows.extend(joined)
        for r in joined:
            state = r.reason or header()["class_order"][r.y]
            counts[state] += 1
            ordinal[int(r.uid.split("/")[-1])][state] += 1
        # The independent oracle also checks hit timestamps, absent from model rows.
        from_labeler = label_batch([r for r in requests[:-1] if r["request_id"] in checks], paths)
        if {l["request_id"]: l for l in from_labeler} != checks:
            raise AssertionError("ordered path oracle disagreement")
        counts["oracle_checked"] += len(checks)
    return Calendar(days, rows), dict(counts, first=dict(ordinal[0]), second=dict(ordinal[1]))
