"""Post-L9/M6 review probes. Generated data and disposable roots only.

Run from the scanner root with the disposable L9 environment:
    PYTHONPATH=src:. "$py" -B -m pytest -q -p no:cacheprovider prob_model/reviews/post_l9_m6/test_probes.py

Tests named test_residual_* pin behaviour that this review reports as a residual
risk or defect. They pass because the hazard is present. Tests named
test_holds_* pin a control that worked under the probe.
"""
from copy import deepcopy
from dataclasses import asdict, replace
from hashlib import sha256
import json
from pathlib import Path
from shutil import copytree, rmtree
import subprocess
import sys

import numpy as np
import pytest

from prob_model.priority11.l9 import run
from prob_model.priority11.l9.admission import admit
from prob_model.priority11.l9.plan import SNAPSHOT, START, sha
from prob_model.priority11.l9.receipts import Record, asof, validate
from prob_model.priority11.m3.evidence import Evidence
from prob_model.priority11.model.maths import probabilities
from prob_model.priority11.model.model import Scorer, _raw
from prob_model.priority11.model.policy import local, verify_source
from prob_model.priority11.model.settings import header


@pytest.fixture(scope="module")
def scored(tmp_path_factory):
    c = run.Custodian(tmp_path_factory.mktemp("probe")/"run")
    c.register(8)
    c.develop()
    c.seal()
    c.score()
    return c


def release_args(c):
    registered, _, sealed, scored = c.audit()[:4]
    return registered["run"], sealed["end"], scored["support"]


def tail(c):
    doc = json.loads(c.plan.read_bytes())
    slots = doc["calendar"]["slots"][START:]
    features = json.loads((c.scoring/"features.json").read_bytes())
    return slots, features


def scorer(c):
    lock = json.loads((c.scoring/"lock.json").read_bytes())
    return Scorer.load(c.scoring, lock["manifest"], runtime=SNAPSHOT), lock


# 1. One-time release is per root, not per cohort.
def test_residual_clone_and_rollback_release_same_cohort_again(scored, tmp_path):
    a = run.Custodian(copytree(scored.root, tmp_path/"a"))
    b = run.Custodian(copytree(scored.root, tmp_path/"b"))
    snapshot = copytree(scored.root, tmp_path/"snapshot")
    first = a.release(*release_args(a))
    second = b.release(*release_args(b))
    assert sha(first) == sha(second)
    # Roll the released root back to its pre-release copy and release again.
    rmtree(a.root)
    copytree(snapshot, a.root)
    third = run.Custodian(a.root).release(*release_args(a))
    assert sha(third) == sha(first)
    assert {release_args(x)[0] for x in (a, b)} == {"L9-synthetic-91027-8"}


# 2. The Python audit hook only covers Python-level open().
def test_residual_audit_hook_bypass_from_scoring_folder(scored):
    script = r"""
import hashlib, json, os, sqlite3, subprocess, sys
from pathlib import Path
from prob_model.priority11.l9.worker import file_guard
folder = Path.cwd()
sys.addaudithook(file_guard(folder, {"features.json"}))
try:
    open("../sealed/outcomes.json", "rb")
    raise SystemExit("control failed: direct open allowed")
except PermissionError:
    pass
listing = os.listdir("../sealed")
data = subprocess.run(["cat", "../sealed/outcomes.json"], capture_output=True, check=True).stdout
steps = [r[0] for r in sqlite3.connect("../../custody.sqlite").execute("SELECT step FROM audit")]
print(json.dumps(dict(listing=listing, sha=hashlib.sha256(data).hexdigest(), steps=steps)))
"""
    env = {"PYTHONPATH": f"{run.ROOT.parent}:{run.ROOT.parent/'src'}"}
    out = subprocess.run([sys.executable, "-B", "-P", "-c", script], cwd=scored.scoring, env=env,
                         check=True, capture_output=True, text=True).stdout
    seen = json.loads(out.strip().splitlines()[-1])
    assert seen["listing"] == ["outcomes.json"]
    assert seen["sha"] == scored.audit()[2]["outcomes"]
    assert sorted(seen["steps"]) == ["developed", "registered", "scored", "sealed"]


