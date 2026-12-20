from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import numpy as np

from prob_model.priority10 import power
from .data import Calendar
from .maths import probabilities
from .model import Frozen, Scorer, calibrate, digest, export, raw, train
from .pipeline import develop, evaluate, select
from .settings import FIXED, header
from .synthetic import generate


class PipelineTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.calendar = generate("directional")
        # Fail if any development step even requests the reserved tail.
        def earlier_only(span):
            if span.stop > 447:
                raise AssertionError("evaluation access during development")
            return Calendar.block(cls.calendar, span)

        with patch.object(cls.calendar, "block", side_effect=earlier_only):
            cls.lock = develop(cls.calendar)
        cls.base = cls.lock.base
        cls.temp = cls.calendar.block(range(367, 447))
        cls.test_block = cls.calendar.block(cls.lock.tail)

    def test_p10_splits_and_tail(self):
        folds, final = power.splits(928, 480, 80)
        for f, record in zip(folds, self.lock.report["folds"], strict=True):
            for name in ("fit", "temp", "select"):
                self.assertEqual(record[name]["span"], [f[name].start, f[name].stop])
        self.assertEqual(self.base.fit.span, final["fit"])
        self.assertEqual(self.lock.tail, final["evaluate"])
        self.assertEqual(self.base.tree_hash, self.lock.report["folds"][-1]["tree_hash"])
        self.assertEqual(self.base.sha, self.lock.report["folds"][-1]["scale"]["model_sha"])
        results = evaluate(self.lock, self.test_block)
        self.assertEqual(results["evaluation"]["known"] + sum(self.test_block.exclusions.values()),
                         sum(len(self.calendar.by_day[d]) for d in self.test_block.days))
        for name in ("raw", "locked", "scaled"):
            for metric, summary in results[name]["paired"].items():
                self.assertAlmostEqual(summary["delta"],
                                       results[name][metric] - results["baseline"][metric])
        with self.assertRaises(ValueError):
            evaluate(self.lock, self.temp)
        with self.assertRaises(ValueError):
            train(self.test_block, FIXED[0])

    def test_contamination_and_embargo(self):
        fit = self.base.fit
        for block in [fit, self.calendar.block(range(284, 324)),
                      self.calendar.block(range(326, 366)), self.test_block]:
            with self.assertRaises(ValueError):
                calibrate(self.base, block)
        with self.assertRaises(ValueError):
            calibrate(self.base, self.calendar.block(range(367, 449)), final=True)
        with self.assertRaises(ValueError):
            replace(self.temp, rows=(fit.rows[0], *self.temp.rows))
        with self.assertRaises(ValueError):
            replace(fit, rows=fit.rows[::-1])
        with self.assertRaises(ValueError):
            replace(fit, rows=fit.rows + (fit.rows[-1],))
        with self.assertRaises(ValueError):
            fit.before(replace(self.temp, rows=(replace(self.temp.rows[0], uid=fit.rows[0].uid),)))
        with self.assertRaises(ValueError):
            develop(generate("expiry", 119))

    def test_insufficient_support(self):
        fit = self.base.fit
        with self.assertRaises(ValueError):
            train(replace(fit, rows=tuple(r for r in fit.rows if r.y)), FIXED[0])
        inner = self.calendar.block(range(285, 325))
        selection = self.calendar.block(range(326, 366))
        with self.assertRaises(ValueError):
            select([(fit, inner, replace(selection, rows=selection.rows[:9]))], FIXED)
        thin = replace(inner, rows=inner.rows[:149])
        self.assertEqual(calibrate(self.base, thin).temperature, 1.)
        # Enough days overall and at least 30 target ticker-days but fewer
        # than ten target sessions.
        first = set(self.temp.days[:9])
        sparse = replace(self.temp, rows=tuple(
            r for r in self.temp.rows if r.y or r.session in first))
        self.assertGreaterEqual(len({r.key for r in sparse.rows if not r.y}), 30)
        result = calibrate(self.base, sparse, final=True)
        self.assertEqual(result.temperature, 1.)
        self.assertEqual(result.reason, "insufficient temperature support")

    def test_immutable_tree_and_calibration_failures(self):
        before = self.base.sha
        z = self.base.logits(self.temp)
        scale = calibrate(self.base, self.temp, final=True)
        self.assertIsNone(scale.reason)
        self.assertNotEqual(scale.temperature, 1.)
        self.assertEqual(self.base.sha, before)
        np.testing.assert_array_equal(self.base.logits(self.temp), z)
        self.assertEqual(train(self.base.fit, FIXED[0]).tree_hash, self.base.tree_hash)
        with patch.object(Frozen, "logits", return_value=np.zeros_like(z)):
            self.assertEqual(calibrate(self.base, self.temp, final=True), raw(self.base, "flat"))
        with patch.object(Frozen, "logits", return_value=np.full_like(z, np.nan)):
            with self.assertRaises(ValueError):
                calibrate(self.base, self.temp, final=True)

    def test_round_trip_nonunit_and_unavailable(self):
        scale = self.lock.diagnostic
        with TemporaryDirectory() as folder:
            path = Path(folder)
            expected = export(path, self.base, scale)
            scorer = Scorer.load(path, expected, runtime="draws-v1/directional")
            rows = self.test_block.rows[:10]
            p = probabilities(self.base.logits(self.test_block)[:10], scale.temperature)
            for r, truth in zip(rows, p, strict=True):
                reply = scorer.score(header(), r.x._asdict(), token=r.policy.token)
                self.assertAlmostEqual(sum(reply["probabilities"]), 1)
                np.testing.assert_allclose(reply["probabilities"], truth, rtol=0, atol=1e-12)
            for meta, features in [(dict(header(), schema="bad"), r.x._asdict()),
                                   (dict(header(), feature_order=[]), r.x._asdict()),
                                   (dict(header(), class_order=[]), r.x._asdict()),
                                   (header(), r.x[:-1]), (header(), [np.nan]*8)]:
                self.assertEqual(scorer.score(meta, features, token=r.policy.token).keys(), {"unavailable"})
            with patch.object(scorer._model, "predict", return_value=np.full((1, 3), np.inf)):
                self.assertEqual(scorer.score(header(), r.x._asdict(), token=r.policy.token).keys(), {"unavailable"})
            self.assertEqual(scorer.score(header(), r.x._asdict(), token=r.policy.token), reply)

    def test_mismatched_artifacts(self):
        with TemporaryDirectory() as folder:
            path = Path(folder)
            scale = self.lock.diagnostic
            with self.assertRaises(ValueError):
                export(path, self.base, replace(scale, model_sha="unrelated"))
            expected = export(path, self.base, scale)
            manifest = path / "manifest.json"
            payload = manifest.read_bytes()
            meta = json.loads(payload)
            for change in [dict(schema="old"), dict(feature_order=meta["feature_order"][::-1]),
                           dict(class_order=meta["class_order"][::-1]), dict(temperature=-1),
                           dict(setting=[6, 300]), dict(version="old"), dict(calibration_ids=None)]:
                bad = json.dumps(dict(meta, **change)).encode()
                manifest.write_bytes(bad)
                with self.assertRaises(ValueError):
                    Scorer.load(path, digest(bad), runtime="draws-v1/directional")
            manifest.write_text(json.dumps(dict(meta, temperature=1.2)))
            with self.assertRaises(ValueError):
                Scorer.load(path, expected, runtime="draws-v1/directional")
            manifest.write_bytes(payload)
            (path / "model.cbm").write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                Scorer.load(path, expected, runtime="draws-v1/directional")
