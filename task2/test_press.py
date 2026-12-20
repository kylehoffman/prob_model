"""Task 2I. Synthetic events and simulated requests only."""
import json
import sys
from collections import Counter
from dataclasses import replace
from decimal import Decimal as D
from types import SimpleNamespace

import pytest

from . import pilot, press
from .adapters import MS, Schwab
from .compare import compare
from .core import Bar, Event
from .fixture import ATR, DAY, fixture
from .inputs import MIN, S, Truncated, opening
from .test_task2 import START, T, bar, trade
from .volume import Baseline


BARS = [bar(i) for i in range(5)]
EMPTY = dict(n=0, median=None, p95=None)


def run(live, ref, times, *, ref_bars=BARS, atr=ATR):
    base = Baseline(DAY, {})
    keys = [(t, f'PRIVATE-{i}') for i, t in enumerate(times)]
    return compare(START, atr, BARS + live, ref_bars + ref, (base, base), keys,
                   press_diagnostics=True)


def check_counts(row):
    both = row['same_side'] + row['opposite_side']
    union = both + row['left_only'] + row['right_only']
    assert union == row['outside_union']
    assert row['requests'] == union + row['neither']
    for side in ('same_side', 'opposite_side'):
        assert row[side+'_over_union'] == (row[side]/union if union else None)
    for feed, one in [('live', 'left_only'), ('reference', 'right_only')]:
        info = row[feed]
        status = info['status']
        assert sum(status.values()) == row['requests']
        outside = both + row[one]
        assert status.get('ok', 0) == outside == info['outside_age_ms']['n']
        assert info['age_ms']['n'] == outside + status.get('inside', 0)
        for name in ('age_ms', 'outside_age_ms'):
            age = info[name]
            assert age['n'] == age['le_500ms'] + age['gt_500_le_1000ms']
    error = row['abs_E_error_R']
    assert error['all']['n'] == row['same_side']
    assert error['long']['n'] + error['short']['n'] == row['same_side']
    assert error['le_500ms']['n'] + error['gt_500_le_1000ms']['n'] == row['same_side']


def test_identical_single_pass_all_arms_and_legacy_parity():
    class Once:
        def __init__(self, events):
            self.events = events
            self.reads = 0

        def __iter__(self):
            self.reads += 1
            assert self.reads == 1
            yield from self.events

    start, atr, a, b, bases = fixture(True)
    left, right = Once(a), Once(b)
    keys = [(T+600*MS, 'PRIVATE-A'), (T+600*MS, 'PRIVATE-B'), (T+2*S, 'PRIVATE-A')]
    result = compare(start, atr, left, right, bases, iter(keys), press_diagnostics=True)
    assert left.reads == right.reads == 1
    diagnostics = result.pop('press_diagnostics')
    assert result == compare(*fixture(True), keys, include_current=True)
    assert diagnostics['version'] == 'press-v1' and diagnostics['status'] == 'available'
    arms = diagnostics['arms']
    assert arms.keys() == result['comparisons'].keys()
    for name, arm in arms.items():
        for kind, requests in [('grid', 3300), ('genuine', 2)]:
            row = arm[kind]
            check_counts(row)
            assert row['requests'] == requests
            old = result['comparisons'][name][kind]['current']
            assert row['same_side'] == old['pairs']['groups']['all']['same_side']
            assert row['reference']['status'] == old['reference']['status']
            if name in ('native', 'fixed'):
                assert row['same_side_over_union'] == 1
                assert row['abs_E_error_R']['all']['p95'] == 0
                assert row['live'] == row['reference']
    assert arms['fixed_delay250ms']['grid'] != arms['fixed']['grid']
    assert arms['fixed_sample1s']['genuine']['left_only'] == 2
    assert 'PRIVATE' not in json.dumps(diagnostics)


def test_partition_both_directions_no_optional_inputs_and_no_prices_in_output():
    prices = [('101.123456789', '101.423456789'), (99, 98.4), (101, 100),
              (99, 101), (101, 100.5), (100.5, 99), (100.5, 100.5)]
    times = [T+i*S for i in range(len(prices))]
    streams = [[trade(t, pair[i]) for t, pair in zip(times, prices)] for i in (0, 1)]
    result = run(*streams, times)
    diag = result['press_diagnostics']
    row = diag['arms']['native']['genuine']
    check_counts(row)
    assert [row[k] for k in ('left_only', 'right_only', 'same_side', 'opposite_side',
                             'neither', 'outside_union')] == [1, 1, 2, 2, 1, 6]
    assert row['same_side_over_union'] == row['opposite_side_over_union'] == 2/6
    error = row['abs_E_error_R']
    assert error['long'] == dict(n=1, median=.5, p95=.5)
    assert error['short'] == dict(n=1, median=1, p95=1)
    assert error['all'] == dict(n=2, median=.75, p95=1)
    current = result['comparisons']['native']['genuine']['current']
    assert current['live']['with_vwap_and_volume'] == current['reference']['with_all'] == 0
    encoded = json.dumps(result, allow_nan=False)
    for marker in ('101.123456789', '101.423456789', 'PRIVATE', str(T), 'LAST_PRICE',
                   'TRADE_TIME_MILLIS', 'received', 'snapshots'):
        assert marker not in encoded


