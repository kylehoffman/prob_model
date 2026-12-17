"""Single-symbol SIP mechanics check. Neither arm is Schwab."""
import argparse
import datetime as dt
import json
from collections import Counter
from heapq import merge
from itertools import tee, zip_longest
from pathlib import Path

from . import current
from .adapters import policy, sip_bars, sip_quotes, sip_trades
from .compare import features, paired, crossings
from .core import Engine
from .inputs import History, S, board, opening, prior, sip_volumes
from .volume import Baseline


def run(h, *, include_current=False):
    day = dt.date(2026, 12, 15)
    name, atr, _ = board(day)
    s = sorted(atr)[0]
    start = opening(day)
    baseline = Baseline(day, {d: sip_volumes(h, d, [s])[s] for d in prior(day)})
    stats = Counter()

    def rows(kind):
        for _, ns, r in h.rows(day, [s], kind):
            yield ns, r

    bars = list(sip_bars(rows('bars')))
    tape, unfiltered = tee(rows('trades'))
    quotes = tee(sip_quotes(rows('quotes'), stats))
    strict = merge(bars, sip_trades(tape, stats, start), quotes[0], key=lambda e: e.received)
    full, sampled = tee(strict)
    all_sales = merge(bars, sip_trades(unfiltered, Counter(), start, all_prints=True),
                      quotes[1], key=lambda e: e.received)
    streams = dict(eligible=full, sample1s=policy(sampled, sample=S), all_sales=all_sales)
    engines = {k: Engine(start, atr[s], baseline) for k in streams}
    runners = [current.views(engines[k], v, include_current=include_current)
               for k, v in streams.items()]
    results = {k: {} for k in streams}
    observations = {k: {} for k in streams}
    for batch in zip_longest(*runners):
        for k, (key, state, now) in zip(streams, batch):
            results[k][key] = state
            if include_current:
                observations[k][key] = now
    output = dict(board=name, symbol=s, rows_and_pages=h.counts, trade_and_quote_flags=stats,
                  bars=len(bars), arms={})
    for k, engine in engines.items():
        arm = output['arms'][k] = features(list(results[k].values()))
        if include_current:
            arm['current'] = current.coverage(observations[k].values())
            if k != 'eligible':
                pairs = current.paired((key[0]-start, a, observations['eligible'][key])
                                       for key, a in observations[k].items())
                arm['current']['vs_eligible'] = pairs
        arm.update(flags=engine.stats, crossings_before_invalid=len(engine.crossings))
        arm['clock_buckets'] = {label: Counter(v.status for key, v in results[k].items()
                                                if lo <= key[2] < hi)
                                for label, lo, hi in [('0935', 300, 360), ('0936', 360, 420),
                                                      ('0937', 420, 480), ('0938-1029', 480, 3600)]}
        if engine.invalid:
            arm['first_invalid_s_since_0935'] = (engine.invalid[0]-start-300*S)/S
        if k != 'eligible':
            diagnostic = paired((key[0]-start, a, results['eligible'][key])
                                for key, a in results[k].items())
            # Keep the labels unambiguous in the aggregate SIP-only artifact.
            def labels(counter):
                return {name.replace('live', 'alternative'): value for name, value in counter.items()}

            arm['vs_eligible'] = dict(requests=labels(diagnostic['groups']['all']),
                                       side=diagnostic['side'], errors=diagnostic['abs_error'],
                                       crossings=labels(crossings(engine, engines['eligible']).get('groups', {}).get('all', {})),
                                       by_break={k: labels(v) for k, v in diagnostic['groups'].items()
                                                 if k.startswith('reference_')},
                                       count=diagnostic['count_same_side'])
    return output


def current_summary(result):
    """Separate dated comparison, with a regression check on the complete original result."""
    strict = dict(result, arms={})
    output = dict(session='2026-12-15', symbol=result['symbol'], source='historical SIP only',
                  rows_and_pages=result['rows_and_pages'], arms={})
    for name, arm in result['arms'].items():
        strict['arms'][name] = {k: v for k, v in arm.items() if k != 'current'}
        output['arms'][name] = dict(strict_status=arm['status'], current=arm['current'])
    saved = Path(__file__).with_name('sip_summary.json')
    output['strict_matches_task2'] = json.loads(json.dumps(strict)) == json.loads(saved.read_text())
    return output


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--fetch', action='store_true', required=True)
    p.add_argument('--key-file', type=Path)
    p.add_argument('--current', action='store_true', help='also compare count-free decisions')
    args = p.parse_args()
    result = run(History(args.key_file), include_current=args.current)
    print(json.dumps(current_summary(result) if args.current else result, indent=2, sort_keys=True))
