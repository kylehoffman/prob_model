"""Deterministic and seeded randomized tests for Priority 11B labeler."""

from __future__ import annotations

import copy
import datetime as dt
import json
import random
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from prob_model.priority11.labels import (
    LabelConflictError,
    label,
    label_batch,
    label_with_diagnostics,
    fake_path,
)
from prob_model.priority11.labels.oracle import oracle_label

ET = ZoneInfo("America/New_York")
S_NS = 10**9
EXAMPLE_PATH = Path(__file__).resolve().parents[2] / "example.json"


def _session_ns(session: str, hour: int, minute: int, second: int = 0) -> int:
    day = dt.date.fromisoformat(session)
    return int(dt.datetime(day.year, day.month, day.day, hour, minute, second, tzinfo=ET).timestamp()) * S_NS


def _make_req(
    request_id: str = "req-1",
    session: str = "2025-02-04",
    security_id: str = "fictional-01",
    t_ns: int | None = None,
    cutoff_ns: int | None = None,
    side: int = 1,
    entry: str = "100.00",
    atr: str = "4.00",
    **extra,
) -> dict:
    if t_ns is None:
        t_ns = _session_ns(session, 9, 36)
    if cutoff_ns is None:
        cutoff_ns = _session_ns(session, 10, 30)
    req = {
        "request_id": request_id,
        "session": session,
        "security_id": security_id,
        "t_ns": t_ns,
        "cutoff_ns": cutoff_ns,
        "side": side,
        "entry": entry,
        "atr": atr,
    }
    req.update(price_basis="raw", label_feed="fixture", eligibility_policy="eligible",
               snapshot_id="label-tests")
    req.update(extra)
    return req


def _observed(req, path):
    # These original unit cases model a scheduled full-window source.
    start = _session_ns(req["session"], 9, 35)
    return {**path, **fake_path(req, path["trades"], [(start, req["cutoff_ns"])])}


def test_shared_example_exact_and_request_immutable():
    data = json.loads(EXAMPLE_PATH.read_text())
    assert label(data["request"], data["path"])["reason"] == "missing_coverage"
    req = _make_req(**data["request"])
    t = req["t_ns"]
    path = fake_path(req, data["path"]["trades"], [(t, t+4*S_NS)])
    req_before = copy.deepcopy(req)
    path_before = copy.deepcopy(path)

    result = label(req, path)
    assert result == data["expected_label"]
    assert tuple(result.keys()) == ("request_id", "outcome", "reason", "hit_ns")
    assert req == req_before
    assert path == path_before


def test_long_and_short_symmetry_equality_and_jumps():
    # Entry 100.00, ATR 4.00 -> R = 0.60, +1.5R = 0.90, -1R = -0.60
    t = _session_ns("2025-02-04", 9, 36)

    # Long exact target
    req_l = _make_req("l-eq-t", t_ns=t, side=1, entry="100.00", atr="4.00")
    out_l = label(req_l, _observed(req_l, {"trades": [[t + S_NS, "100.90"]]}))
    assert out_l == {"request_id": "l-eq-t", "outcome": "target", "reason": None, "hit_ns": t + S_NS}

    # Short exact target (mirrored)
    req_s = _make_req("s-eq-t", t_ns=t, side=-1, entry="100.00", atr="4.00")
    out_s = label(req_s, _observed(req_s, {"trades": [[t + S_NS, "99.10"]]}))
    assert out_s == {"request_id": "s-eq-t", "outcome": "target", "reason": None, "hit_ns": t + S_NS}

    # Long exact stop
    out_ls = label(req_l, _observed(req_l, {"trades": [[t + 2 * S_NS, "99.40"]]}))
    assert out_ls == {"request_id": "l-eq-t", "outcome": "stop", "reason": None, "hit_ns": t + 2 * S_NS}

    # Short exact stop
    out_ss = label(req_s, _observed(req_s, {"trades": [[t + 2 * S_NS, "100.60"]]}))
    assert out_ss == {"request_id": "s-eq-t", "outcome": "stop", "reason": None, "hit_ns": t + 2 * S_NS}

    # Jump past barrier counts as hit
    out_lj = label(req_l, _observed(req_l, {"trades": [[t + S_NS, "105.00"]]}))
    assert out_lj["outcome"] == "target"
    out_sj = label(req_s, _observed(req_s, {"trades": [[t + S_NS, "90.00"]]}))
    assert out_sj["outcome"] == "target"


