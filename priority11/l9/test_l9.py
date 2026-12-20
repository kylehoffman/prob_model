"""Adversarial checks use generated controls and disposable registries only."""
from copy import deepcopy
from dataclasses import asdict, replace
import json
from pathlib import Path
from random import Random
from shutil import copytree
import sqlite3
import subprocess
import sys

import pytest

from prob_model.priority11.integration import replay
from prob_model.priority11.m3.evidence import Evidence
from prob_model.priority11.model.policy import canonical, local
from . import run, source
from .admission import admit, checked, encode
from .plan import STANDARD, START, TWIN, calendar, check_calendar, exchange, expand, sha, verify
from .receipts import Record, asof, block, validate
from .review import reconcile
from .source import generate
from .worker import read


@pytest.fixture(scope="module")
def small():
    cal = calendar(8)
    slots = cal["slots"][START:]
    f, y = generate(slots, {"tail": cal["limits"]["tail"]})
    return slots, json.loads(canonical(f)), y


def test_director_omission():
    stamp, name = "2040-01-03", "A"
    batch, path = replay.morning(stamp, name, Random(3))
    receipts = {r["request_id"]: r["cutoff_ns"]+1 for r in batch}
    legacy = replay.connect(batch, {(name, stamp): path}, receipts)
    assert [r.y for r in legacy] == [1, 1] and all(r.baseline_evidence is None for r in legacy)
    with pytest.raises(ValueError, match="M5"):
        checked(batch)
    with pytest.raises(ValueError, match="unregistered"):
        checked(batch, dict.fromkeys(receipts, encode(replay.baseline(stamp, name).evidence)))


@pytest.mark.parametrize("fault", ["omitted", "missing", "extra", "source", "snapshot", "direct",
                                   "legacy", "anchor", "revision", "code", "fixture", "swapped"])
def test_history_before_purge_and_prediction(small, fault):
    slots, original, y = small
    f = deepcopy(original)
    # A pending label must have every bit of the same proof as a known one.
    uid = next(u for u, v in y.items() if v["receipts"][0][1]["y"] is None)
    r = next(q for q in f["requests"] if q["request_id"] == uid)
    proofs = f["baselines"]
    proof = proofs[uid]
    if fault == "omitted":
        del f["baselines"]
    elif fault == "missing":
        del proofs[uid]
    elif fault == "extra":
        proofs["extra"] = proof
    elif fault == "source":
        proof["source"]["feed"] = r["label_feed"]
    elif fault == "snapshot":
        r.update(local("h1-v1/harm/9001").pins())
    elif fault == "direct":
        r.update(local("draws-v1/expiry").pins())
    elif fault == "legacy":
        proof["source"]["calendar"] = "11c-fictional-weekdays-v1"
    elif fault == "anchor":
        proof["anchor"] = "2030-01-02"
    elif fault == "revision":
        assert any(p["source"] == proof["source"] and p["anchor"] != proof["anchor"]
                   for p in proofs.values())
        proof["revisions"][7][2] = "1"*64
        proof["digest"] = sha([proof["anchor"], [v[2] for v in proof["revisions"]]])
    elif fault == "code":
        r["policy_token"] = "0"*64
    elif fault == "fixture":
        proofs[uid] = None
    else:
        r["request_id"] = "borrowed"
        proofs["borrowed"] = proofs.pop(uid)
    with pytest.raises(ValueError):
        admit(f, slots)


def test_exchange_and_no_backfill(small):
    slots, f, y = small
    days = {d: (a, b) for d, a, b, _ in exchange()}
    assert "2032-11-25" not in days and "2032-12-24" not in days
    assert days["2032-03-15"][0]-days["2032-03-12"][0] == 71*3600*10**9
    assert days["2032-11-08"][0]-days["2032-11-05"][0] == 73*3600*10**9
    assert slots[1]["status"] == "missing" and slots[3]["status"] == "empty"
    rows, _ = admit(f, slots)
    b, _, _ = block(rows, validate(rows, y), slots, calendar(8)["limits"]["tail"])
    assert len(b.days) == 8 and not {b.days[1], b.days[3]} & {r.session for r in b.rows}
    f = deepcopy(f)
    del f["sessions"][1]
    with pytest.raises(ValueError, match="scheduled"):
        admit(f, slots)


@pytest.mark.parametrize("gap", [120, 161, 202, 243, 284, 325, 366, 447])
def test_half_day_at_each_gap(gap):
    dates = [r[0] for r in exchange()]
    index = dates.index("2032-11-26")
    gaps = {s["i"] for s in calendar(8)["slots"] if s["embargo"]}
    # Align this boundary even if an earlier embargo had its own extra day.
    for shift in range(len(gaps)):
        slots = expand(dates[index-gap-shift], gap+2, gaps)
        if slots[gap]["extra"]:
            break
    assert [e[0] for e in slots[gap]["extra"]] == ["2032-11-26"]
    assert slots[gap]["day"] == "2032-11-29" and slots[gap+1]["day"] == "2032-11-30"
    assert not slots[gap]["early"] and slots[gap]["embargo"]


