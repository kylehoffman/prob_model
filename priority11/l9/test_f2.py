"""Generated F2 regressions. The old post-L9 probes remain historical."""
from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
import json
from math import fsum, log1p, nextafter

import pytest

from prob_model.task2.core import Bar, Event
from prob_model.task2.inputs import MIN, prior
from prob_model.priority11.baseline import CheckedBaseline, publish, start_ns
from prob_model.priority11.h1 import morning
from prob_model.priority11.model.policy import canonical
from . import worker
from .admission import admit, history
from .observations import binding, capture, compare
from .plan import STANDARD, START, TWIN, calendar, manifest, sha
from .receipts import validate
from .source import generate


@pytest.fixture(scope="module")
def generated():
    schedule = calendar(8)
    slots = schedule["slots"][START:]
    f, y = generate(slots, {"tail": schedule["limits"]["tail"]})
    return slots, json.loads(canonical(f)), y


def session(f, r):
    return f["current"][r["session"] + "/" + r["security_id"]]


def rebind(f, r):
    uid = r["request_id"]
    record = session(f, r)
    key = record["keys"][uid]
    bars = {str(i): record["bars"][str(i)] for i in key["minutes"]}
    f["bindings"][uid] = binding(f["profile"], r, f["baselines"][uid]["digest"], key, bars)


LOGS = ("log_open_rvol", "log_minute_rvol", "log_rvol_change")


def arithmetic(records, bars, m):
    # Hand reference from raw dated counts, without CheckedBaseline.at or Task 2.
    def ratio(i):
        return 15*bars[str(i)]["shares"]/sum(d.minutes[i][1] for d in records)
    opening = 15*sum(bars[str(i)]["shares"] for i in range(5))
    prior_total = sum(v for d in records for _, v in d.minutes[:5])
    prev = fsum(ratio(i) for i in range(m-3, m))/3
    return log1p(opening/prior_total), log1p(ratio(m)), log1p(ratio(m))-log1p(prev)


def test_reordered_keys_exact_examples_and_shared_minutes(generated, monkeypatch):
    slots, original, y = generated
    f = deepcopy(original)
    f["requests"].reverse()
    for r in f["requests"]:
        r["features"] = dict(reversed(list(r["features"].items())))
    def forbidden(*args, **kwargs):
        pytest.fail("verification regenerated paths")
    for name in ("generate_tape", "receipts", "observe", "acquire"):
        monkeypatch.setattr(morning, name, forbidden)
    rows, _ = admit(f, slots)
    assert rows == admit(original, slots)[0]
    assert len(validate(rows, y)) == len(rows)
    covered = set()
    for row in rows:
        current = session(f, row.request())
        key = current["keys"][row.uid]
        m = (row.t - (row.end-60*MIN))//MIN-1
        assert key["m"] == m and key["minutes"] == sorted({0, 1, 2, 3, 4, m-3, m-2, m-1, m})
        base = history(*row.key)
        assert len(row.x) == 8
        assert tuple(getattr(row.x, k) for k in LOGS) == arithmetic(base.records, current["bars"], m)
        if m == 4:
            assert len(key["minutes"]) == 5
            covered.add("earliest")
        if row.diag.repeat:
            covered.add("repeat")
        if row.diag.number > 1 and row.diag.ordinal == 1:
            covered.add("first later")
        if len({k["m"] for k in current["keys"].values()}) > 1:
            covered.add("different windows")
        assert set(current["bars"]) == {str(i) for k in current["keys"].values() for i in k["minutes"]}
    assert covered == {"earliest", "repeat", "first later", "different windows"}


@pytest.mark.parametrize("change", ["swap", "+1", "stale", "extension_r", *LOGS])
def test_plausible_rebound_values_rejected(generated, change):
    slots, original, outcomes = generated
    f = deepcopy(original)
    if change == "swap":
        r = next(r for r in f["requests"] if (x := r["features"])["log_minute_rvol"] > 0
                 and x["log_rvol_change"] <= x["log_open_rvol"]
                 and abs(x["log_minute_rvol"]-x["log_open_rvol"]) > .2)
    else:
        r = next(r for r in f["requests"]
                 if outcomes[r["request_id"]]["receipts"][0][1]["y"] is None)
    x = r["features"]
    if change == "swap":
        a, b = LOGS[:2]
        x[a], x[b] = x[b], x[a]
    elif change == "+1":
        x["log_open_rvol"] += 1.0
    elif change == "stale":
        current = session(f, r)
        m = current["keys"][r["request_id"]]["m"]
        old = history(str(prior(history(r["session"], r["security_id"]).anchor)[-1]), r["security_id"])
        x.update(zip(LOGS, arithmetic(old.records, current["bars"], m), strict=True))
    else:
        x[change] = nextafter(x[change], float("inf"))
    rebind(f, r)
    with pytest.raises(ValueError, match="geometry|RVOL"):
        admit(f, slots)