# 3. M5 evidence binds source and dates, not the feature values derived from it.
def test_residual_plausible_rvol_value_swap_passes_admission(scored):
    slots, features = tail(scored)
    model, _ = scorer(scored)
    changed = deepcopy(features)
    for r in changed["requests"]:
        x = r["features"]
        if x["log_minute_rvol"] > 0 and x["log_rvol_change"] <= x["log_open_rvol"] \
                and abs(x["log_minute_rvol"]-x["log_open_rvol"]) > .2:
            original = dict(x)
            x["log_open_rvol"], x["log_minute_rvol"] = x["log_minute_rvol"], x["log_open_rvol"]
            uid = r["request_id"]
            break
    else:
        pytest.skip("no in-domain swap candidate")
    rows, _ = admit(changed, slots)   # seal- and score-time boundary accepts the swapped values
    row = next(q for q in rows if q.uid == uid)
    token = row.policy.token
    before = model.score(header(), original, token=token)["probabilities"]
    after = model.score(header(), row.x._asdict(), token=token)["probabilities"]
    assert before != after


# 4. The scorer itself requires no M5 evidence; the token is public.
def test_residual_scorer_accepts_features_without_m5(scored):
    slots, features = tail(scored)
    model, _ = scorer(scored)
    values = features["requests"][0]["features"]
    public = local(SNAPSHOT).token   # computable by any caller from local code
    assert "probabilities" in model.score(header(), values, token=public)


# 5. Named transport, ordering and error behaviour.
def test_holds_named_transport_and_no_stale_triple(scored):
    slots, features = tail(scored)
    model, _ = scorer(scored)
    token = local(SNAPSHOT).token
    values = features["requests"][0]["features"]
    good = model.score(header(), values, token=token)["probabilities"]
    reordered = dict(reversed(list(values.items())))
    assert model.score(header(), reordered, token=token)["probabilities"] == good
    strict = {**{k: v for k, v in values.items() if k != "extension_r"}, "excursion_count": 2.0}
    bad = [
        list(values.values()),                                   # positional list
        tuple(values.values()),                                  # positional tuple
        strict,                                                  # strict-arm name in slot
        {k: v for k, v in values.items() if k != "log_rvol_change"},  # missing input
        {**values, "extra": 1.0},                                # extra input
        {**values, "side": True},                                # bool side
        {**values, "log_open_rvol": float("nan")},               # non-finite
    ]
    for item in bad:
        result = model.score(header(), item, token=token)
        assert set(result) == {"unavailable"}
        # The next valid call is recomputed, never a cached or earlier triple.
        assert model.score(header(), values, token=token)["probabilities"] == good
    assert set(model.score(header(), values, token="0"*64)) == {"unavailable"}
    assert set(model.score(header(), values, token=None)) == {"unavailable"}


def test_holds_wrong_role_and_reordered_json_pins(scored):
    _, features = tail(scored)
    r = deepcopy(features["requests"][0])
    assert verify_source(json.loads(json.dumps(r, sort_keys=False)[::1])) == verify_source(r)
    swapped = dict(r, predictor_feed=r["serving_feed"], serving_feed=r["predictor_feed"])
    with pytest.raises(ValueError, match="incompatible source policy"):
        verify_source(swapped)
    with pytest.raises(ValueError):
        verify_source(dict(r, predictor_adapter="11c-legacy-v2"))


