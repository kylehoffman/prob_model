import unittest
import pandas as pd
from coverage45 import HERE, select, eligible, panel, validate


class TestAdditionalCoverage(unittest.TestCase):
    def test_dates(self):
        self.assertFalse(eligible('2026-06-30','2026-08-11','2026-08-11'))
        self.assertTrue(eligible('2026-03-31','2026-05-20','2026-09-27'))
        self.assertFalse(eligible('2026-03-31','2026-05-20','2026-09-28'))
        self.assertIsNone(select('BABA','2026-10-09'))
        self.assertEqual(select('B','2026-08-11')[3],1676000000)
        self.assertEqual(select('B','2026-08-12')[3],1646000000)

    def test_units(self):
        validate()
        self.assertEqual(select('BABA','2026-08-14')[3],18580374278/8)
        self.assertEqual(select('TSM','2026-11-13')[3],25932370000/5)
        self.assertEqual(select('NU','2026-11-13')[3],3815933617)
        self.assertEqual(select('PSLV','2026-11-13')[3],608052775)
        self.assertLess(select('XBI','2026-08-14')[3],1e10)

    def test_reconcile(self):
        a=panel()
        self.assertEqual(a.groupby('route').size().to_dict(),
                         dict(foreign=43,issued_proxy=26,trust=30,net_assets=27,unverified=103))
        counts=pd.read_csv(HERE/'incremental_coverage.csv',keep_default_na=False)
        self.assertEqual(counts.groupby('route').passes.sum().to_dict(),
                         dict(foreign=43,issued_proxy=26,trust=30,net_assets=26,unverified=0))
        self.assertEqual(a.groupby(['symbol','route']).size().to_dict(),
                         counts.set_index(['symbol','route']).candidates.to_dict())
        self.assertEqual(len(a[a.route.isin(['foreign','trust']) & a.proxy]),71)
