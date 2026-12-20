"""Synthetic acquisition protocol. No press, price thresholds or outcomes here.

The fake source publishes event-time fences every minute and at each
scheduled segment end, even in silence. Each consecutive pair commits to
ALL rows that could intersect that half-open frame, including tied prints.
These are trusted fixture inputs, not authentication or a real feed policy.
"""
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
import json
from zoneinfo import ZoneInfo

SCHEMA = "synthetic-coverage-v1"
MINUTE = 60_000_000_000
PINS = ("security_id", "session", "label_feed", "price_basis", "eligibility_policy", "snapshot_id")
ET = ZoneInfo("America/New_York")


def source_context(obj):
    return {k: obj.get(k) for k in PINS}


def _window(session):
    end = datetime.fromisoformat(session + "T10:30").replace(tzinfo=ET)
    stop = int(end.timestamp()) * 10**9
    return stop - 55 * MINUTE, stop


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _digest(value):
    return sha256(_json(value).encode()).hexdigest()


def _intersections(trades, start, end):
    for row in trades:
        if isinstance(row, Mapping):
            lo = row.get("ts_lower_ns")
            hi = row.get("ts_upper_ns")
            if lo is None:
                lo = hi = row["ts_ns"]
        else:
            lo = hi = row[0]
        if lo < end and hi >= start:
            yield row, max(lo, start), min(hi, end-1)


def _slice(trades, start, end):
    return [row for row, _, _ in _intersections(trades, start, end)]


def _query(source, mode, start, end, order, page_size):
    return _digest([SCHEMA, source, mode, start, end, order, page_size])


def _pages(query, member, rows, size):
    # Deterministic fake history API. Even an empty member has a terminal page.
    pages = []
    for i in range(0, max(1, len(rows)), size):
        chunk = rows[i:i+size]
        terminal = i + size >= len(rows)
        pages.append(dict(query=query, member=member, ordinal=i//size,
                          cursor=str(i) if i else None, next=None if terminal else str(i+size),
                          terminal=terminal, count=len(chunk), digest=_digest(chunk)))
    return pages


