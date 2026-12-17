import datetime as dt
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from prototype import Fake, Query, acquire, catalog, known_symbol, mcal, read, window


class Proof(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.db = catalog(self.root)
        self.addCleanup(self.db.close)
        self.q = Query(*window(dt.date(2026, 11, 27)))
        self.a = dict(event_ns=self.q.start, trade_id="1", price_cents=500, shares=10)
        self.b = dict(self.a, trade_id="2")

    def put(self, source, revision=1, **kwargs):
        return acquire(self.root, self.db, self.q, revision, source, retain=True, **kwargs)

    def sql(self, query, *args):
        return self.db.execute(query, args).fetchall()

    def rows(self, key):
        [(sha,)] = self.sql("SELECT sha FROM snapshot WHERE id=?", key)
        return read(self.root, sha)

    def test_resume_tied_distinct_overlap_and_cache_hit(self):
        source = Fake([([self.a], 1), ([self.a, self.b], None)], fail_once=1)
        with self.assertRaises(TimeoutError):
            self.put(source)
        self.assertEqual(self.sql("SELECT cursor FROM stage"), [(0,)])
        self.assertFalse(self.sql("SELECT * FROM head"))
        self.db.close()
        self.db = catalog(self.root)
        self.addCleanup(self.db.close)
        key = self.put(source)
        self.assertEqual(self.put(source), key)
        self.assertEqual(source.calls, [0, 1, 1])
        self.assertEqual(self.rows(key), [self.a, self.b])
        self.assertEqual(self.sql("SELECT id FROM snapshot"), [(key,)])
        self.assertFalse(self.sql("SELECT * FROM stage"))

    def test_atomic_visibility_revision_and_pinned_read(self):
        old = self.put(Fake([([self.a], None)]))
        with self.db:
            self.db.execute("INSERT INTO dependency VALUES('window',?)", (old,))
        source = Fake([([self.b], None)])

        def crash():
            reader = catalog(self.root)
            try:
                self.assertEqual(reader.execute("SELECT id FROM head").fetchall(), [(old,)])
            finally:
                reader.close()
            raise InterruptedError

        with self.assertRaises(InterruptedError):
            self.put(source, 2, before_commit=crash)
        self.assertEqual(self.sql("SELECT id FROM snapshot"), [(old,)])
        self.assertFalse(self.sql("SELECT * FROM stale"))
        new = self.put(source, 2)
        self.assertEqual(source.calls, [0])
        self.assertEqual(self.rows(new), [self.b])
        self.assertEqual(self.rows(self.put(Fake([]))), [self.a])
        self.assertEqual(self.sql("SELECT id FROM head"), [(new,)])
        self.assertEqual(self.sql("SELECT * FROM stale"), [("window",)])

    def test_corrupt_checkpoint_stops_resume(self):
        source = Fake([([self.a], 1), ([self.b], None)], fail_once=1)
        with self.assertRaises(TimeoutError):
            self.put(source)
        with self.db:
            self.db.execute("UPDATE stage SET body=?", (b"tampered",))
        with self.assertRaisesRegex(ValueError, "corrupt checkpoint"):
            self.put(source)
        self.assertEqual(source.calls, [0, 1])
        self.assertFalse(self.sql("SELECT * FROM snapshot"))

    def test_reject_out_of_order_across_pages(self):
        later = dict(self.a, event_ns=self.q.start + 1)
        with self.assertRaisesRegex(ValueError, "out of order"):
            self.put(Fake([([later], 1), ([self.b], None)]))
        self.assertFalse(self.sql("SELECT * FROM head"))

    def test_corruption_on_cache_hit(self):
        self.put(Fake([([self.a], None)]))
        next(self.root.glob("*.parquet")).write_bytes(b"damaged")
        with self.assertRaisesRegex(ValueError, "corrupt partition"):
            self.put(Fake([]))

    def test_missing_then_explicit_empty(self):
        with self.assertRaisesRegex(ValueError, "missing"):
            self.put(Fake([(None, None)]))
        self.assertFalse(self.sql("SELECT * FROM snapshot"))
        key = self.put(Fake([([], 1), ([], None)]))
        self.assertEqual(self.rows(key), [])
        self.assertEqual(self.sql("SELECT status FROM snapshot"), [("verified_empty",)])

    def test_loop_conflict_and_exclusive_cutoff(self):
        for revision, pages in enumerate([
            [([self.a], 0)],
            [([self.a, dict(self.a, shares=20)], None)],
            [([dict(self.a, event_ns=self.q.end)], None)],
        ]):
            with self.assertRaises(ValueError):
                self.put(Fake(pages), revision)
        self.assertFalse(self.sql("SELECT * FROM snapshot"))

    def test_denied_before_fetch_or_stage(self):
        source = Fake([([self.a], None)])
        with self.assertRaises(PermissionError):
            acquire(self.root, self.db, self.q, 1, source)
        self.assertFalse(source.calls)
        self.assertFalse(self.sql("SELECT * FROM stage"))
        self.assertFalse(self.sql("SELECT * FROM snapshot"))
        self.assertFalse(list(self.root.glob("*.parquet")))

    def test_feed_and_mapping_isolation(self):
        a = self.put(Fake([([self.a], None)]))
        self.q = replace(self.q, feed="tape-b")
        b = self.put(Fake([([self.b], None)]))
        self.assertNotEqual(a, b)
        self.assertEqual(self.rows(a), [self.a])
        self.assertEqual(self.rows(b), [self.b])
        for change in (dict(mapping="v2"), dict(end=self.q.end-1),
                       dict(basis="split"), dict(scope="other")):
            self.assertNotEqual(self.q.key(), replace(self.q, **change).key())

    def test_rename_and_publication(self):
        facts = [(0, 20, 1, "OLD"), (20, 50, 21, "NEW"), (0, 50, None, "UNKNOWN")]
        self.assertEqual(known_symbol(facts, 19), "OLD")
        for at in (20, 21, 50):
            self.assertIsNone(known_symbol(facts, at))
        self.assertEqual(known_symbol(facts, 22), "NEW")
        self.assertIsNone(known_symbol(facts + [(20, 50, 19, "OTHER")], 22))

    def test_calendar(self):
        date = dt.date
        with self.assertRaises(ValueError):
            window(date(2026, 11, 26))
        fri = mcal.prior_session(date(2026, 11, 30))
        self.assertEqual(fri, date(2026, 11, 27))
        self.assertEqual(mcal.trading_sessions(fri, 25)[-1], date(2026, 11, 25))
        for n in (15, 20):
            self.assertEqual(mcal.trading_sessions(fri, n, include_half_days=True)[-1], fri)
        for day, hour in [(date(2026, 3, 6), 14), (date(2026, 3, 9), 13)]:
            start, end = window(day)
            utc = dt.datetime.fromtimestamp(start // 10**9, dt.timezone.utc)
            self.assertEqual(utc.time(), dt.time(hour, 30))
            self.assertEqual(end - start, 3600 * 10**9)
