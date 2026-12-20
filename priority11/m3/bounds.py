"""P10 §7 on scored requests. All loss arrays use the same paired ID order."""
from collections import Counter

import numpy as np

from prob_model.priority10 import power
from prob_model.priority11.model.maths import METRICS
from .evidence import CODES

MODES = ("ticker_day", "session", "event")


def groups(presses, mode):
    if mode == "ticker_day":
        return [r.key for r in presses]
    if mode == "session":
        return [r.key[0] for r in presses]
    if mode == "event":
        return [None]*len(presses)
    raise ValueError("invalid weighting")


def weights(keys):
    counts = Counter(keys)
    return np.array([1/counts[k] for k in keys])


def mean(values, keys):
    if len(values) != len(keys):
        raise ValueError("unpaired weights")
    return float(np.average(values, weights=weights(keys))) if keys else None


def differences(cases):
    """Rows × possible class × endpoint. U has no conditional loss."""
    a = np.asarray([c.pair.locked for c in cases]).reshape(-1, 3)
    b = np.asarray([c.pair.baseline for c in cases]).reshape(-1, 3)
    def delta(y):
        labels = np.full(len(cases), y)
        return power.losses(a, labels) - power.losses(b, labels)
    return np.stack([delta(j) for j in range(3)], axis=1)


def outer(delta, allowed, keys):
    """Relax path constraints. Every expanded row enters the three-way loss."""
    lo, hi = power.resolved_envelope(delta[:, 0, 2], delta[:, 1, 2], allowed, keys)
    resolved = [float(lo), float(hi)] if np.isfinite(lo) else [None, None]
    options = [[row[CODES.index(k), 0] for k in a] for row, a in zip(delta, allowed, strict=True)]
    return dict(resolved=resolved, nll=[mean([f(v) for v in options], keys) for f in (min, max)])


def stress(delta, allowed, keys, prefer):
    """Point scenarios only. Fixed classes cannot move."""
    chosen = [a if len(a) == 1 else prefer if prefer in a else None for a in allowed]
    kept = [(i, CODES.index(a)) for i, a in enumerate(chosen) if a]
    result = dict(excluded=len(keys)-len(kept), resolved_n=sum(y != 2 for _, y in kept))
    for j, name in enumerate(METRICS):
        selected = [(i, y) for i, y in kept if name != "resolved" or y != 2]
        result[name] = mean([delta[i, y, j] for i, y in selected], [keys[i] for i, _ in selected])
    return result


def tipping(delta, evidence):
    """All unassigned unknowns remain excluded, including forced resolutions."""
    observed, adverse = [], []
    missing = 0
    for row, e in zip(delta, evidence, strict=True):
        if e.y is None:
            missing += 1
            options = [row[j, 2] for j in (0, 1) if CODES[j] in e.feasible]
            if options:
                adverse.append(max(options))
        elif e.y != 2:
            observed.append(row[e.y, 2])
    w = len(observed)
    totals = np.cumsum([sum(observed), *sorted(adverse, reverse=True)])
    def crossing(target):
        positions = np.flatnonzero(totals >= target*(w + np.arange(len(totals))))
        k = int(positions[0]) if w and len(positions) else None
        return dict(add=k, fraction_unknown=k/missing if k is not None and missing else None,
                    fraction_capable=k/len(adverse) if k is not None and adverse else None)
    return dict(W=w, observed=float(totals[0]/w) if w else None, unknown=missing,
                capable=len(adverse), floor=crossing(-power.PRACTICAL), sign=crossing(0))


def unscored(tip, count):
    """Index is putative resolved M. Neither zero nor absent W identifies a mean."""
    w, d = tip["W"], tip["observed"]
    return [[-w*d/m, (-power.PRACTICAL*(w+m)-w*d)/m] if w and m else [None, None]
            for m in range(count+1)]


def sensitivity(cases):
    delta = differences(cases)
    evidence = [c.evidence for c in cases]
    allowed = [e.feasible for e in evidence]
    out = {}
    for mode in MODES:
        keys = groups([c.press for c in cases], mode)
        out[mode] = dict(outer=outer(delta, allowed, keys),
                         stress={k: stress(delta, allowed, keys, k) for k in CODES})
    return out, tipping(delta, evidence)