@pytest.mark.parametrize("bad", ["exposed", "pilot", "extra", "embargo", "cutoff", "replacement"])
def test_calendar_rejection(bad):
    cal = calendar(8)
    if bad in ("exposed", "pilot"):
        cal[bad].append(cal["slots"][-1]["day"])
    elif bad == "extra":
        cal["slots"][120]["extra"].clear()
    elif bad == "embargo":
        cal["slots"][447]["embargo"] = False
    elif bad == "cutoff":
        cal["limits"]["temp2"]["cutoff"] += 1
    else:
        cal["slots"].pop(19)
    with pytest.raises(ValueError):
        check_calendar(cal, 8)


def test_each_cutoff_and_late_revision(small):
    slots, f, _ = small
    r = admit(f, slots)[0][0]
    for limit in calendar(8)["limits"].values():
        cutoff, boundary = limit["cutoff"], limit["boundary"]
        first = Evidence(r.uid, 2, None, None, "U", True, "U")
        late = Evidence(r.uid, None, "corrected", None, "TSU", False, "TSU")
        for offset in (-1, 0, 1):
            record = Record(True, cutoff-10, ((cutoff+offset, first),))
            assert (asof(r, record, cutoff, boundary)[1].y == 2) == (offset == -1)
        record = Record(True, cutoff-10, ((cutoff-2, first), (cutoff+1, late)))
        frozen = asof(r, record, cutoff, boundary)
        assert asof(r, record, cutoff+2, boundary)[1] == late
        assert asof(r, record, cutoff, boundary) == frozen == (cutoff-2, first)
        assert asof(r, replace(record, through=boundary), cutoff, boundary)[1].reason == "overlap"


def test_expanding_prefix_keeps_earlier_fit_immutable():
    cal = calendar(8)
    slots = cal["slots"][:284]
    f, y = generate(slots[:2], {})
    rows, _ = admit(f, slots[:2])
    row = rows[0]
    early, later = (cal["limits"][name] for name in ("fit1", "fit2"))
    before = block(rows, validate(rows, y), slots, early)[0]
    corrected = Evidence(row.uid, None, "withdrawn", None, "TSU", False, "TSU")
    y[row.uid]["receipts"].append([early["cutoff"], asdict(corrected)])
    records = validate(rows, y)
    assert block(rows, records, slots, early)[0] == before
    assert block(rows, records, slots, later)[1][row.uid] == corrected


@pytest.mark.parametrize("fault", ["receipt", "conflict", "swap", "missing", "empty", "path"])
def test_outcome_integrity(small, fault):
    slots, f, original = small
    rows, _ = admit(f, slots)
    y = deepcopy(original)
    a, b = next((r.uid, s.uid) for r, s in zip(rows, rows[1:]) if r.key == s.key)
    if fault == "receipt":
        y[a]["receipts"][0][0] = 1
    elif fault == "conflict":
        y[a]["receipts"].append([y[a]["receipts"][0][0],
                                 asdict(Evidence(a, None, "conflict", None, "TSU", False, "TSU"))])
    elif fault == "swap":
        y[a], y[b] = y[b], y[a]
    elif fault == "missing":
        del y[b]
    elif fault == "path":
        y[a]["through"] += 1
    else:
        y[b]["receipts"].clear()
    with pytest.raises(ValueError):
        validate(rows, y)


def test_registration_and_restart(tmp_path):
    c = run.Custodian(tmp_path/"one")
    digest = c.register(8)
    with pytest.raises(ValueError, match="digest"):
        verify(c.plan, "0"*64)
    doc = verify(c.plan, digest)
    doc["settings"]["cpu_threads"] = 2
    c.plan.chmod(0o600)
    c.plan.write_bytes(canonical(doc))
    with pytest.raises(ValueError, match="drift"):
        verify(c.plan, sha(doc))
    with pytest.raises(ValueError, match="digest"):
        c.develop()
    assert c.audit()[-1]["step"] == "failed"
    with pytest.raises(ValueError, match="retired"):
        run.Custodian(c.root).develop()
    with pytest.raises(FileExistsError):
        run.Custodian(c.root).register()
    c.registry.unlink()
    with pytest.raises(sqlite3.OperationalError):
        c.develop()


@pytest.fixture(scope="module")
def scored(tmp_path_factory):
    c = run.Custodian(tmp_path_factory.mktemp("baseline")/"run")
    c.register(8)
    c.develop()
    assert not c.scoring.exists() and not c.outcomes.exists()
    c.seal()
    c.score()
    return c


def request(c):
    registered, _, sealed, scored = c.audit()
    return [registered["run"], sealed["end"], scored["support"]]


