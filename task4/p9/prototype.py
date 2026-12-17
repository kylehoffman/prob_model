"""Offline, single-writer proof. Only synthetic trades, one immutable query per revision."""
import datetime as dt
import hashlib
import json
import os
import sqlite3
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from zoneinfo import ZoneInfo

import pyarrow as pa
import pyarrow.parquet as pq
from orb_scanner import mcal

ET = ZoneInfo("America/New_York")
SCHEMA = pa.schema([("event_ns", pa.int64()), ("trade_id", pa.string()),
                    ("price_cents", pa.int64()), ("shares", pa.int64())])


def window(day):
    if not mcal.is_session(day):
        raise ValueError("closed")
    start = int(dt.datetime.combine(day, mcal.RTH_START, ET).timestamp()) * 10**9
    return start, start + 3600 * 10**9


def known_symbol(intervals, at):
    """Fixture has one security, [start,end) UTC ns and strict publication cutoff."""
    names = [symbol for start, end, published, symbol in intervals
             if start <= at < end and published is not None and published < at]
    return names[0] if len(names) == 1 else None


def digest(data):
    return hashlib.sha256(data).hexdigest()


@dataclass(frozen=True)
class Query:
    start: int
    end: int
    feed: str = "tape-a"
    symbol: str = "DEMO"
    mapping: str = "security-1/map-v1"
    basis: str = "raw"
    scope: str = "fake/v1/trades/all-venues"

    def key(self):
        return digest(json.dumps(asdict(self), sort_keys=True).encode())


class Fake:
    """Each page is (rows or None for omitted symbol, next ordinal or None)."""
    def __init__(self, pages, fail_once=None):
        self.pages, self.fail_once, self.calls = pages, fail_once, []

    def get(self, cursor):
        self.calls.append(cursor)
        if cursor == self.fail_once:
            self.fail_once = None
            raise TimeoutError
        return self.pages[cursor]


def catalog(root):
    db = sqlite3.connect(root / "catalog.sqlite")
    db.executescript("""
        CREATE TABLE IF NOT EXISTS stage(
            id TEXT, cursor INTEGER, body BLOB, sha TEXT, PRIMARY KEY(id,cursor));
        CREATE TABLE IF NOT EXISTS snapshot(
            id TEXT PRIMARY KEY, scope TEXT, revision INTEGER, sha TEXT, status TEXT);
        CREATE TABLE IF NOT EXISTS head(scope TEXT PRIMARY KEY, id TEXT);
        CREATE TABLE IF NOT EXISTS dependency(artifact TEXT, parent TEXT,
            PRIMARY KEY(artifact,parent));
        CREATE VIEW IF NOT EXISTS stale AS
            SELECT DISTINCT artifact FROM dependency JOIN snapshot ON parent=snapshot.id
            JOIN head USING(scope) WHERE head.id != parent;
    """)
    return db


def read(root, sha):
    data = (root / (sha + ".parquet")).read_bytes()
    if digest(data) != sha:
        raise ValueError("corrupt partition")
    return pq.ParquetFile(pa.BufferReader(data)).read().to_pylist()


def collect(db, key, source, q):
    cursor, seen, rows = 0, set(), {}
    last = q.start
    while cursor is not None:
        if type(cursor) is not int or cursor < 0 or cursor in seen:
            raise ValueError("pagination loop or bad token")
        seen.add(cursor)
        cached = db.execute("SELECT body,sha FROM stage WHERE id=? AND cursor=?",
                            (key, cursor)).fetchone()
        if cached:
            body, sha = cached
            if digest(body) != sha:
                raise ValueError("corrupt checkpoint")
            batch, following = json.loads(body)
        else:
            batch, following = source.get(cursor)
            if not isinstance(batch, list):
                raise ValueError("missing symbol")
            body = json.dumps([batch, following]).encode()
        for row in batch:
            if (set(row) != set(SCHEMA.names) or not isinstance(row["trade_id"], str)
                    or not row["trade_id"]
                    or any(type(row[k]) is not int for k in ("event_ns", "price_cents", "shares"))
                    or not q.start <= row["event_ns"] < q.end
                    or min(row["price_cents"], row["shares"]) <= 0):
                raise ValueError("invalid trade")
            tid = row["trade_id"]
            if tid in rows:
                if rows[tid] != row:
                    raise ValueError("conflicting trade")
                continue
            if row["event_ns"] < last:
                raise ValueError("out of order")
            last = row["event_ns"]
            rows[tid] = row
        if not cached:
            with db:
                db.execute("INSERT INTO stage VALUES(?,?,?,?)",
                           (key, cursor, body, digest(body)))
        cursor = following
    return list(rows.values())


def acquire(root, db, q, revision, source, *, retain=False, before_commit=None):
    # Explicit permission even for a cache hit. No disk staging under a denial.
    if retain is not True:
        raise PermissionError("local retention denied")
    scope = q.key()
    key = f"{scope}/{revision}"
    prior = db.execute("SELECT sha FROM snapshot WHERE id=?", (key,)).fetchone()
    if prior:
        read(root, prior[0])
        return key
    rows = collect(db, key, source, q)
    table = pa.Table.from_pylist(rows, schema=SCHEMA)
    tmp = tempfile.NamedTemporaryFile(dir=root, delete=False)
    path = Path(tmp.name)
    try:
        with tmp:
            pq.write_table(table, tmp, compression="zstd")
            tmp.flush()
            os.fsync(tmp.fileno())
        sha = digest(path.read_bytes())
        target = root / (sha + ".parquet")
        if not target.exists():
            os.replace(path, target)
        if read(root, sha) != rows:
            raise ValueError("round-trip mismatch")
    finally:
        path.unlink(missing_ok=True)
    # The catalog is the only visibility boundary. Unreferenced objects are inert.
    with db:
        db.execute("INSERT INTO snapshot VALUES(?,?,?,?,?)",
                   (key, scope, revision, sha, "present" if rows else "verified_empty"))
        db.execute("""INSERT INTO head VALUES(?,?)
                      ON CONFLICT(scope) DO UPDATE SET id=excluded.id
                      WHERE ? > (SELECT revision FROM snapshot WHERE id=head.id)""",
                   (scope, key, revision))
        db.execute("DELETE FROM stage WHERE id=?", (key,))
        if before_commit:
            before_commit()
    return key


def benchmark():
    import resource
    import time

    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        db = catalog(root)
        q = Query(*window(dt.date(2026, 11, 27)))
        pages = [([dict(event_ns=q.start + i * 10**8, trade_id=str(i),
                        price_cents=10000 + i % 27, shares=1 + i % 100)
                   for i in range(k * 10000, (k + 1) * 10000)], k+1 if k < 2 else None)
                 for k in range(3)]
        source = Fake(pages)

        def size():
            return sum(p.stat().st_size for p in root.iterdir())

        samples = []
        start = time.perf_counter()
        acquire(root, db, q, 1, source, retain=True, before_commit=lambda: samples.append(size()))
        cold = time.perf_counter() - start
        start = time.perf_counter()
        acquire(root, db, q, 1, source, retain=True)
        warm = time.perf_counter() - start
        db.close()
        print(dict(pages=len(source.calls), rows=30000, cold_s=round(cold, 4),
                   warm_s=round(warm, 4), precommit_bytes=samples[0], retained_bytes=size(),
                   parquet_bytes=next(root.glob("*.parquet")).stat().st_size,
                   maxrss_native=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))


if __name__ == "__main__":
    benchmark()
