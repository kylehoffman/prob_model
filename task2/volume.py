"""Exact exchange-minute baselines. Series keys are minutes since the RTH open."""
from dataclasses import dataclass
from math import log1p
from statistics import fmean, median, quantiles

from .inputs import prior


def summary(values):
    xs = list(values)
    if not xs:
        return {'n': 0}
    return dict(n=len(xs), p50=round(median(xs), 7),
                p95=round(quantiles(xs, n=20, method='inclusive')[-1] if len(xs)>1 else xs[0], 7))


def total(series, previous=False):
    vs = [series.get(i) for i in range(5)]
    return sum(vs) if all(v is not None and (v >= 0 if previous else v > 0) for v in vs) else None


def ratio(current, previous):
    xs = list(previous)
    if (current is None or len(xs) != 15 or any(v is None or v < 0 for v in xs)
            or not sum(xs)):
        return None
    return current * 15 / sum(xs)


@dataclass(frozen=True)
class Volume:
    raw: int | None = None
    minute: float | None = None
    change: float | None = None
    opening: float | None = None

    def features(self):
        if None in (self.minute, self.change, self.opening):
            return None
        return log1p(self.opening), log1p(self.minute), self.change


class Baseline:
    def __init__(self, day, history):
        rows = [history.get(d, {}) for d in prior(day)]
        self.values = [[r.get(j) for r in rows] for j in range(60)]
        self.totals = [total(r, previous=True) for r in rows]

    def at(self, current, m):
        if not 4 <= m < 60:
            return Volume()
        rs = [ratio(current.get(j), self.values[j]) for j in range(m-3, m+1)]
        change = None if None in rs else log1p(rs[-1]) - log1p(fmean(rs[:-1]))
        return Volume(current.get(m), rs[-1], change, ratio(total(current), self.totals))


def sign(x):
    return (x > 0) - (x < 0)


def volume_pairs(pairs):
    """One pair per closed clock minute, independent of request density."""
    pairs = list(pairs)
    result = {'minutes': len(pairs)}
    for name in ('raw', 'minute', 'change', 'opening'):
        xy = [(getattr(a, name), getattr(b, name)) for a, b in pairs]
        valid = [(x, y) for x, y in xy if None not in (x, y)]
        data = dict(live_missing=sum(x is None for x, _ in xy),
                    sip_missing=sum(y is None for _, y in xy),
                    abs_error=summary(abs(y-x) for x, y in valid))
        if name == 'change':
            data.update(sign_mismatch=sum(sign(x) != sign(y) for x, y in valid),
                        live=summary(x for x, _ in valid), sip=summary(y for _, y in valid))
        else:
            data['abs_relative'] = summary(abs(y/x - 1) for x, y in valid if x)
        result[name] = data
    return result
