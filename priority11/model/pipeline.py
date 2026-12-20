"""P10.1 forward selection and independent final calibration on fictional data."""
from dataclasses import asdict, dataclass
from math import ceil

import numpy as np

from prob_model.priority10 import power
from .data import support
from .maths import Baseline, fit_baseline, paired, probabilities, summarize
from .model import Frozen, Scale, calibrate, ids, raw, train
from .policy import common_policy
from .settings import FIXED, GRID, MIN_TEMP, PREFIX, SLOTS


def size_temperature(prefix):
    """Conservative rates from the first 120 slots only, including empty slots."""
    days = {day: i for i, day in enumerate(prefix.days)}
    counts = np.zeros((len(days), 7))
    for day, _ in {r.key for r in prefix.rows}:
        counts[days[day], 0] += 1
    for day, _, y in {(*r.key, r.y) for r in prefix.rows}:
        counts[days[day], 1+y] += 1
        counts[days[day], 4+y] = 1
    rng = np.random.default_rng(power.SEED)
    starts = rng.integers(len(days), size=(4096, ceil(len(days)/10), 1))
    draws = ((starts + np.arange(10)) % len(days)).reshape(4096, -1)[:, :len(days)]
    rates = np.quantile(counts[draws].mean(axis=1), .10, axis=0)
    if min(rates) == 0:
        return MIN_TEMP, False, rates.tolist()
    required = np.array([300, 30, 30, 30, 10, 10, 10])
    return max(MIN_TEMP, ceil(max(required/rates))), True, rates.tolist()


def choose(scores):
    candidates = list(scores)
    for metric in ("resolved", "nll"):
        best = min(scores[k][metric] for k in candidates)
        candidates = [k for k in candidates if scores[k][metric] <= best + 1e-10]
    return min(candidates)


def prefer_scaled(unscaled, scaled, changes):
    drift = abs(np.array(scaled["residual"])) - abs(np.array(unscaled["residual"]))
    return bool(len(changes) == 3 and sum(v < 0 for v in changes) >= 2
                and scaled["nll"] - unscaled["nll"] <= -.001
                and scaled["resolved"] <= unscaled["resolved"]
                and scaled["brier"] <= unscaled["brier"] and max(drift) <= .005)


def audit(block):
    return dict(span=[block.span.start, block.span.stop], excluded=block.exclusions,
                ids=ids(block), **support(block.rows))


def select(folds, settings):
    """Only inner blocks are arguments. Recover a trained last-fold base by key."""
    # Blocks validate every row. Also check across separately assembled folds
    # before pooling their selection losses and temperature decisions.
    common_policy([block.rows[0] for fold in folds for block in fold if block.rows])
    predictions = {k: [] for k in settings}
    bases = {k: [] for k in settings}
    log = []
    for fit, temp, selection in folds:
        fit.before(temp)
        temp.before(selection)
        if min(support(selection.rows)["class_days"]) < 10:
            raise ValueError("insufficient selection support")
        log.append(dict(fit=audit(fit), temp=audit(temp), select=audit(selection)))
        for k in settings:
            base = train(fit, k)
            bases[k].append(base)
            predictions[k].append(base.logits(selection))

    # Pool IDs across folds before averaging. A dated security cannot cross folds.
    rows = tuple(r for _, _, block in folds for r in block.rows)
    scores = {k: summarize(rows, probabilities(np.vstack(predictions[k]))) for k in settings}
    key = choose(scores)
    scaled, changes = [], []
    for i, (_, temp, selection) in enumerate(folds):
        base, z = bases[key][i], predictions[key][i]
        scale = calibrate(base, temp)
        log[i].update(tree_hash=base.tree_hash, scale=asdict(scale))
        if scale.reason is None:
            p = probabilities(z, scale.temperature)
            scaled.append(p)
            raw_nll = summarize(selection.rows, probabilities(z))["nll"]
            delta = summarize(selection.rows, p)["nll"] - raw_nll
            changes.append(delta)
            log[i]["scaled_nll_delta"] = delta
    pooled = summarize(rows, np.vstack(scaled)) if len(scaled) == 3 else None
    use = pooled is not None and prefer_scaled(scores[key], pooled, changes)
    report = dict(folds=log, chosen=key, prefer_scaled=use, pooled_scaled=pooled,
                  raw_grid={str(k): v for k, v in scores.items()})
    return bases[key][-1], use, report


@dataclass(frozen=True)
class Lock:
    base: Frozen
    scale: Scale
    diagnostic: Scale
    baseline: Baseline
    tail: range
    tail_days: tuple
    report: dict


def develop(calendar, *, grid=False):
    ct, eligible, rates = size_temperature(calendar.block(range(PREFIX)))
    if len(calendar.days) != SLOTS + ct - MIN_TEMP:
        raise ValueError("need the fixed 120-session prefix and complete reserved tail")
    folds, final = power.splits(len(calendar.days), power.CAP, ct)
    blocks = [(calendar.block(f["fit"]), calendar.block(f["temp"]), calendar.block(f["select"]))
              for f in folds]
    base, use, log = select(blocks, GRID if grid else FIXED)
    baseline = fit_baseline(base.fit)
    temp = calendar.block(final["temp"])
    blocks[-1][2].before(temp)
    diagnostic = calibrate(base, temp, final=True, ct=ct)
    scale = (diagnostic if use and eligible else
             raw(base, "development chose raw" if eligible else "zero lower rate"))
    log.update(rates=rates, final_temp=audit(temp), diagnostic=asdict(diagnostic),
               locked=asdict(scale), gradient=baseline.gradient, tree_hash=base.tree_hash)
    tail = final["evaluate"]
    return Lock(base, scale, diagnostic, baseline, tail, calendar.days[tail.start:tail.stop], log)


def evaluate(lock, block):
    if block.span != lock.tail or len(block.days) != power.CAP or block.days != lock.tail_days:
        raise ValueError("invalid evaluation tail")
    if min(support(block.rows)["class_days"]) == 0:
        raise ValueError("inadequate evaluation support")
    z = lock.base.logits(block)
    baseline = lock.baseline.predict(block.x)
    report = dict(evaluation=audit(block), baseline=summarize(block.rows, baseline))
    for name, scale in [("raw", raw(lock.base)), ("scaled", lock.diagnostic), ("locked", lock.scale)]:
        if name == "scaled" and scale.reason:
            report[name] = None
            continue
        if scale.model_sha != lock.base.sha:
            raise ValueError("wrong model for temperature")
        p = probabilities(z, scale.temperature)
        report[name] = dict(**summarize(block.rows, p), paired=paired(block, p, baseline))
    return report
