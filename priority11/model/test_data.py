"""No dependencies on observation or future-path implementations."""
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
from unittest import TestCase

from .data import Calendar, NS, join
from .policy import producer
from .settings import header
from .synthetic import generate


class InterfaceTests(TestCase):
    def setUp(self):
        self.case = json.loads((Path(__file__).parents[1] / "example.json").read_text())
        self.r = dict(self.case["request"], **producer("short-v1").pins())
        self.r["features"] = dict(zip(self.case["feature_order"], self.r["features"], strict=True))
        self.label = self.case["expected_label"]
        self.meta = {k: self.case[k] for k in header()}

    def test_example_and_new_press(self):
        original = deepcopy(self.case)
        later = dict(self.r, request_id="again", t_ns=self.r["t_ns"] + 1,
                     features=dict(self.r["features"], seconds_left=3239.999999999))
        labels = [dict(self.label, request_id="again", hit_ns=None, outcome="unresolved"),
                  self.label]
        rows = join(self.meta, [later, self.r], labels)
        self.assertEqual([r.y for r in rows], [0, 2])
        self.assertEqual(rows[0].x, tuple(self.case["request"]["features"]))
        self.assertEqual(self.case, original)
        self.assertEqual(join(self.meta, [self.r, later], labels[::-1]), rows)

    def test_reject_unpaired_duplicate_or_conflicting(self):
        r, l = self.r, self.label
        for req, lab in [([r], []), ([], [l]), ([r, r], [l]),
                         ([r, dict(r, entry="9")], [l]), ([r], [l, l]),
                         ([r], [dict(l, request_id="else")])]:
            with self.assertRaises(ValueError):
                join(self.meta, req, lab)
        for ready in [{}, {r["request_id"]: r["t_ns"]}]:
            with self.assertRaises(ValueError):
                join(self.meta, [r], [l], available_ns=ready)

    def test_schema_and_values(self):
        for k, v in self.meta.items():
            with self.assertRaises(ValueError):
                join({**self.meta, k: v[::-1]}, [self.r], [self.label])
        bad = [dict(entry=1.), dict(atr="-1"), dict(atr="NaN"), dict(entry="0"),
               dict(security_id=" "), dict(side=True), dict(side=-1), dict(account=3),
               dict(session="2025-02-03"), dict(t_ns=1), dict(cutoff_ns=True),
               dict(features=[1, 2])]
        for j, value in enumerate([1, True, 0, float("nan"), -1., float("inf"), 7., -.1]):
            x = self.r["features"].copy()
            x[self.case["feature_order"][j]] = value
            bad.append(dict(features=x))
        for patch in bad:
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                join(self.meta, [dict(self.r, **patch)], [self.label])

    def test_bad_future(self):
        for patch in [dict(outcome=None, hit_ns=None), dict(outcome="other"),
                      dict(outcome="unresolved"), dict(reason="gap"), dict(hit_ns=None),
                      dict(hit_ns=self.r["t_ns"]), dict(hit_ns=self.r["cutoff_ns"]),
                      dict(path=[])]:
            with self.assertRaises(ValueError):
                join(self.meta, [self.r], [dict(self.label, **patch)])

    def test_clock_exclusions_and_no_future_predictor(self):
        unknown = dict(self.label, outcome=None, reason="gap", hit_ns=None)
        row, = join(self.meta, [self.r], [self.label])
        gap, = join(self.meta, [self.r], [unknown])
        self.assertEqual(row.x, gap.x)
        asof = row.end + 19800*NS
        examples = [row, replace(gap, uid="gap"), replace(row, uid="late", available=asof),
                    replace(row, uid="ok", available=asof-1)]
        block = Calendar([row.session], examples).block(range(1))
        self.assertEqual(block.exclusions, {"unknown/gap": 1, "unavailable": 2})
        self.assertEqual([r.uid for r in block.rows], ["ok"])
        with self.assertRaises(ValueError):
            replace(block, rows=(examples[2],))
        with self.assertRaises(ValueError):
            Calendar([row.session], [replace(row, end=asof+1)])

    def test_fictional_laws_share_covariates_and_expiry(self):
        a, b = [generate(s, 46) for s in ("expiry", "directional")]
        self.assertEqual(a.by_day, generate("expiry", 46).by_day)
        self.assertEqual(sum(not v for v in a.by_day.values()), 2)
        self.assertEqual(a.days, b.days)
        rows = [r for day in a.by_day.values() for r in day]
        self.assertEqual({r.y for r in rows}, {None, 0, 1, 2})
        self.assertGreater(len(rows), len({r.key for r in rows}))
        self.assertEqual({r.x[1] for r in rows}, {-1, 1})
        other = [r for day in b.by_day.values() for r in day]
        self.assertEqual([(r.x, r.y == 2, r.reason) for r in rows],
                         [(r.x, r.y == 2, r.reason) for r in other])
        self.assertTrue(any(x.y != y.y for x, y in zip(rows, other, strict=True)))
