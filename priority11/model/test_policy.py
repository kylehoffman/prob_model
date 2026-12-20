"""Generated producer → join → fit → independent runtime → stateless scoring."""
from dataclasses import replace
import json
from pathlib import Path
from random import Random
from shutil import copyfile

import numpy as np
import pytest

from prob_model.priority11.integration import replay
from prob_model.priority11.model import model, policy
from prob_model.priority11.model.fields import current_features
from prob_model.priority11.model.data import Calendar, REQUEST, join
from prob_model.priority11.model.maths import probabilities
from prob_model.priority11.model.model import Scorer, calibrate, digest, export, raw, train
from prob_model.priority11.model.pipeline import select
from prob_model.priority11.model.settings import FIELDS, FIXED, FOLDS, header

RUNTIME = "scheduled-v1"


@pytest.fixture(scope="module")
def fitted():
    fold = FOLDS[0]
    calendar, _ = replay.generate(fold["temp"].stop, covered=True)
    base = train(calendar.block(fold["fit"]), FIXED[0])
    return base, calendar.block(fold["temp"])


@pytest.fixture
def artifact(tmp_path, fitted):
    base, _ = fitted
    expected = export(tmp_path, base, raw(base))
    return tmp_path, expected


def test_canonical_portable_and_ordered(tmp_path, monkeypatch):
    binding = policy.local(RUNTIME)
    spec = json.loads(binding.payload)
    assert policy.canonical(dict(reversed(list(spec.items())))) == binding.payload
    assert binding.token == digest(binding.payload)
    assert tuple(f["name"] for f in spec["features"]) == FIELDS
    assert all(f["unit"] and f["definition"] for f in spec["features"])
    assert str(policy.ROOT).encode() not in binding.payload
    assert spec["calendar"]["baseline"] == "11c-fictional-weekdays-v1"
    assert policy.document("h1-v1/null/901")["calendar"]["pandas_market_calendars"]
    for key, sha in spec["code_sha256"].items():
        assert not Path(key).is_absolute()
        if key.startswith("orb_scanner/"):
            continue
        src = policy.ROOT / key
        assert sha == digest(src.read_bytes())
        (tmp_path / key).parent.mkdir(parents=True, exist_ok=True)
        copyfile(src, tmp_path / key)
    monkeypatch.setattr(policy, "ROOT", tmp_path)
    assert policy.local(RUNTIME) == binding
    with pytest.raises(ValueError):
        policy.canonical({"bad": np.nan})


@pytest.mark.parametrize("path", [
    ("version",), ("feature_transport",), ("features", 0, "unit"), ("features", 7, "definition"),
    ("feature_order",), ("features",), ("class_order",), ("price_basis",),
    ("feeds", "training_predictor"), ("feeds", "serving_predictor"), ("feeds", "label"),
    ("code_sha256", "priority11/model/fields.py"), ("code_sha256", "task2/core.py"), ("code_sha256", "task2/volume.py"),
    ("adapters", "training"), ("adapters", "serving"), ("adapters", "label"),
    ("calendar", "exchange"), ("calendar", "baseline"),
    ("baseline", "volume_basis"), ("baseline", "vintage"), ("code_sha256", "priority11/baseline.py"),
    ("timing", "entry"), ("eligibility_policy",), ("conventions", "rvol"),
])
def test_consistent_but_wrong_policy(artifact, path):
    folder, _ = artifact
    file = folder / "manifest.json"
    meta = json.loads(file.read_bytes())
    target = meta["policy"]
    for k in path[:-1]:
        target = target[k]
    old = target[path[-1]]
    target[path[-1]] = old[::-1] if isinstance(old, list) else old + "-other"
    meta["policy_sha256"] = digest(policy.canonical(meta["policy"]))
    payload = policy.canonical(meta)
    file.write_bytes(payload)
    with pytest.raises(ValueError, match="runtime or local code"):
        Scorer.load(folder, digest(payload), runtime=RUNTIME)


def test_independent_runtime_and_fresh_code(artifact, fitted, monkeypatch):
    folder, expected = artifact
    for runtime in (None, True, {}, "", "unregistered", "short-v1"):
        with pytest.raises(ValueError, match="policy"):
            Scorer.load(folder, expected, runtime=runtime)
    original = policy.fingerprint
    monkeypatch.setattr(policy, "fingerprint",
                        lambda k: "0"*64 if k == "task2/core.py" else original(k))
    with pytest.raises(ValueError, match="local code"):
        Scorer.load(folder, expected, runtime=RUNTIME)
    base, _ = fitted
    with pytest.raises(ValueError, match="stale training"):
        train(base.fit, base.setting)
    with pytest.raises(ValueError, match="fit policy"):
        export(folder, base, raw(base))


