"""Generated paths only. Constructed score tests do not call fit or replay."""
from collections import Counter
from dataclasses import replace
from datetime import date
from decimal import Decimal as D
from itertools import product
from math import log
from random import Random

import numpy as np
import pytest

from prob_model.priority11.baseline import CheckedBaseline
from prob_model.priority11.labels import fake_path, label
from prob_model.priority11.model.data import Row, cutoff
from prob_model.priority11.model.maths import paired
from prob_model.priority11.model.settings import FIELDS
from prob_model.task2.core import Event
from prob_model.task2.inputs import MIN, S, prior
from .analysis import REQUIRED, contrast, decision, groups
from .morning import (MS, Policy, Print, Tape, acquire, bars, generate_tape,
                      observe, receipts, source, volumes)

DAY = date(2031, 1, 2)
PINS = source("null", 901, str(DAY), "toy")
END = cutoff(str(DAY))
START = END - 60*MIN
OPEN = START + 5*MIN
WATCH = Policy(1, 0, False, ((90, False), (90, False)))


def histories(process="null"):
    return tuple(volumes(process, 901, d, "toy") for d in prior(DAY))


def sample():
    prices = [100, 101, 99, 100, 100, 100, 100, 100, 100, 100,
              101, 102, 100, 101, 99, 98]
    prints = tuple(Print(START+(2+30*i)*S, D(p), 500) for i, p in enumerate(prices))
    return Tape(START, D(2), prints, {})


def observe_toy(policy=WATCH, tape=None, events=None, counts=None):
    tape = tape or sample()
    return observe(START, tape.atr, CheckedBaseline(DAY, histories()),
                   receipts(tape, Random(901)) if events is None else events,
                   PINS, policy, Counter() if counts is None else counts)


def test_dated_coherent_path_and_policy_independence():
    for process in ("null", "signal", "harm"):
        history = histories(process)
        today = volumes(process, 901, DAY, "toy")
        with pytest.raises(ValueError, match="misdated"):
            CheckedBaseline(DAY, (*history[1:], today))

        def make():
            return generate_tape(process, 901, DAY, "toy", CheckedBaseline(DAY, history), today)
        tape = make()
        for j, first, bar in bars(tape):
            p, q = tape.prints[2*j:2*j+2]
            assert first == p.price and bar.close == q.price
            assert bar.volume == p.size+q.size == today.minutes[j][1]
            assert bar.high == max(first, q.price) and bar.low == min(first, q.price) > 0
        original = acquire(PINS, tape, Random(902))
        for policy in (WATCH, replace(WATCH, watch=100), replace(WATCH, delay=1),
                       replace(WATCH, another=True, bursts=((80, True), (120, True)))):
            observe_toy(policy, tape)
            assert tape == make()
            assert acquire(PINS, tape, Random(902)) == original


def test_rearm_flip_skip_repeat_and_delay():
    policy = Policy(2, 0, True, ((80, True), (80, False)))
    events = [replace(e, received=e.at+100*MS) if e.kind == "trade" else e
              for e in receipts(sample(), Random(901))]
    req, info, path = observe_toy(policy, events=events)
    assert path.count == 3 and path.flips == len(path.returns) == 1
    assert [(d.number, d.same_side, d.ordinal, d.repeat, d.skipped)
            for d in info.values()] == [(2, 2, 1, False, True), (2, 2, 2, True, True),
                                        (3, 1, 3, False, True)]
    assert [r["side"] for r in req] == [1, 1, -1]
    assert all(len(r["features"]) == len(FIELDS) == 8 for r in req)
    assert observe_toy(replace(WATCH, delay=1))[0][0]["entry"] == "102"
    assert not observe_toy(replace(WATCH, watch=4))[0]


def test_frozen_before_future_change_and_revision():
    tape = sample()
    req, info, _ = observe_toy(tape=tape)
    assert len(req) == 1
    frozen = req[0]
    changed = replace(tape, prints=tuple(replace(p, price=D(77), size=42)
                                        if p.at > frozen["t_ns"] else p for p in tape.prints))
    events = receipts(changed, Random(901))
    revision = replace(next(e for e in events if e.kind == "bar"),
                       received=frozen["t_ns"]+S, value=list(bars(changed))[-1][2])
    later, later_info, _ = observe_toy(replace(WATCH, another=True),
                                     events=sorted([revision, *events], key=lambda e: e.received))
    assert later[0] == frozen and later_info[frozen["request_id"]] == next(iter(info.values()))
    assert label(frozen, acquire(PINS, tape, Random(902)))["outcome"] == "target"
    assert label(frozen, acquire(PINS, changed, Random(902)))["outcome"] == "stop"


def test_cross_zone_tie_recovers_only_current_state():
    events = receipts(sample(), Random(901))
    i = next(i for i, e in enumerate(events) if e.kind == "trade" and e.at >= OPEN)
    events[i] = replace(events[i], value=(D(101), D(100)))
    req, info, _ = observe_toy(events=events)
    d = next(iter(info.values()))
    assert len(req) == 1 and req[0]["entry"] == "102"
    assert d.number is d.repeat is d.skipped is d.same_side is None
    assert "unknown" in set(groups(Row("u", "", "", 0, 0, tuple(req[0]["features"][k] for k in FIELDS),
                                       0, None, 1), d))