def test_shifted_edges_separate_e_from_extension_and_fixed_from_native():
    shifted = [replace(b, value=Bar(D('101.3'), D('100.3'), D('100.5'), 100)) for b in BARS]
    # First pair has equal native extensions. Second pair shares E.
    for ref_price, extension, error in [('101.9', 0, .5), ('101.6', .5, 0)]:
        r = run([trade(T, '101.6')], [trade(T, ref_price)], [T], ref_bars=shifted)
        assert r['abs_edge_error_R'] == [.5, .5]
        for name, expected in [('native', extension), ('fixed', error)]:
            now = r['comparisons'][name]['genuine']['current']
            assert now['pairs']['abs_error']['extension']['p95'] == expected
            row = r['press_diagnostics']['arms'][name]['genuine']
            assert row['abs_E_error_R']['all']['p95'] == error
    r = run([trade(T, 101)], [trade(T, 101)], [T], ref_bars=shifted)
    arms = r['press_diagnostics']['arms']
    assert arms['native']['genuine']['left_only'] == arms['fixed']['genuine']['same_side'] == 1


def test_exact_prices_original_atr_and_nearest_rank():
    r = run([trade(T, '101.000000000000000001')], [trade(T, 101)], [T], atr=D('2.5'))
    error = r['press_diagnostics']['arms']['native']['genuine']['abs_E_error_R']['all']
    assert error['median'] == error['p95'] == float(D('1e-18')/D('.375'))
    assert press.summary(range(20, 0, -1)) == dict(n=20, median=10.5, p95=19)
    assert press.summary([1, 10, 4]) == dict(n=3, median=4, p95=10)


def test_source_age_ns_boundaries_receipt_quote_and_stale():
    half = 500*MS
    times = [T+half-1, T+half, T+half+1, T+S, T+S+1]
    live = [trade(T, 101, delay=half), Event('bid', T+half, T+half, D(100)),
            Event('ask', T+half, T+half, D(101))]
    ref = [trade(T+half, '101.3'), trade(T+S, '101.6')]
    row = run(live, ref, times)['press_diagnostics']['arms']['native']['genuine']
    check_counts(row)
    assert row['live']['status'] == {'no_trade': 1, 'ok': 3, 'stale': 1}
    assert row['live']['age_ms'] == dict(n=3, median=500.000001, p95=1000,
                                         le_500ms=1, gt_500_le_1000ms=2)
    assert row['reference']['age_ms']['le_500ms'] == 4
    assert row['right_only'] == row['neither'] == 1
    errors = row['abs_E_error_R']
    assert errors['le_500ms'] == dict(n=1, median=.5, p95=.5)
    assert errors['gt_500_le_1000ms'] == dict(n=2, median=.75, p95=1)


def test_ties_recovery_unknown_history_gap_and_future_suffix():
    times = [T, T+1, T+2, T+3, T+4]
    live = [trade(T, 101), trade(T, 100, delay=1), trade(T+2, 99),
            Event('gap', T+3, T+3), trade(T+4, 101)]
    ref = [trade(T, '101.3'), trade(T+2, '98.4')]
    prefix = run(live, ref, times)['press_diagnostics']['arms']
    later = run(live + [trade(T+5, 99)], ref + [trade(T+5, 105), Event('reset', T+6, T+6)],
                times)['press_diagnostics']['arms']
    for name, arm in prefix.items():
        assert arm['genuine'] == later[name]['genuine']
    row = prefix['native']['genuine']
    check_counts(row)
    assert row['live']['status'] == {'ok': 2, 'ambiguous_price': 1, 'gap': 2}
    assert row['live']['unknown_history'] == 4
    assert row['live']['outside_unknown_history'] == row['same_side_unknown_history'] == 1
    assert row['abs_E_error_R']['all'] == dict(n=2, median=.75, p95=1)
    assert row['right_only'] == 3