def test_legacy_and_corrupt_binding(artifact):
    folder, expected = artifact
    file = folder / "manifest.json"
    meta = json.loads(file.read_bytes())
    old = {k: v for k, v in meta.items() if k not in ("artifact", "policy", "policy_sha256")}
    for change, reason in [(old, "legacy"), (dict(meta, policy_sha256=None), "policy digest"),
                           (dict(meta, policy=None), "policy digest"),
                           (dict(meta, artifact="old"), "unsupported artifact")]:
        payload = policy.canonical(change)
        file.write_bytes(payload)
        with pytest.raises(ValueError, match=reason):
            Scorer.load(folder, digest(payload), runtime=RUNTIME)
    duplicate = b'{"policy":null,' + policy.canonical(meta)[1:]
    file.write_bytes(duplicate)
    with pytest.raises(ValueError, match="duplicate"):
        Scorer.load(folder, digest(duplicate), runtime=RUNTIME)
    with pytest.raises(ValueError, match="wrong manifest"):
        Scorer.load(folder, expected, runtime=RUNTIME)


def test_source_verification_before_narrowing():
    requests, path = replay.morning("2040-01-03", "test", Random(3), covered=True)
    r = requests[0]
    label = dict(request_id=r["request_id"], outcome=None, reason="gap", hit_ns=None)
    clean = {k: r[k] for k in REQUEST}
    with pytest.raises(ValueError, match="missing request policy"):
        join(header(), [clean], [label])
    for key in policy.PINS:
        with pytest.raises(ValueError):
            join(header(), [{k: v for k, v in r.items() if k != key}], [label])
        with pytest.raises(ValueError, match="policy"):
            join(header(), [dict(r, **{key: "wrong"})], [label])
    other = dict(requests[1], **replay.policy(False))
    labels = [label, dict(label, request_id=other["request_id"])]
    with pytest.raises(ValueError, match="mixed"):
        join(header(), [r, other], labels)
    with pytest.raises(ValueError):
        replay.connect([r, other], {("test", path["session"]): path}, {}, covered=True)


def test_producer_cannot_interchange_feed_roles():
    pins = replay.policy(True)
    assert pins["predictor_feed"] != pins["serving_feed"] != pins["label_feed"]
    source = {k: v for k, v in pins.items() if k not in ("policy_token", "snapshot_id")}
    for key in source:
        with pytest.raises(ValueError, match="producer policy"):
            policy.declare(RUNTIME, **{**source, key: "other"})


def test_rows_bound_through_selection_calibration_and_batch_prediction(fitted):
    base, temp = fitted
    first, *rest = base.fit.rows
    other = policy.producer("short-v1")
    for bad in (None, other, replace(first.policy, token="0"*64)):
        with pytest.raises(ValueError, match="polic"):
            replace(base.fit, rows=(replace(first, policy=bad), *rest))
    unknown = replace(first, policy=other, y=None, reason="gap")
    with pytest.raises(ValueError, match="mixed"):
        Calendar(base.fit.days, [unknown, *rest])
    wrong = replace(temp, rows=tuple(replace(r, policy=other) for r in temp.rows))
    with pytest.raises(ValueError, match="policy"):
        calibrate(base, wrong)
    with pytest.raises(ValueError, match="policy"):
        base.logits(wrong)
    assert base.fit.x.shape[1] == len(FIELDS) == 8


def test_disallow_pooling_distinct_policies_across_folds():
    from prob_model.priority11.model.synthetic import generate

    folds = []
    for scenario, fold in zip(("expiry", "directional"), FOLDS):
        calendar = generate(scenario, fold["select"].stop)
        folds.append(tuple(calendar.block(fold[k]) for k in ("fit", "temp", "select")))
    with pytest.raises(ValueError, match="mixed row policies"):
        select(folds, FIXED)


def test_press_callback_token_follows_the_producer(artifact):
    folder, expected = artifact
    scorer = Scorer.load(folder, expected, runtime=RUNTIME)
    results = []

    def press(engine, t, uid, token):
        state = engine.press(t, uid)
        results.append(scorer.score(header(), current_features(engine, state, t), token=token))
        return state

    for covered in (True, False):
        replay.morning("2040-01-03", "test", Random(3),
                       on_press=press, covered=covered)
    assert all(set(result) == {"probabilities"} for result in results[:2])
    assert all(set(result) == {"unavailable"} for result in results[2:])
    assert len(results) == 4


