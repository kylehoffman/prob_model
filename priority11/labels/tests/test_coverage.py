"""H2 acquisition failures, binding, interval semantics and monotonicity."""
from copy import deepcopy
from random import Random

import pytest

from prob_model.priority11.labels import (
    LabelConflictError, fake_path, fake_segment, label, label_batch,
    label_with_diagnostics, verify_coverage,
)
from prob_model.priority11.labels.oracle import oracle_label

T = 1738679760000000000
END = 1738683000000000000
MIN = 60_000_000_000
KEY = ("s", "2025-02-04")
R = dict(request_id="r", security_id=KEY[0], session=KEY[1], t_ns=T,
         cutoff_ns=END, entry="100", atr="1", side=1)
SOURCE = dict(security_id=KEY[0], session=KEY[1], label_feed="fake",
              price_basis="raw", eligibility_policy="v1", snapshot_id="sim-1")
REQ = dict(R, **SOURCE)


def check(path, outcome=None, reason=None, req=REQ):
    scalar = label(req, path)
    assert scalar["outcome"] == outcome
    if outcome is None:
        assert scalar["reason"] and scalar["hit_ns"] is None
    if reason:
        assert scalar["reason"] == reason
    diag = label_with_diagnostics(req, path)
    assert {k: diag[k] for k in scalar} == scalar
    assert label_batch([req, req.copy()], {KEY: path}) == [scalar]
    assert label_batch([req], {KEY: path}, include_diagnostics=True) == [diag]
    return diag


def test_h2_original_empty_path_and_no_flag_only_hits():
    bare = dict(complete_to_cutoff=True, trades=[])
    assert label(R, bare) == dict(request_id="r", outcome=None,
                                  reason="missing_coverage", hit_ns=None)
    for trades in ([], [[T+1, "101"]], [[T+1, "99"]]):
        check(dict(bare, trades=trades), reason="missing_coverage", req=R)
    for trades in ([], [[T+1, "100"]]):
        path = fake_path(SOURCE, trades, [(T+1, END)])
        for flag in (True, False):
            check(dict(path, complete_to_cutoff=flag), "unresolved")
        check(dict(path, complete_to_cutoff=1), reason="invalid_complete_flag")
        path["coverage"]["segments"][0]["clock"].pop()
        check(dict(path, complete_to_cutoff=True), reason="stalled_source_clock")


@pytest.mark.parametrize("field", list(SOURCE))
def test_source_binding_independent_of_proof(field):
    path = fake_path(SOURCE, [[T+1, "101"]], [(T, T+3)])
    check(path, "target")
    wrong = dict(SOURCE, **{field: "2025-02-05" if field == "session" else "other"})
    path["coverage"]["source"] = wrong
    check(path, reason="coverage_context_mismatch")
    # Even replacing the outer record cannot relabel a foreign receipt.
    path["coverage"]["source"] = SOURCE
    start = T + 1440*MIN if field == "session" else T
    segment = fake_segment(wrong, [[start+1, "101"]], start, start+3)
    segment.update(start=T, end=T+3)
    path["coverage"]["segments"] = [segment]
    check(path, reason="query_mismatch")
    if field not in ("session", "security_id"):
        check(dict(path, **wrong))


@pytest.mark.parametrize("proof", [None, False, "watermark", {}, {"schema": 1},
                                   {"through": END, "count": 0}])
def test_malformed_coverage(proof):
    check(dict(SOURCE, trades=[], coverage=proof))


def test_invalid_inputs_precede_missing_evidence():
    check(dict(SOURCE, trades=[[True, "100"]]), reason="invalid_trade_timestamp")
    check(dict(SOURCE, trades=[]), reason="invalid_side", req=dict(REQ, side=True))
    p = fake_path(SOURCE, [], [(T, END)])
    p["coverage"]["requested"][0] += 1
    check(p, reason="invalid_coverage")
    p["coverage"]["requested"][0] -= 1
    p["coverage"]["schema"] = "synthetic-coverage-v2"
    check(p, reason="invalid_coverage")


@pytest.mark.parametrize("side,target,stop", [(1, "100.225", "99.85"), (-1, "99.775", "100.15")])
def test_nanosecond_boundaries_and_decisive_frame(side, target, stop):
    req = dict(REQ, side=side)
    edges = [[T, stop], [END, target]]
    check(fake_path(SOURCE, edges, [(T+1, END)]), "unresolved", req=req)
    for price, kind in [(target, "target"), (stop, "stop")]:
        for hit in (T+1, END-1):
            rows = [edges[0], [hit, price], edges[1]]
            p = fake_path(SOURCE, rows, [(T+1, hit+1)])
            assert check(p, kind, req=req)["hit_ns"] == hit
            check(fake_path(SOURCE, rows, [(T, hit)]), req=req)
            check(fake_path(SOURCE, rows, [(T+2, END)]), req=req)
            check(dict(p, gaps=[[hit, hit]]), reason="gap_before_resolution", req=req)