def test_no_union_and_empty_kind_keep_nulls():
    r = run([trade(T, '100.5')], [trade(T, 101, 102)], [])
    for kind, row in r['press_diagnostics']['arms']['native'].items():
        check_counts(row)
        assert row['requests'] == row['neither'] == (3300 if kind == 'grid' else 0)
        assert row['same_side_over_union'] is row['opposite_side_over_union'] is None
        assert all(s == EMPTY for s in row['abs_E_error_R'].values())
        assert row['reference']['age_ms'] == dict(**EMPTY, le_500ms=0, gt_500_le_1000ms=0)
    grid = r['press_diagnostics']['arms']['native']['grid']
    assert grid['live']['age_ms']['n'] == grid['reference']['status']['ambiguous_price'] == 2
    assert grid['reference']['unknown_history'] == 0


def test_delayed_dual_app_cli_offline_and_failed_terminal_page(monkeypatch, capsys):
    day = pilot.mornings()[0]
    start = opening(day)
    now = start - MIN
    reads = Counter()
    atr = {'X': ATR, 'Y': 2*ATR, 'Z': ATR}

    def advance(seconds):
        nonlocal now
        now += round(seconds*S)

    class History:
        counts = Counter()

        def rows(self, d, symbols, kind, **kwargs):
            assert now == start + 75*MIN + S
            reads[d, tuple(symbols), kind] += 1
            if d != day:
                return
            symbol, = symbols
            if kind == 'bars':
                for j in range(5):
                    yield symbol, start+j*MIN, dict(h=101, l=100, c=100, v=10)
            elif kind == 'trades':
                yield symbol, start+5*MIN, dict(c=['@'], s=1, i=1, p='101.6')
                if symbol == 'Z':
                    yield symbol, start+59*MIN, dict(c=['@'], s=1, i=2, p=101)
                    raise Truncated('PRIVATE terminal page')

    async def capture(api, streams, session_start, connection):
        assert session_start == start
        connection.update(subscribed_utc_ns=now, reached_open=True, status='ended',
                          cleanup='closed', cleanup_reason='normal', local_closed=True)
        for stream in streams.values():
            for j in range(5):
                stream.update('CHART_EQUITY', dict(CHART_TIME_MILLIS=(start+j*MIN)//MS,
                              HIGH_PRICE=101, LOW_PRICE=100, CLOSE_PRICE=100, VOLUME=10,
                              SEQUENCE=j), start+(j+1)*MIN, j)
            stream.update('LEVELONE_EQUITIES', dict(TRADE_TIME_MILLIS=(start+5*MIN)//MS,
                          LAST_PRICE=101), start+5*MIN, 5)
        advance(61*60)

    class Clock(pilot.dt.datetime):
        @classmethod
        def now(cls, tz=None):
            return cls.fromtimestamp(now/S, tz)

    monkeypatch.setattr(pilot, 'dt', SimpleNamespace(datetime=Clock, date=pilot.dt.date))
    monkeypatch.setattr(pilot, 'time', SimpleNamespace(time_ns=lambda: now, sleep=advance))
    monkeypatch.setattr(pilot, 'board', lambda d: ('fake.csv', atr, {}))
    monkeypatch.setattr(pilot.grants, 'pair', lambda: ('PRIVATE-market', 'PRIVATE-stream'))
    monkeypatch.setattr(pilot.grants, 'observer', lambda: 'PRIVATE-stream')
    monkeypatch.setattr(pilot.MarketAccess, 'baseline', lambda self, d, s: Baseline(d, {}))
    monkeypatch.setattr(pilot, 'History', lambda path: History())
    monkeypatch.setattr(pilot, 'capture', capture)
    monkeypatch.setattr(sys, 'argv', ['pilot', '--dual-app', '--observe', '--exclusive-stream',
                                      '--key-file', 'PRIVATE-fake', '--press-diagnostics'])
    pilot.main()
    text = capsys.readouterr().out
    assert 'PRIVATE' not in text and '101.6' not in text
    _, x, y, z, _ = map(json.loads, text.splitlines())
    assert len(reads) == 15 + 3*len(atr) and set(reads.values()) == {1}
    for result, symbol, expected in [(x, 'X', 1), (y, 'Y', .5)]:
        assert result['symbol'] == symbol and result['session'] == str(day)
        arm = result['press_diagnostics']['arms']['native']
        assert arm['grid']['abs_E_error_R']['all'] == dict(n=2, median=expected, p95=expected)
        assert arm['genuine']['requests'] == 0
    assert z['reference_failed_or_truncated'] == 'Truncated'
    assert 'comparisons' not in z and 'live_only' in z
    assert z['press_diagnostics'] == dict(version='press-v1', status='unavailable',
                                          reason='reference_failed_or_truncated')