def test_stale_and_invalid_suppressed():
    events = receipts(sample(), Random(901))
    counts = Counter()
    lagged = [replace(e, received=e.at+650*MS) if e.kind == "trade" else e for e in events]
    assert not observe_toy(replace(WATCH, bursts=((450, False),)), events=lagged, counts=counts)[0]
    assert counts["suppressed/stale"] == 1
    gap = Event("gap", OPEN+S, OPEN+S)
    assert not observe_toy(events=sorted([gap, *events], key=lambda e: e.received))[0]


def test_independent_silence_outages_and_ties():
    req = observe_toy()[0][0]
    t = req["t_ns"]
    def result(trades, until=END, gap=None):
        path = fake_path(PINS, trades, [(OPEN, until)])
        if gap is not None:
            path["gaps"] = [[gap, gap]]
        return label(req, path)

    # E=101, R=.30. The pre-key hit, exact key and cutoff never resolve it.
    assert result([[t-1, "99"], [t, "99"], [END, "102"]])["outcome"] == "unresolved"
    assert result([], END-1)["reason"] == "incomplete_coverage"
    hit = [[t+2, "101.45"]]
    assert result(hit, t+2)["outcome"] is None
    assert result(hit, t+3) == result(hit, gap=t+3) == result(hit)
    assert result(hit, gap=t+2)["reason"] == "gap_before_resolution"
    assert result(hit+[[t+2, "100.70"]])["reason"] == "ambiguous_same_timestamp_order"
    assert result([[t+2, "100.70"]])["outcome"] == "stop"


def test_null_lattice_reflection_for_each_horizon():
    for n in range(7):
        counts = Counter()
        for signs in product((-1, 1), repeat=n):
            x = 0
            for i, sign in enumerate(signs):
                x += 120*sign
                if x >= 225 or x <= -150:
                    counts[i, x > 0] += 1
                    break
            else:
                counts["U"] += 1
        assert counts["U"]/2**n == 2**(-(n//2))
        assert all(counts[i, True] == counts[i, False] for i in range(n))


def constructed(kind, days=480, pooled=False):
    # Fixed variation gives a nondegenerate cluster interval without model fitting.
    rows, p, index = [], [], []
    for day in range(days):
        variation = (1, 2, -2, -1, 2, 0, -2, 1, -1, -2, 2, 0)[day//40] * .001
        for j in range(15 if pooled else 3):
            y = j % 3
            rows.append(Row(f"{day}/{j}", str(day), str(j), 0, 0, (), y, None, 0))
            index.append(day)
            expiry = (.68 if y == 2 else .12) + variation
            q = .5
            if kind == "harm":
                correct = (.17 if j < 3 else .91) + variation
                q = correct if y == 0 else 1-correct
            p.append([(1-expiry)*q, (1-expiry)*(1-q), expiry])
    base = np.tile([.375, .375, .25], (len(rows), 1))
    return contrast(rows, np.array(index), dict(baseline=base, locked=np.array(p)), pooled)


def test_harm_overrides_pooled_gain():
    pooled, later = constructed("harm", pooled=True), constructed("harm")
    assert pooled["locked"]["guard"]["primary"]
    assert pooled["locked"]["bands"]["nll"]["delta"] < 0
    assert later["locked"]["guard"]["status"] == "harm"
    mock = {k: dict(pooled, mass=.2) for k in [*REQUIRED, "all"]}
    mock.update(later=later, unknown={"support": {"known": 0}})
    assert decision(mock)["status"] == "harm"


def test_inadequate_support_is_inconclusive():
    assert constructed("harm", 12)["locked"]["guard"]["status"] == "inconclusive"


def test_expiry_alone_never_passes():
    result = constructed("expiry", pooled=True)["locked"]
    assert result["bands"]["expiry"]["delta"] < 0 and result["bands"]["nll"]["delta"] < 0
    assert result["resolved"] == pytest.approx(log(2))
    assert not result["guard"]["directional"] and not result["guard"]["primary"]


def test_matched_bands_against_pipeline_with_mixed_days_and_empty_slots():
    from types import SimpleNamespace

    # On date 0 security a has one T, one S and one U. The U cannot dilute
    # its resolved vote. Leave most of the 480 slots completely empty.
    days = tuple(map(str, range(480)))
    index = np.array([0, 0, 0, 0, 156, 445])
    y = np.array([0, 1, 2, 1, 0, 1])
    rows = [Row(str(i), days[day], "b" if i == 3 else "a", 0, 0, (), int(y[i]), None, 0)
            for i, day in enumerate(index)]
    block = SimpleNamespace(days=days, rows=rows, y=y)
    baseline = np.tile([.4, .4, .2], (6, 1))
    candidate = np.tile([.6, .25, .15], (6, 1))
    actual = contrast(rows, index, dict(baseline=baseline, locked=candidate))["locked"]
    for key, expected in paired(block, candidate, baseline).items():
        assert actual["bands"][key]["delta"] == pytest.approx(expected["delta"])
        assert actual["bands"][key]["widths"] == pytest.approx(expected["widths"])
    assert actual["resolved"] != pytest.approx(actual["inherited"])


def test_simulated_silence_has_independent_fences():
    req = observe_toy()[0][0]
    silent = replace(sample(), prints=sample().prints[:11])
    path = acquire(PINS, silent, Random(902))
    assert path["trades"][-1][0] < req["t_ns"]
    assert label(req, path)["outcome"] == "unresolved"
    path["coverage"]["segments"][0]["clock"].pop()
    assert label(req, path)["outcome"] is None
