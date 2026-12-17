"""Translate labeled Schwab deltas and timestamp-ordered SIP rows to the same events."""
from collections import Counter
from dataclasses import replace
from decimal import Decimal
from heapq import merge
from itertools import groupby

from .core import Bar, Event
from .inputs import MIN, S

MS = S // 1000


def price(x):
    return Decimal(str(x))


class Schwab:
    """One symbol per instance. Never manufacture a trade from quote activity."""
    def __init__(self, start):
        self.start = start
        self.fields = {}
        self.events = []
        self.stats = Counter()
        self.last_mono = self.last_wall = 0
        self.timestamps = {}
        self.sequence = None

    def send(self, kind, at, value=None):
        self.events.append(Event(kind, at, self.last_wall, value, self.last_mono))
        self.stats[kind] += 1

    def update(self, service, row, wall, mono):
        if mono < self.last_mono or wall < self.last_wall:
            self.send('gap', self.last_wall)
            self.stats['clock_reversal'] += 1
            return
        self.last_wall, self.last_mono = wall, mono
        if service in ('gap', 'disconnect', 'reconnect', 'reset'):
            self.send(service, wall)
            return
        if service == 'CHART_EQUITY':
            self.chart(row)
            return
        if service != 'LEVELONE_EQUITIES':
            raise ValueError("unexpected service")
        old = self.fields.get('TOTAL_VOLUME')
        self.fields.update(row)
        if 'TOTAL_VOLUME' in row:
            self.stats['cumulative_updates'] += 1
            if old is not None and row['TOTAL_VOLUME'] < old and wall >= self.start:
                self.send('reset', wall)
        if 'LAST_SIZE' in row:
            self.stats['size_updates'] += 1
        for kind, prefix, stamp in (('bid', 'BID', 'BID_TIME_MILLIS'),
                                    ('ask', 'ASK', 'ASK_TIME_MILLIS'),
                                    ('trade', 'LAST', 'TRADE_TIME_MILLIS')):
            field = prefix + '_PRICE'
            old_pair = self.timestamps.get(kind)
            if stamp not in row:
                if field in row and (not old_pair or price(row[field]) != old_pair[1]):
                    self.stats[kind+'_unstamped'] += 1
                    if kind != 'trade':
                        self.send(kind, wall, None)
                    elif wall >= self.start + 5*MIN:
                        self.send('gap', wall)
                continue
            ns = int(row[stamp])*MS
            if field not in self.fields:
                self.stats[kind+'_without_price'] += 1
                if kind == 'trade' and ns >= self.start + 5*MIN:
                    self.send('gap', wall)
                continue
            p = price(self.fields[field])
            if old_pair == (ns, p):
                self.stats[kind+'_duplicate'] += 1
                continue
            if old_pair and ns < old_pair[0]:
                self.stats[kind+'_regression'] += 1
                self.fields[field] = old_pair[1]
                if kind == 'trade' and wall >= self.start + 5*MIN:
                    self.send('gap', wall)
                continue
            self.timestamps[kind] = (ns, p)
            if kind == 'trade' and ns >= self.start:
                self.stats['trade_observations'] += 1
            self.send(kind, ns, (p,) if kind == 'trade' else p)
        if 'TRADE_TIME_MILLIS' not in row:
            self.stats['non_trade_updates'] += 1

    def chart(self, row):
        if 'CHART_TIME_MILLIS' not in row:
            self.stats['chart_missing_time'] += 1
            return
        ns = int(row['CHART_TIME_MILLIS'])*MS
        if ns < self.start:
            self.stats['chart_before_open_stamp'] += 1
            return
        seq = row.get('SEQUENCE')
        if seq is not None:
            if self.sequence is not None:
                if seq == self.sequence:
                    self.stats['chart_sequence_repeat'] += 1
                elif seq == self.sequence+1:
                    self.stats['chart_sequence_next'] += 1
                else:
                    self.stats['chart_sequence_jump'] += 1
                    self.send('gap', self.last_wall)
            self.sequence = seq
        else:
            self.stats['chart_sequence_missing'] += 1
        if any(row.get(k) is None for k in ('HIGH_PRICE', 'LOW_PRICE', 'CLOSE_PRICE', 'VOLUME')):
            self.stats['chart_missing_fields'] += 1
            return
        b = Bar(*(price(row[k+'_PRICE']) for k in ('HIGH', 'LOW', 'CLOSE')), int(row['VOLUME']))
        self.send('bar', ns, b)


def sip_bars(rows):
    """Final historical bars as a named idealized arm. Never patch a live bar."""
    for ns, r in rows:
        yield Event('bar', ns, ns+MIN, Bar(price(r['h']), price(r['l']), price(r['c']), int(r['v'])))


# Diagnostic whitelist, deliberately narrower than all last-sale conditions.
REGULAR = frozenset(('@', ' ', 'E', 'F', 'O', 'X', '5', 'Y', 'A', 'L', 'K', 'D'))


def sip_trades(rows, stats, start, all_prints=False):
    for ns, group in groupby(rows, key=lambda item: item[0]):
        prices, seen = [], set()
        bucket = '0930' if ns < start+MIN else 'later'
        for _, r in group:
            conditions = frozenset(r.get('c') or ())
            p = price(r['p'])
            identity = (r.get('x'), r.get('i'), p, r['s'], conditions)
            if r.get('i') is not None and identity in seen:
                stats['trade_duplicates'] += 1
                continue
            seen.add(identity)
            stats[bucket+'_prints'] += 1
            if 'I' in conditions:
                stats[bucket+'_odd_lot'] += 1
            if conditions & {'O', 'Q'}:
                stats[bucket+'_opening_flag'] += 1
            allowed = REGULAR | {'B'} if r.get('z') == 'C' else REGULAR
            eligible = bool(conditions) and conditions <= allowed and r['s'] > 0
            stats[bucket+('_eligible' if eligible else '_excluded')] += 1
            if eligible or (all_prints and r['s'] > 0):
                prices.append(p)
        if prices:
            if len(prices) > 1:
                stats['eligible_tied_groups'] += 1
            if len(set(prices)) > 1:
                stats['different_price_ties'] += 1
            yield Event('trade', ns, ns, tuple(prices))


def sip_quotes(rows, stats):
    for ns, group in groupby(rows, key=lambda item: item[0]):
        pairs = {(price(r['bp']), price(r['ap'])) for _, r in group}
        for k, side in enumerate(('bid', 'ask')):
            values = {p[k] for p in pairs}
            if len(values) > 1:
                stats[side+'_tied'] += 1
            yield Event(side, ns, ns, values.pop() if len(values) == 1 else None)


def sip_stream(history, day, sym, start, stats):
    def rows(kind):
        for _, ns, r in history.rows(day, [sym], kind):
            yield ns, r
    yield from merge(sip_bars(rows('bars')), sip_trades(rows('trades'), stats, start),
                     sip_quotes(rows('quotes'), stats), key=lambda e: e.received)


def policy(events, delay=0, sample=0):
    """Optional last observed trade per [k,k+sample), released at its right edge."""
    if delay < 0 or sample < 0:
        raise ValueError("negative timing")
    pending = None
    for e in events:
        if pending and pending.received <= e.received:
            yield replace(pending, received=pending.received+delay)
            pending = None
        if sample and e.kind == 'trade':
            pending = replace(e, received=(e.received//sample+1)*sample)
        else:
            yield replace(e, received=e.received+delay) if delay else e
    if pending:
        yield replace(pending, received=pending.received+delay)
