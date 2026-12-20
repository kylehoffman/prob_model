"""Weighted likelihoods on one validated, ordered risk set."""
from dataclasses import dataclass

import numpy as np
from scipy.special import logsumexp

from prob_model.priority10 import power
from .data import weights


def centered(logits):
    z = np.asarray(logits, dtype=np.float64)
    if z.ndim != 2 or z.shape[1] != 3 or not np.isfinite(z).all():
        raise ValueError("invalid logits")
    with np.errstate(over="raise", invalid="raise"):
        return z - z.max(axis=1, keepdims=True)


def probabilities(logits, temperature=1.):
    if not np.isfinite(temperature) or not .1 <= temperature <= 10:
        raise ValueError("invalid temperature")
    with np.errstate(under="ignore", over="raise", invalid="raise"):
        p = np.exp(centered(logits) / temperature)
        p /= p.sum(axis=1, keepdims=True)
    if not np.isfinite(p).all() or (abs(p.sum(axis=1) - 1) > 1e-10).any():
        raise ValueError("invalid probabilities")
    return p


def inverse_temperature(logits, y, w):
    """Return (beta, reason). No probability floor in the convex objective."""
    z = centered(logits)
    y, w = np.asarray(y), np.asarray(w, dtype=float)
    if (y.shape != (len(z),) or w.shape != y.shape or y.dtype.kind not in "iu"
            or not np.isin(y, [0, 1, 2]).all() or not np.isfinite(w).all()
            or (w <= 0).any() or not np.isfinite(w.sum())):
        raise ValueError("invalid temperature labels or weights")
    if len(set(y)) != 3:
        return None, "absent class"
    if not z.any():
        return None, "flat"
    truth = z[np.arange(len(z)), y]

    def derivative(beta):
        with np.errstate(over="raise", invalid="raise", under="ignore"):
            scaled = beta*z
            p = np.exp(scaled - logsumexp(scaled, axis=1, keepdims=True))
            return np.average((p*z).sum(axis=1) - truth, weights=w)

    lo, hi = .1, 10.
    if derivative(lo) >= 0 or derivative(hi) <= 0:
        return None, "boundary"
    while hi - lo > 1e-10:
        mid = (lo+hi)/2
        if derivative(mid) < 0:
            lo = mid
        else:
            hi = mid
    return (lo+hi)/2, None


# Orthonormal contrasts enforce zero sum without changing the L2 norm.
BASIS = np.array([[1., 1.], [-1., 1.], [0., -2.]]) / np.sqrt([2., 6.])


@dataclass(frozen=True)
class Baseline:
    mean: np.ndarray
    scale: np.ndarray
    coef: np.ndarray
    gradient: float

    def predict(self, x):
        design = np.column_stack(((x[:, :2]-self.mean)*self.scale, np.ones(len(x))))
        return probabilities(design @ self.coef)


def fit_baseline(block):
    if len(set(block.y)) != 3:
        raise ValueError("missing baseline class")
    x, w = block.x[:, :2], weights(block.rows)
    mean = np.average(x, weights=w, axis=0)
    std = np.sqrt(np.average((x-mean)**2, weights=w, axis=0))
    scale = np.divide(1., std, out=np.zeros_like(std), where=np.ptp(x, axis=0) > 0)
    design = np.column_stack(((x-mean)*scale, np.ones(len(x))))
    truth = np.eye(3)[block.y]
    reg = np.array([[1.], [1.], [0.]])  # C=1, unpenalized intercept

    def objective(a):
        z = design @ a @ BASIS.T
        log_p = z - logsumexp(z, axis=1, keepdims=True)
        loss = -(w[:, None]*truth*log_p).sum() + .5*(reg*a*a).sum()
        return loss, np.exp(log_p)

    a = np.zeros((3, 2))
    for _ in range(100):
        loss, p = objective(a)
        grad = design.T @ ((p-truth)*w[:, None]) @ BASIS + reg*a
        norm = float(abs(grad).max())
        if norm <= 1e-7:
            return Baseline(mean, scale, a @ BASIS.T, norm)
        # Per-row covariance of the two class contrasts.
        mu = p @ BASIS
        cov = np.einsum("nk,ki,kj->nij", p, BASIS, BASIS) - mu[:, :, None]*mu[:, None, :]
        h = np.einsum("ni,nj,nab,n->iajb", design, design, cov, w).reshape(6, 6)
        h += np.diag(np.repeat(reg, 2))
        step = np.linalg.solve(h, grad.ravel()).reshape(a.shape)
        alpha = 1.
        while objective(a-alpha*step)[0] > loss - 1e-4*alpha*(grad*step).sum() + 1e-12:
            alpha *= .5
            if alpha < 1e-12:
                raise ArithmeticError("baseline line search failed")
        a -= alpha*step
    raise ArithmeticError("baseline failed to converge")


METRICS = ("nll", "expiry", "resolved", "brier")


def summarize(rows, p):
    """Reweight resolved IDs separately. Use inherited weights only for the identity."""
    if not rows:
        raise ValueError("no known outcomes")
    y = np.array([r.y for r in rows])
    loss = power.losses(p, y)
    w = weights(rows)
    resolved = y != 2
    wr = weights([r for r in rows if r.y != 2])
    nll, expiry, brier = np.average(loss[:, [0, 1, 3]], axis=0, weights=w)
    conditional = loss[resolved, 2]
    inherited = np.average(conditional, weights=w[resolved]) if len(wr) else None
    mass = w[resolved].sum()/w.sum()
    if abs(nll - expiry - mass*(inherited or 0.)) > 1e-12:
        raise ArithmeticError("inconsistent loss decomposition")
    smooth = np.maximum(p, 1e-15)
    smooth /= smooth.sum(axis=1, keepdims=True)
    residual = np.average(np.eye(3)[y] - smooth, weights=w, axis=0)
    return dict(nll=nll, expiry=expiry, brier=brier, resolved_mass=mass,
                inherited=inherited, resolved=np.average(conditional, weights=wr) if len(wr) else None,
                floor_hits=int((p < 1e-15).sum()), residual=residual.tolist())


def paired(block, candidate, baseline):
    """Both arrays produced directly on block.x, no independent filtering or reorder."""
    days = {day: i for i, day in enumerate(block.days)}
    d = [days[r.session] for r in block.rows]
    names = [r.security for r in block.rows]
    diff = power.losses(candidate, block.y) - power.losses(baseline, block.y)
    result = {}
    for name, delta in zip(METRICS, diff.T, strict=True):
        num, den = power.daily_totals(delta, d, names, len(days), mode="ticker_day")
        if not den.sum():
            result[name] = None
            continue
        center, widths = power.paired_bands(num, den)
        half = float(power.conservative_half(widths))
        result[name] = dict(delta=float(center), half=half if np.isfinite(half) else None,
                            widths={k: float(v) for k, v in widths.items()})
    return result