def test_no_cent_rounding_exact_arithmetic():
    # Entry 10.00, ATR 1.01 -> R = 0.1515, target = 10 + 1.5*0.1515 = 10.22725
    t = _session_ns("2025-02-04", 9, 36)
    req = _make_req("exact-subcent", t_ns=t, side=1, entry="10.00", atr="1.01")

    # 10.22724 is strictly below 10.22725 (even though rounded to cents both are 10.23)
    res_miss = label(req, _observed(req, {"trades": [[t + S_NS, "10.22724"]]}))
    assert res_miss["outcome"] == "unresolved"

    # 10.22725 hits target exactly
    res_hit = label(req, _observed(req, {"trades": [[t + S_NS, "10.22725"]]}))
    assert res_hit == {
        "request_id": "exact-subcent",
        "outcome": "target",
        "reason": None,
        "hit_ns": t + S_NS,
    }


def test_recross_prepress_and_cutoff():
    t = _session_ns("2025-02-04", 9, 36)
    cutoff = _session_ns("2025-02-04", 10, 30)
    req = _make_req("bounds", t_ns=t, cutoff_ns=cutoff, side=1, entry="100.00", atr="4.00")

    path = {
        "trades": [
            [t - 5 * S_NS, "90.00"],  # pre-press stop
            [t, "120.00"],  # exact press timestamp excluded
            [t + S_NS, "99.90"],  # recross below entry does NOT cancel bracket
            [cutoff, "110.00"],  # exact cutoff excluded
        ],
    }
    assert label(req, _observed(req, path)) == {
        "request_id": "bounds",
        "outcome": "unresolved",
        "reason": None,
        "hit_ns": None,
    }

    # One nanosecond before cutoff IS included
    path["trades"].append([cutoff - 1, "100.90"])
    assert label(req, _observed(req, path)) == {
        "request_id": "bounds",
        "outcome": "target",
        "reason": None,
        "hit_ns": cutoff - 1,
    }


def test_dst_summer_session_bounds():
    session = "2025-07-08"  # EDT (UTC-4)
    t = _session_ns(session, 9, 35)
    cutoff = _session_ns(session, 10, 30)
    req = _make_req("dst-1", session=session, t_ns=t, cutoff_ns=cutoff, side=-1, entry="50.00", atr="2.00")
    # R=0.30, target=49.55, stop=50.30
    out = label(req, _observed(req, {"trades": [[t + 10 * S_NS, "49.55"]]}))
    assert out == {"request_id": "dst-1", "outcome": "target", "reason": None, "hit_ns": t + 10 * S_NS}


def test_same_timestamp_order_reliable_and_unreliable():
    t = _session_ns("2025-02-04", 9, 36)
    ts = t + 2 * S_NS
    req = _make_req("tie", t_ns=t, side=1, entry="100.00", atr="4.00")

    # No seq -> ambiguous, must NOT sort by price
    p1 = {"trades": [[ts, "100.90"], [ts, "99.40"]]}
    p2 = {"trades": [[ts, "99.40"], [ts, "100.90"]]}
    d1 = label_with_diagnostics(req, _observed(req, p1))
    d2 = label_with_diagnostics(req, _observed(req, p2))
    assert d1["outcome"] is None and d1["reason"] == "ambiguous_same_timestamp_order"
    assert d1["hit_ns"] is None and d1["feasible_outcomes"] == ["target", "stop"]
    assert d1 == d2

    # Reliable distinct seq resolves target first
    p_seq_t = {
        "trades": [
            {"ts_ns": ts, "price": "99.40", "seq": 2},
            {"ts_ns": ts, "price": "100.90", "seq": 1},
        ],
    }
    assert label(req, _observed(req, p_seq_t)) == {"request_id": "tie", "outcome": "target", "reason": None, "hit_ns": ts}

    # Explicit order_reliable=False overrides seq
    p_unrel = {
        "trades": [
            {"ts_ns": ts, "price": "99.40", "seq": 2, "order_reliable": False},
            {"ts_ns": ts, "price": "100.90", "seq": 1, "order_reliable": False},
        ],
    }
    assert label(req, _observed(req, p_unrel))["outcome"] is None

    # Same barrier type on tied timestamp without seq IS unambiguous
    p_same = {"trades": [[ts, "100.90"], [ts, "101.50"]]}
    assert label(req, _observed(req, p_same)) == {"request_id": "tie", "outcome": "target", "reason": None, "hit_ns": ts}


