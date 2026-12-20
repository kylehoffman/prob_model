"""M5 probes. All observations and publication clocks are invented."""
from dataclasses import FrozenInstanceError, replace
from datetime import date, datetime, timezone
from decimal import Decimal as D
from math import log1p
from random import Random

import pytest

from prob_model.priority11.baseline import (LEGACY, NYSE, CheckedBaseline, checked_engine,
                                            publish, sessions, start_ns)
from prob_model.priority11.h1 import morning as h1
from prob_model.priority11.integration import replay
from prob_model.priority11.m3 import replay as m3
from prob_model.priority11.model.policy import producer
from prob_model.task2.core import Bar, Engine, Event
from prob_model.task2.inputs import MIN, S, prior
from prob_model.task2.volume import Baseline

DAY = date(2024, 12, 2)
DATES = tuple(date(2024, 11, d) for d in (8, 11, 12, 13, 14, 15, 18, 19, 20, 21, 22, 25, 26, 27, 29))
SOURCE = h1.volume_source("null", 42, "A")
PINS = h1.source("null", 42, str(DAY), "A")
TODAY = (164, 164, 164, 164, 164, 85, 172, 261, 352)


def daily(day, i, edits=None, source=SOURCE):
    start = start_ns(day)
    return publish(source, day, start+60*MIN+S,
                   ((start+j*MIN, (edits or {}).get(j, 10*(i+1)+j)) for j in range(60)))


def window(edits=None, source=SOURCE):
    return CheckedBaseline(DAY, tuple(daily(d, i, (edits or {}).get(i), source)
                                      for i, d in enumerate(DATES)))


def ready(history):
    start = start_ns(DAY)
    engine = checked_engine(start, D(4), history, PINS)
    for j, volume in enumerate(TODAY):
        ns = start+j*MIN
        engine.receive(Event("bar", ns, ns+MIN, Bar(D(101), D(99), D(100), volume)))
    at = start + 9*MIN
    engine.receive(Event("trade", at, at, (D(101),)))
    return engine, at


def test_stale_2025_template_rejected_before_2040_press():
    old = date(2025, 2, 4)
    bare = Baseline(old, {d: dict.fromkeys(range(60), 1000) for d in prior(old)})
    # The original Task 2 object still produces plausible numbers in 2040.
    start = start_ns(date(2040, 1, 3))
    engine = Engine(start, D(4), bare, current=True)
    for j in range(5):
        ns = start+j*MIN
        engine.receive(Event("bar", ns, ns+MIN, Bar(D(101), D(99), D(100), 1000)))
    t = start+5*MIN
    engine.receive(Event("trade", t, t, (D(101),)))
    assert engine.press(t, "stale").vector[4:7] == (log1p(1), log1p(1), 0)
    dated = replay.baseline(str(old), "A")
    for bad in (bare, dated, replay.baseline("2040-01-03", "B"),
                replay.baseline("2040-01-03", "A", covered=True)):
        with pytest.raises(ValueError, match="observation"):
            replay.morning("2040-01-03", "A", Random(1), bad,
                           on_press=lambda *_: pytest.fail("press reached"))
    with pytest.raises(ValueError, match="misdated"):
        replace(dated, anchor=date(2040, 1, 3))


