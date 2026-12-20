"""Independent test oracle for fully ordered, gap-free synthetic intervals.

Uses straightforward Decimal displacement math and a linear scan over
strictly ordered, eligible, gap-free trades. Intended solely for testing
the general labeler on unambiguous paths.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any, Mapping


def oracle_label(request: Mapping[str, Any], path: Mapping[str, Any],
                 *, observed_end: int) -> dict[str, Any]:
    """Simple oracle assuming valid request and fully ordered, gap-free eligible path."""
    t_ns = request["t_ns"]
    cutoff_ns = request["cutoff_ns"]
    side = Decimal(request["side"])
    entry = Decimal(request["entry"])
    atr = Decimal(request["atr"])
    risk = Decimal("0.15") * atr
    target_disp = Decimal("1.5") * risk
    stop_disp = -risk

    # Trades may be [ts_ns, price_str] or dict with ts_ns/price/eligible/seq
    rows = []
    for idx, tr in enumerate(path["trades"]):
        if isinstance(tr, Mapping):
            if not tr.get("eligible", True):
                continue
            ts_ns = tr["ts_ns"]
            price = Decimal(tr["price"])
            seq = tr.get("seq", idx)
        else:
            ts_ns, price_str = tr
            price = Decimal(price_str)
            seq = idx
        if t_ns < ts_ns < min(cutoff_ns, observed_end):
            rows.append((ts_ns, seq, price))

    rows.sort(key=lambda r: (r[0], r[1]))
    for ts_ns, _seq, price in rows:
        disp = side * (price - entry)
        if disp >= target_disp:
            return {
                "request_id": request["request_id"],
                "outcome": "target",
                "reason": None,
                "hit_ns": ts_ns,
            }
        if disp <= stop_disp:
            return {
                "request_id": request["request_id"],
                "outcome": "stop",
                "reason": None,
                "hit_ns": ts_ns,
            }

    # Test-only ground truth from the independent simulator schedule.
    if observed_end < cutoff_ns:
        return dict(request_id=request["request_id"], outcome=None,
                    reason="incomplete_coverage", hit_ns=None)

    return {
        "request_id": request["request_id"],
        "outcome": "unresolved",
        "reason": None,
        "hit_ns": None,
    }