def test_gaps_truncation_eligibility_and_uncertain_boundary():
    t = _session_ns("2025-02-04", 9, 36)
    req = _make_req("gap", t_ns=t, side=1, entry="100.00", atr="4.00")

    # Hit strictly before later gap remains KNOWN
    p_after = {
        "complete_to_cutoff": False,
        "gaps": [{"start_ns": t + 5 * S_NS, "end_ns": t + 10 * S_NS}],
        "trades": [[t + 2 * S_NS, "100.90"]],
    }
    assert label(req, _observed(req, p_after)) == {"request_id": "gap", "outcome": "target", "reason": None, "hit_ns": t + 2 * S_NS}

    # Gap before hit -> unknown
    p_before = {
        "gaps": [[t + S_NS, t + 2 * S_NS]],
        "trades": [[t + 3 * S_NS, "100.90"]],
    }
    d_before = label_with_diagnostics(req, _observed(req, p_before))
    assert d_before["outcome"] is None and d_before["reason"] == "gap_before_resolution"
    assert d_before["feasible_outcomes"] == ["target", "stop", "unresolved"]

    # Truncated no-touch -> unknown
    partial = fake_path(req, [[t + S_NS, "100.10"]], [(t, t + 2*S_NS)])
    d_trunc = label_with_diagnostics(req, partial)
    assert d_trunc["outcome"] is None and d_trunc["reason"] == "incomplete_coverage"
    assert d_trunc["feasible_outcomes"] == ["target", "stop", "unresolved"]

    # Ineligible trade is ignored
    p_inelig = {
        "trades": [
            {"ts_ns": t + S_NS, "price": "99.00", "eligible": False},
            {"ts_ns": t + 2 * S_NS, "price": "100.90", "eligible": True},
        ],
    }
    assert label(req, _observed(req, p_inelig)) == {"request_id": "gap", "outcome": "target", "reason": None, "hit_ns": t + 2 * S_NS}

    # Uncertain timestamp straddling press boundary t_ns
    p_ub = {
        "trades": [
            {"ts_lower_ns": t - S_NS, "ts_upper_ns": t + S_NS, "price": "100.90"},
        ],
    }
    d_ub = label_with_diagnostics(req, _observed(req, p_ub))
    assert d_ub["outcome"] is None and d_ub["reason"] == "uncertain_boundary_timestamp"
    assert d_ub["feasible_outcomes"] == ["target", "unresolved"]


def test_invalid_inputs_and_invalid_observations_never_gain_label():
    t = _session_ns("2025-02-04", 9, 36)
    good_path = _observed(_make_req(), {"trades": [[t + S_NS, "105.00"]]})

    cases = [
        _make_req("bad-entry", entry="-1.00"),
        _make_req("bad-atr", atr="0.00"),
        _make_req("bad-atr-float", atr=4.0),  # type: ignore[arg-type]
        _make_req("bad-side", side=True),  # type: ignore[arg-type]
        _make_req("bad-time", t_ns=_session_ns("2025-02-04", 9, 34)),
        _make_req("bad-cutoff", cutoff_ns=_session_ns("2025-02-04", 10, 31)),
        _make_req("bad-obs-flag", valid=False),
        _make_req("bad-obs-status", observation_status="stale_trade"),
        _make_req("missing-request-basis", price_basis=None),
    ]
    for req in cases:
        res = label(req, good_path)
        assert res["outcome"] is None
        assert res["hit_ns"] is None
        assert isinstance(res["reason"], str) and res["reason"]

    # Mismatched basis
    req_b = _make_req("basis-mismatch", price_basis="raw")
    res_b = label(req_b, {**good_path, "price_basis": "adjusted"})
    assert res_b["outcome"] is None and res_b["reason"] == "basis_mismatch"


def test_batch_idempotent_retry_and_conflict_rejection():
    t = _session_ns("2025-02-04", 9, 36)
    r1 = _make_req("id-1", t_ns=t, security_id="sec-a", side=1, entry="100.00", atr="4.00")
    r2 = _make_req("id-2", t_ns=t + 10 * S_NS, security_id="sec-a", side=-1, entry="100.20", atr="4.00")
    paths = {
        ("sec-a", "2025-02-04"): {
            "trades": [[t + 5 * S_NS, "100.90"], [t + 15 * S_NS, "99.30"]],
        }
    }

    paths["sec-a", r1["session"]] = _observed(r1, paths["sec-a", r1["session"]])

    # Exact retry is idempotent
    out = label_batch([r1, copy.deepcopy(r1), r2], paths)
    assert len(out) == 2
    assert out[0]["request_id"] == "id-1" and out[0]["outcome"] == "target"
    assert out[1]["request_id"] == "id-2" and out[1]["outcome"] == "target"

    # Conflicting duplicate raises LabelConflictError
    r1_conflict = _make_req("id-1", t_ns=t, security_id="sec-a", side=-1, entry="100.00", atr="4.00")
    with pytest.raises(LabelConflictError):
        label_batch([r1, r1_conflict], paths)


