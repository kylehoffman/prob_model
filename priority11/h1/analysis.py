"""Predeclared matched loss contrasts. Diagnostics never enter a model vector."""
from collections import Counter, defaultdict

import numpy as np

from prob_model.priority10 import power
from prob_model.priority11.model.data import support, weights
from prob_model.priority11.model.maths import METRICS, probabilities, summarize
from prob_model.priority11.model.settings import CLASSES


def band(index, values, w):
    """Keep 480 slots even in sparse strata. w already reflects this endpoint."""
    if not len(values):
        return None
    x = np.bincount(index, weights=w*values, minlength=480)
    den = np.bincount(index, weights=w, minlength=480)
    delta, widths = power.paired_bands(x, den)
    half = float(power.conservative_half(widths))
    z = (x - delta*den).reshape(-1, 40).sum(axis=1)
    blocks = den.reshape(-1, 40).sum(axis=1)
    lag = float(z[1:] @ z[:-1] / (z @ z)) if z @ z else None
    valid = np.isfinite(half) and np.ptp(values) > 0
    return dict(delta=float(delta), h=half if valid else None,
                widths={k: float(v) for k, v in widths.items()},
                informative=int((blocks > 0).sum()), largest=float(max(blocks)/den.sum()),
                lag=lag, sessions=int((den > 0).sum()))


def supported(stats, bands, pooled):
    days = stats["class_days"]
    if pooled:
        if stats["ticker_days"] < 385 or min(days) < 50 or min(stats["class_sessions"]) < 20:
            return False
    elif stats["resolved_days"] < 100 or min(days) < 10:
        return False
    for name, b in bands.items():
        if (not b or b["h"] is None or b["sessions"] < 20
                or b["informative"] < (10 if pooled else 5)
                or b["lag"] is None or abs(b["lag"]) > .5
                or (name == "resolved" and b["largest"] > .25)):
            return False
    return True


def screen(stats, bands, residuals, pooled):
    eligible = supported(stats, bands, pooled)
    if not eligible:
        return dict(status="inconclusive", directional=False, primary=False, harm=False)
    upper = {k: b["delta"]+b["h"] for k, b in bands.items()}
    lower = {k: b["delta"]-b["h"] for k, b in bands.items()}
    r = bands["resolved"]
    primary = bool(power.primary_screen(r["delta"], r["h"]))
    directional = upper["resolved"] < 0
    harm = max(lower["resolved"], lower["nll"]) > .02
    if pooled:
        triple = (upper["nll"] < 0 and bands["brier"]["delta"] <= 0
                  and upper["brier"] <= .005 and upper["expiry"] <= .005)
        reliable = all(abs(b["delta"]) <= .03 and b["h"] is not None
                       and abs(b["delta"])+b["h"] <= .06 for b in residuals)
        return dict(status="clear" if primary and triple and reliable else "hold",
                    primary=primary, triple=triple, reliable=reliable, directional=directional,
                    harm=harm, insufficient_benefit=lower["resolved"] > -.005)
    safe = (max(upper["resolved"], upper["nll"]) <= .02
            and max(abs(b["delta"]) for b in residuals) <= .08)
    return dict(status="harm" if harm else "clear" if safe else "hold",
                primary=primary, directional=directional, harm=harm)


def bins(p, y, index, weights_by_endpoint, rows):
    """Fixed-bin reliability table with mass measured on the parent sample."""
    table = []
    for col in range(4):
        w = weights_by_endpoint[int(col == 3)]
        keep = y != 2 if col == 3 else np.ones(len(y), dtype=bool)
        pred = p[:, col] if col < 3 else p[:, 0]/p[:, :2].sum(axis=1)
        truth = (y == (col if col < 3 else 0)).astype(float)
        pos = np.digitize(pred, [.1, .3, .5, .7, .9])
        cells = []
        for i in range(6):
            mask = keep & (pos == i)
            if not mask.any():
                cells.append(dict(mass=0))
                continue
            mass = float(w[mask].sum()/w[keep].sum())
            b = band(index[mask], (truth-pred)[mask], w[mask])
            days = len({rows[k].key for k in np.flatnonzero(mask)})
            adequate = (days >= 100 and b["sessions"] >= 20 and b["informative"] >= 5
                        and b["h"] is not None and abs(b["delta"]) <= .08
                        and abs(b["delta"])+b["h"] <= .15)
            cells.append(dict(mass=mass, days=days, predicted=np.average(pred[mask], weights=w[mask]),
                              observed=np.average(truth[mask], weights=w[mask]), residual=b,
                              status="weak" if mass < .10 else "clear" if adequate else "hold"))
        table.append(dict(cells=cells, absolute_error=sum(
            c["mass"]*abs(c["residual"]["delta"]) for c in cells if c["mass"])))
    return table


