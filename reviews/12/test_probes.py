"""Priority 12 review probes. Generated inputs only, no network, no credentials.

Each test pins one observed behaviour of the 11A-11C code. Tests named
``test_hazard_*`` pass on the reviewed code and document a behaviour the
review flags (see REPORT.md). They are minimal reproducible examples, not
proposed fixes. Run from the scanner root in the isolated 11C environment:

    PYTHONPATH=src:. "$py" -B -m pytest -q -p no:cacheprovider prob_model/reviews/12/test_probes.py
"""
from decimal import Decimal as D

import pytest

from prob_model.priority11.integration.replay import baseline
from prob_model.priority11.labels import label, label_batch, LabelConflictError
from prob_model.priority11.model.data import cutoff, vector
from prob_model.priority11.model.settings import header
from prob_model.task2.core import Bar, Engine, Event
from prob_model.task2.inputs import MIN, S

SESSION = "2025-02-04"
END = cutoff(SESSION)
T = END - 3240 * S  # 09:36 ET


def req(**changes):
    r = dict(request_id="r", session=SESSION, security_id="s", t_ns=T, cutoff_ns=END,
             side=1, entry="100", atr="1")  # R=0.15, target 100.225, stop 99.85
    r.update(changes)
    return r


def path(trades, **changes):
    p = dict(complete_to_cutoff=True, trades=trades)
    p.update(changes)
    return p


def outcome(r, p):
    result = label(r, p)
    return result["outcome"], result["reason"]


# --- Labeler: barriers, boundaries, ambiguity --------------------------------

@pytest.mark.parametrize("side,price,expected", [
    (1, "100.225", "target"), (1, "100.2249999999", "unresolved"), (1, "99.85", "stop"),
    (-1, "99.775", "target"), (-1, "100.15", "stop"), (-1, "99.7750000001", "unresolved"),
])
def test_sub_cent_barriers_are_exact(side, price, expected):
    assert outcome(req(side=side), path([[T + 1, price]]))[0] == expected


def test_press_and_cutoff_prints_are_outside_the_window():
    assert outcome(req(), path([[T, "90"], [T + 1, "100.3"]])) == ("target", None)
    assert outcome(req(), path([[END, "90"]])) == ("unresolved", None)


def test_pre_press_stop_and_post_press_recross():
    assert outcome(req(), path([[T - 5, "99"], [T + 1, "99.9"], [T + 2, "100.3"]]))[0] == "target"
    assert outcome(req(), path([[T + 1, "99.95"], [T + 2, "100.5"]]))[0] == "target"


def test_ties_never_price_sorted():
    tie = [[T + 1, "101"], [T + 1, "99"]]
    assert outcome(req(), path(tie)) == (None, "ambiguous_same_timestamp_order")
    # The reliable_seq mode cannot order bare pairs: list position is not a sequence.
    assert outcome(req(), path(tie, same_timestamp_order="reliable_seq"))[0] is None
    seq = [dict(ts_ns=T + 1, price="101", seq=2), dict(ts_ns=T + 1, price="99", seq=1)]
    assert outcome(req(), path(seq)) == ("stop", None)
    mixed = [dict(ts_ns=T + 1, price="101", seq=1), dict(ts_ns=T + 1, price="99")]
    assert outcome(req(), path(mixed))[0] is None


def test_gaps_partial_paths_and_boundaries():
    hit = [[T + 10, "101"]]
    assert outcome(req(), path(hit, gaps=[[T + 2, T + 3]]))[1] == "gap_before_resolution"
    assert outcome(req(), path(hit, gaps=[[T + 10, T + 30]]))[1] == "gap_before_resolution"
    assert outcome(req(), path(hit, gaps=[[T + 11, T + 30]]))[0] == "target"
    assert outcome(req(), path(hit, gaps=[[T - 100, T]]))[0] == "target"
    assert outcome(req(), path(hit, complete_to_cutoff=False))[0] == "target"
    assert outcome(req(), path([], complete_to_cutoff=False))[1] == "truncated_path"
    straddle = [dict(ts_lower_ns=T - 5, ts_upper_ns=T + 5, price="99"), [T + 10, "101"]]
    assert outcome(req(), path(straddle))[1] == "uncertain_boundary_timestamp"


