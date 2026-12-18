"""Priority 10. Synthetic planning only. No market, credential or label readers.

Run with the scanner Python. The CLI writes only its sibling scenarios.csv.
Positive 'gain' is the assumed reduction. All observed deltas are candidate
minus baseline, in natural logs. The planning experiment tests a statistical
screen, not model fitting, feed equivalence or the complete deployment gate.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass, replace
from functools import lru_cache
from math import atan, ceil, cos, log, pi, sin, sqrt
from pathlib import Path
from statistics import NormalDist

import numpy as np

SEED = 1020261217
TRIALS = 4096
LENGTHS = (10, 20, 40)
CAP = 480
PRACTICAL = 0.005
MAX_HALF = 0.004
DESIGN_HALF = 0.0026
LONG_BUFFER = 1.15  # L=40, geometric persistence stress up to rho=.90
GAINS = (0.0, PRACTICAL, 2 * PRACTICAL)
Z = NormalDist().inv_cdf(0.975)


def losses(prob, label):
    """Return columns [three-way NLL, expiry NLL, conditional NLL, Brier].

    Input is a paired-ID aligned, known-label table only. Unknown is illegal.
    Conditional NLL is NaN on unresolved rows. Smooth once before factoring.
    """
    p = np.asarray(prob, dtype=float)
    y = np.asarray(label)
    if (p.ndim != 2 or p.shape[1] != 3 or y.shape != (len(p),)
            or not np.isin(y, [0, 1, 2]).all()
            or not np.isfinite(p).all() or (p < 0).any() or (p > 1).any()
            or (abs(p.sum(axis=1) - 1) > 1e-10).any()):
        raise ValueError("invalid triple or unknown class")
    y = y.astype(int)
    p = np.maximum(p, 1e-15)
    p /= p.sum(axis=1, keepdims=True)
    mass = p[:, 0] + p[:, 1]
    truth = p[np.arange(len(p)), y]
    expiry = -np.log(np.where(y == 2, p[:, 2], mass))
    binary = np.full(len(y), np.nan)
    resolved = y != 2
    binary[resolved] = -np.log(truth[resolved] / mass[resolved])
    brier = ((p - np.eye(3)[y]) ** 2).sum(axis=1)
    return np.column_stack((-np.log(truth), expiry, binary, brier))


def daily_totals(delta, session, security, n_days, mode="event"):
    """Endpoint-specific day numerator and denominator. Keep empty days.

    IDs must be deduplicated upstream. Pass NaN for inapplicable rows.
    """
    values, days, names = map(np.asarray, (delta, session, security))
    if (values.ndim != 1 or days.shape != values.shape or names.shape != days.shape
            or n_days < 1 or days.dtype.kind not in "iu"
            or (days < 0).any() or (days >= n_days).any() or np.isinf(values).any()):
        raise ValueError("invalid session or delta")
    ok = ~np.isnan(values)
    d = days[ok].astype(int)
    if mode == "event":
        weights = np.ones(len(d))
    elif mode == "session":
        weights = 1 / np.bincount(d)[d]
    elif mode == "ticker_day":
        _, index, count = np.unique(
            np.rec.fromarrays([d, names[ok]]), return_inverse=True, return_counts=True
        )
        weights = 1 / count[index.ravel()]
    else:
        raise ValueError("unknown weight")
    return (np.bincount(d, weights=weights * values[ok], minlength=n_days),
            np.bincount(d, weights=weights, minlength=n_days))


def ratio(num, den):
    """No risk set means no estimate, never an imputed zero."""
    a, b = np.broadcast_arrays(np.asarray(num, float), np.asarray(den, float))
    return np.divide(a, b, out=np.full_like(a, np.nan), where=b > 0)


def resolved_envelope(target_delta, stop_delta, admissible, groups):
    """Outer point bounds over all completions with nonempty resolved set.

    Each row has an allowed subset of TSU. One group for event weighting,
    or group by (session,security) / session to give each nonempty group
    equal weight. Rows are relaxed independently, even if paths overlap.
    """
    def best(required, optional):
        # For each possible denominator take the most favorable prefix.
        if not required and not optional:
            return None
        total, n = sum(required), len(required)
        answer = total / n if n else float("inf")
        for value in sorted(optional):
            total += value
            n += 1
            answer = min(answer, total / n)
        return answer

    def bound(sign):
        pairs = {}
        for t, s, allowed, key in zip(target_delta, stop_delta, admissible, groups, strict=True):
            if not allowed or not set(allowed) <= set("TSU"):
                raise ValueError("bad admissible set")
            options = [sign * v for c, v in (("T", t), ("S", s)) if c in allowed]
            if options:
                if not np.isfinite(options).all():
                    raise ValueError("missing score")
                pairs.setdefault(key, ([], []))[int("U" in allowed)].append(min(options))
        fixed, optional = [], []
        for req, opt in pairs.values():
            (fixed if req else optional).append(best(req, opt))
        answer = best(fixed, optional)
        return np.nan if answer is None else sign * answer

    return bound(1), bound(-1)


def splits(n, evaluation, calibration=80):
    """Zero-based half-open ranges. Each omitted index is an embargo.

    The three inner folds fit a disposable temperature on temp and assess
    choices on select. The final base stops BEFORE the last select block.
    Additional history expands the initial prefix. No final refit on select.
    """
    if min(calibration, evaluation) <= 0:
        raise ValueError("empty block")
    # prefix | gap | 40 temp | gap | 40 select (three cycles)
    # | gap | independent temperature | gap | confirmation
    start = n - evaluation - calibration - 2 - 3 * (40 + 40 + 2)
    if start < 120:
        raise ValueError("insufficient history")
    folds = []
    for j in range(3):
        end = start + 82 * j
        folds.append(dict(fit=range(end), temp=range(end + 1, end + 41),
                          select=range(end + 42, end + 82)))
    end_dev = folds[-1]["select"].stop
    return folds, dict(fit=folds[-1]["fit"], select=folds[-1]["select"],
                       temp=range(end_dev + 1, end_dev + 1 + calibration),
                       evaluate=range(n - evaluation, n))


@lru_cache(None)
def critical(df):
    """Student t .975 quantile by integrating cos(theta) ** (df-1)."""
    if df < 1:
        raise ValueError("need two or more blocks")

    def integral(theta):
        m = df - 1
        s, c = sin(theta), cos(theta)
        value = theta if m % 2 == 0 else s
        for i in range(2 + (m % 2), m + 1, 2):
            value = (s * c ** (i - 1) + (i - 1) * value) / i
        return value

    target = 0.95 * integral(pi / 2)
    lo, hi = 0.0, 20.0
    for _ in range(55):
        mid = (lo + hi) / 2
        if integral(atan(mid / sqrt(df))) < target:
            lo = mid
        else:
            hi = mid
    return hi


def paired_bands(num, den, unit=1, lengths=LENGTHS):
    """Paired ratio and block t half-widths. Last axis is time.

    For simulation only, unit=10 accepts pre-summed ten-session blocks.
    No independent-row SE. Inferential use also requires support checks.
    """
    x, w = np.asarray(num, float), np.asarray(den, float)
    if (x.shape != w.shape or x.ndim < 1 or (w < 0).any()
            or ((w == 0) & (x != 0)).any()
            or not (np.isfinite(x).all() and np.isfinite(w).all())):
        raise ValueError("invalid paired totals")
    n = w.shape[-1] * unit
    total = w.sum(axis=-1)
    center = ratio(x.sum(axis=-1), total)
    widths = {}
    for length in lengths:
        if length % unit or n % length or n < 2 * length:
            raise ValueError("need whole blocks")
        k = n // length
        shape = w.shape[:-1] + (k, length // unit)
        z = x.reshape(shape).sum(axis=-1) - center[..., None] * w.reshape(shape).sum(axis=-1)
        se = ratio(np.sqrt(k / (k - 1) * (z * z).sum(axis=-1)), total)
        widths[length] = critical(k - 1) * se
    return center, widths


def conservative_half(widths):
    """Veto a degenerate estimate at any prespecified length."""
    raw = np.stack([widths[j] for j in LENGTHS])
    h = np.maximum(raw.max(axis=0), LONG_BUFFER * widths[40])
    return np.where(raw.min(axis=0) > 0, h, np.nan)


def primary_screen(delta, half):
    """Statistical screen only. Support and safety vetoes are additional."""
    d, h = np.asarray(delta), np.asarray(half)
    return (np.isfinite(d) & np.isfinite(h) & (h > 0) & (h <= MAX_HALF)
            & (d <= -PRACTICAL) & (d + h < 0))


@dataclass(frozen=True)
class Scenario:
    name: str
    sizes: tuple[int, int, int]  # distinct request ticker-days/session
    probs: tuple[float, float, float]
    repeat: float  # one extra, perfectly clustered press
    eligible: float
    available: float
    known: float
    resolved: float
    q0: float
    step: float
    shock: float
    rho: float

    @property
    def k(self):
        return sum(i * p for i, p in zip(self.sizes, self.probs))

    @property
    def matched(self):
        return self.eligible * self.available * self.known

    @property
    def gate(self):
        return self.name[0]


LOW = Scenario("C_low", (0, 1, 2), (.50, .35, .15), .40, .70, .90, .94, .68,
               .30, .050, .09, .75)
CENTRAL = Scenario("C_central", (0, 2, 4), (.25, .50, .25), .25, .80, .96, .98, .82,
                   .35, .045, .07, .50)
HIGH = Scenario("C_high", (0, 6, 12), (.10, .50, .40), .15, .90, .99, .995, .95,
                .40, .032, .04, .25)
REPLAY = Scenario("B_replay", (4, 10, 27), (.20, .60, .20), 0., .85, .97, .98, .82,
                  .35, .040, .07, .50)
STRESS = replace(HIGH, name="C_persistent", rho=.90, shock=.08)
CASES = (LOW, CENTRAL, HIGH, REPLAY, STRESS)


def moments(s, gain):
    """Exact population mean shift and asymptotic variance per session.

    X and Z are signs. P(T | resolved,X,Z)=q0 + X*(b + shock*Z).
    Find b so the population paired delta is exactly -gain.
    """
    a = s.q0
    t, stop = np.array([(log(a / (a + x * s.step)),
                         log((1 - a) / (1 - a - x * s.step))) for x in (-1, 1)]).T
    x = np.array([-1., 1.])
    slope = (x * (t - stop)).mean()
    offset = (a * t + (1 - a) * stop).mean()
    b = (-gain - offset) / slope
    if abs(b) + s.shock >= min(a, 1 - a):
        raise ValueError("invalid conditional probability")
    v = ((a + x * b) * t**2 + (1 - a - x * b) * stop**2).mean() - gain**2
    f = sum(i * (i - 1) * p for i, p in zip(s.sizes, s.probs))
    rep = (1 + 3 * s.repeat) / (1 + s.repeat)**2
    long_run = (v * rep / (s.k * s.matched * s.resolved)
                + (s.shock * slope)**2 * (f / s.k**2 + 2 * s.rho / (1 - s.rho)))
    return b, sqrt(v), long_run, t, stop


def support(s):
    """Expected-count planning floors only. No model or precision guarantees."""
    known = s.k * s.matched
    small = min(s.resolved * s.q0, s.resolved * (1 - s.q0), 1 - s.resolved)
    cal = ceil(max(300, 30 / small) / known)
    overall = ceil(max(385, 50 / small) / known)
    sub10 = ceil(max(100 / s.resolved, 10 / small) / (.10 * known))
    return cal, overall, sub10


def size(s):
    var = max(moments(s, g)[2] for g in GAINS)
    power_n = ceil(var * ((Z + NormalDist().inv_cdf(.80)) / PRACTICAL)**2)
    precision_n = ceil(var * (Z / DESIGN_HALF)**2)
    _, overall, sub10 = support(s)
    return power_n, precision_n, 40 * ceil(max(400, overall, sub10, precision_n, power_n) / 40)


def simulate(s, n, trials, seed):
    """Draw session sequences in bounded batches. Share random numbers across gains."""
    if n % 40 or n < 80 or trials < 1:
        raise ValueError("invalid horizon or trial count")
    rng = np.random.Generator(np.random.PCG64(seed))
    params = [moments(s, g) for g in GAINS]
    results = [[] for _ in GAINS]
    batch = max(1, min(256, int(350_000 / (n * max(1., s.k)))))
    for first in range(0, trials, batch):
        m = min(batch, trials - first)
        days = m * n
        u = rng.random(days)
        k = np.where(u < s.probs[0], s.sizes[0],
                     np.where(u < 1 - s.probs[2], s.sizes[1], s.sizes[2]))
        # Stationary two-state chain. Correlation across j sessions = rho**j.
        flip = rng.random((m, n)) < (1 - s.rho) / 2
        flip[:, 0] = rng.random(m) < .5
        state = (1 - 2 * (flip.cumsum(axis=1, dtype=np.int32) % 2)).ravel()
        day = np.repeat(np.arange(days), k)
        actual = len(day)
        # Collapse eligibility, paired availability and known labels here.
        # A shared uniform implements group-level thinning incl. expiry.
        u = rng.random(actual)
        resolved = u < s.matched * s.resolved
        expiry = (~resolved) & (u < s.matched)
        expiry_count = np.bincount(day[expiry] // n, minlength=m)
        day = day[resolved]
        idx = day // 10
        run = day // n
        td = np.bincount(run, minlength=m)
        w = 1. + (rng.random(len(day)) < s.repeat)
        x = rng.integers(0, 2, len(day), dtype=np.int8)
        base = s.q0 + (2 * x - 1) * s.shock * state[day]
        uniform = rng.random(len(day))
        small = rng.random(len(day)) < .10
        small_td = np.bincount(run[small], minlength=m)
        small_u = rng.binomial(expiry_count, .10)

        def blocks(values):
            return np.bincount(idx, weights=values, minlength=days // 10).reshape(m, -1)

        den = blocks(w)
        for j, (b, _, _, t, stop) in enumerate(params):
            target = uniform < base + (2 * x - 1) * b
            target_count = np.bincount(run[target], minlength=m)
            small_t = np.bincount(run[target & small], minlength=m)
            # Count-only subset of support gates. Independent of any choice of model.
            all_ok = ((td + expiry_count >= 385) & (target_count >= 50)
                      & (td - target_count >= 50) & (expiry_count >= 50))
            small_ok = ((small_td >= 100) & (small_t >= 10)
                        & (small_td - small_t >= 10) & (small_u >= 10))
            num = blocks(w * np.where(target, t[x], stop[x]))
            point, widths = paired_bands(num, den, unit=10)
            results[j].append(np.column_stack((
                point, *widths.values(), den.sum(axis=1), all_ok, small_ok,
                expiry_count, target_count, td - target_count,
            )))
    return [np.concatenate(chunks) for chunks in results]


def wilson(hits, trials):
    p = hits / trials
    d = 1 + Z**2 / trials
    center = (p + Z**2 / (2 * trials)) / d
    h = Z * sqrt(p * (1 - p) / trials + Z**2 / (4 * trials**2)) / d
    return max(0., center - h), min(1., center + h)


def summarize(s, n, gain, values, seed):
    b, sd, var, _, _ = moments(s, gain)
    power_n, precision_n, design = size(s)
    cal, overall, sub = support(s)
    trials = len(values)
    point = values[:, 0]
    widths = values[:, 1:4]
    h = conservative_half(dict(zip(LENGTHS, widths.T)))
    valid = np.isfinite(point) & np.isfinite(h) & (widths.min(axis=1) > 0)
    screen = valid & primary_screen(point, h)
    p = n * s.k * (1 + s.repeat)
    r = p * s.matched * s.resolved
    row = dict(
        synthetic_case=s.name, gate=s.gate, horizon="design" if n == design else ("cap" if n == CAP else "step"),
        within_cap=int(n <= CAP), sessions=n, years_at_252=n / 252,
        expected_genuine_presses=p if s.gate == "C" else 0,
        expected_request_ticker_days=n * s.k, expected_eligible_units=p * s.eligible,
        expected_scored_units=p * s.eligible * s.available, expected_known_units=p * s.matched,
        expected_resolved_units=r, unit="press" if s.gate == "C" else "ticker_day",
        td_sizes="|".join(map(str, s.sizes)), td_probs="|".join(map(str, s.probs)),
        repeat_prob=s.repeat, eligible_rate=s.eligible, scored_given_eligible=s.available,
        known_given_scored=s.known, resolved_given_known=s.resolved,
        q0=s.q0, q_step=s.step, signal_b=b, regime_shock=s.shock, regime_rho=s.rho,
        true_gain_nats=gain, paired_sd_nats=sd, long_run_variance=var,
        practical_nats=PRACTICAL, design_half_nats=DESIGN_HALF, max_half_nats=MAX_HALF,
        normal_sign80_sessions=power_n, design_precision_sessions=precision_n,
        temp_support_sessions=cal, overall_support_sessions=overall,
        slice10_support_sessions=sub, design_sessions=design,
        long_block_multiplier=LONG_BUFFER, seed=seed, trials=trials, mean_delta_nats=np.nanmean(point),
        sd_delta_nats=np.nanstd(point, ddof=1), valid_rate=valid.mean(),
        mean_resolved_units=values[:, 4].mean(), p05_resolved_units=np.quantile(values[:, 4], .05),
        p95_resolved_units=np.quantile(values[:, 4], .95),
        mean_target_td=values[:, 8].mean(), mean_stop_td=values[:, 9].mean(),
        mean_unresolved_td=values[:, 7].mean(),
        overall_count_support_rate=values[:, 5].mean(), slice10_count_support_rate=values[:, 6].mean(),
        median_max_half_nats=np.nanmedian(h), precision_rate=(valid & (h <= MAX_HALF)).mean(),
        interval_coverage=(valid & (abs(point + gain) <= h)).mean(),
    )
    for j, length in enumerate(LENGTHS):
        row[f"sign_L{length}_rate"] = (valid & (point + widths[:, j] < 0)).mean()
        row[f"median_half_L{length}_nats"] = np.nanmedian(widths[:, j])
    for key, passed in (
        ("unbuffered_sign", valid & (point + widths.max(axis=1) < 0)),
        ("sign", valid & (point + h < 0)),
        ("screen", screen),
        ("screen_and_counts", screen & (values[:, 5] > 0) & (values[:, 6] > 0)),
        ("beyond", valid & (point + h < -PRACTICAL)),
    ):
        rate = passed.mean()
        lo, hi = wilson(passed.sum(), trials)
        row.update({f"{key}_rate": rate, f"{key}_mcse": sqrt(rate * (1 - rate) / trials),
                    f"{key}_mc95_lo": lo, f"{key}_mc95_hi": hi})
    return {key: round(float(v), 10) if isinstance(v, (float, np.floating)) else v
            for key, v in row.items()}


def qualifies(rows):
    """Minimum simulation criteria, before feed/utility and other vetoes."""
    null, edge, strong = rows
    if tuple(r["true_gain_nats"] for r in rows) != GAINS:
        raise ValueError("need null, boundary and strong alternatives in order")
    return (null["design_sessions"] <= null["sessions"] <= CAP
            and null["sign_rate"] <= .025 and null["sign_mc95_hi"] <= .035
            and edge["sign_mc95_lo"] >= .80
            and strong["screen_and_counts_mc95_lo"] >= .80)


def study():
    for i, s in enumerate(CASES):
        initial = size(s)[2]
        horizons = sorted({CAP, initial, *range(initial, CAP, 40)})
        selected = False
        for n in horizons:
            seed = SEED + 100_000 * i + n
            runs = simulate(s, n, TRIALS, seed)
            rows = [summarize(s, n, g, values, seed) for g, values in zip(GAINS, runs)]
            pick = not selected and qualifies(rows)
            selected |= pick
            for row in rows:
                row["selected_by_synthetic_screen"] = int(pick)
                yield row


def main():
    rows = []
    for row in study():
        rows.append(row)
        print(f"{row['synthetic_case']:13} {row['sessions']:5} "
              f"gain={row['true_gain_nats']:.3f} sign={row['sign_rate']:.4f} "
              f"screen={row['screen_rate']:.4f} counts+screen={row['screen_and_counts_rate']:.4f}",
              flush=True)
    with Path(__file__).with_name("scenarios.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