def test_reload_and_stateless_failures(artifact, fitted, monkeypatch):
    folder, expected = artifact
    base, block = fitted
    row = block.rows[0]
    token = row.policy.token
    stale = replay.policy(False)["policy_token"]
    spec = json.loads((folder / "manifest.json").read_bytes())
    assert spec["policy_sha256"] == digest(policy.canonical(spec["policy"])) == token
    assert spec["policy"] == policy.document(RUNTIME)
    truth = probabilities(base.logits(block))[0]
    scorers = [Scorer.load(folder, expected, runtime=RUNTIME) for _ in range(2)]

    def forbidden(*args, **kwargs):
        pytest.fail("unexpected file or digest work during scoring")

    monkeypatch.setattr(Path, "read_bytes", forbidden)
    monkeypatch.setattr(Path, "read_text", forbidden)
    monkeypatch.setattr(policy, "sha256", forbidden)
    monkeypatch.setattr(model, "digest", forbidden)
    good = scorers[0].score(header(), row.x._asdict(), token=token)
    assert sum(good["probabilities"]) == pytest.approx(1, abs=1e-12)
    np.testing.assert_allclose(good["probabilities"], truth, rtol=0, atol=1e-12)
    scorer = scorers[1]
    assert scorer.score(header(), row.x._asdict(), token=token) == good
    assert set(scorer.score(header(), row.x._asdict())) == {"unavailable"}

    class PretendToken(str):
        pass

    for bad in (None, False, 1, [], {}, np.array([token]), token.encode(), PretendToken(token),
                "", "0"*64, token.upper(), token+" ", stale):
        assert scorer.score(header(), row.x._asdict(), token=token) == good
        failure = scorer.score(header(), row.x._asdict(), token=bad)
        assert set(failure) == {"unavailable"} and "policy token" in failure["unavailable"]


def test_named_boundary_rejects_positional_and_wrong_keys(artifact, fitted):
    from prob_model.priority11.model.fields import Features

    assert Features._fields == FIELDS
    assert policy.document(RUNTIME)["feature_transport"] == "named-object-v1"
    folder, expected = artifact
    scorer = Scorer.load(folder, expected, runtime=RUNTIME)
    row = fitted[1].rows[0]
    x = row.x._asdict()
    token = row.policy.token

    def score(values):
        return scorer.score(header(), values, token=token)

    good = score(x)
    assert set(good) == {"probabilities"}
    # Canonical JSON sorts keys. Only names, never insertion order, define the matrix.
    assert score(json.loads(json.dumps(x, sort_keys=True))) == good
    assert score(dict(reversed(list(x.items())))) == good
    swapped = list(row.x)
    assert swapped[4] != swapped[5]
    swapped[4], swapped[5] = swapped[5], swapped[4]
    strict_prefix = [*row.x[:7], 2]
    missing = {k: v for k, v in x.items() if k != "extension_r"}
    for bad in (swapped, strict_prefix, tuple(row.x), row.x, missing,
                dict(missing, count=2), dict(x, count=2), dict(x, log_open_rvol=True),
                dict(x, log_minute_rvol=float("nan"))):
        assert set(score(bad)) == {"unavailable"}
        assert score(x) == good


def test_observer_adapter_checks_distinct_rvol_and_arm():
    from prob_model.task2.core import State

    def probe(engine, t, uid, token):
        state = engine.press(t, uid)
        fields = current_features(engine, state, t)
        assert tuple(fields) == FIELDS
        assert tuple(fields.values()) == state.vector
        assert fields["log_open_rvol"] != fields["log_minute_rvol"]
        swapped = list(state.vector)
        swapped[4], swapped[5] = swapped[5], swapped[4]
        with pytest.raises(ValueError, match="disagrees"):
            current_features(engine, replace(state, vector=tuple(swapped)), t)
        with pytest.raises(ValueError, match="current-arm"):
            current_features(engine, State("ok", vector=(*state.vector[:7], 2)), t)
        with pytest.raises(ValueError, match="current-arm"):
            current_features(engine, state, t+1)
        return state

    for seed in (3, 4):
        replay.morning("2040-01-03", "test", Random(seed), on_press=probe, covered=True)


def test_training_rejects_anonymous_features_before_unknown_exclusion():
    requests, _ = replay.morning("2040-01-03", "test", Random(3), covered=True)
    r = requests[0]
    x = r["features"]
    lab = dict(request_id=r["request_id"], outcome=None, reason="gap", hit_ns=None)
    row, = join(header(), [dict(r, features=dict(reversed(list(x.items()))))], [lab])
    assert row.x._asdict() == x
    for bad in (list(x.values()), [*row.x[:7], 2], dict(x, excursion=1)):
        with pytest.raises(ValueError, match="named"):
            join(header(), [dict(r, features=bad)], [lab])