def test_prediction_ids(scored):
    doc = json.loads(scored.plan.read_bytes())
    rows, stale = admit(json.loads((scored.scoring/"features.json").read_bytes()),
                        doc["calendar"]["slots"][START:])
    p = json.loads((scored.scoring/"predictions.json").read_bytes())
    p["pairs"][:2] = reversed(p["pairs"][:2])
    with pytest.raises(ValueError, match="swapped"):
        reconcile(rows, stale, p, p["features"], p["lock"])


def test_once(scored, tmp_path):
    c = run.Custodian(copytree(scored.root, tmp_path/"study"))
    args = request(c)
    assert c.release(*args)["status"] == "test only"
    assert c.audit()[-1]["step"] == "released"
    with pytest.raises(ValueError, match="retired"):
        run.Custodian(c.root).release(*args)


def test_process_open_denied(scored):
    # The audit hook is installed only in a child, never in the test runner.
    script = """
import sys
from pathlib import Path
from prob_model.priority11.l9.worker import file_guard
folder = Path.cwd()
sys.addaudithook(file_guard(folder, {"features.json"}))
assert (folder/"features.json").read_bytes()
for p in ("../sealed/outcomes.json", "../development/receipts.json", "../../custody.sqlite"):
    try:
        open(p, "rb")
    except PermissionError:
        continue
    raise AssertionError("forbidden open succeeded")
"""
    env = {"PYTHONPATH": f"{run.ROOT.parent}:{run.ROOT.parent/'src'}"}
    subprocess.run([sys.executable, "-B", "-P", "-c", script], cwd=scored.scoring,
                   env=env, check=True)


def test_interrupted_release(scored, tmp_path):
    c = run.Custodian(copytree(scored.root, tmp_path/"study"))
    args = request(c)
    db = c.connect()
    with db:
        db.execute("INSERT INTO audit VALUES (?,?,?)", ("busy", run.stamp(), b'{"at":"released"}'))
    db.close()
    with pytest.raises(ValueError, match="retired"):
        run.Custodian(c.root).release(*args)


@pytest.mark.parametrize("fault", ["partial", "early", "wrong", "lock", "tree", "features",
                                   "predictions", "outcomes", "missing"])
def test_failed_cohort(scored, tmp_path, fault):
    c = run.Custodian(copytree(scored.root, tmp_path/"study"))
    args = request(c)
    if fault == "partial":
        args[2]["paired"] -= 1
    elif fault == "early":
        args[1] -= 1
    elif fault == "wrong":
        args[0] += "!"
    elif fault == "missing":
        c.outcomes.unlink()
    else:
        path = {"lock": c.dev/"lock.json", "tree": c.dev/"model.cbm",
                "features": c.scoring/"features.json", "outcomes": c.outcomes,
                "predictions": c.scoring/"predictions.json"}[fault]
        path.chmod(0o600)
        with path.open("ab") as stream:
            stream.write(b" ")
    with pytest.raises((ValueError, FileNotFoundError)):
        c.release(*args)
    assert c.audit()[-1]["step"] == "failed" and not (c.study/"final.json").exists()
    with pytest.raises(ValueError, match="retired"):
        run.Custodian(c.root).release(*request(scored))


@pytest.mark.parametrize("variant", ["labels", "features"])
def test_isolation(scored, tmp_path, monkeypatch, variant):
    # Separate test-only source universes, each fixed before its store is sealed.
    def altered(slots, limits, *, profile):
        f, y = generate(slots, limits, profile=profile)
        if variant == "labels":
            for uid, record in y.items():
                for receipt in record["receipts"]:
                    receipt[1] = asdict(Evidence(uid, None, "hidden", None, "TSU", False, "TSU"))
        return f, y

    monkeypatch.setattr(source, "generate", altered)
    other = run.Custodian(tmp_path/"run")
    other.register(8, profile=TWIN if variant == "features" else STANDARD)
    other.develop()
    other.seal()
    original_read = Path.read_bytes

    def no_outcomes(path):
        assert path != other.outcomes
        return original_read(path)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "read_bytes", no_outcomes)
        with pytest.raises(ValueError, match="stage"):
            other.release(*request(scored))
        other.score()

    def data(c):
        _, dev, seal, score = c.audit()
        lock = read(c.dev/"lock.json", dev["artifact"]["lock.json"])
        predictions = read(c.scoring/"predictions.json", score["predictions"])
        return lock["stable"], seal, predictions["pairs"]
    base, sealed, pairs = data(scored)
    twin, changed, result = data(other)
    assert twin == base and scored.audit()[1]["inputs"] == other.audit()[1]["inputs"]
    assert sealed["support"] == changed["support"]
    assert [p[0] for p in pairs] == [p[0] for p in result]
    assert sealed["outcomes"] != changed["outcomes"]
    if variant == "labels":
        assert sealed["inputs"] == changed["inputs"] and pairs == result
    else:
        assert sealed["inputs"] != changed["inputs"]
        assert [p[1] for p in pairs] != [p[1] for p in result]
        assert [p[2] for p in pairs] == [p[2] for p in result]
