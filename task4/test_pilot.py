"""Availability regression checks. Historical fixtures use only the isolated SEC cache."""
import unittest
from pilot import known, shares


class TestPilot(unittest.TestCase):
    def test_no_lookahead(self):
        old = dict(form="10-Q", end="2026-08-01", filed="2026-08-04", val=50)
        new = dict(form="10-Q/A", end="2026-08-01", filed="2026-08-07", val=51)
        future = dict(form="10-Q", end="2026-09-01", filed="2026-08-03", val=100)
        rows = [future,new,old]
        self.assertEqual(known(rows,"2026-08-07"),old)
        self.assertEqual(known(rows,"2026-08-08"),new)
        self.assertIsNone(known([old,dict(old,val=49)],"2026-08-05"))

    def test_split_needs_adjustment(self):
        a = shares(320193,False)
        before = known(a,"2020-08-28")
        self.assertEqual(before,known(a,"2020-09-01"))
        self.assertEqual(before["val"],4275634000)
        self.assertNotEqual(before,known(a,"2020-11-03"))

    def test_share_facts_cannot_establish_listing(self):
        twitter = shares(1418091,False)
        before = known(twitter,"2022-10-20")
        self.assertIsNotNone(before)
        self.assertEqual(before,known(twitter,"2022-11-02"))
        meta = shares(1326801,False)
        self.assertIsNone(known(meta,"2022-06-08"))
        self.assertIsNone(known(meta,"2022-06-10"))


if __name__=="__main__":
    unittest.main()