def test_path_substitution_eligibility_order_and_tied_group():
    rows = [dict(ts_ns=T+2, price="99", seq=2), dict(ts_ns=T+2, price="101", seq=1)]
    p = fake_path(SOURCE, rows, [(T, T+3)])
    check(p, "target")
    for change in (dict(price="102"), dict(eligible=False), dict(seq=0),
                   dict(ts_ns=T+1), dict(order_reliable=False)):
        check(dict(p, trades=[dict(rows[0], **change), rows[1]]))
    check(dict(p, same_timestamp_order="unreliable"))
    check(dict(p, trades=rows[1:]))
    check(dict(p, trades=rows+[[T+1, "99"]]))
    check(dict(p, trades=[]))
    assert check(fake_path(SOURCE, rows, [(T, T+3)], order="unreliable"),
                 reason="ambiguous_same_timestamp_order")["feasible_outcomes"] == ["target", "stop"]


def test_history_empty_terminal_needs_independent_source():
    p = fake_path(SOURCE, [], [(T, END)], page_size=1)
    check(p, "unresolved")
    seg = p["coverage"]["segments"][0]
    assert seg["pages"][0]["terminal"] is True and seg["pages"][0]["count"] == 0
    seg["clock"] = []
    check(p, reason="missing_source_clock")


@pytest.mark.parametrize("fault", [
    "middle", "terminal", "loop", "repeat", "member", "query", "ordinal",
    "premature", "truncated", "wrong_payload", "count", "source", "cursor",
])
def test_history_is_atomic_even_when_a_hit_appears_on_page_one(fault):
    rows = [[T+1, "101"], [T+1, "102"], [T+2, "99"]]
    p = fake_path(SOURCE, rows, [(T, T+4)], page_size=1)
    check(p, "target")
    seg = p["coverage"]["segments"][0]
    pages = seg["pages"]
    if fault == "middle":
        pages.pop(1)
    elif fault == "terminal":
        pages.pop()
    elif fault == "loop":
        pages[1]["next"] = pages[1]["cursor"]
    elif fault == "repeat":
        pages.insert(1, pages[0])
    elif fault == "premature":
        pages[0].update(terminal=True, next=None)
        del pages[1:]
    elif fault == "truncated":
        pages[-1]["terminal"] = False
    elif fault == "wrong_payload":
        pages[1]["digest"] = pages[0]["digest"]
    elif fault == "count":
        pages[1]["count"] = True
    elif fault == "source":
        seg["clock"][1]["seq"] += 1
    else:
        pages[1][fault] = "wrong"
    check(p, reason="source_discontinuity" if fault == "source" else "invalid_page_chain")
    p["coverage"]["segments"].append(fake_segment(SOURCE, rows, T+1, T+2, page_size=1))
    assert check(p, "target")["hit_ns"] == T+1


def test_unverified_suffix_and_uncertain_time():
    at = T+20
    rows = [[at, "99"], [at+1, "101"]]
    p = fake_path(SOURCE, rows, [(T, at+1), (at+1, END)], page_size=1)
    p["coverage"]["segments"][1]["pages"].clear()
    assert check(p, "stop")["hit_ns"] == at
    p["coverage"]["segments"].pop()
    check(p, "stop")
    p["trades"][1][1] = "100"
    check(p, "stop")
    rows = [dict(ts_lower_ns=at-3, ts_upper_ns=at+3, price="101"),
            dict(ts_lower_ns=at, ts_upper_ns=at+10, price="99")]
    check(fake_path(SOURCE, rows, [(T, at+3)]), reason="incomplete_coverage")
    d = check(fake_path(SOURCE, rows, [(T, at+4)]), reason="ambiguous_same_timestamp_order")
    assert d["feasible_outcomes"] == ["target", "stop"]


def test_stream_continuity_and_silence():
    p = fake_path(SOURCE, [[T+1, "99"], [T+2*MIN, "101"]], [(T, END)])
    late = dict(REQ, request_id="late", t_ns=T+MIN)
    for field in ("digest", "seq", "at"):
        bad = deepcopy(p)
        bad["coverage"]["segments"][0]["clock"][2][field] = 0
        check(bad, "stop")
        check(bad, reason="source_discontinuity", req=late)
    p["coverage"]["segments"][0]["clock"].pop(1)
    check(p, reason="source_discontinuity")
    check(p, reason="source_discontinuity", req=late)


