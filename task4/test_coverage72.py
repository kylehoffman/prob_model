"""Offline checks against the frozen 72-session sample."""
import unittest
import pandas as pd
from coverage72 import HERE, annotate, archive, flags, inputs, ids


class CoverageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = flags(annotate(archive()))

    def test_reference_dates(self):
        a = self.a
        self.assertTrue((a.roster_day <= a.refresh).all())
        self.assertTrue((a.refresh <= a.day).all())
        self.assertEqual(a.refresh.nunique(), 22)
        self.assertEqual(a.listing.value_counts().to_dict(), {'Stock':828,'ETF':57,'absent':1})

    def test_class_lookup(self):
        lookup = ids()
        for sym in ['GOOGL','RBLX','NKE','BRK/B','HRL','DELL','GOOG']:
            row = next(self.a.loc[self.a.symbol == sym].itertuples())
            reason, shares, pooled = inputs(row, lookup)
            self.assertEqual(reason, 'classes')
            self.assertGreater(shares, 0)
            if sym != 'DELL':
                self.assertEqual(pooled, 0)

    def test_summaries(self):
        for key in ['day','symbol']:
            df = pd.read_csv(HERE/f'coverage_by_{key}.csv', index_col=key, keep_default_na=False)
            self.assertTrue(df.candidates.equals(self.a.groupby(key).size()))
            self.assertTrue((df.simple <= df.seven).all())
            self.assertTrue((df.simple <= df.traded).all())
            self.assertTrue((df[['seven','traded']].max(axis=1) <= df.combined).all())
            self.assertTrue((df.lost_combined == df.candidates - df.combined).all())
            self.assertEqual(df[['simple','seven','traded','combined']].sum().tolist(), [472,514,638,647])