def test_holds_ordered_raw_and_scaled_equivalence(scored):
    slots, features = tail(scored)
    model, lock = scorer(scored)
    rows, stale = admit(features, slots)
    token = rows[0].policy.token
    x = np.array([r.x for r in rows], dtype=float)
    z = _raw(model._model, x)
    stored = json.loads((scored.scoring/"predictions.json").read_bytes())["pairs"]
    assert [p[0] for p in stored] == [r.uid for r in rows]
    for temperature in {model.temperature, 1.0}:
        one = replace(model, temperature=temperature)
        batch = probabilities(z, temperature)
        single = np.array([one.score(header(), r.x._asdict(), token=token)["probabilities"]
                           for r in rows])
        np.testing.assert_allclose(single, batch, rtol=0, atol=1e-12)
        if temperature == model.temperature:
            np.testing.assert_allclose(np.array([p[1] for p in stored]), batch, rtol=0, atol=1e-12)


# 6. Revisions may flip one known class to another with no finality rule.
def test_residual_known_class_flip_is_accepted(scored):
    slots, features = tail(scored)
    rows, _ = admit(features, slots)
    outcomes = json.loads(Path(scored.outcomes).read_bytes())
    r = next(q for q in rows if outcomes[q.uid]["receipts"][0][1]["y"] == 0)
    first = outcomes[r.uid]["receipts"][0]
    hit = first[1]["hit"]
    flipped = asdict(Evidence(r.uid, 1, None, hit, "S", True, "TSU"))
    outcomes[r.uid]["receipts"].append([first[0]+1, flipped])
    records = validate(rows, outcomes)       # target then stop: accepted, no error
    cutoff = json.loads(scored.plan.read_bytes())["calendar"]["limits"]["tail"]["cutoff"]
    _, chosen = asof(r, records[r.uid], cutoff, cutoff)
    assert chosen.y == 1


# 7. A caller error after intent retires the cohort although no outcome was read.
def test_residual_malformed_release_request_retires_cohort(scored, tmp_path):
    c = run.Custodian(copytree(scored.root, tmp_path/"typo"))
    run_id, end, support = release_args(c)
    with pytest.raises(ValueError, match="wrong cohort"):
        c.release(run_id + " ", end, support)
    assert c.audit()[-1]["step"] == "failed"
    assert not (c.root/"release-attempted").exists()
    with pytest.raises(ValueError, match="retired"):
        run.Custodian(c.root).release(run_id, end, support)


# 8. The release reducer accepts any valid simplex bound by the worker's own labels.
def test_residual_reducer_accepts_substituted_valid_triples(scored):
    from prob_model.priority11.l9.review import reconcile
    slots, features = tail(scored)
    rows, stale = admit(features, slots)
    p = json.loads((scored.scoring/"predictions.json").read_bytes())
    for pair in p["pairs"]:
        pair[1] = [1/3, 1/3, 1/3]          # not what the locked model produced
        pair[2] = [0.2, 0.3, 0.5]          # not what the frozen comparator produced
    pairs = reconcile(rows, stale, p, p["features"], p["lock"])
    assert len(pairs) == len(rows)


# 9. A hard link renames sealed outcomes into the scoring worker's allowlist.
def test_residual_hardlink_into_allowlisted_output(scored, tmp_path):
    c = run.Custodian(copytree(scored.root, tmp_path/"link"))
    script = r"""
import hashlib, os, sys
from pathlib import Path
from prob_model.priority11.l9.worker import file_guard
sys.addaudithook(file_guard(Path.cwd(), {"features.json", "predictions.json"}))
os.unlink("predictions.json")
os.link("../sealed/outcomes.json", "predictions.json")
print(hashlib.sha256(open("predictions.json", "rb").read()).hexdigest())
"""
    env = {"PYTHONPATH": f"{run.ROOT.parent}:{run.ROOT.parent/'src'}"}
    out = subprocess.run([sys.executable, "-B", "-P", "-c", script], cwd=c.scoring, env=env,
                         check=True, capture_output=True, text=True).stdout.strip()
    assert out == c.audit()[2]["outcomes"]
