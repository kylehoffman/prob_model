"""Generated-only checks for the M3 projection, optimization and decision."""
from dataclasses import replace
from itertools import product
from math import log

import numpy as np
import pytest

from prob_model.priority11.h1.morning import Diagnostic, source
from prob_model.priority11.labels import fake_path
from prob_model.priority11.model.fields import Features
from prob_model.priority11.model.data import Calendar, Row, cutoff
from prob_model.priority11.model.policy import verify_source
from .analysis import coverage, member, verdict
from .bounds import MODES, differences, groups, outer, sensitivity, stress, tipping, unscored
from .evidence import Case, Evidence, join_pairs, read, shared_orders
from .generator import hard_later, tied_paths
from .replay import Pair, Press, Suppressed

DAY = "2031-01-02"
END = cutoff(DAY)
T = END - 100
PINS = source("null", 901, DAY, "s")
REQ = dict(**PINS, request_id="x", entry="100", side=1, atr="1", t_ns=T, cutoff_ns=END)
DIAG = Diagnostic(2, 1, 1, False, True, 120, 100, 1, 2)


def pair(i, side=1):
    r = Press(str(i), DAY if i < 3 else "2031-01-03", "a" if i < 2 else "b",
              T, END, "100", "1", Features(1e-7, side, 1., 1., 1., 1., 0., 1.), DIAG, verify_source(PINS))
    p = [(.7,.2,.1), (.15,.5,.35), (.32,.33,.35), (.1,.1,.8)][i]
    return Pair(r, p, (.4,.4,.2))


def obs(i, allowed, y=None):
    return Evidence(str(i), y, "missing" if y is None else None,
                    T+1 if y in (0, 1) else None, allowed, False, allowed)


def brute(delta, masks, keys):
    """Enumerate every row assignment, explicitly rebuilding nonempty groups."""
    answer = {}
    for metric, col in (("resolved", 2), ("nll", 0)):
        values = []
        for labels in product(*masks):
            buckets = {}
            for i, c in enumerate(labels):
                if col == 2 and c == "U":
                    continue
                buckets.setdefault(keys[i], []).append(delta[i, "TSU".index(c), col])
            if buckets:
                values.append(sum(sum(v)/len(v) for v in buckets.values())/len(buckets))
        answer[metric] = [min(values), max(values)] if values else [None, None]
    return answer


@pytest.mark.parametrize("mode", MODES)
def test_enumeration(mode):
    cases = [Case(pair(i), obs(i, "TSU")) for i in range(4)]
    keys = groups([c.press for c in cases], mode)
    delta = differences(cases)
    options = ("T", "S", "U", "TS", "TU", "SU", "TSU")
    for masks in product(options, repeat=4):
        expected = brute(delta, masks, keys)
        actual = outer(delta, masks, keys)
        for k, v in expected.items():
            if v[0] is None:
                assert actual[k] == [None, None]
            else:
                np.testing.assert_allclose(actual[k], v, atol=1e-14)


def test_no_missing_or_resolved():
    cases = [Case(pair(i), obs(i, k, i)) for i, k in enumerate("TSU")]
    table, tip = sensitivity(cases)
    assert tip["unknown"] == 0 and tip["W"] == 2
    for item in table.values():
        for k, (lo, hi) in item["outer"].items():
            assert lo == hi == pytest.approx(item["stress"]["U"][k])
    for empty in ([], cases[2:]):
        table, tip = sensitivity(empty)
        assert table["event"]["outer"]["resolved"] == [None, None]
        assert tip["W"] == 0 and tip["sign"]["add"] is None
        assert unscored(tip, 2) == [[None, None]]*3
        if not empty:
            assert table["ticker_day"]["outer"]["nll"] == [None, None]


