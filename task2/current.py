"""Count-free diagnostics within one symbol-day, policy and request kind."""
from collections import Counter, defaultdict
from itertools import tee
from math import log1p

from .core import Engine, decisions
from .inputs import MIN
from .volume import sign, summary


def views(strict, events, genuine=(), *, include_current=False, snapshots=None):
    """Consume even a paginated source once. Keep both clocks at the same key."""
    if not include_current:
        for key, state in decisions(strict, events, genuine):
            yield key, state, None
        return
    current = Engine(strict.start, strict.atr, strict.baseline, strict.fixed, current=True)
    genuine = tuple(genuine)
    left, right = tee(events)
    for (key, state), (other, now) in zip(decisions(strict, left, genuine),
                                         decisions(current, right, genuine), strict=True):
        if key != other:
            raise ValueError("unaligned decision keys")
        if snapshots is not None and now.status in ('ok', 'inside'):
            # Both iterators are paused at this key. Keep only an eligible E
            # and its source time, never the mutable engine or the event.
            snapshots[key] = (current.last.value[0], current.last.at)
        yield key, state, now


def suppression_minutes(states, start):
    """First grid minute per cause, with no prices, request IDs or individual timestamps."""
    examples = {}
    for (at, kind, _), state in states.items():
        if kind != 'grid':
            continue
        minute = (at-start)//MIN
        if state.status != 'ok':
            examples.setdefault(state.status, minute)
        for field, reason in state.missing:
            examples.setdefault(field+'_'+reason, minute)
    return examples


def inputs(state):
    v = state.volume
    return dict(extension=state.extension, vwap=state.vwap, opening=v.opening,
                minute=v.minute, change=v.change, spread=state.spread)


def coverage(states):
    states = list(states)
    status = Counter(s.status for s in states)
    outside = [s for s in states if s.status == 'ok']
    reasons = defaultdict(Counter)
    for s in outside:
        for field, reason in s.missing:
            reasons[field][reason] += 1
    present = Counter(name for s in outside for name, x in inputs(s).items() if x is not None)
    categories = Counter()
    for reason, n in status.items():
        bucket = {'ok': 'outside', 'inside': 'ineligible', 'outside_window': 'ineligible',
                  'stale': 'stale', 'incomplete_or': 'incomplete'}.get(reason, 'unknown')
        categories[bucket] += n
    return dict(requests=len(states), outside=len(outside), status=status, categories=categories,
                outside_without_history=sum(not s.history_known for s in outside),
                present_on_outside=present, missing_on_outside=reasons,
                with_vwap_and_volume=sum(s.vector is not None for s in outside),
                with_all=sum(s.vector is not None and s.spread is not None for s in outside),
                quote_age_s=summary(s.quote_age for s in outside if s.quote_age is not None))


def paired(rows):
    """Pair before filtering. Errors are conditional on same-side measured values."""
    groups = defaultdict(Counter)
    status, sides = Counter(), Counter()
    errors = {k: [] for k in ('extension', 'vwap', 'opening', 'minute', 'change', 'spread',
                              'log1p_opening', 'log1p_minute', 'raw')}
    mismatches = 0
    for offset, a, b in rows:
        status[f'{a.status}/{b.status}'] += 1
        both = a.status == b.status == 'ok'
        same = both and a.side == b.side
        for label in ('all', f'minute_{offset//MIN:02}'):
            c = groups[label]
            c['requests'] += 1
            c['left_outside'] += a.status == 'ok'
            c['right_outside'] += b.status == 'ok'
            c['both_outside'] += both
            c['different_side'] += both and not same
            c['same_side'] += same
            c['same_side_without_history'] += same and not (a.history_known and b.history_known)
            c['same_side_with_vectors'] += same and None not in (a.vector, b.vector)
            c['same_side_with_all'] += same and not a.missing and not b.missing
        if both:
            sides[f'{a.side}/{b.side}'] += 1
        if not same:
            continue
        left, right = inputs(a), inputs(b)
        left['raw'], right['raw'] = a.volume.raw, b.volume.raw
        for name, x in left.items():
            y = right[name]
            if x is None or y is None:
                continue
            errors[name].append(abs(x-y))
            if name in ('opening', 'minute'):
                errors['log1p_'+name].append(abs(log1p(x)-log1p(y)))
            if name == 'change':
                mismatches += sign(x) != sign(y)
    return dict(groups=groups, status=status, side=sides, change_sign_mismatch=mismatches,
                abs_error={k: summary(v) for k, v in errors.items()})