def contrast(rows, index, predictions, pooled=False):
    stats = support(rows)
    if not rows:
        return dict(support=stats, locked=dict(guard=dict(status="inconclusive", harm=False,
                                                         directional=False, primary=False)))
    y = np.array([r.y for r in rows])
    resolved = y != 2
    w = weights(rows)
    wr = weights([r for r in rows if r.y != 2])
    truth = np.eye(3)[y]
    result = dict(support=stats, observed=np.average(truth, weights=w, axis=0).tolist(),
                  sessions=len(set(index)), resolved_sessions=len(set(index[resolved])))
    base = power.losses(predictions["baseline"], y)
    for name, p in predictions.items():
        scores = summarize(rows, p)
        smooth = np.maximum(p, 1e-15)
        smooth /= smooth.sum(axis=1, keepdims=True)
        scores["predicted"] = np.average(smooth, weights=w, axis=0).tolist()
        residuals = [band(index, column, w) for column in (truth-smooth).T]
        scores["class_bands"] = residuals
        if pooled:
            full_wr = np.zeros(len(rows))
            full_wr[resolved] = wr
            scores["reliability"] = bins(smooth, y, index, (w, full_wr), rows)
        if name != "baseline":
            diff = power.losses(p, y)-base
            bands = {k: band(index[resolved], v[resolved], wr) if k == "resolved"
                     else band(index, v, w) for k, v in zip(METRICS, diff.T, strict=True)}
            scores["bands"] = bands
            scores["guard"] = screen(stats, bands, residuals, pooled)
        result[name] = scores
    return result


def groups(row, diag):
    left, side, width, *_, extension = row.x
    yield "all"
    yield "long" if side == 1 else "short"
    yield "early" if left > 3000 else "middle" if left > 1800 else "late"
    yield "age_low" if diag.age_ms <= 500 else "age_high"
    yield "lag_low" if diag.lag_ms <= 500 else "lag_high"
    yield "first_key" if diag.ordinal == 1 else "subsequent_key"
    yield "key_"+str(diag.ordinal)
    yield "atr_"+str(diag.atr)
    yield "rule_yes" if width/.3+extension >= 1 else "rule_no"
    if diag.number is None:
        yield "unknown"
    else:
        yield "first" if diag.number == 1 else "later"
        yield "repeat" if diag.repeat else "initial"
        if diag.number > 1 and diag.ordinal == 1:
            yield "first_key_later"


def accounting(rows, meta, hits):
    tables = defaultdict(lambda: defaultdict(Counter))
    for r in rows:
        d = meta[r.uid]
        label = r.reason or CLASSES[r.y]
        rule = r.x[2]/.3+r.x[7] >= 1
        dims = dict(ordinal=d.ordinal, excursion=d.number, same_side=d.same_side,
                    cross=f"{d.ordinal}/{d.number}/{d.skipped}/{d.repeat}",
                    rule=f"{d.ordinal}/{rule}", atr=d.atr, all="all",
                    seconds_left_bin=int((r.x[0]-1e-9)//600))
        for name, key in dims.items():
            counts = tables[name][str(key)]
            counts[label] += 1
            counts["total"] += 1
            if r.y == 1 and hits[r.uid] == r.t+4*10**9:
                counts["stop_4s"] += 1
    return tables


CORE = ["first", "later", "first_key_later", "initial", "repeat",
                "first_key", "subsequent_key", "long", "short", "early", "middle", "late"]
TIMING = ("age_low", "age_high", "lag_low", "lag_high")
REQUIRED = CORE + list(TIMING) + ["unknown"]


def decision(slices):
    overall = slices["all"]["locked"]["guard"]
    required = CORE.copy()
    for key in TIMING:
        if slices[key]["mass"] >= .10:
            required.append(key)
    veto = {k: slices[k]["locked"]["guard"]["status"] for k in required
            if slices[k]["locked"]["guard"]["status"] != "clear"}
    later_harm = any(slices[k]["locked"]["guard"]["harm"] for k in ("later", "first_key_later"))
    if slices["unknown"]["support"]["known"]:
        veto["unknown"] = "history incomplete"
    return dict(pooled=overall, veto=veto, later_harm=later_harm,
                status="harm" if later_harm else "hold" if veto else overall["status"])


def analyze(lock, block, meta):
    if lock.base.sha != lock.scale.model_sha or block.days != lock.tail_days or block.span != lock.tail:
        raise ValueError("changed lock or dates")
    # All arrays originate on the exact same immutable ordered Block.
    z = lock.base.logits(block)
    pred = dict(baseline=lock.baseline.predict(block.x), raw=probabilities(z),
                locked=probabilities(z, lock.scale.temperature))
    lookup = {day: i for i, day in enumerate(block.days)}
    index = np.array([lookup[r.session] for r in block.rows])
    selections = defaultdict(list)
    for i, row in enumerate(block.rows):
        for key in groups(row, meta[row.uid]):
            selections[key].append(i)
    w = weights(block.rows)
    results = {}
    for key in sorted(set(selections) | set(REQUIRED)):
        pos = np.asarray(selections[key], dtype=int)
        rows = [block.rows[i] for i in pos]
        sliced = contrast(rows, index[pos], {k: p[pos] for k, p in pred.items()}, key == "all")
        sliced["mass"] = float(w[pos].sum()/w.sum())
        results[key] = sliced
    return results, decision(results)