def test_holiday_half_day_and_dst():
    assert window().dates == DATES  # omits Thanksgiving, keeps the Friday half day
    with pytest.raises(ValueError):
        sessions(date(2024, 11, 28), NYSE)
    day = date(2024, 3, 12)
    days = sessions(day, NYSE)
    assert date(2024, 2, 29) in days
    assert days[-2:] == (date(2024, 3, 8), date(2024, 3, 11))
    history = CheckedBaseline(day, tuple(daily(d, i) for i, d in enumerate(days)))
    for r, hour in zip(history.records[-2:], (14, 13), strict=True):
        utc = datetime.fromtimestamp(r.minutes[0][0] // S, timezone.utc)
        assert (utc.date(), utc.hour, utc.minute) == (r.day, hour, 30)
    assert history.values[8][-2:] == (148, 158)


def test_legacy_weekday_is_never_nyse_or_direct_draw():
    holiday = date(2040, 7, 4)
    with pytest.raises(ValueError):
        sessions(holiday, NYSE)
    fixture = replay.baseline(str(holiday), "A")
    assert fixture.source.calendar == LEGACY and fixture.anchor == holiday
    assert holiday == replay.baseline("2040-07-05", "A").dates[-1]
    req, _ = replay.morning(str(holiday), "A", Random(3), fixture)
    assert all(r["session"] == str(holiday) for r in req)
    with pytest.raises(ValueError, match="observation"):
        checked_engine(start_ns(holiday), D(4), fixture, h1.source("null", 42, str(holiday), "A"))
    draw = dict(session=str(holiday), security_id="A", **producer("draws-v1/expiry").pins())
    with pytest.raises(ValueError, match="direct draws"):
        checked_engine(start_ns(holiday), D(4), fixture, draw)


@pytest.mark.parametrize("field,value", [
    ("security", "B"), ("feed", "h1-receipts"), ("feed", "h1-final-clock"),
    ("price_basis", "split"), ("volume_basis", "split"), ("snapshot", "h1-v1/null/43"),
    ("calendar", LEGACY),
])
def test_source_swaps_in_one_record_or_whole_window(field, value):
    other = replace(SOURCE, **{field: value})
    history = window()
    with pytest.raises(ValueError, match="mixed source"):
        replace(history, records=(*history.records[:-1], daily(DATES[-1], 14, source=other)))
    days = sessions(DAY, other.calendar)
    wrong = CheckedBaseline(DAY, tuple(daily(d, i, source=other) for i, d in enumerate(days)))
    with pytest.raises(ValueError, match="observation"):
        ready(wrong)


def test_independent_clock_and_pins():
    h = window()
    with pytest.raises(ValueError, match="observation"):
        checked_engine(start_ns(DAY)+MIN, D(4), h, PINS)
    for update in (dict(security_id="B"), dict(session="2024-12-03"),
                   dict(predictor_feed="h1-final-clock"), dict(price_basis="adjusted")):
        with pytest.raises(ValueError):
            checked_engine(start_ns(DAY), D(4), h, dict(PINS, **update))


def test_m3_rolling_cache_swaps():
    day, past = next(m3.mornings([str(DAY)]))
    a, b = m3.NAMES[:2]
    _, original = m3.tape_for(day, past, a)
    assert original.dates == DATES
    past[DATES[0]][a] = past[DATES[0]][b]
    with pytest.raises(ValueError, match="mixed source"):
        m3.tape_for(day, past, a)
    past[DATES[0]][a] = past[DATES[1]][a]
    with pytest.raises(ValueError, match="misdated"):
        m3.tape_for(day, past, a)


def test_order_and_membership_before_any_dictionary_collapse():
    rows = window().records
    for bad in (rows[:-1], (*rows, rows[-1]), (rows[0], *rows[:-1]),
                (rows[1], rows[0], *rows[2:]), (*rows[:-1], daily(DAY, 0)),
                (*rows[:-1], daily(date(2024, 12, 3), 0)),
                (*rows[:-1], daily(date(2024, 11, 28), 0))):
        with pytest.raises(ValueError):
            CheckedBaseline(DAY, bad)
    r = rows[0]
    a, b, *rest = r.minutes
    for bad in (rest, [a, a, *rest], [b, a, *rest], [(a[0]+1, a[1]), b, *rest]):
        with pytest.raises(ValueError):
            publish(SOURCE, r.day, r.available_ns, bad)
    with pytest.raises(ValueError):
        publish(SOURCE, rows[1].day, rows[1].available_ns, r.minutes)


def test_availability_and_revisions():
    h = window()
    r = h.records[-1]

    def revise(at):
        revision = publish(SOURCE, r.day, at, r.minutes)
        return replace(h, records=(*h.records[:-1], revision))

    assert revise(start_ns(DAY)).evidence.digest != h.evidence.digest
    for bad in (r.minutes[-1][0], True, None, start_ns(DAY)+1, start_ns(DAY)+10*MIN,
                start_ns(date(2026, 5, 1))):
        with pytest.raises(ValueError):
            revise(bad)


def test_detached_immutable_evidence_and_changed_history():
    original = window()
    r = original.records[0]
    items = [list(point) for point in r.minutes]
    copy = publish(SOURCE, r.day, r.available_ns, items)
    items[0][1] = 500
    assert copy == r
    with pytest.raises(FrozenInstanceError):
        original.anchor = DATES[0]
    with pytest.raises(TypeError):
        original.values[0][0] = 500
    with pytest.raises(ValueError, match="changed source"):
        replace(r, minutes=tuple(map(tuple, items)))
    changed = publish(SOURCE, r.day, r.available_ns, items)
    revised = replace(original, records=(changed, *original.records[1:]))
    assert revised.evidence.digest != original.evidence.digest
    assert revised.totals[0] == original.totals[0]+490
    assert revised.values[0][0] == 500 and original.values[0][0] == 10
    with pytest.raises((ValueError, TypeError), match="init=False"):
        replace(revised, values=original.values)
    with pytest.raises((ValueError, TypeError), match="init=False"):
        replace(revised, totals=original.totals)
    # Even a change outside this press's inputs must have its own identity.
    distant = window({0: {59: 0}})
    assert original.evidence.digest != distant.evidence.digest
    assert original.at(dict(enumerate(TODAY)), 8) == distant.at(dict(enumerate(TODAY)), 8)


@pytest.mark.parametrize("bad", [True, -1, 1.0, 0.5, float("nan"), float("inf"), "1", 2**63])
def test_invalid_volumes(bad):
    with pytest.raises(ValueError):
        window({0: {7: bad}})
    with pytest.raises(ValueError):
        window().at({**dict(enumerate(TODAY)), 7: bad}, 8)


def test_hand_denominators_and_two_presses_without_io(monkeypatch):
    h = window()
    assert h.totals == tuple(range(60, 761, 50))
    assert sum(h.totals)/15 == 410
    assert [sum(col)/15 for col in h.values] == list(range(80, 140))
    engine, at = ready(h)
    monkeypatch.setattr("builtins.open", lambda *_a, **_k: pytest.fail("press file I/O"))
    monkeypatch.setattr("pathlib.Path.open", lambda *_a, **_k: pytest.fail("press file I/O"))
    monkeypatch.setattr("prob_model.priority11.baseline.sha256", lambda *_: pytest.fail("rehash"))
    # OR = 820/410, m-3:m = (85/85, 172/86, 261/87), m = 352/88.
    for delay in (0, S//4):
        state = engine.press(at+delay, str(delay))
        assert engine.baseline is h
        assert state.volume.opening == 2 and state.volume.minute == 4
        assert state.vector == (3060-delay/S, 1, .5, .25, log1p(2), log1p(4),
                                log1p(4)-log1p(2), 0)


@pytest.mark.parametrize("minute,missing", [
    (0, {"opening"}), (5, {"change"}), (6, {"change"}), (7, {"change"}),
    (8, {"minute", "change"}), (9, set()),
])
def test_missing_slot_is_local_and_never_a_zero(minute, missing):
    history = window({0: {minute: None}})
    engine, t = ready(history)
    state = engine.press(t, "missing")
    assert {k for k, reason in state.missing if reason == "missing_baseline"} == missing
    assert (state.vector is None) == bool(missing)
    assert state.volume.raw == 352
    zero = window({0: {minute: 0}})
    engine, t = ready(zero)
    known = engine.press(t, "quiet")
    assert known.vector is not None and zero.evidence.digest != history.evidence.digest
    if minute == 8:
        assert known.volume.minute == 352*15/(88*15-18)
    if minute == 0:
        assert known.volume.opening == 820*15/(410*15-10)


def test_nonpositive_denominators_and_current_zero():
    for slots, missing in [(range(5), {"opening"}), ([5], {"change"}), ([8], {"minute", "change"})]:
        h = window({i: dict.fromkeys(slots, 0) for i in range(15)})
        engine, t = ready(h)
        state = engine.press(t, "zero")
        assert state.vector is None
        assert {k for k, reason in state.missing if reason == "missing_baseline"} == missing
    current = dict(enumerate(TODAY))
    h = window()
    assert h.at({**current, 8: 0}, 8).minute == 0
    del current[8]
    assert h.at(current, 8).minute is None


def test_session_evidence_separate_from_common_policy():
    calendar, _ = replay.generate(2, covered=True)
    rows = [r for day in calendar.days for r in calendar.by_day[day]]
    assert len({r.policy.token for r in rows}) == 1
    assert len({r.baseline_evidence for r in rows}) == 16
    for r in rows:
        assert len(r.x) == 8
        assert r.baseline_evidence == replay.baseline(r.session, r.security, covered=True).evidence


def test_join_detects_copied_evidence():
    day = "2040-01-03"
    requests, path = replay.morning(day, "A", Random(3))
    paths = {("A", day): path}
    ready = {r["request_id"]: r["cutoff_ns"]+S for r in requests}
    good = replay.baseline(day, "A").evidence
    rows = replay.connect(requests, paths, ready, baselines=dict.fromkeys(ready, good))
    assert all(row.baseline_evidence is good for row in rows)
    for other in (None, good.digest, replay.baseline(day, "B").evidence,
                  replay.baseline("2040-01-04", "A").evidence):
        with pytest.raises(ValueError):
            replay.connect(requests, paths, ready, baselines=dict.fromkeys(ready, other))
    with pytest.raises(ValueError, match="unpaired"):
        replay.connect(requests, paths, ready, baselines={})
