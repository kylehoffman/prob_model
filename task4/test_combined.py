"""Offline checks against the Phase 0 reference samples. No API calls."""
import unittest
from unittest.mock import patch

from combined import estimate, listings
from cover_check import cover
from sources import roster


class JoinTests(unittest.TestCase):
    def test_ambiguous_symbol_is_excluded(self):
        early = roster('2016-01-05')
        self.assertGreater(len(set(r['name'] for r in early if r['symbol']=='B')),1)
        self.assertNotIn('B',listings('2016-01-05',False).index)

    def test_ticker_change_and_delisting(self):
        self.assertIn('META',listings('2022-06-08',False).index)
        self.assertNotIn('FB',listings('2022-06-08',False).index)
        self.assertIn('TWTR',listings('2022-10-20',False).index)
        self.assertNotIn('TWTR',listings('2022-11-02',False).index)

    @patch("combined.shares")
    def test_missing_and_stale(self, mocked):
        ls=listings('2026-12-11',False)
        row=dict(form='10-Q',filed='2026-10-22',end='2026-09-30',val=1000)
        mocked.return_value=[row]
        def attempt(volume):
            return estimate('AAPL','2026-12-11',ls,{'AAPL':320193},
                            {'AAPL':[dict(c=10,v=volume)]},False)
        self.assertEqual(attempt(0),('no price',None))
        self.assertEqual(attempt(1),('estimate',10000))
        mocked.return_value=[dict(row,end='2025-01-01')]
        self.assertEqual(attempt(1),('stale',None))
        mocked.return_value=[dict(row,filed='2026-12-11')]
        self.assertEqual(attempt(1),('no shares',None))

    def test_inline_scale_and_classes(self):
        facts=cover('APP',1751008,'2026-12-11',False)
        self.assertEqual(sorted(r[2] for r in facts),[30064000,301258000])


if __name__=='__main__':
    unittest.main()
