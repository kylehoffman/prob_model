"""Priority 12 review: how the 11C synthetic tape shapes the apparent model gain.

Generated data only. Regenerates the 11C calendar (seed 1103), refits the
fixed depth-4 x 100 configuration the 11C grid selected, and splits the
locked evaluation tail by press order and by label mechanism. Diagnostic
only: nothing here feeds back into any setting.

Run from the scanner root in the isolated 11C environment:
    PYTHONPATH=src:. "$py" -B prob_model/reviews/12/artifacts.py
"""
from collections import Counter, defaultdict
from decimal import Decimal
import json
from random import Random

import numpy as np

from prob_model.priority10 import power
from prob_model.priority11.integration import replay
from prob_model.priority11.labels import label_with_diagnostics
from prob_model.priority11.model.pipeline import develop
from prob_model.priority11.model.maths import summarize

S = 10**9


def mechanics():
    """Replay the generator and record how each known label arose."""
    rng = Random(1103)
    history = replay.baseline()
    out = {}
    from datetime import date, timedelta
    day, days = date(2040, 1, 1), 0
    while days < replay.SLOTS:
        day += timedelta(days=1)
        if day.weekday() >= 5:
            continue
        days += 1
        if days % 23 == 0:
            continue
        session = day.isoformat()
        for i in range(8):
            pair, path = replay.morning(session, f"fictional-{i}", rng, history)
            last = max(tr[0] for tr in path["trades"])
            for k, r in enumerate(pair):
                d = label_with_diagnostics(r, path)
                rel = None if d["hit_ns"] is None else (d["hit_ns"] - r["t_ns"]) / S
                f = r["features"]
                # First press: stop at the scheduled return inside iff w + x >= R,
                # i.e. or_atr / 0.3 + extension_r >= 1, entirely from the features.
                rule = f[2] / 0.3 + f[7] >= 1
                out[r["request_id"]] = dict(order=k, outcome=d["outcome"], rel=rel,
                                            rule=rule, tape_s=(last - r["t_ns"]) / S,
                                            left=f[0])
    return out


def split(rows, p, b, mask, days):
    sel = [r for r, m in zip(rows, mask) if m]
    if not sel:
        return None
    pm, bm = p[mask], b[mask]
    a, z = summarize(sel, pm), summarize(sel, bm)
    bands = {}
    for col, name in ((0, "nll"), (2, "resolved")):
        delta = power.losses(pm, np.array([r.y for r in sel]))[:, col] - \
            power.losses(bm, np.array([r.y for r in sel]))[:, col]
        num, den = power.daily_totals(delta, [days[r.session] for r in sel],
                                      [r.security for r in sel], len(days), mode="ticker_day")
        center, widths = power.paired_bands(num, den)
        bands[name] = dict(delta=round(float(center), 4),
                           H=round(float(power.conservative_half(widths)), 4))
    return dict(n=len(sel), paired_ticker_day=bands, classes=Counter(int(r.y) for r in sel),
                catboost={k: round(a[k], 4) for k in ("nll", "expiry", "resolved")},
                baseline={k: round(z[k], 4) for k in ("nll", "expiry", "resolved")},
                delta={k: round(a[k] - z[k], 4) for k in ("nll", "expiry", "resolved")})


def tercile_rates(x, y):
    """Unresolved share within equal-count terciles of one feature."""
    cut = np.quantile(x, [1/3, 2/3])
    group = np.digitize(x, cut)
    return [round(float(np.mean(y[group == g] == 2)), 4) for g in range(3)]


def main():
    calendar, _ = replay.generate()
    lock = develop(calendar)  # fixed (4, 100), the setting the 11C grid chose
    tail = calendar.block(lock.tail)
    from prob_model.priority11.model.maths import probabilities
    p = probabilities(lock.base.logits(tail))
    b = lock.baseline.predict(tail.x)
    mech = mechanics()
    rows = tail.rows
    days = {d: i for i, d in enumerate(tail.days)}
    order = np.array([mech[r.uid]["order"] for r in rows])
    rule = np.array([mech[r.uid]["rule"] for r in rows])
    rel = [mech[r.uid]["rel"] for r in rows]
    y = tail.y

    first = order == 0
    recross_stop = np.array([o == 0 and rr is not None and abs(t - 4) < 1e-9 and yy == 1
                             for o, rr, t, yy in zip(order, rule, [x if x is not None else -1 for x in rel], y)])
    report = dict(
        tree_hash=lock.base.tree_hash,
        overall=split(rows, p, b, np.ones(len(rows), bool), days),
        first_press=split(rows, p, b, first, days),
        second_press=split(rows, p, b, ~first, days),
        first_press_rule_true=split(rows, p, b, first & rule, days),
        first_press_rule_false=split(rows, p, b, first & ~rule, days),
        first_press_stopped_by_scheduled_return=int(recross_stop.sum()),
        first_press_rule_accuracy=float(np.mean((y[first] == 1) == rule[first]) if first.any() else np.nan),
        first_press_rule_stop_precision=float(np.mean(y[first & rule] == 1)),
        tape_after_press_seconds=dict(
            first=np.percentile([mech[r.uid]["tape_s"] for r in rows if mech[r.uid]["order"] == 0], [0, 50, 100]).tolist(),
            second=np.percentile([mech[r.uid]["tape_s"] for r in rows if mech[r.uid]["order"] == 1], [0, 50, 100]).tolist()),
        seconds_left_range=[float(tail.x[:, 0].min()), float(tail.x[:, 0].max())],
        unresolved_rate_by_seconds_left_tercile=tercile_rates(tail.x[:, 0], y),
        unresolved_rate_by_or_atr_tercile=tercile_rates(tail.x[:, 2], y),
    )
    # Does first-press certainty leak into second presses with the same rule value?
    for name, mask in (("second_rule_true", ~first & rule), ("second_rule_false", ~first & ~rule)):
        report[name + "_mean_p_vs_observed"] = dict(
            n=int(mask.sum()),
            mean_p=[round(float(v), 4) for v in p[mask].mean(axis=0)],
            baseline_mean_p=[round(float(v), 4) for v in b[mask].mean(axis=0)],
            observed=[round(float(np.mean(y[mask] == k)), 4) for k in range(3)])
    # Unknown labels by press order across the whole calendar.
    unk = Counter((mech[r.uid]["order"], r.reason) for d in calendar.days for r in calendar.by_day[d] if r.y is None)
    report["unknown_by_order"] = {f"{o}/{k}": v for (o, k), v in sorted(unk.items())}
    print(json.dumps(report, indent=2, default=lambda o: dict(o) if isinstance(o, Counter) else str(o)))


if __name__ == "__main__":
    main()
