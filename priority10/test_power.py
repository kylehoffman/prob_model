"""Offline unit tests. Use unittest discovery from scanner root."""
from itertools import product
from math import log
import unittest

import numpy as np

if __package__:
    from . import power as p
else:
    import power as p


class Scores(unittest.TestCase):
    def test_direction_and_class_order(self):
        baseline = p.losses([[.25, .25, .50]] * 3, [0, 1, 2])
        richer = p.losses([[.45, .15, .40]] * 3, [0, 1, 2])
        diff = richer - baseline
        self.assertAlmostEqual(diff[0, 2], log(.5 / .75))
        self.assertGreater(diff[1, 2], 0)
        self.assertTrue(np.isnan(diff[2, 2]))
        self.assertAlmostEqual(richer[0, 3], .55**2 + .15**2 + .40**2)
        self.assertAlmostEqual(richer[2, 1], -log(.40))

    def test_decomposition_common_weights_and_boundaries(self):
        w = np.array([.5, .5, 1., 1., .25])
        y = np.array([0, 2, 1, 2, 0])
        nll, expiry, binary, _ = p.losses(
            [[1, 0, 0], [.5, .3, .2], [0, 0, 1], [0, 1, 0], [.4, .3, .3]], y
        ).T
        resolved = y != 2
        self.assertTrue(np.isfinite(nll).all())
        self.assertAlmostEqual(binary[2], log(2))
        self.assertAlmostEqual(
            np.average(nll, weights=w),
            np.average(expiry, weights=w) + w[resolved].sum() / w.sum()
            * np.average(binary[resolved], weights=w[resolved]),
        )

    def test_expiry_only_gain(self):
        a = p.losses([[.4, .4, .2]] * 2, [0, 1])
        b = p.losses([[.2, .2, .6]] * 2, [0, 1])
        self.assertTrue(np.all(a[:, 0] < b[:, 0]))
        np.testing.assert_allclose(a[:, 2], b[:, 2])

    def test_invalid_triples_and_unknowns_rejected(self):
        for prob, label in (([1, 0, 0], -1), ([.4, .3, .2], 0),
                            ([-.1, 1., .1], 1), ([.2, np.nan, .8], 2)):
            with self.assertRaises(ValueError):
                p.losses([prob], [label])

    def test_admissible_completion_outer_bounds(self):
        t = [-1., .4, .8, -.2, 1.]
        s = [.2, -.6, .1, -.8, -1.]
        allowed = ["T", "TS", "TSU", "TU", "U"]
        for groups in ([0] * 5, [0, 0, 1, 1, 2], [0, 0, 0, 1, 1]):
            brute = []
            for labels in product(*allowed):
                vals = [dict(T=a, S=b, U=np.nan)[y] for a, b, y in zip(t, s, labels)]
                x, w = p.daily_totals(vals, groups, ["A"] * 5, 3, "session")
                brute.append(x.sum() / w.sum())
            np.testing.assert_allclose(p.resolved_envelope(t, s, allowed, groups),
                                       [min(brute), max(brute)])
        self.assertTrue(np.isnan(p.resolved_envelope([1], [1], ["U"], [0])).all())


class Aggregation(unittest.TestCase):
    def test_weights_and_empty_day(self):
        # A repeats in the same session and again on a different day.
        args = ([1, 1, 4, 6, np.nan], [0, 0, 0, 2, 3], list("AABAC"), 4)
        for mode, expected in (("event", 3.), ("ticker_day", 11 / 3), ("session", 4.)):
            x, w = p.daily_totals(*args, mode)
            self.assertAlmostEqual(float(p.ratio(x.sum(), w.sum())), expected)
            np.testing.assert_array_equal(w[[1, 3]], [0, 0])
        with self.assertRaises(ValueError):
            p.daily_totals([1], [-1], ["A"], 4)

    def test_zero_risk_set(self):
        x, w = p.daily_totals([np.nan], [3], ["X"], 400)
        d, widths = p.paired_bands(x, w)
        self.assertTrue(np.isnan(d))
        self.assertTrue(np.isnan(p.conservative_half(widths)))
        self.assertFalse(p.primary_screen(d, p.conservative_half(widths)))

    def test_duplicates_do_not_shrink_cluster_uncertainty(self):
        daily = np.random.default_rng(91).normal(-.005, .1, 480)
        for mode in ("event", "ticker_day", "session"):
            def estimate(copies):
                x, w = p.daily_totals(np.repeat(daily, copies),
                                      np.arange(480).repeat(copies),
                                      ["A"] * (480 * copies), 480, mode)
                self.assertEqual(np.count_nonzero(w), 480)
                d, widths = p.paired_bands(x, w)
                return [d, *widths.values(), p.conservative_half(widths)]
            orig = estimate(1)
            self.assertGreater(orig[-1], 0)
            np.testing.assert_allclose(orig, estimate(50), rtol=1e-12)

    def test_t_critical_and_hand_check(self):
        self.assertAlmostEqual(p.critical(9), 2.26215716, places=7)
        self.assertAlmostEqual(p.critical(19), 2.09302405, places=7)
        x = np.arange(10.)
        d, widths = p.paired_bands(x, np.ones(10), lengths=(1,))
        self.assertEqual(d, 4.5)
        self.assertAlmostEqual(widths[1], p.critical(9) * x.std(ddof=1) / np.sqrt(10))
        with self.assertRaises(ValueError):
            p.paired_bands(np.ones(111), np.ones(111))


