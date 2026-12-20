"""Scored outcomes, coverage and sensitivity. No tape or generator access."""
from collections import Counter

import numpy as np

from prob_model.priority10 import power
from prob_model.task2.inputs import S
from prob_model.priority11.h1.analysis import band, screen
from prob_model.priority11.model.data import Calendar, join, support
from prob_model.priority11.model.maths import METRICS
from prob_model.priority11.model.model import ids
from prob_model.priority11.model.settings import header
from .bounds import MODES, groups, mean, sensitivity, unscored, weights
from .replay import fingerprint, predict

SLICES = ("all", "first", "later", "first_key_later", "unknown")


def member(name, number, ordinal):
    if name == "all":
        return True
    if number is None:
        return name == "unknown"
    if name == "first_key_later":
        return number > 1 and ordinal == 1
    return name == ("first" if number == 1 else "later")


def official(lock, days, cases):
    """Reproduce the untouched known-only block after diagnostic scoring."""
    requests = (c.press.request() for c in cases)
    rows = join(header(), requests, [c.evidence.label() for c in reversed(cases)],
                available_ns={c.press.uid: c.press.end + S for c in cases},
                baselines={c.press.uid: c.press.baseline_evidence for c in cases})
    block = Calendar(days, rows).block(lock.tail)
    known = [c for c in cases if c.evidence.y is not None]
    if [c.press.uid for c in known] != [r.uid for r in block.rows]:
        raise AssertionError("official block mismatch")
    if known:
        p, b = predict(lock, block)
        np.testing.assert_array_equal(p, [c.pair.locked for c in known])
        np.testing.assert_array_equal(b, [c.pair.baseline for c in known])
    return block


def coverage(cases, stale, mode, *, excluded=()):
    # Keep the original attempt denominator for full-observation sensitivity.
    selected = [c.press for c in cases]
    attempted = selected + list(stale) + [c.press for c in excluded]
    known = [c for c in cases if c.evidence.y is not None]
    return dict(paired=mean([1]*len(selected)+[0]*(len(attempted)-len(selected)),
                            groups(attempted, mode)),
                known=mean([int(c.evidence.y is not None) for c in cases], groups(selected, mode)),
                resolved=mean([int(c.evidence.y != 2) for c in known],
                              groups([c.press for c in known], mode)))


def metrics(rows, pairs, lookup, pooled, mode):
    """Known-only risk set. The H1 screen applies to ticker-day weights."""
    stats = support(rows)
    if not rows:
        return dict(support=stats, guard=dict(status="inconclusive"), bands={})
    y = np.array([r.y for r in rows])
    index = np.array([lookup[r.session] for r in rows])
    a = np.asarray([pairs[r.uid].locked for r in rows])
    b = np.asarray([pairs[r.uid].baseline for r in rows])
    baseline = power.losses(b, y)
    diff = power.losses(a, y) - baseline
    w = weights(groups(rows, mode))
    resolved = y != 2
    wr = weights(groups([r for r in rows if r.y != 2], mode))
    bands = {k: band(index[resolved], v[resolved], wr) if k == "resolved"
             else band(index, v, w) for k, v in zip(METRICS, diff.T, strict=True)}
    output = dict(bands=bands, baseline_nll=float(np.average(baseline[:, 0], weights=w)),
                  baseline_resolved=float(np.average(baseline[resolved, 2], weights=wr))
                  if len(wr) else None)
    if mode == "ticker_day":
        smooth = np.maximum(a, 1e-15)
        smooth /= smooth.sum(axis=1, keepdims=True)
        residuals = [band(index, v, w) for v in (np.eye(3)[y]-smooth).T]
        output.update(support=stats, guard=screen(stats, bands, residuals, pooled))
    return output


def verdict(name, scored, reach, outer):
    guard = scored["guard"]
    reasons = []
    if guard["status"] != "clear":
        reasons.append(guard["status"])
    if reach["paired"] is None or reach["paired"] < (.90 if name == "all" else .80):
        reasons.append("paired coverage")
    if reach["known"] is None or reach["known"] < .98:
        reasons.append("label coverage")
    r, n = outer["resolved"][1], outer["nll"][1]
    benefit = r is not None and n is not None and r <= -power.PRACTICAL and n < 0
    if r is None or n is None:
        reasons.append("undefined endpoint")
    elif name == "all" and not benefit:
        reasons.append("outer benefit")
    elif name in ("later", "first_key_later") and max(r, n) > .02:
        reasons.append("outer harm possible")
    if name == "unknown":
        reasons.append("unidentified history")
    return dict(outer_benefit=benefit, reasons=reasons,
                status="hold" if reasons else "clear")


def evaluate(lock, days, cases, stale):
    block = official(lock, days, cases)
    pairs = {c.press.uid: c.pair for c in cases}
    known = {r.uid: r for r in block.rows}
    lookup = {d: i for i, d in enumerate(lock.tail_days)}
    result = {}
    for name in SLICES:
        cohort = [c for c in cases if member(name, c.press.diag.number, c.press.diag.ordinal)]
        suppressed = [s for s in stale if member(name, s.number, s.ordinal)]
        reasons = Counter(c.evidence.reason for c in cohort if c.evidence.y is None)
        feasible = Counter(c.evidence.feasible for c in cohort if c.evidence.y is None)
        raw = Counter(c.evidence.h2_feasible for c in cohort if c.evidence.y is None)
        bounds, tip = sensitivity(cohort)

        def summarize(selected, excluded=()):
            rows = [known[c.press.uid] for c in selected if c.press.uid in known]
            scores = {k: metrics(rows, pairs, lookup, name == "all", k) for k in MODES}
            reach = {k: coverage(selected, suppressed, k, excluded=excluded) for k in MODES}
            return dict(scores=scores, coverage=reach)

        main = summarize(cohort)
        decision = verdict(name, main["scores"]["ticker_day"], main["coverage"]["ticker_day"],
                           bounds["ticker_day"]["outer"])
        full = [c for c in cohort if c.evidence.full]
        partial = [c for c in cohort if not c.evidence.full]
        extra = None
        if partial:
            extra = summarize(full, partial)
            full_bounds, _ = sensitivity(full)
            extra["decision"] = verdict(name, extra["scores"]["ticker_day"],
                                        extra["coverage"]["ticker_day"],
                                        full_bounds["ticker_day"]["outer"])
        result[name] = dict(attempts=len(cohort)+len(suppressed), paired=len(cohort),
                            suppressed=Counter(s.reason for s in suppressed), unknown=reasons,
                            feasible=feasible, h2_feasible=raw, full_count=len(full), full_only=extra,
                            **main, sensitivity=bounds, tipping=tip, decision=decision)
    failures = [name for name, row in result.items() if (name != "unknown" or row["attempts"])
                and (row["decision"]["reasons"] or
                     row["full_only"] and row["full_only"]["decision"]["reasons"])]
    return dict(known_ids=ids(block), excluded=block.exclusions,
                evidence_sha=fingerprint([vars(c.evidence) for c in cases]),
                slices=result, holds=failures, status="hold" if failures else "clear")


def missing_table(report):
    for name, row in report["slices"].items():
        for m, (sign, floor) in enumerate(unscored(row["tipping"], sum(row["suppressed"].values()))):
            yield name, m, sign, floor