def _clock(query, trades, start, end):
    yield dict(seq=0, at=start, digest=query)
    # A single pass also handles an uncertain row spanning multiple frames.
    frames = [[] for _ in range(start, end, MINUTE)]
    for row, lo, hi in _intersections(trades, start, end):
        for index in range((lo-start)//MINUTE, (hi-start)//MINUTE + 1):
            frames[index].append(row)
    for seq, rows in enumerate(frames, 1):
        stop = min(start + MINUTE, end)
        yield dict(seq=seq, at=stop, digest=_digest([query, seq, start, stop, rows]))
        start = stop


def fake_segment(source, trades, start, end, *, page_size=None, order="seq_only"):
    """Generate fake source receipts from a simulation schedule and event log.

    page_size=None selects the stream. History simulates a separate transport.
    This function must never be used to attest an acquired market path.
    """
    lo, hi = _window(source["session"])
    if type(start) is not int or type(end) is not int or not lo <= start < end <= hi:
        raise ValueError("invalid acquisition window")
    if page_size is not None and (type(page_size) is not int or page_size < 1):
        raise ValueError("invalid page size")
    mode = "stream" if page_size is None else "history"
    query = _query(source_context(source), mode, start, end, order, page_size)
    segment = dict(mode=mode, start=start, end=end, query=query,
                   clock=list(_clock(query, trades, start, end)))
    if page_size is not None:
        segment.update(page_size=page_size, pages=_pages(
            query, source["security_id"], _slice(trades, start, end), page_size))
    return segment


def coverage_record(source, segments):
    """Package independent acquisitions under the session's requested window."""
    return dict(schema=SCHEMA, source=source_context(source),
                requested=list(_window(source["session"])), segments=list(segments))


def fake_path(source, trades, windows, *, page_size=None, order="seq_only"):
    """Convenience fixture for scheduled synthetic intervals [start,end)."""
    receipts = [fake_segment(source, trades, a, b, page_size=page_size, order=order)
                for a, b in windows]
    return dict(source_context(source), trades=trades, same_timestamp_order=order,
                coverage=coverage_record(source, receipts))


@dataclass(frozen=True)
class Coverage:
    requested: tuple[int, int]
    verified: tuple[tuple[int, int], ...]
    uncovered: tuple[tuple[int, int], ...]
    issues: tuple[str, ...]

    def covers(self, start, end):
        return any(a <= start and end <= b for a, b in self.verified)


def _audit(window, verified, issues):
    merged = []
    for a, b in sorted(verified):
        if merged and merged[-1][1] >= a:
            merged[-1] = merged[-1][0], max(merged[-1][1], b)
        else:
            merged.append((a, b))
    missing = []
    cursor = window[0]
    for a, b in merged:
        if cursor < a:
            missing.append((cursor, a))
        cursor = b
    if cursor < window[1]:
        missing.append((cursor, window[1]))
    if missing and not issues:
        issues.append("incomplete_coverage")
    return Coverage(window, tuple(merged), tuple(missing), tuple(dict.fromkeys(issues)))


def _verify_segment(source, path, window, segment, verified):
    """Record only independently closed frames. History transport is atomic."""
    if type(segment) is not dict:
        return "invalid_segment"
    mode, a, b = segment.get("mode"), segment.get("start"), segment.get("end")
    size = segment.get("page_size")
    fields = {"mode", "start", "end", "query", "clock"}
    if mode == "history":
        fields.update(("pages", "page_size"))
        if type(size) is not int or size <= 0:
            return "invalid_page_size"
    elif mode != "stream":
        return "invalid_segment"
    if (segment.keys() != fields or type(a) is not int or type(b) is not int
            or not window[0] <= a < b <= window[1]):
        return "invalid_segment"
    query = _query(source, mode, a, b, path.get("same_timestamp_order", "seq_only"), size)
    if segment["query"] != query:
        return "query_mismatch"
    trades = path["trades"]
    if mode == "history":
        expected = _pages(query, source["security_id"], _slice(trades, a, b), size)
        # Exact canonical equality includes cursor links, member, page position,
        # terminal state and payload. In particular True cannot stand in for 1.
        if type(segment["pages"]) is not list or _json(segment["pages"]) != _json(expected):
            return "invalid_page_chain"
    clock = segment["clock"]
    if type(clock) is not list or not clock:
        return "missing_source_clock"
    cursor = a
    for i, expected in enumerate(_clock(query, trades, a, b)):
        if i >= len(clock):
            return "stalled_source_clock"
        if _json(clock[i]) != _json(expected):
            return "source_discontinuity"
        if expected["at"] == b and len(clock) != i+1:
            return "invalid_source_clock"
        if i and mode == "stream":
            verified.append((cursor, expected["at"]))
        cursor = expected["at"]
    if mode == "history":
        verified.append((a, b))


def verify_coverage(request, path):
    """Validate receipts against expected pins and already validated path rows.

    Returns source coverage. Explicit path gaps independently veto decisions.
    A broken segment cannot donate coverage or invalidate another acquisition.
    """
    source = source_context(request)
    window = _window(request["session"])
    proof = path.get("coverage")
    if proof is None:
        return _audit(window, [], ["missing_coverage"])
    if (type(proof) is not dict or proof.keys() != {"schema", "source", "requested", "segments"}
            or proof["schema"] != SCHEMA or type(proof["segments"]) is not list
            or type(proof["requested"]) is not list
            or any(type(t) is not int for t in proof["requested"])
            or proof["requested"] != list(window)):
        return _audit(window, [], ["invalid_coverage"])
    if (not all(type(v) is str and v.strip() for v in source.values())
            or source_context(path) != source or proof["source"] != source):
        return _audit(window, [], ["coverage_context_mismatch"])
    verified, issues = [], []
    for segment in proof["segments"]:
        try:
            issue = _verify_segment(source, path, window, segment, verified)
            if issue:
                issues.append(issue)
        except (TypeError, ValueError, KeyError, RecursionError, OverflowError):
            issues.append("invalid_coverage")
    return _audit(window, verified, issues)