def test_per_press_coverage_and_cache_pins():
    rows = [[T+10, "101"]]
    p = fake_path(SOURCE, rows, [(T+5, T+11), (T, T+4)])
    audit = verify_coverage(REQ, p)
    assert audit.verified == ((T, T+4), (T+5, T+11))
    assert audit.uncovered == ((T-MIN, T), (T+4, T+5), (T+11, END))
    later = dict(REQ, request_id="later", t_ns=T+4)
    wrong = dict(later, request_id="stale", snapshot_id="other")
    check(p, reason="incomplete_coverage")
    check(p, "target", req=later)
    check(p, reason="coverage_context_mismatch", req=wrong)
    for batch in ([REQ, later, wrong], [wrong, later, REQ], [later, wrong, REQ]):
        assert label_batch([*batch, later.copy()], [p]) == [label(r, p) for r in batch]
    with pytest.raises(LabelConflictError):
        label_batch([later, dict(later, snapshot_id="other")], [p])
    p["coverage"]["segments"].append(fake_segment(SOURCE, rows, T+4, T+5))
    check(p, "target")
    p["trades"].clear()
    check(p)


def test_dynamic_lookup_cannot_reuse_parse_or_retry_identity():
    class Changing(dict):
        def __getitem__(self, key):
            p = super().__getitem__(key)
            if self.used:
                p["coverage"]["segments"].clear()
            self.used = True
            return p

        used = False

    p = fake_path(SOURCE, [[T+1, "101"]], [(T, T+2)])
    result = label_batch([REQ, dict(REQ, request_id="new")], Changing({KEY: deepcopy(p)}))
    assert [r["outcome"] for r in result] == ["target", None]
    with pytest.raises(LabelConflictError):
        label_batch([REQ, REQ.copy()], Changing({KEY: p}))


def test_seeded_evidence_removal_is_monotone():
    rng = Random(121802)
    for _ in range(200):
        req = dict(REQ, side=rng.choice((-1, 1)), t_ns=END-81)
        rows = [[END-i, rng.choice(("100", "99.85", "100.225", "100", "99.775", "100.15"))]
                for i in sorted(rng.sample(range(1, 81), rng.randrange(10)), reverse=True)]
        windows = [(a, a+10) for a in range(END-80, END, 10)]
        p = fake_path(SOURCE, rows, windows, page_size=rng.choice((None, 1)))
        original = oracle_label(req, p, observed_end=END)
        assert label(req, p) == original
        segments = p["coverage"]["segments"]
        rng.shuffle(segments)
        unknown = False
        while segments:
            removed = segments.pop()
            result = label(req, p)
            if removed["start"] <= (original["hit_ns"] or END-1):
                unknown = True
            if unknown:
                assert result["outcome"] is None
            else:
                assert result == original


def test_reviewer_cases_with_source_receipts():
    rows = [[T+1, "101"], [T+1, "99"]]
    check(fake_path(SOURCE, rows, [(T, T+2)], order="reliable_seq"),
          reason="ambiguous_same_timestamp_order")
    mixed = [dict(ts_ns=T+1, price="101", seq=1), dict(ts_ns=T+1, price="99")]
    check(fake_path(SOURCE, mixed, [(T, T+2)]), reason="ambiguous_same_timestamp_order")
    check(fake_path(SOURCE, [[T+1, "101"]], [(T, T+2)]), "target",
          req=dict(REQ, entry="1.00E2"))
    for side, price in [(1, "100.2249999999"), (-1, "99.7750000001")]:
        check(fake_path(SOURCE, [[T+1, price]], [(T, END)]), "unresolved",
              req=dict(REQ, side=side))


def test_lost_tail_after_closed_stream_frame_preserves_hit():
    p = fake_path(SOURCE, [[T+1, "101"]], [(T, T+2*MIN)])
    p["coverage"]["segments"][0]["clock"].pop()
    assert check(p, "target")["hit_ns"] == T+1
    # An uncertain row must be committed in every intersected frame.
    row = dict(ts_lower_ns=T+MIN-1, ts_upper_ns=T+MIN+1, price="99")
    partial = fake_path(SOURCE, [row], [(T, T+2*MIN)])
    check(partial, reason="uncertain_hit_timestamp")
    partial["coverage"]["segments"][0]["clock"].pop()
    check(partial, reason="stalled_source_clock")
