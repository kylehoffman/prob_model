"""Descriptive paired diagnostics. No independence assumption on grid seconds."""
from collections import Counter, defaultdict
from dataclasses import replace
from heapq import merge
from itertools import tee, zip_longest

from . import current, press
from .adapters import MS, policy
from .core import Engine, Event
from .inputs import S, MIN
from .volume import Volume, summary, volume_pairs


def number(n):
    return 'first' if n == 1 else 'later' if n else 'unavailable'


def crossings(live, ref):
    """One-to-one same-direction matching on source times within one second.
    Ignore both tails from first known loss of path, including pending OR prints.
    """
    if not live.edges or not ref.edges:
        return {'status': 'no_common_range'}
    end = live.start + 60*MIN
    for engine in (live, ref):
        if engine.invalid:
            end = min(end, engine.invalid[0])
    # A delayed match could still be pending at the end. Censor the final
    # second rather than attributing that tail to a feed omission.
    boundary = end-S
    counts = defaultdict(Counter)
    lag, delta = [], []
    def bump(e, label):
        for group in ('all', number(e.number), f'minute_{(e.at-live.start)//MIN:02}'):
            counts[group][label] += 1

    for side in (-1, 1):
        available = [e for e in live.crossings if e.side == side and e.received < end]
        j = 0
        for e in ref.crossings:
            if e.side != side or e.received >= end:
                continue
            bump(e, 'reference')
            while j < len(available) and available[j].at < e.at-S:
                bump(available[j], 'spurious' if available[j].at < boundary else 'live_censored')
                j += 1
            if j == len(available) or available[j].at > e.at+S:
                bump(e, 'missed' if e.at < boundary else 'reference_censored')
                continue
            hit = available[j]
            bump(e, 'matched')
            lag.append((hit.received-hit.at)/MS)
            delta.append((hit.at-e.at)/MS)
            j += 1
        for e in available[j:]:
            bump(e, 'spurious' if e.at < boundary else 'live_censored')
        for e in available:
            bump(e, 'live')
    return dict(through_open_s=(end-live.start)/S, groups=counts,
                matched_live_receipt_lag_ms=summary(lag), source_delta_ms=summary(delta))


def paired(rows):
    table = Counter()
    counts = Counter()
    status = Counter()
    groups = defaultdict(Counter)
    errors = defaultdict(list)
    for t, a, b in rows:
        status[f'{a.status}/{b.status}'] += 1
        ok = a.status == b.status == 'ok'
        same = ok and a.side == b.side
        for group in ('all', f'minute_{t//MIN:02}', 'reference_'+number(b.count)):
            c = groups[group]
            c['requests'] += 1
            c['live_unavailable'] += a.status != 'ok'
            c['reference_unavailable'] += b.status != 'ok'
            c['both_outside'] += ok
            c['different_side'] += ok and not same
            c['different_count_same_side'] += same and a.count != b.count
            c['both_vectors'] += a.vector is not None and b.vector is not None
        if ok:
            table[f'{a.side}/{b.side}'] += 1
        if same:
            counts[f'{a.count}/{b.count}'] += 1
            for k in ('opposite', 'age', 'extension', 'spread', 'vwap'):
                x, y = getattr(a, k), getattr(b, k)
                if None not in (x, y):
                    errors[k].append(abs(x-y))
    return dict(groups=groups, status=status, side=table, count_same_side=counts,
                abs_error={k: summary(v) for k, v in errors.items()})


def features(states):
    outside = [a for a in states if a.status == 'ok']
    return dict(requests=len(states), outside=len(outside),
                status=Counter(a.status for a in states),
                missing_on_outside={k: sum(getattr(a, k) is None for a in outside)
                                    for k in ('vwap', 'spread', 'vector')},
                quote_age_s=summary(a.quote_age for a in outside if a.quote_age is not None))


def closed(engine, m):
    # Compare once at :59 of the following minute, not once per request.
    t = engine.start+(m+2)*MIN-S
    if engine.disruption is not None and t >= engine.disruption:
        return Volume()
    known = {j: v for j, v in engine.volumes.items() if engine.available[j] <= t}
    return engine.baseline.at(known, m)


def zero_trade_delay(events, start):
    """Retrospective control only. Keep original bar and quote availability.
    Refuse to reorder or retime across uncertainty in the observed path.
    """
    trades, others = [], []
    for e in events:
        if e.kind in ('disconnect', 'gap', 'reset', 'reconnect'):
            return None
        if e.kind == 'trade' and e.at >= start+5*MIN:
            if e.at > e.received or (trades and e.at < trades[-1].at):
                return None
            trades.append(replace(e, received=e.at, mono=None))
        else:
            others.append(e)
    return merge(others, trades, key=lambda e: e.received)


