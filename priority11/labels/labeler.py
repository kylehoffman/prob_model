"""Pure-Python independent future-path labeler for Priority 11B.

Implements exact rational arithmetic (no cent rounding, no float error),
strict boundary checks in (t_ns, cutoff_ns), explicit gap / eligibility /
same-timestamp order / uncertain boundary timestamp handling, separate
diagnostics for feasible outcomes, and idempotent batch processing with
explicit ID and conflict validation.
"""

from __future__ import annotations

import datetime as dt
import json
from copy import deepcopy
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from typing import Any, Mapping, Sequence
from zoneinfo import ZoneInfo

from .coverage import source_context, verify_coverage

ET = ZoneInfo("America/New_York")
S_NS = 10**9
R = Fraction(3, 20)  # 0.15 * scan ATR14
TARGET_MULT = Fraction(3, 2)  # +1.5R
STOP_MULT = Fraction(-1, 1)  # -1.0R
WINDOW_OPEN_TIME = dt.time(9, 35)
WINDOW_CUTOFF_TIME = dt.time(10, 30)

_LABEL_KEYS = ("request_id", "outcome", "reason", "hit_ns")


class LabelConflictError(ValueError):
    """Raised when batch requests share a request_id with conflicting content."""


@dataclass(frozen=True)
class _ParsedTrade:
    lo_ns: int
    hi_ns: int
    ts_ns: int | None
    price: Fraction
    seq: int | None
    order_reliable: bool
    boundary_uncertain: bool
    hit: str  # "target" | "stop" | "none"


@dataclass(frozen=True)
class _ParsedGap:
    start_ns: int
    end_ns: int
    reason: str | None


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_nonempty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _parse_positive_decimal(value: Any) -> Fraction | None:
    if not isinstance(value, str):
        return None
    if value != value.strip() or not value:
        return None
    try:
        dec = Decimal(value)
    except InvalidOperation:
        return None
    if not dec.is_finite() or dec <= 0:
        return None
    return Fraction(dec)


def _session_bounds_ns(session_str: str) -> tuple[int, int] | None:
    try:
        day = dt.date.fromisoformat(session_str)
    except (TypeError, ValueError):
        return None
    if day.isoformat() != session_str:
        return None
    open_dt = dt.datetime.combine(day, WINDOW_OPEN_TIME, tzinfo=ET)
    cutoff_dt = dt.datetime.combine(day, WINDOW_CUTOFF_TIME, tzinfo=ET)
    # Exact integer seconds -> UTC nanoseconds
    open_ns = int(open_dt.timestamp()) * S_NS
    cutoff_ns = int(cutoff_dt.timestamp()) * S_NS
    return open_ns, cutoff_ns