class Design(unittest.TestCase):
    def test_embargoes_and_expanding_history(self):
        folds, final = p.splits(928, 480)
        self.assertEqual([len(f["fit"]) for f in folds], [120, 202, 284])
        for f in folds + [final]:
            blocks = list(f.values())
            for left, right in zip(blocks, blocks[1:]):
                self.assertGreaterEqual(right.start - left.stop, 1)
        for prev, after in zip(folds, folds[1:]):
            self.assertEqual(prev["select"].stop + 1, after["temp"].start)
        self.assertEqual(final["fit"], folds[-1]["fit"])
        self.assertEqual(final["temp"], range(367, 447))
        self.assertEqual(final["evaluate"], range(448, 928))
        self.assertEqual(p.splits(1000, 480)[1]["evaluate"].stop, 1000)
        for n in (72, 927):
            with self.assertRaises(ValueError):
                p.splits(n, 480)

    def test_decision_edges(self):
        self.assertTrue(p.primary_screen(-.005, .004))
        self.assertFalse(p.primary_screen(-.005, .005))
        self.assertFalse(p.primary_screen(-.004999, .001))
        self.assertFalse(p.primary_screen(-.020, .004001))
        self.assertFalse(p.primary_screen(.005, .001))
        self.assertFalse(p.primary_screen(-.006, 0))
        self.assertFalse(p.primary_screen(np.nan, .001))
        self.assertTrue(np.isnan(p.conservative_half({10: .001, 20: .001, 40: 0.})))
        self.assertAlmostEqual(p.conservative_half({10: .002, 20: .002, 40: .002}), .0023)

    def test_population_gain_and_design(self):
        for case, gain in product(p.CASES, p.GAINS):
            b, sd, var, t, stop = p.moments(case, gain)
            target = case.q0 + np.array([-b, b])
            self.assertAlmostEqual((target * t + (1 - target) * stop).mean(), -gain)
            self.assertGreater(sd * var, 0)
            self.assertEqual(p.size(case)[2] % 40, 0)
        self.assertGreater(p.size(p.STRESS)[2], p.size(p.HIGH)[2])
        self.assertGreater(p.size(p.CENTRAL)[2], p.CAP)
        self.assertAlmostEqual(p.CENTRAL.k * (1 + p.CENTRAL.repeat), 2.5)

    def test_design_power_and_budget_vetoes(self):
        rows = [dict(true_gain_nats=g, design_sessions=400, sessions=480,
                     sign_rate=.025, sign_mc95_hi=.035, sign_mc95_lo=.80,
                     screen_and_counts_mc95_lo=.80) for g in p.GAINS]
        self.assertTrue(p.qualifies(rows))
        for i, key, value in [(0, "sessions", 520), (0, "design_sessions", 520),
                              (0, "sign_rate", .026), (1, "sign_mc95_lo", .799),
                              (2, "screen_and_counts_mc95_lo", .799)]:
            check = [dict(row) for row in rows]
            check[i][key] = value
            self.assertFalse(p.qualifies(check))

    def test_seed_and_totals(self):
        a = p.simulate(p.CENTRAL, 480, 96, 314)
        b = p.simulate(p.CENTRAL, 480, 96, 314)
        np.testing.assert_array_equal(a, b)
        self.assertFalse(np.array_equal(a, p.simulate(p.CENTRAL, 480, 96, 315)))
        np.testing.assert_array_equal(a[0][:, 4], a[-1][:, 4])
        row = p.summarize(p.CENTRAL, 480, .01, a[-1], 314)
        self.assertAlmostEqual(row["expected_genuine_presses"], 1200)
        self.assertAlmostEqual(row["mean_resolved_units"] / row["expected_resolved_units"],
                               1., delta=.04)
        self.assertAlmostEqual(row["mean_delta_nats"], -.01, delta=.002)
        self.assertGreater(p.wilson(0, p.TRIALS)[1], 0)


if __name__ == "__main__":
    unittest.main()