def test_repeated_request_ids_in_batch():
    p = {("s", SESSION): dict(path([[T + 1, "101"]]), security_id="s", session=SESSION)}
    assert len(label_batch([req(), req()], p)) == 1
    with pytest.raises(LabelConflictError):
        label_batch([req(), req(t_ns=T + S)], p)


def test_hazard_empty_path_declared_complete_is_unresolved():
    """F1: the completeness flag alone creates a known 'unresolved' class."""
    assert label(req(), path([])) == dict(request_id="r", outcome="unresolved", reason=None,
                                          hit_ns=None)


def test_hazard_labeler_and_join_disagree_on_decimal_syntax():
    """Nit: 11B accepts exponent decimals that 11A's join rejects."""
    assert outcome(req(entry="1.00E2"), path([[T + 1, "101"]]))[0] == "target"


# --- Observer: causality, ties, retries, prior-press independence ------------

def engine(bars=7, skip=()):
    end = cutoff("2040-01-03")
    e = Engine(end - 60 * MIN, D(4), baseline(), current=True)
    for j in range(bars):
        if j not in skip:
            ns = e.start + j * MIN
            e.receive(Event("bar", ns, ns + MIN + S // 10, Bar(D("101"), D("99"), D("100"), 1000)))
    return e


def trade(e, at, *prices, received=None):
    e.receive(Event("trade", at, at if received is None else received,
                    tuple(D(p) for p in prices)))


def press_time(e):
    return e.start + 7 * MIN + 5 * S


def test_prior_press_does_not_change_a_later_press():
    a, b = engine(), engine()
    t = press_time(a)
    for e, first in ((a, True), (b, False)):
        trade(e, t - S // 2, "101.2")
        if first:
            e.press(t, "p1")
        trade(e, t + 3 * S, "100")
        trade(e, t + 9 * S, "101.3")
    assert a.press(t + 10 * S, "p2") == b.press(t + 10 * S, "p2")


def test_edge_equality_ties_and_restoration():
    e = engine(); t = press_time(e); trade(e, t - S // 2, "101")
    assert e.press(t, "x").side == 1  # E == H is long
    e = engine(); trade(e, t - S // 2, "101.2"); trade(e, t - S // 2, "100.5")
    assert e.press(t, "x").status == "ambiguous_price"
    e = engine(); trade(e, t - S // 2, "101.2"); trade(e, t - S // 2, "100.5")
    trade(e, t - S // 4, "101.3")
    s = e.press(t, "x")
    assert s.status == "ok" and not s.history_known


def test_gap_missing_bar_and_stale_fail_closed():
    e = engine(); t = press_time(e)
    trade(e, t - 3 * S, "101.2"); e.receive(Event("gap", t - 2 * S, t - 2 * S))
    trade(e, t - S // 2, "101.3")
    assert e.press(t, "x").status == "gap"
    e = engine(skip=(6,)); trade(e, t - S // 2, "101.2")
    s = e.press(t, "x")
    assert s.status == "ok" and s.vector is None and ("vwap", "incomplete") in s.missing
    e = engine(); trade(e, t - S - 1, "101.2")
    assert e.press(t, "x").status == "stale"


def test_hazard_engine_retry_cannot_detect_id_reuse_at_another_time():
    """F7: a reused ID at a later time returns None, same as an exact retry."""
    e = engine(); t = press_time(e); trade(e, t - S // 2, "101.2")
    assert e.press(t, "x").status == "ok"
    trade(e, t + S, "100")
    assert e.press(t + 2 * S, "x") is None


# --- Scorer boundary: order is checked by header only ------------------------

def test_hazard_permuted_or_strict_arm_vectors_pass_validation():
    """F6: vector() cannot tell a permuted or strict-arm row from the P11 order."""
    good = [3240, 1, 0.5, 0.17, 1.0986, 1.0986, 0.4055, 0.3]
    permuted = good[:4] + [good[5], good[4]] + good[6:]
    assert vector(header(), permuted) == tuple(permuted)
    strict_prefix = good[:7] + [2]  # strict State.vector[:8] puts the excursion count last
    assert vector(header(), strict_prefix) == tuple(strict_prefix)


def test_hazard_volume_baseline_carries_no_session_identity():
    """F5: the 11C replay normalizes 2040 sessions with a 2025 template undetected."""
    b = baseline()
    assert not any(hasattr(b, k) for k in ("day", "session", "anchor"))
