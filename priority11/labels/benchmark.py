"""Benchmark and state-count report for a fictional 3,300-instant morning."""

from __future__ import annotations

import datetime as dt
import json
import random
import time
from collections import Counter
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

from .coverage import fake_path
from .labeler import label, label_batch

ET = ZoneInfo("America/New_York")
S_NS = 10**9
EXAMPLE_PATH = Path(__file__).resolve().parents[1] / "example.json"


BENCH_SOURCE = dict(label_feed="fixture-v1", eligibility_policy="eligible-v1",
                    price_basis="fictional-raw-v1", snapshot_id="benchmark-v1")


def run_benchmark(seed: int = 20261218) -> dict:
    # 1. Verify the shared example exactly
    example = json.loads(EXAMPLE_PATH.read_text())
    req = dict(example["request"], **BENCH_SOURCE)
    # Independent four-second demonstration clock, no claim about the tail.
    t = req["t_ns"]
    ex_out = label(req, fake_path(req, example["path"]["trades"], [(t, t + 4*S_NS)]))
    assert ex_out == example["expected_label"], f"Example mismatch: {ex_out}"

    # 2. Build a fictional one-symbol morning with 3,300 integer-second grid instants
    session = "2025-02-04"
    security_id = "fictional-bench-01"
    day = dt.date.fromisoformat(session)
    open_ns = int(dt.datetime(day.year, day.month, day.day, 9, 35, 0, tzinfo=ET).timestamp()) * S_NS
    cutoff_ns = int(dt.datetime(day.year, day.month, day.day, 10, 30, 0, tzinfo=ET).timestamp()) * S_NS
    assert (cutoff_ns - open_ns) // S_NS == 3300

    rng = random.Random(seed)
    price = Decimal("100.00")
    trades = []
    for sec in range(3300):
        ts_ns = open_ns + sec * S_NS
        delta = Decimal(rng.randint(-8, 8)) / Decimal(100)
        price = max(Decimal("50.00"), price + delta)
        trades.append({"ts_ns": ts_ns, "price": str(price), "eligible": True, "seq": sec})

    source = dict(BENCH_SOURCE, session=session, security_id=security_id,
                  snapshot_id=f"grid-{seed}")
    path = fake_path(source, trades, [(open_ns, cutoff_ns)])
    requests = []
    for sec in range(3300):
        ts_ns = open_ns + sec * S_NS
        side = 1 if sec % 2 == 0 else -1
        entry_price = trades[sec]["price"]
        requests.append(
            {
                "request_id": f"{security_id}-{session}-{sec:04d}",
                **source,
                "t_ns": ts_ns,
                "cutoff_ns": cutoff_ns,
                "side": side,
                "entry": entry_price,
                "atr": "4.00",
            }
        )

    t0 = time.perf_counter()
    results = label_batch(requests, {(security_id, session): path})
    elapsed_s = time.perf_counter() - t0

    counts = Counter(r["outcome"] if r["outcome"] is not None else "unknown" for r in results)
    reasons = Counter(r["reason"] for r in results if r["reason"] is not None)
    return {
        "example_verified": True,
        "grid_instants": len(results),
        "elapsed_seconds": round(elapsed_s, 4),
        "state_counts": dict(counts),
        "unknown_reasons": dict(reasons),
        "seed": seed,
    }


def main() -> None:
    report = run_benchmark()
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
