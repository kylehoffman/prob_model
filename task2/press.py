"""Transient current-state comparisons for one symbol, session, arm and key kind."""
from collections import Counter
from statistics import median

from .adapters import MS

VERSION = 'press-v1'
YOUNG = 'le_500ms'
OLDER = 'gt_500_le_1000ms'


def summary(values):
    """Nearest-rank p95, unlike the interpolated legacy feature summaries."""
    xs = sorted(values)
    n = len(xs)
    if not n:
        return dict(n=0, median=None, p95=None)
    return dict(n=n, median=float(median(xs)), p95=float(xs[(95*n-1)//100]))


def band(age_ns):
    return YOUNG if age_ns <= 500*MS else OLDER


def ages(values):
    counts = Counter(band(v) for v in values)
    return {**summary(v/MS for v in values), YOUNG: counts[YOUNG], OLDER: counts[OLDER]}


def feed(keys, states, snapshots):
    status = Counter()
    valid, outside = [], []
    unknown = outside_unknown = 0
    for key in keys:
        state = states[key]
        status[state.status] += 1
        unknown += not state.history_known
        if state.status in ('ok', 'inside'):
            age = key[0] - snapshots[key][1]
            valid.append(age)
            if state.status == 'ok':
                outside.append(age)
                outside_unknown += not state.history_known
    return dict(status=status, unknown_history=unknown, outside_unknown_history=outside_unknown,
                age_ms=ages(valid), outside_age_ms=ages(outside))


def paired(keys, live, reference, live_snapshots, ref_snapshots, risk):
    """Use all aligned requests for side counts and only same-side pairs for E."""
    counts = dict(left_only=0, right_only=0, same_side=0, opposite_side=0, neither=0)
    errors = {k: [] for k in ('all', 'long', 'short', YOUNG, OLDER)}
    unknown = 0
    for key in keys:
        a, b = live[key], reference[key]
        left, right = a.status == 'ok', b.status == 'ok'
        if left != right:
            counts['left_only' if left else 'right_only'] += 1
        elif not left:
            counts['neither'] += 1
        elif a.side != b.side:
            counts['opposite_side'] += 1
        else:
            counts['same_side'] += 1
            unknown += not (a.history_known and b.history_known)
            price, source = live_snapshots[key]
            other, _ = ref_snapshots[key]
            error = abs(price - other) / risk
            for group in ('all', 'long' if a.side == 1 else 'short', band(key[0] - source)):
                errors[group].append(error)
    union = len(keys) - counts['neither']
    return dict(requests=len(keys), **counts, outside_union=union,
                same_side_over_union=counts['same_side']/union if union else None,
                opposite_side_over_union=counts['opposite_side']/union if union else None,
                same_side_unknown_history=unknown,
                live=feed(keys, live, live_snapshots),
                reference=feed(keys, reference, ref_snapshots),
                abs_E_error_R={k: summary(v) for k, v in errors.items()})
