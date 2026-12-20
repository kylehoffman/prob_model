"""Offline synthetic example. No requests here are genuine hotkey presses."""
import argparse
import datetime as dt
import json
from collections import Counter
from decimal import Decimal
from heapq import merge

from .adapters import MS, Schwab, sip_bars, sip_quotes, sip_trades
from .compare import compare
from .core import Event
from .inputs import MIN, S, opening, prior
from .volume import Baseline

DAY = dt.date(2026, 12, 15)
ATR = Decimal(4)


def fixture(identical=False):
    start = opening(DAY)
    t = start+5*MIN
    lag = 0 if identical else 120*MS
    live = Schwab(start)
    bars, sales, quotes, updates = [], [], [], []
    prices = [(100, 101), (240, 100.9), (480, 101.1), (1500, 101.2),
              (2500, 100), (3500, 99.9), (3900, 100.5), (4400, 99.9),
              (5600, 100.5), (5990, 101.1), (7100, 100.5), (8100, 101.1)]
    for j in range(60):
        ns = start+j*MIN
        h = 101 if identical or j != 3 else 101.05
        v = 1000 + (j%5)*100
        bars.append((ns, dict(h=h, l=100, c=100.5, v=v)))
        volume = v if identical else (2000 if j == 4 else 2*v)
        updates.append((ns+MIN+lag, 'CHART_EQUITY',
                        dict(HIGH_PRICE=101, LOW_PRICE=100, CLOSE_PRICE=100.5,
                             VOLUME=volume, SEQUENCE=j, CHART_TIME_MILLIS=ns//MS)))
    for i, (ms, p) in enumerate(prices):
        ns = t+ms*MS
        sales.append((ns, dict(c=['@'], s=100, i=i, p=p)))
        if identical or ms != 240:
            updates.append((ns+lag, 'LEVELONE_EQUITIES',
                            dict(LAST_PRICE=p, TRADE_TIME_MILLIS=ns//MS,
                                 LAST_SIZE=100, TOTAL_VOLUME=(i+1)*100)))
    if not identical:
        updates.append((t+12000*MS, 'LEVELONE_EQUITIES',
                        dict(LAST_PRICE=100, TRADE_TIME_MILLIS=(t+12000*MS-lag)//MS)))
    for i in range(11):
        ns = t+i*S
        quotes.append((ns, dict(bp=100, ap=100.03)))
        updates.append((ns+lag, 'LEVELONE_EQUITIES',
                        dict(BID_TIME_MILLIS=ns//MS, ASK_TIME_MILLIS=ns//MS,
                             BID_PRICE=100, ASK_PRICE=100.03 if identical else 100.04)))
    for wall, service, content in sorted(updates, key=lambda v: v[0]):
        live.update(service, content, wall, wall-start)
    stats = Counter()
    reference = list(merge(sip_bars(bars), sip_trades(sales, stats, start),
                           sip_quotes(quotes, stats), key=lambda e: e.received))

    def baseline(factor):
        return Baseline(DAY, {d: {j: factor*(1000+k-7) for j in range(60)}
                              for k, d in enumerate(prior(DAY))})
    return start, ATR, live.events, reference, (baseline(1 if identical else 2), baseline(1))


def run():
    out = compare(*fixture())
    # Keep all denominators but omit repeated empty minute breakdowns.
    pairs = [report[kind]['pairs'] for report in out['comparisons'].values()
             for kind in ('grid', 'genuine')]
    pairs.extend(v for arm in out['trade_latency_control'].values() for v in arm.values())
    for table in pairs:
        groups = table['groups']
        for key in list(groups):
            if key.startswith('minute_') and key > 'minute_05':
                del groups[key]
    return dict(synthetic=True, session=str(DAY), ticker='FIXTURE', **out)


def current_trial():
    """Inject an unordered recross and decisions straddling a delayed chart close."""
    start, atr, live, ref, bases = fixture()
    t = start+5*MIN
    ref.append(Event('trade', t+5*S, t+5*S, (Decimal('100.5'), Decimal(101))))
    for i in (60, 61, 62):
        at = t+i*S
        live.append(Event('trade', at, at, (Decimal('101.2'),)))
        ref.append(Event('trade', at, at, (Decimal('101.1'),)))
    for events in (live, ref):
        events.sort(key=lambda e: e.received)
    result = compare(start, atr, live, ref, bases, include_current=True)
    arms = {}
    for name, data in result['comparisons'].items():
        grid = data['grid']
        now = grid['current']
        pairs = now['pairs']
        pairs['groups'] = {k: v for k, v in pairs['groups'].items() if k == 'all'}
        arms[name] = dict(strict=grid['pairs']['groups']['all'], current=now)
    return dict(synthetic=True, session=str(DAY), symbol='FIXTURE', arms=arms,
                later=result['volume']['decision_minutes'])


def press_trial():
    result = compare(*fixture(), press_diagnostics=True)
    return dict(synthetic=True, session=str(DAY), symbol='FIXTURE',
                press_diagnostics=result['press_diagnostics'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    parser.set_defaults(trial=run)
    mode.add_argument('--current', action='store_const', dest='trial', const=current_trial)
    mode.add_argument('--press-diagnostics', action='store_const', dest='trial', const=press_trial)
    print(json.dumps(parser.parse_args().trial(), indent=2, sort_keys=True))
