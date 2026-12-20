"""Post-release only. Reduce frozen pairs without loading or refitting a model."""
from collections import defaultdict

import numpy as np

from prob_model.priority10 import power
from prob_model.priority11.h1 import analysis as h1
from prob_model.priority11.m3 import analysis as m3
from prob_model.priority11.m3.evidence import join_pairs
from prob_model.priority11.m3.replay import Pair
from prob_model.priority11.model.data import support, weights
from .admission import commitment
from .plan import require
from .receipts import block, validate


def reconcile(rows, stale, predictions, features_sha, lock_sha):
    require(predictions["support"] == commitment(rows, stale)
            and predictions["features"] == features_sha and predictions["lock"] == lock_sha,
            "unbound prediction set")
    pairs = {}
    for r, (uid, p, b) in zip(rows, predictions["pairs"], strict=True):
        require(r.uid == uid and uid not in pairs, "swapped prediction IDs")
        for triple in (p, b):
            require(len(triple) == 3 and all(0 <= v <= 1 for v in triple)
                    and abs(sum(triple)-1) < 1e-10, "bad probabilities")
        pairs[uid] = Pair(r, tuple(p), tuple(b))
    return pairs


def guards(known, pairs, cases, stale):
    lookup = {d: i for i, d in enumerate(known.days)}
    groups = defaultdict(list)
    for i, r in enumerate(known.rows):
        for name in h1.groups(r, pairs[r.uid].press.diag):
            groups[name].append(i)
    slices = {}
    w = weights(known.rows)
    for name in ["all", *h1.REQUIRED]:
        pos = groups[name]
        rows = [known.rows[i] for i in pos]
        pred = {k: np.array([getattr(pairs[r.uid], k) for r in rows])
                for k in ("baseline", "locked")}
        contrast = h1.contrast(rows, np.array([lookup[r.session] for r in rows]), pred, name == "all")
        contrast["mass"] = float(w[pos].sum()/w.sum())
        slices[name] = contrast

    results, holds = {}, []
    by_id = {r.uid: r for r in known.rows}
    for name in m3.SLICES:
        cohort = [c for c in cases if m3.member(name, c.press.diag.number, c.press.diag.ordinal)]
        suppressed = [s for s in stale if m3.member(name, s.number, s.ordinal)]

        def assess(selected, excluded=()):
            rows = [by_id[c.press.uid] for c in selected if c.press.uid in by_id]
            scores = m3.metrics(rows, pairs, lookup, name == "all", "ticker_day")
            coverage = m3.coverage(selected, suppressed, "ticker_day", excluded=excluded)
            bounds, tipping = m3.sensitivity(selected)
            decision = m3.verdict(name, scores, coverage, bounds["ticker_day"]["outer"])
            if (cohort or suppressed or name != "unknown") and decision["reasons"]:
                holds.append(name)
            return dict(coverage=coverage, sensitivity=bounds, tipping=tipping, decision=decision)

        results[name] = assess(cohort)
        partial = [c for c in cohort if not c.evidence.full]
        if partial:
            results[name]["full_only"] = assess([c for c in cohort if c.evidence.full], partial)
    return dict(h1=h1.decision(slices), m3_holds=sorted(set(holds)), sensitivity=results)


def finish(rows, stale, pairs, outcomes, slots, limit):
    records = validate(rows, outcomes)
    known, evidence, revisions = block(rows, records, slots, limit)
    cases = join_pairs(tuple(pairs.values()), evidence)
    result = dict(support=support(known.rows), purges=known.exclusions, revisions=revisions,
                  scheduled=len(slots), status="test only", confirmation=False)
    if len(slots) == power.CAP:
        require(min(result["support"]["class_days"]) > 0, "absent evaluation class")
        result.update(guards(known, pairs, cases, stale))
        result["status"] = "closed synthetic rehearsal"
    return result
