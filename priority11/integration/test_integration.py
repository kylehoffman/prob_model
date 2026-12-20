"""Offline tests crossing the boundaries between observation, labeling and scoring."""
from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
import json
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

import numpy as np
import pytest

from prob_model.priority11.labels import LabelConflictError, fake_path, label
from prob_model.priority11.model.data import Calendar, weights
from prob_model.priority11.model.model import Scorer, export
from prob_model.priority11.model.pipeline import develop, evaluate
from prob_model.priority11.model.settings import SLOTS, header
from .replay import BASIS, connect, generate, morning, policy


def test_example_crosses_both_interfaces():
    example = json.loads((Path(__file__).parents[1] / "example.json").read_text())
    assert {k: example[k] for k in header()} == header()
    r = dict(example["request"], **policy())
    r["features"] = dict(zip(example["feature_order"], r["features"], strict=True))
    t = r["t_ns"]
    p = fake_path(r, example["path"]["trades"], [(t, t + 4_000_000_000)])
    assert label(r, p) == example["expected_label"]
    row, = connect([r], {(r["security_id"], r["session"]): p}, {r["request_id"]: r["cutoff_ns"]})
    assert row.x == tuple(r["features"][k] for k in header()["feature_order"]) and row.y == 0


@pytest.fixture(scope="module")
def pair():
    requests, path = morning("2040-01-03", "fictional", Random(3))
    key = path["security_id"], path["session"]
    return requests, {key: path}, {r["request_id"]: r["cutoff_ns"]+1 for r in requests}


def test_idempotency_accounting_and_conflicts(pair):
    req, paths, ready = pair
    rows = connect([req[1], req[0], deepcopy(req[0])], paths, ready)
    assert rows == connect(*pair)
    assert len(rows) == 2 and rows[0].t < rows[1].t and rows[0].key == rows[1].key
    np.testing.assert_array_equal(weights(rows), [.5, .5])
    with pytest.raises(LabelConflictError):
        connect([*req, dict(req[0], entry="999")], paths, ready)


def test_bad_paths_and_metadata(pair):
    req, paths, ready = pair
    key, p = next(iter(paths.items()))
    for bad in ({}, {key: dict(p, security_id="other")}, {key: dict(p, session="2040-01-04")},
                {key: dict(p, price_basis="wrong")}, {key: dict(p, basis=BASIS)}):
        with pytest.raises(ValueError):
            connect(req, bad, ready)
    for attr in (dict(price_basis=None), dict(valid=False), dict(outcome="target")):
        with pytest.raises(ValueError):
            connect([dict(req[0], **attr), req[1]], paths, ready)
    with pytest.raises(ValueError):
        connect(req, paths, {})


def test_independent_suffix_does_not_rewrite_features(pair):
    requests, paths, receipts = pair
    r = requests[-1]
    key, p = next(iter(paths.items()))
    ns = r["t_ns"] + 1
    x = []
    for y, multiplier in enumerate((1, -1, 0)):
        price = Decimal(r["entry"])+r["side"]*multiplier*3
        changed = fake_path(r, [(ns, str(price))], [(requests[0]["t_ns"], r["cutoff_ns"])])
        row = connect(requests, {key: changed}, receipts)[-1]
        assert row.y == y
        x.append(row.x)
    assert x[0] == x[1] == x[2] == tuple(r["features"][k] for k in header()["feature_order"])
    altered = {key: dict(p, gaps=[[ns, ns]])}
    rows = connect(requests, altered, receipts)
    assert rows[-1].y is None and rows[-1].x == x[0]
    block = Calendar([key[1]], rows).block(range(1))
    assert rows[-1] not in block.rows and block.exclusions["unknown/gap_before_resolution"] >= 1


def test_short_replay_cannot_train():
    calendar, counts = generate()
    assert counts["first"] == dict(target=248, stop=6074, incomplete_coverage=742,
                                   gap_before_resolution=23, ambiguous_same_timestamp_order=17)
    assert counts["second"] == dict(target=1610, stop=2693, incomplete_coverage=2568,
                                    gap_before_resolution=107, ambiguous_same_timestamp_order=126)
    assert counts["oracle_checked"] == 13742
    with pytest.raises(ValueError, match="insufficient selection support"):
        develop(calendar, grid=True)


def test_frozen_model_and_isolated_tail():
    calendar, counts = generate(covered=True)
    assert counts["oracle_checked"] > 0 and counts["retries"] + counts["empty_slots"] == SLOTS
    lock = develop(calendar)
    tail = calendar.block(lock.tail)
    excluded = {r.uid for day in calendar.days for r in calendar.by_day[day] if r.y is None}
    assert excluded and excluded.isdisjoint(r.uid for r in lock.base.fit.rows)
    assert excluded.isdisjoint(r.uid for r in tail.rows)
    assert lock.base.fit.x.shape[1] == len(header()["feature_order"]) == 8
    with pytest.raises(ValueError, match="contaminated"):
        replace(lock.base.fit, rows=(next(r for d in lock.base.fit.days
                                          for r in calendar.by_day[d] if r.y is None),))
    # Same length and integer range, but deliberately overlap calibration dates.
    wrong = replace(calendar.block(range(367, 847)), span=lock.tail)
    with pytest.raises(ValueError, match="evaluation tail"):
        evaluate(lock, wrong)
    expected = evaluate(lock, tail)
    assert expected["evaluation"]["known"] == len(tail.rows)
    # Withhold every evaluation observation and label. Development must match.
    prefix = [r for d in calendar.days[:lock.tail.start] for r in calendar.by_day[d]]
    blinded = develop(Calendar(calendar.days, prefix))
    assert blinded.base.tree_hash == lock.base.tree_hash
    assert blinded.scale.temperature == lock.scale.temperature
    assert blinded.diagnostic.temperature == lock.diagnostic.temperature
    assert blinded.report["raw_grid"] == lock.report["raw_grid"]
    # Synthetic scoring must also work before we know whether a label will exist.
    unknown = next(r for d in tail.days for r in calendar.by_day[d] if r.y is None)
    with TemporaryDirectory() as tmp:
        path = Path(tmp)
        scorer = Scorer.load(path, export(path, lock.base, lock.scale), runtime="scheduled-v1")
        result = scorer.score(header(), unknown.x._asdict(), token=unknown.policy.token)
        assert len(result["probabilities"]) == 3 and sum(result["probabilities"]) == pytest.approx(1)
        assert set(scorer.score(header(), unknown.x[:-1], token=unknown.policy.token)) == {"unavailable"}


def test_coverage_only_affects_labels_and_exclusions(pair):
    requests, paths, receipts = pair
    key, p = next(iter(paths.items()))
    expected = connect(*pair)
    for attr, reason in [({"coverage": None}, "missing_coverage"),
                         ({"label_feed": "sampled"}, "coverage_context_mismatch"),
                         ({"snapshot_id": "older"}, "coverage_context_mismatch")]:
        rows = connect(requests, {key: dict(p, **attr)}, receipts)
        assert [r.x for r in rows] == [r.x for r in expected]
        assert all(r.y is None and r.reason == reason for r in rows)
        block = Calendar([key[1]], rows).block(range(1))
        assert not block.rows and block.exclusions == {"unknown/" + reason: 2}