def _make_result(
    request_id: str | None,
    outcome: str | None,
    reason: str | None,
    hit_ns: int | None,
    *,
    feasible_outcomes: Sequence[str] = (),
    barriers: Mapping[str, str] | None = None,
    notes: Sequence[str] = (),
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Build both the shared label dict and separate diagnostic dict."""
    if outcome is None:
        if not reason:
            raise ValueError("Null outcome requires a nonempty reason.")
        hit_ns = None
    elif outcome in ("target", "stop"):
        if not _is_int(hit_ns):
            raise ValueError(f"Outcome {outcome!r} requires integer hit_ns.")
        reason = None
    elif outcome == "unresolved":
        hit_ns = None
        reason = None
    else:
        raise ValueError(f"Invalid outcome: {outcome!r}")

    label_dict = {
        "request_id": request_id,
        "outcome": outcome,
        "reason": reason,
        "hit_ns": hit_ns,
    }
    diag_dict = {
        "request_id": request_id,
        "outcome": outcome,
        "reason": reason,
        "hit_ns": hit_ns,
        "feasible_outcomes": list(feasible_outcomes),
        "barriers": dict(barriers) if barriers is not None else None,
        "notes": list(notes),
    }
    return label_dict, diag_dict


def _extract_basis(obj: Mapping[str, Any]) -> tuple[bool, str | None]:
    """Return (present, value). Reject invalid non-empty string violations."""
    if "price_basis" in obj and "basis" in obj:
        if obj["price_basis"] != obj["basis"]:
            return True, None
        val = obj["price_basis"]
    elif "price_basis" in obj:
        val = obj["price_basis"]
    elif "basis" in obj:
        val = obj["basis"]
    else:
        return False, None
    if not _is_nonempty_str(val):
        return True, None
    return True, val


def _fraction_str(frac: Fraction) -> str:
    """Exact decimal representation when terminating, else rational 'p/q'."""
    n, d = frac.numerator, frac.denominator
    neg = n < 0
    if neg:
        n = -n
    # Check if denominator has only factors 2 and 5
    tmp = d
    twos = 0
    while tmp % 2 == 0:
        tmp //= 2
        twos += 1
    fives = 0
    while tmp % 5 == 0:
        tmp //= 5
        fives += 1
    if tmp != 1:
        return f"{'-' if neg else ''}{n}/{d}"
    scale = max(twos, fives)
    scaled = n * (2 ** (scale - twos)) * (5 ** (scale - fives))
    s = str(scaled)
    if scale == 0:
        out = s
    elif len(s) <= scale:
        out = "0." + ("0" * (scale - len(s))) + s
    else:
        out = s[:-scale] + "." + s[-scale:]
    if "." in out:
        out = out.rstrip("0").rstrip(".")
    return f"-{out}" if neg else out


def _parse_gaps(raw_gaps: Any, t_ns: int, cutoff_ns: int) -> tuple[list[_ParsedGap] | None, str | None]:
    if raw_gaps is None:
        return [], None
    if not isinstance(raw_gaps, (list, tuple)):
        return None, "invalid_path_gaps"
    parsed: list[_ParsedGap] = []
    for item in raw_gaps:
        reason = None
        if isinstance(item, Mapping):
            start_ns = item.get("start_ns")
            end_ns = item.get("end_ns")
            raw_reason = item.get("reason")
            if raw_reason is not None and not _is_nonempty_str(raw_reason):
                return None, "invalid_gap_reason"
            reason = raw_reason
        elif isinstance(item, (list, tuple)) and len(item) == 2:
            start_ns, end_ns = item
        else:
            return None, "invalid_gap_entry"
        if not (_is_int(start_ns) and _is_int(end_ns)) or start_ns > end_ns:
            return None, "invalid_gap_bounds"
        # Does this gap overlap the open window (t_ns, cutoff_ns)?
        if start_ns == end_ns:
            overlaps = t_ns < start_ns < cutoff_ns
        else:
            overlaps = start_ns < cutoff_ns and end_ns > t_ns
        if overlaps:
            parsed.append(_ParsedGap(start_ns=start_ns, end_ns=end_ns, reason=reason))
    return parsed, None


def _preparse_trades(
    raw_trades: Any,
    same_ts_order_mode: str,
) -> tuple[list[tuple[int, int, int | None, Fraction, int | None, bool]] | None, str | None]:
    if not isinstance(raw_trades, (list, tuple)):
        return None, "invalid_path_trades"
    parsed: list[tuple[int, int, int | None, Fraction, int | None, bool]] = []
    for item in raw_trades:
        if isinstance(item, (list, tuple)) and len(item) == 2:
            ts_ns, raw_price = item
            if not _is_int(ts_ns):
                return None, "invalid_trade_timestamp"
            lo_ns = hi_ns = ts_ns
            eligible = True
            seq = None
            order_reliable = same_ts_order_mode == "reliable_seq"
        elif isinstance(item, Mapping):
            raw_eligible = item.get("eligible", True)
            if not isinstance(raw_eligible, bool):
                return None, "invalid_trade_eligibility"
            eligible = raw_eligible

            has_ts = "ts_ns" in item and item["ts_ns"] is not None
            has_lo = "ts_lower_ns" in item and item["ts_lower_ns"] is not None
            has_hi = "ts_upper_ns" in item and item["ts_upper_ns"] is not None

            if has_ts and not _is_int(item["ts_ns"]):
                return None, "invalid_trade_timestamp"
            if has_lo and not _is_int(item["ts_lower_ns"]):
                return None, "invalid_trade_timestamp"
            if has_hi and not _is_int(item["ts_upper_ns"]):
                return None, "invalid_trade_timestamp"

            if has_lo or has_hi:
                if not (has_lo and has_hi):
                    return None, "invalid_trade_timestamp_bounds"
                lo_ns = item["ts_lower_ns"]
                hi_ns = item["ts_upper_ns"]
                if lo_ns > hi_ns:
                    return None, "invalid_trade_timestamp_bounds"
                ts_ns = item["ts_ns"] if has_ts else (lo_ns if lo_ns == hi_ns else None)
                if has_ts and not (lo_ns <= item["ts_ns"] <= hi_ns):
                    return None, "invalid_trade_timestamp_bounds"
            elif has_ts:
                ts_ns = item["ts_ns"]
                lo_ns = hi_ns = ts_ns
            else:
                return None, "invalid_trade_timestamp"

            raw_price = item.get("price")
            raw_seq = item.get("seq")
            if raw_seq is not None and not _is_int(raw_seq):
                return None, "invalid_trade_seq"
            seq = raw_seq
            raw_reliable = item.get("order_reliable")
            if raw_reliable is not None and not isinstance(raw_reliable, bool):
                return None, "invalid_trade_order_flag"
            if same_ts_order_mode == "unreliable":
                order_reliable = False
            elif raw_reliable is not None:
                order_reliable = raw_reliable
            else:
                order_reliable = seq is not None
        else:
            return None, "invalid_trade_entry"

        price = _parse_positive_decimal(raw_price)
        if price is None:
            return None, "invalid_trade_price"

        if not eligible:
            continue

        parsed.append((lo_ns, hi_ns, ts_ns, price, seq, order_reliable))
    return parsed, None


def _filter_hit_trades(
    preparsed: list[tuple[int, int, int | None, Fraction, int | None, bool]],
    t_ns: int,
    cutoff_ns: int,
    side: int,
    target: Fraction,
    stop: Fraction,
) -> list[_ParsedTrade]:
    parsed: list[_ParsedTrade] = []
    if side == 1:
        for lo_ns, hi_ns, ts_ns, price, seq, order_reliable in preparsed:
            if hi_ns <= t_ns or lo_ns >= cutoff_ns:
                continue
            if price >= target:
                hit = "target"
            elif price <= stop:
                hit = "stop"
            else:
                continue
            boundary_uncertain = not (lo_ns > t_ns and hi_ns < cutoff_ns)
            parsed.append(
                _ParsedTrade(lo_ns, hi_ns, ts_ns, price, seq, order_reliable, boundary_uncertain, hit)
            )
    else:
        for lo_ns, hi_ns, ts_ns, price, seq, order_reliable in preparsed:
            if hi_ns <= t_ns or lo_ns >= cutoff_ns:
                continue
            if price <= target:
                hit = "target"
            elif price >= stop:
                hit = "stop"
            else:
                continue
            boundary_uncertain = not (lo_ns > t_ns and hi_ns < cutoff_ns)
            parsed.append(
                _ParsedTrade(lo_ns, hi_ns, ts_ns, price, seq, order_reliable, boundary_uncertain, hit)
            )
    return parsed


def _evaluate(
    request: Mapping[str, Any],
    path: Mapping[str, Any],
    *,
    _cache: dict | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    if not isinstance(request, Mapping):
        return _make_result(None, None, "invalid_request", None)
    request_id = request.get("request_id")
    if not _is_nonempty_str(request_id):
        return _make_result(
            request_id if isinstance(request_id, str) else None,
            None,
            "invalid_request_id",
            None,
        )

    # Known invalid observation must never gain a training label.
    if request.get("valid", True) is not True:
        return _make_result(request_id, None, "invalid_observation", None)
    for field in ("observation_status", "status"):
        if field in request and request[field] not in ("ok", "valid"):
            return _make_result(request_id, None, "invalid_observation", None)

    if not isinstance(path, Mapping):
        return _make_result(request_id, None, "invalid_path", None)

    session = request.get("session")
    if not _is_nonempty_str(session):
        return _make_result(request_id, None, "invalid_session", None)
    bounds = _session_bounds_ns(session)
    if bounds is None:
        return _make_result(request_id, None, "invalid_session", None)
    window_open_ns, expected_cutoff_ns = bounds

    security_id = request.get("security_id")
    if not _is_nonempty_str(security_id):
        return _make_result(request_id, None, "invalid_security_id", None)

    # If path carries identity fields, they must match request exactly.
    if "session" in path and path["session"] != session:
        return _make_result(request_id, None, "session_mismatch", None)
    if "security_id" in path and path["security_id"] != security_id:
        return _make_result(request_id, None, "security_id_mismatch", None)

    # Price basis validation (when present on either side).
    req_has_basis, req_basis = _extract_basis(request)
    path_has_basis, path_basis = _extract_basis(path)
    if req_has_basis or path_has_basis:
        if not (req_has_basis and path_has_basis):
            return _make_result(request_id, None, "missing_basis", None)
        if req_basis is None or path_basis is None:
            return _make_result(request_id, None, "invalid_basis", None)
        if req_basis != path_basis:
            return _make_result(request_id, None, "basis_mismatch", None)

    t_ns = request.get("t_ns")
    cutoff_ns = request.get("cutoff_ns")
    if not (_is_int(t_ns) and _is_int(cutoff_ns)):
        return _make_result(request_id, None, "invalid_time", None)
    if cutoff_ns != expected_cutoff_ns:
        return _make_result(request_id, None, "invalid_cutoff", None)
    if not (window_open_ns <= t_ns < cutoff_ns):
        return _make_result(request_id, None, "time_out_of_window", None)

    side = request.get("side")
    if not _is_int(side) or side not in (1, -1):
        return _make_result(request_id, None, "invalid_side", None)

    entry = _parse_positive_decimal(request.get("entry"))
    if entry is None:
        return _make_result(request_id, None, "invalid_entry", None)
    atr = _parse_positive_decimal(request.get("atr"))
    if atr is None:
        return _make_result(request_id, None, "invalid_atr", None)

    risk = R * atr
    if side == 1:
        target = entry + TARGET_MULT * risk
        stop = entry + STOP_MULT * risk
    else:
        target = entry - TARGET_MULT * risk
        stop = entry - STOP_MULT * risk

    if min(target, stop) <= 0:
        return _make_result(request_id, None, "invalid_bracket", None)

    barriers = {
        "entry": _fraction_str(entry),
        "atr": _fraction_str(atr),
        "r": _fraction_str(risk),
        "target": _fraction_str(target),
        "stop": _fraction_str(stop),
    }

    # Accepted only as legacy metadata. It grants and vetoes nothing.
    if "complete_to_cutoff" in path and type(path["complete_to_cutoff"]) is not bool:
        return _make_result(request_id, None, "invalid_complete_flag", None, barriers=barriers)

    same_ts_order_mode = path.get("same_timestamp_order", "seq_only")
    if same_ts_order_mode not in ("seq_only", "reliable_seq", "unreliable"):
        return _make_result(request_id, None, "invalid_order_mode", None, barriers=barriers)

    gaps, gap_err = _parse_gaps(path.get("gaps"), t_ns, cutoff_ns)
    if gap_err is not None:
        return _make_result(request_id, None, gap_err, None, barriers=barriers)
    assert gaps is not None

    # Only share session parsing within a static batch. Check expected pins
    # on every press, even when two requests use exactly the same object.
    key = (security_id, session)
    pins = source_context(request)
    cached = _cache.get(key) if _cache is not None else None
    if cached is not None and cached[0] is path and cached[1] == pins:
        _, _, preparsed, coverage = cached
    else:
        preparsed, trade_err = _preparse_trades(path.get("trades"), same_ts_order_mode)
        if trade_err is not None:
            return _make_result(request_id, None, trade_err, None, barriers=barriers)
        assert preparsed is not None
        coverage = verify_coverage(request, path)
        if _cache is not None:
            _cache[key] = (path, pins, preparsed, coverage)
    hits = _filter_hit_trades(preparsed, t_ns, cutoff_ns, side, target, stop)

    earliest_gap_start = min((max(g.start_ns, t_ns + 1) for g in gaps), default=None)
    # A guaranteed in-window touch bounds the latest possible first hit.
    # An overlapping interval may extend beyond it. Neither a later gap nor
    # another interval chained to that later end can erase the earlier touch.
    latest = min((tr.hi_ns for tr in hits if not tr.boundary_uncertain), default=None)
    if earliest_gap_start is not None and (latest is None or earliest_gap_start <= latest):
        return _make_result(
            request_id, None, "gap_before_resolution", None,
            feasible_outcomes=["target", "stop", "unresolved"], barriers=barriers,
        )

    # Closed trade timestamps on a nanosecond grid. Include every print
    # at the latest possible first hit, or observe to the exclusive cutoff.
    end = cutoff_ns if latest is None else latest + 1
    if not coverage.covers(t_ns + 1, end):
        return _make_result(
            request_id, None, coverage.issues[0] if coverage.issues else "incomplete_coverage",
            None, feasible_outcomes=["target", "stop", "unresolved"], barriers=barriers,
            notes=list(coverage.issues),
        )

    if hits:
        possible = [tr for tr in hits if latest is None or tr.lo_ns <= latest]
        # Only use sequence evidence at an identical, exact timestamp.
        # Sequence fields alone cannot resolve overlapping clock intervals.
        tied = [tr for tr in possible if tr.lo_ns == tr.hi_ns == latest]
        first_seq = min((tr.seq for tr in tied if tr.order_reliable and tr.seq is not None),
                        default=None)
        if first_seq is not None:
            possible = [tr for tr in possible if not (
                tr.lo_ns == tr.hi_ns == latest and tr.order_reliable
                and tr.seq is not None and tr.seq > first_seq
            )]
        kinds = {tr.hit for tr in possible}
        feasible = [k for k in ("target", "stop") if k in kinds]
        if latest is None:
            feasible.append("unresolved")
        if any(tr.boundary_uncertain for tr in possible):
            reason = "uncertain_boundary_timestamp"
        elif len(kinds) > 1:
            reason = "ambiguous_same_timestamp_order"
        elif min(tr.lo_ns for tr in possible) != latest:
            reason = "uncertain_hit_timestamp"
        else:
            return _make_result(request_id, feasible[0], None, latest,
                                feasible_outcomes=feasible, barriers=barriers)
        return _make_result(request_id, None, reason, None,
                            feasible_outcomes=feasible, barriers=barriers)

    return _make_result(
        request_id,
        "unresolved",
        None,
        None,
        feasible_outcomes=["unresolved"],
        barriers=barriers,
    )


def label(request: Mapping[str, Any], path: Mapping[str, Any]) -> dict[str, Any]:
    """Return the shared label dict with keys request_id, outcome, reason, hit_ns."""
    lbl, _ = _evaluate(request, path)
    return lbl


def label_with_diagnostics(
    request: Mapping[str, Any], path: Mapping[str, Any]
) -> dict[str, Any]:
    """Return the label plus separate ambiguity/barrier diagnostics."""
    _, diag = _evaluate(request, path)
    return diag


def _same_content(left: Any, right: Any) -> bool:
    if left is right:
        return True
    try:
        return json.dumps(left, sort_keys=True) == json.dumps(right, sort_keys=True)
    except (TypeError, ValueError, RecursionError):
        # Non-JSON metadata cannot establish an exact retry.
        return False


def _lookup_path_for_request(
    request: Mapping[str, Any],
    paths: Mapping[tuple[str, str], Mapping[str, Any]] | Sequence[Mapping[str, Any]],
) -> tuple[Mapping[str, Any] | None, str | None]:
    session = request.get("session")
    security_id = request.get("security_id")
    if not (_is_nonempty_str(session) and _is_nonempty_str(security_id)):
        return None, "invalid_request_identity"

    key = (security_id, session)
    if isinstance(paths, Mapping):
        try:
            return paths[key], None
        except KeyError:
            return None, "missing_path"

    if isinstance(paths, Sequence) and not isinstance(paths, (str, bytes)):
        matches = [
            p
            for p in paths
            if isinstance(p, Mapping)
            and p.get("security_id") == security_id
            and p.get("session") == session
        ]
        if not matches:
            return None, "missing_path"
        if len(matches) > 1:
            return None, "ambiguous_path"
        return matches[0], None

    return None, "invalid_paths_container"


def label_batch(
    requests: Sequence[Mapping[str, Any]],
    paths: Mapping[tuple[str, str], Mapping[str, Any]] | Sequence[Mapping[str, Any]],
    *,
    include_diagnostics: bool = False,
) -> list[dict[str, Any]]:
    """Label a batch of requests with explicit ID, session/security matching, and deduplication.

    - Exact duplicate retries (same request_id, identical request and matched path) are idempotent.
    - Conflicting duplicates (same request_id with different request or path) raise LabelConflictError.
    - Paths are matched by dated (security_id, session).
    """
    seen: dict[str, tuple[Mapping[str, Any], Mapping[str, Any] | None]] = {}
    # A custom lookup may construct or mutate its result on each access.
    # Keep independent snapshots for retry checks, never reuse their parses.
    static = (type(paths) in (dict, list, tuple) and type(requests) in (list, tuple)
              and all(type(r) is dict for r in requests))
    cache = {} if static else None
    results: list[dict[str, Any]] = []

    for req in requests:
        if not isinstance(req, Mapping):
            raise ValueError("Each request in batch must be a mapping.")
        rid = req.get("request_id")
        if not _is_nonempty_str(rid):
            raise ValueError("Each request in batch requires a nonempty string request_id.")

        matched_path, lookup_err = _lookup_path_for_request(req, paths)

        if not static or type(matched_path) is not dict:
            req = deepcopy(dict(req))
            if isinstance(matched_path, Mapping):
                matched_path = deepcopy(dict(matched_path))
        if rid in seen:
            prev_req, prev_path = seen[rid]
            if _same_content(prev_req, req) and _same_content(prev_path, matched_path):
                continue
            raise LabelConflictError(f"Conflicting duplicate request_id {rid!r}.")

        if lookup_err is not None:
            lbl, diag = _make_result(rid, None, lookup_err, None)
        else:
            lbl, diag = _evaluate(req, matched_path, _cache=cache)

        out = diag if include_diagnostics else lbl
        seen[rid] = (req, matched_path)
        results.append(out)

    return results