def test_tipping_and_forced_unknowns():
    evidence = [obs(0, "T", 0), obs(1, "TS"), obs(2, "T"), obs(3, "U")]
    delta = np.zeros((4, 3, 4))
    delta[:, :2, 2] = [[-.21, 1], [-1, .20], [.05, 1], [2, 3]]
    tip = tipping(delta, evidence)
    assert tip["floor"]["add"] == 1 and tip["sign"]["add"] == 2
    assert tip["sign"]["fraction_capable"] == 1
    assert tip["sign"]["fraction_unknown"] == pytest.approx(2/3)
    assert unscored(tip, 2)[0] == [None, None]
    assert unscored(tip, 2)[2] == pytest.approx([.105, .0975])
    allowed = [e.feasible for e in evidence]
    u = stress(delta, allowed, [0, 0, 0, 1], "U")
    assert u["excluded"] == 1 and u["resolved_n"] == 2
    assert u["resolved"] == pytest.approx(-.08)
    assert tipping(delta, [obs(0, "S", 1), *evidence[1:]])["sign"]["add"] == 0


def test_all_unknown_not_unresolved():
    cases = [Case(pair(i), obs(i, k)) for i, k in enumerate(["TS", "TSU", "T"])]
    out, tip = sensitivity(cases)
    assert tip["W"] == 0 and tip["unknown"] == 3
    assert out["event"]["outer"]["resolved"][0] < out["event"]["outer"]["resolved"][1]
    assert coverage(cases, [], "event") == dict(paired=1, known=0, resolved=None)
    assert coverage([], [], "event") == dict(paired=None, known=None, resolved=None)
    with pytest.raises(ValueError):
        obs(1, "")
    with pytest.raises(ValueError):
        obs(0, "TU", 0)


def test_stale_and_history_denominators():
    press = pair(0).press
    stale = Suppressed("z", press.key, 2, 2, "stale")
    cases = [Case(pair(i), obs(i, "T", 0)) for i in (0, 2)]
    assert coverage(cases, [stale], "ticker_day")["paired"] == .75
    assert coverage(cases, [stale], "event")["paired"] == pytest.approx(2/3)
    assert not hasattr(stale, "locked") and not hasattr(stale, "baseline")
    assert member("unknown", None, 1) and not member("first_key_later", None, 1)
    assert member("first_key_later", 3, 1) and not member("first_key_later", 2, 2)


def test_id_failure_and_official_exclusion():
    pairs = [pair(0), pair(1)]
    with pytest.raises(ValueError):
        join_pairs(pairs, {"0": obs(0, "TS")})
    with pytest.raises(ValueError):
        join_pairs(pairs, {"0": obs(1, "TS"), "1": obs(0, "TS")})
    result = join_pairs(pairs, {"1": obs(1, "U", 2), "0": obs(0, "TS")})
    assert result[0].evidence.y is None and result[1].evidence.y == 2
    rows = [Row(c.press.uid, DAY, "a", T, END, c.press.x,
                c.evidence.y, c.evidence.reason, END+1, c.press.policy) for c in result]
    block = Calendar([DAY], rows).block(range(1))
    assert block.rows == (rows[1],) and block.exclusions == {"unknown/missing": 1}


def single(path):
    return read([REQ], path)[0]["x"]


def test_prepress_attribution_and_segment_permutations():
    path = fake_path(PINS, [], [(T-20, T-5), (T, T+10), (T+30, END)])
    expected = single(path)
    assert expected.reason == "incomplete_coverage" and expected.feasible == "TSU"
    segments = path["coverage"]["segments"]
    segments[0]["query"] = "bad"
    segments[2]["clock"] = []
    for _ in range(2):
        result, issues = read([REQ], path)
        assert result["x"] == expected and "query_mismatch" in issues
        assert "missing_source_clock" in issues
        segments.reverse()