def compare(start, atr, live_events, reference, bases, genuine=(), *, include_current=False,
            press_diagnostics=False):
    include_current = include_current or press_diagnostics
    genuine = list(genuine)
    live_events = list(live_events)
    live = Engine(start, atr, bases[0])
    actual, now = {}, {}
    live_snapshots = {} if press_diagnostics else None
    for key, state, observation in current.views(live, live_events, genuine,
                                                 include_current=include_current,
                                                 snapshots=live_snapshots):
        actual[key] = state
        if include_current:
            now[key] = observation
    arms = {'native': (0, 0), 'fixed': (0, 0), 'fixed_delay250ms': (250*MS, 0),
            'fixed_sample1s': (0, S)}
    engines, runners = {}, {}
    ref_snapshots = {name: {} if press_diagnostics else None for name in arms}
    for (name, timing), stream in zip(arms.items(), tee(reference, len(arms))):
        fixed = name != 'native'
        engine = engines[name] = Engine(start, atr, bases[1], fixed)
        events = policy(stream, *timing)
        if fixed and live.edges:
            override = Event('edges', live.lock_time, live.lock_time, live.edges)
            events = merge([override], events, key=lambda e: e.received)
        runners[name] = current.views(engine, events, genuine, include_current=include_current,
                                      snapshots=ref_snapshots[name])
    # Consume the branches together to bound the SIP buffer to the policy delay.
    results = {name: {} for name in arms}
    observations = {name: {} for name in arms}
    for batch in zip_longest(*runners.values()):
        for name, (key, state, observation) in zip(arms, batch):
            results[name][key] = state
            if include_current:
                observations[name][key] = observation
    native = engines['native']
    out = dict(live_stats=live.stats, reference_stats=native.stats, comparisons={})
    if press_diagnostics:
        out['press_diagnostics'] = dict(version=press.VERSION, status='available',
                                        arms={name: {} for name in arms})
    if live.edges and native.edges:
        out['abs_edge_error_R'] = [float(abs(x-y)/live.risk)
                                  for x, y in zip(live.edges, native.edges)]
    for name, engine in engines.items():
        ref = results[name]
        report = out['comparisons'][name] = dict(crossings=crossings(live, engine),
                                               path_flags=engine.stats)
        for kind in ('grid', 'genuine'):
            keys = [k for k in actual if k[1] == kind]
            report[kind] = dict(live=features([actual[k] for k in keys]),
                                reference=features([ref[k] for k in keys]),
                                pairs=paired((k[0]-start, actual[k], ref[k]) for k in keys))
            if include_current:
                other = observations[name]
                report[kind]['current'] = dict(
                    live=current.coverage(now[k] for k in keys),
                    reference=current.coverage(other[k] for k in keys),
                    pairs=current.paired((k[0]-start, now[k], other[k]) for k in keys))
                if press_diagnostics:
                    out['press_diagnostics']['arms'][name][kind] = press.paired(
                        keys, now, other, live_snapshots, ref_snapshots[name], live.risk)
                if kind == 'grid':
                    report[kind]['current']['first_suppression_minute'] = dict(
                        live=current.suppression_minutes(now, start),
                        reference=current.suppression_minutes(other, start))
    control = zero_trade_delay(live_events, start)
    out['trade_latency_control'] = None
    if include_current:
        out['current_trade_latency_control'] = None
    if control is not None:
        reclocked, source = {}, {}
        for key, state, observation in current.views(Engine(start, atr, bases[0]), control, genuine,
                                                     include_current=include_current):
            reclocked[key] = state
            if include_current:
                source[key] = observation
        out['trade_latency_control'] = {
            label: {kind: paired((k[0]-start, a[k], b[k]) for k in actual if k[1] == kind)
                    for kind in ('grid', 'genuine')}
            for label, a, b in [('receipt_vs_source', actual, reclocked),
                                ('source_vs_fixed_sip', reclocked, results['fixed'])]}
        if include_current:
            out['current_trade_latency_control'] = {
                label: {kind: current.paired((k[0]-start, a[k], b[k]) for k in actual if k[1] == kind)
                        for kind in ('grid', 'genuine')}
                for label, a, b in [('receipt_vs_source', now, source),
                                    ('source_vs_fixed_sip', source, observations['fixed'])]}
    out['volume'] = {group: volume_pairs((closed(live, j), closed(native, j)) for j in minutes)
                     for group, minutes in [('decision_minutes', range(4, 59)), ('OR_once', [4])]}
    del out['volume']['decision_minutes']['opening']  # OR contributes only once
    for group, minutes in [('0930', [0]), ('0931-34', range(1, 5)), ('0935-1028', range(5, 59))]:
        out['volume'][group] = volume_pairs((Volume(raw=closed_raw(live, j)),
                                             Volume(raw=closed_raw(native, j)))
                                            for j in minutes)['raw']
    return out


def closed_raw(engine, m):
    t = engine.start + max(5*MIN, (m+2)*MIN-S)
    if engine.disruption is not None and t >= engine.disruption:
        return None
    return engine.volumes.get(m) if engine.available.get(m, t+1) <= t else None