@pytest.mark.parametrize("field", ["missing", "extra", "borrowed", "duplicate", "version", "binding",
                                   "session", "source", "key", "entry", "minutes", "watermark", "atr",
                                   "high", "low", "start_ns", "complete_ns", "received_ns", "post-key",
                                   "revision", "sequence", "unfinished", "missing minute", "future"])
def test_current_evidence_must_match_registered_prefix(generated, field):
    slots, original, _ = generated
    f = deepcopy(original)
    r = f["requests"][0]
    uid = r["request_id"]
    record = session(f, r)
    key, bars = record["keys"][uid], record["bars"]
    b = bars["0"]
    if field == "missing":
        del f["current"]
    elif field == "extra":
        record["keys"]["bogus"] = key
    elif field == "borrowed":
        record["keys"][uid] = next(v for c in f["current"].values()
                                    for k, v in c["keys"].items() if k != uid)
    elif field == "duplicate":
        f["requests"].append(r)
    elif field == "version":
        f["version"] = "old"
    elif field == "binding":
        del f["bindings"][uid]
    elif field == "session":
        record["session"] = slots[-1]["day"]
    elif field == "source":
        record["source"]["volume_basis"] = "adjusted"
    elif field == "key":
        key["t_ns"] += 1
    elif field == "entry":
        key["entry"] = "150.123"
    elif field == "minutes":
        key["minutes"].append(0)
    elif field == "watermark":
        key["watermark"] += 1
        f["diagnostics"][uid]["watermark"] += 1
    elif field == "atr":
        record["atr"] = r["atr"] = "7"
    elif field in ("high", "low"):
        b[field] = "1"
    elif field == "post-key":
        b["received_ns"] = r["t_ns"]+1
    elif field == "unfinished":
        b["received_ns"] = b["complete_ns"]-1
    elif field == "missing minute":
        del bars["1"]
    elif field == "future":
        bars["59"] = b
    else:
        b[field] += 1
    with pytest.raises(ValueError):
        admit(f, slots)


@pytest.mark.parametrize("shares", [None, 0, -1, True, 1.5, 2**63, float("nan"), float("inf")])
def test_invalid_current_counts(generated, shares):
    slots, original, _ = generated
    f = deepcopy(original)
    session(f, f["requests"][0])["bars"]["1"]["shares"] = shares
    with pytest.raises(ValueError):
        admit(f, slots)


def test_rehash_of_coherent_but_false_volume_source(generated):
    slots, original, outcomes = generated
    f, y = deepcopy((original, outcomes))
    shared = next(s for s in f["current"].values() if len(s["keys"]) > 1)
    for bar in shared["bars"].values():
        bar["shares"] *= 2
    for r in f["requests"]:
        uid = r["request_id"]
        if uid in shared["keys"]:
            base = history(r["session"], r["security_id"])
            logs = arithmetic(base.records, shared["bars"], shared["keys"][uid]["m"])
            r["features"].update(zip(LOGS, logs, strict=True))
            rebind(f, r)
            y[uid]["request"] = f["bindings"][uid]
    assert sha(f) != sha(original) and sha(y) != sha(outcomes)
    with pytest.raises(ValueError, match="RVOL"):
        admit(f, slots)
    # Even a coordinated volume change preserving the OR total and all logs
    # cannot pass as the registered source.
    f = deepcopy(original)
    r = next(q for q in f["requests"] if session(f, q)["keys"][q["request_id"]]["m"] > 4)
    current = session(f, r)
    current["bars"]["0"]["shares"] += 1
    current["bars"]["1"]["shares"] -= 1
    rebind(f, r)
    with pytest.raises(ValueError, match="commitment"):
        admit(f, slots)


def test_tie_first_eligible_and_late_revisions():
    start, t = 0, 5*MIN
    bar = Bar(Decimal(3), Decimal(1), Decimal(2), 100)
    feed = [Event("bar", j*MIN, (j+1)*MIN, bar) for j in range(5)]
    trade = Event("trade", t, t, (Decimal(3),))
    later = Event("bar", 4*MIN, t+1, replace(bar, volume=999))
    key, bars = capture([*feed, trade, later], start, t)
    assert key["watermark"] == 6 and bars["4"]["received_ns"] == t
    assert capture([*feed, trade, replace(later, received=t)], start, t)[1] == bars
    assert capture([*feed, trade, later], start, t+1)[1] == bars
    with pytest.raises(ValueError, match="incomplete"):
        capture([*feed[:-1], trade, later], start, t)
    zero = replace(feed[-1], value=replace(bar, volume=0))
    with pytest.raises(ValueError, match="incomplete"):
        capture([*feed[:-1], zero, trade], start, t)
    assert capture([*feed[:-1], zero, feed[-1], trade], start, t)[1]["4"]["revision"] == 2