def test_overlapping_presses_future_invariance_and_irrelevant_fields():
    t1 = _session_ns("2025-02-04", 9, 36)
    t2 = _session_ns("2025-02-04", 9, 37)
    r1 = _make_req("p1", t_ns=t1, side=1, entry="100.00", atr="4.00", account_size=10_000, unknown_earlier_crossings=True)
    r2 = _make_req("p2", t_ns=t2, side=1, entry="100.50", atr="4.00", account_size=500_000, prior_crossing_count=None)

    base_trades = [
        [t1 + 30 * S_NS, "100.90"],  # hits p1 target before p2
        [t2 + 10 * S_NS, "99.90"],  # hits p2 stop (p1 already resolved)
    ]
    alt_suffix_trades = [
        [t1 + 30 * S_NS, "100.90"],
        [t2 + 10 * S_NS, "99.90"],
        [t2 + 20 * S_NS, "50.00"],
        [t2 + 25 * S_NS, "200.00"],
    ]

    p_base = {"trades": base_trades}
    p_alt = {"trades": alt_suffix_trades}

    # Changing future suffix after first touch does not change answer
    assert label(r1, _observed(r1, p_base)) == label(r1, _observed(r1, p_alt))
    assert label(r2, _observed(r2, p_base)) == label(r2, _observed(r2, p_alt))
    assert label(r1, _observed(r1, p_base))["outcome"] == "target"
    assert label(r2, _observed(r2, p_base))["outcome"] == "stop"

    # Changing account size does not change answer
    r1_big = {**r1, "account_size": 99_999_999}
    assert label(r1, _observed(r1, p_base)) == label(r1_big, _observed(r1_big, p_base))


def test_seeded_randomized_vs_independent_oracle():
    rng = random.Random(20261218)
    session = "2025-02-04"
    open_ns = _session_ns(session, 9, 35)
    cutoff_ns = _session_ns(session, 10, 30)

    for i in range(500):
        side = rng.choice([1, -1])
        t_offset = rng.randint(0, 3200)
        t_ns = open_ns + t_offset * S_NS
        entry = f"{rng.randint(1000, 50000) / 100:.2f}"
        atr = f"{rng.randint(25, 1000) / 100:.2f}"
        req = _make_req(
            f"rnd-{i}",
            session=session,
            t_ns=t_ns,
            cutoff_ns=cutoff_ns,
            side=side,
            entry=entry,
            atr=atr,
        )

        # Generate strictly ordered trades in [t_ns - 5s, cutoff_ns + 5s]
        n_trades = rng.randint(0, 25)
        cur_ns = t_ns - rng.randint(0, 5) * S_NS
        price = Decimal(entry)
        trades = []
        for seq in range(n_trades):
            cur_ns += rng.randint(1, 30) * S_NS
            if cur_ns > cutoff_ns + 5 * S_NS:
                break
            delta = Decimal(rng.randint(-120, 120)) / Decimal(100)
            price = max(Decimal("0.01"), price + delta)
            trades.append(
                {
                    "ts_ns": cur_ns,
                    "price": str(price),
                    "eligible": rng.random() > 0.15,
                    "seq": seq,
                }
            )
        path = fake_path(req, trades, [(open_ns, cutoff_ns)])
        assert label(req, path) == oracle_label(req, path, observed_end=cutoff_ns)


@pytest.mark.parametrize("patch", [
    {"entry": "0.60"}, {"side": -1, "entry": "0.89"},
    {"observation_status": "ok", "status": "stale"}, {"valid": 0},
])
def test_invalid_request_cannot_be_unresolved(patch):
    result = label(_make_req(**patch), _observed(_make_req(), {"trades": []}))
    assert result["outcome"] is None and result["reason"]


def test_exact_earliest_hit_survives_overlapping_suffix_and_later_gap():
    r = _make_req()
    t = r["t_ns"] + S_NS
    path = dict(complete_to_cutoff=False, trades=[
        [t, "101"], dict(ts_lower_ns=t, ts_upper_ns=t+20, price="102"),
        [t+15, "99"]], gaps=[[t+10, t+11]])
    result = label(r, _observed(r, path))
    assert (result["outcome"], result["hit_ns"]) == ("target", t)
    path["gaps"] = [[t, t]]
    assert label(r, _observed(r, path))["reason"] == "gap_before_resolution"
    path["gaps"] = []
    path["trades"][1]["ts_lower_ns"] = t-1
    assert label(r, _observed(r, path))["reason"] == "uncertain_hit_timestamp"
    path["trades"][1]["price"] = "99"
    assert label(r, _observed(r, path))["reason"] == "ambiguous_same_timestamp_order"


def test_sequence_does_not_resolve_overlapping_uncertain_clocks():
    r = _make_req()
    t = r["t_ns"] + S_NS
    path = dict(trades=[
        dict(ts_ns=t, price="101", seq=1),
        dict(ts_lower_ns=t-1, ts_upper_ns=t+1, price="99", seq=2)])
    assert label(r, _observed(r, path))["reason"] == "ambiguous_same_timestamp_order"
