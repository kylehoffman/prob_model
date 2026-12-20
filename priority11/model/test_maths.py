from dataclasses import replace
from unittest import TestCase

import numpy as np

from .data import weights
from .maths import fit_baseline, inverse_temperature, probabilities, summarize
from .pipeline import choose, prefer_scaled, size_temperature
from .synthetic import generate


class TemperatureTests(TestCase):
    def test_weighted_known_optimum_and_offset(self):
        # Identical logits, with weighted empirical probabilities 4:1:1.
        z = np.tile([np.log(2), 0, 0], (3, 1)) + np.arange(3)[:, None]*1000
        beta, reason = inverse_temperature(z, [0, 1, 2], [1, .25, .25])
        self.assertIsNone(reason)
        self.assertAlmostEqual(beta, 2, places=9)
        np.testing.assert_allclose(probabilities(z, 1/beta)[0], np.array([4, 1, 1])/6)

    def test_extreme_flat_absent_and_boundaries(self):
        z = np.eye(3)*1e6
        np.testing.assert_equal(probabilities(z, .1), np.eye(3))
        for logits, y, expected in [(z, [0, 1, 2], "boundary"),
                                    (z, [1, 2, 0], "boundary"),
                                    (z, [1, 1, 0], "absent class"),
                                    (np.ones((3, 3)), [0, 1, 2], "flat")]:
            self.assertEqual(inverse_temperature(logits, y, [1]*3), (None, expected))

    def test_invalid(self):
        for v in [np.nan, np.inf, -np.inf]:
            with self.assertRaises(ValueError):
                inverse_temperature(np.full((3, 3), v), [0, 1, 2], [1]*3)
        for w in [[0, 1, 1], [-1, 1, 1], [np.nan, 1, 1], [1]]:
            with self.assertRaises(ValueError):
                inverse_temperature(np.eye(3), [0, 1, 2], w)
        for y in [[0, 1, 3], [1., 1., 2.], [0, None, 2]]:
            with self.assertRaises(ValueError):
                inverse_temperature(np.eye(3), y, [1]*3)
        for t in [0, -1, np.inf, np.nan, 11]:
            with self.assertRaises(ValueError):
                probabilities(np.eye(3), t)

    def test_selection_ties_and_scaling_vetoes(self):
        scores = {(6, 100): dict(resolved=.5, nll=1), (4, 300): dict(resolved=.5, nll=1),
                  (4, 100): dict(resolved=.5 + 5e-11, nll=1 + 5e-11)}
        self.assertEqual(choose(scores), (4, 100))
        scores[4, 100]["nll"] = 1.1
        self.assertEqual(choose(scores), (4, 300))
        scores[6, 100]["resolved"] = .499
        self.assertEqual(choose(scores), (6, 100))
        raw = dict(resolved=.5, nll=1, brier=.4, residual=[-.01, 0, .01])
        good = dict(raw, nll=.998)
        changes = [-.003, -.002, .001]
        self.assertTrue(prefer_scaled(raw, good, changes))
        for patch in [dict(nll=.9999), dict(resolved=.501), dict(brier=.401),
                      dict(residual=[-.016, 0, .016])]:
            self.assertFalse(prefer_scaled(raw, dict(good, **patch), changes))
        self.assertFalse(prefer_scaled(raw, good, [-.01, 0, 0]))


class WeightTests(TestCase):
    def test_reweight_resolved_and_decompose(self):
        r = generate("expiry", 1).block(range(1)).rows[0]
        rows = [replace(r, y=0), replace(r, y=2, uid="b"),
                replace(r, y=1, uid="c", security="other")]
        np.testing.assert_equal(weights(rows), [.5, .5, 1])
        p = np.array([[.4, .1, .5], [.2, .3, .5], [.5, .5, 0]])
        m = summarize(rows, p)
        self.assertAlmostEqual(m["resolved"], -np.log([.8, .5]).mean())
        self.assertAlmostEqual(m["resolved_mass"], .75)
        self.assertNotAlmostEqual(m["resolved"], m["inherited"])
        self.assertAlmostEqual(m["nll"], m["expiry"] + .75*m["inherited"])
        self.assertEqual(m["floor_hits"], 1)
        self.assertIsNone(summarize(rows[1:2], p[1:2])["resolved"])
        for bad in [[.1, .2, .6], [1.1, 0, -.1], [np.nan, 0, 1]]:
            with self.assertRaises(ValueError):
                summarize(rows[:1], np.array([bad]))

    def test_baseline_independent_gradient_and_constant(self):
        b = generate("expiry", 20).block(range(20))
        b = replace(b, rows=tuple(replace(r, x=r.x._replace(side=1)) for r in b.rows))
        model = fit_baseline(b)
        self.assertEqual(model.scale[1], 0)
        w = weights(b.rows)
        x = b.x[:, :2]
        mean = (w @ x)/w.sum()
        np.testing.assert_allclose(mean, model.mean)
        std = np.sqrt(w @ (x[:, 0]-mean[0])**2 / w.sum())
        self.assertAlmostEqual(model.scale[0], 1/std)
        err = w[:, None]*(model.predict(b.x) - np.eye(3)[b.y])
        grad = ((x-mean)*model.scale).T @ err + model.coef[:-1]
        self.assertLessEqual(abs(grad).max(), 1e-7)
        self.assertLessEqual(abs(err.sum(axis=0)).max(), 1e-7)
        self.assertAlmostEqual(model.coef[-1].sum(), 0)
        self.assertLessEqual(model.gradient, 1e-7)

    def test_sizing_zero_and_sparse(self):
        prefix = generate("expiry", 120).block(range(120))
        self.assertEqual(size_temperature(prefix)[:2], (80, True))
        sparse = replace(prefix, rows=tuple(r for r in prefix.rows if r.security.endswith("00")))
        self.assertGreater(size_temperature(sparse)[0], 80)
        absent = replace(prefix, rows=tuple(r for r in prefix.rows if r.y != 1))
        self.assertEqual(size_temperature(absent)[:2], (80, False))