def test_verified_zero_vs_missing_history(generated):
    slots, f, _ = generated
    row = admit(f, slots)[0][0]
    base = history(*row.key)
    record = session(f, row.request())
    key = record["keys"][row.uid]
    bars = {str(i): record["bars"][str(i)] for i in key["minutes"]}
    m = key["m"]

    def changed(value, count):
        records = list(base.records)
        for i, d in enumerate(records[:count]):
            points = list(d.minutes)
            points[m] = (start_ns(d.day)+m*MIN, value)
            records[i] = publish(d.source, d.day, d.available_ns, points)
        return CheckedBaseline(base.anchor, tuple(records))

    zero = changed(0, 1)
    x = row.x._replace(**dict(zip(LOGS, arithmetic(zero.records, bars, m), strict=True)))
    compare(x, zero, row.atr, key, bars)
    for invalid in (changed(None, 1), changed(0, 15)):
        with pytest.raises(ValueError, match="RVOL"):
            compare(x, invalid, row.atr, key, bars)
    # No generic publication, even with valid arithmetic, replaces the study history.
    with pytest.raises(ValueError, match="M5"):
        validate([replace(row, x=x, baseline_evidence=zero.evidence)], {row.uid: {}})


@pytest.mark.parametrize("fault", ["identity", "time", "swap", "source"])
def test_reloaded_before_fit_or_score(generated, tmp_path, monkeypatch, fault):
    slots, original, y = generated
    f = deepcopy(original)
    r = next(r for r in f["requests"] if y[r["request_id"]]["receipts"][0][1]["y"] is None)
    if fault == "identity":
        r["security_id"] = "generated-99"
    elif fault == "time":
        session(f, r)["bars"]["4"]["received_ns"] = r["t_ns"]+1
    elif fault == "source":
        session(f, r)["source"]["feed"] = r["label_feed"]
    else:
        a, b = LOGS[:2]
        x = r["features"]
        x[a], x[b] = x[b], x[a]
    path = tmp_path/"features.json"
    payload = worker.read(path, worker.write(path, f))
    spec = dict(slots=slots, profile=STANDARD)

    def forbidden(*args, **kwargs):
        pytest.fail("reached outcomes, fitting or scoring")

    for name in ("validate", "select", "fit_baseline", "read"):
        monkeypatch.setattr(worker, name, forbidden)
    monkeypatch.setattr(worker.Scorer, "load", forbidden)
    with pytest.raises(ValueError):
        worker.develop(tmp_path, spec, payload, y)
    with pytest.raises(ValueError):
        worker.score(tmp_path, spec, payload, {})


def test_join_rechecks_even_unknown_before_exclusions(generated):
    slots, f, y = generated
    rows, _ = admit(f, slots)
    row = next(r for r in rows if y[r.uid]["receipts"][0][1]["y"] is None)
    x = row.x._replace(log_open_rvol=row.x.log_open_rvol+1)
    with pytest.raises(ValueError, match="RVOL"):
        validate([replace(row, x=x)], {row.uid: y[row.uid]})
    with pytest.raises(ValueError, match="commitment"):
        validate([row], {row.uid: dict(y[row.uid], request=sha(row.request()))})


def test_twin_declared_only_for_short_tail_and_paths_frozen(generated, monkeypatch):
    slots, original, outcomes = generated
    with pytest.raises(ValueError, match="unregistered"):
        manifest(480, profile=TWIN)
    assert manifest(8, profile=TWIN)["generator"]["tail_predictor"] == TWIN
    # Capture whole price and acquisition paths in this generated-only test.
    acquire = morning.acquire
    paths = []

    def audited(pins, tape, rng):
        result = acquire(pins, tape, rng)
        paths.append((tape, deepcopy(result)))
        return result

    monkeypatch.setattr(morning, "acquire", audited)
    limits = {"tail": calendar(8)["limits"]["tail"]}
    generate(slots, limits)
    before, paths = paths, []
    f, y = generate(slots, limits, profile=TWIN)
    assert paths == before and paths
    assert f["diagnostics"] == original["diagnostics"]
    assert y.keys() == outcomes.keys()
    for uid in y:
        assert y[uid] == dict(outcomes[uid], request=f["bindings"][uid])
    with pytest.raises(ValueError, match="feature store"):
        admit(f, slots)
    rows, _ = admit(f, slots, profile=TWIN)
    assert len(validate(rows, y)) == len(rows)
    for r, q in zip(original["requests"], f["requests"], strict=True):
        assert r == dict(q, features=r["features"])
        if r["session"] == slots[-1]["day"]:
            assert r["features"]["log_open_rvol"] < q["features"]["log_open_rvol"]
        else:
            assert r == q