def test_verified_hit_gap_silence_and_uncertain_time():
    window = [(T+1, END)]
    assert single(fake_path(PINS, [], window)).y == 2
    before = fake_path(PINS, [[T+3, "101"]], [(T+1, T+4)])
    before["gaps"] = [[T+4, T+8]]
    assert single(before).hit == T+3 and single(before).feasible == "T"
    after = fake_path(PINS, [[T+9, "101"]], [(T+1, T+4), (T+9, END)])
    after["gaps"] = [[T+4, T+8]]
    assert single(after).feasible == "TS" and single(after).y is None
    assert single(after).h2_feasible == "TSU"
    after["coverage"]["segments"].reverse()
    assert single(after).reason == "gap_before_resolution"
    uncertain = dict(ts_lower_ns=T+2, ts_upper_ns=T+3, price="99")
    fixed = single(fake_path(PINS, [uncertain], window))
    assert fixed.feasible == "S" and fixed.y is None
    boundary = dict(uncertain, ts_lower_ns=T)
    assert single(fake_path(PINS, [boundary], window)).feasible == "SU"


def test_shared_ties_and_reliable_order():
    other = dict(REQ, request_id="other", side=-1)
    raw, orders, preferences = tied_paths(PINS, [], (T, END), [REQ, other])
    assert all(e.feasible == "TS" and e.y is None for e in raw.values())
    assert preferences == {"target_first": None, "stop_first": None}
    assert [e.y for e in orders["low_first"].values()] == [1, 0]
    assert [e.y for e in orders["high_first"].values()] == [0, 1]
    same = dict(other, side=1)
    _, orders, preferences = tied_paths(PINS, [], (T, END), [REQ, same])
    assert preferences["target_first"] == orders["high_first"]
    with pytest.raises(ValueError):
        shared_orders(orders["low_first"], [orders["high_first"]])


def test_planted_selection_and_veto_even_at_perfect_coverage():
    p = pair(0)
    assert hard_later([p], {"0": obs(0, "S", 1)})
    assert not hard_later([p], {"0": obs(0, "T", 0)})
    first = replace(p, press=replace(p.press, diag=replace(DIAG, number=1)))
    assert not hard_later([first], {"0": obs(0, "S", 1)})
    cases = [Case(p, obs(0, "T", 0)), Case(pair(1), obs(1, "TSU"))]
    bounds, tip = sensitivity(cases)
    assert tip["observed"] == pytest.approx(log(.5/(.7/.9)))
    for name in ("all", "later"):
        result = verdict(name, {"guard": {"status": "clear"}}, {"paired": 1, "known": 1},
                         bounds["ticker_day"]["outer"])
        assert result["status"] == "hold" and not result["outer_benefit"]


def test_stored_replay_and_decision():
    """Guard the offline return against a changed H1 lock or a missed reversal."""
    import json
    from .run import ROOT, compare, regression

    def saved(name):
        return json.loads((ROOT / "results" / f"{name}.json").read_text())

    arms = {k: saved(k) for k in ("independent", "random10", "selective")}
    regression(arms["independent"], saved("lock"))
    truth = saved("complete")
    result = compare(arms, truth)
    assert result == saved("comparison")
    assert all(result["exposed"].values())
    for name in ("later", "first_key_later"):
        observed = arms["selective"]["slices"][name]
        assert observed["scores"]["ticker_day"]["guard"]["directional"]
        assert truth["slices"][name]["scores"]["ticker_day"]["guard"]["harm"]
        assert 0 < observed["tipping"]["sign"]["fraction_unknown"] < 1
        assert observed["decision"]["status"] == "hold"
    for arm in [*arms.values(), truth, saved("tie")]:
        for row in arm["slices"].values():
            known = row["scores"]["ticker_day"]["support"]["known"]
            assert known + sum(row["unknown"].values()) == row["paired"]
            assert row["paired"] + sum(row["suppressed"].values()) == row["attempts"]


def test_coherent_results_stay_inside_tie_envelope():
    import json
    from .run import ROOT

    def slices(name):
        return json.loads((ROOT / "results" / f"{name}.json").read_text())["slices"]

    bounds = slices("tie")
    for arm in ("target_first", "stop_first", "low_first", "high_first"):
        for name, row in slices(arm).items():
            for mode in MODES:
                for k, (lo, hi) in bounds[name]["sensitivity"][mode]["outer"].items():
                    b = row["scores"][mode]["bands"].get(k)
                    if b:
                        assert lo-1e-12 <= b["delta"] <= hi+1e-12
                    else:
                        assert lo is hi is None
