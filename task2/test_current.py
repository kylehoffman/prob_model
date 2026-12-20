"""Task 2B regression tests. No credentials, network or real waiting."""
import json
from collections import Counter
from dataclasses import replace
from decimal import Decimal as D
from pathlib import Path
from types import SimpleNamespace

import pytest

from . import current, pilot
from .adapters import MS, Schwab
from .compare import closed, compare
from .core import Bar, Engine, Event, replay
from .fixture import ATR, DAY, current_trial, fixture, run
from .inputs import MIN, S, Truncated, opening
from .test_task2 import START, T, bar, machine, trade
from .volume import Baseline


def fresh(n=5, base=None):
    e = Engine(START, ATR, base or machine(0).baseline, current=True)
    for j in range(n):
        e.receive(bar(j))
    return e


def test_strict_snapshot_and_dual_mode_are_additive():
    saved = Path(__file__).with_name('fixture_summary.json')
    assert json.dumps(run(), indent=2, sort_keys=True)+'\n' == saved.read_text()
    dual = compare(*fixture(), include_current=True)
    dual.pop('current_trade_latency_control')
    for report in dual['comparisons'].values():
        for kind in ('grid', 'genuine'):
            report[kind].pop('current')
    assert dual == compare(*fixture())


@pytest.mark.parametrize('price,side', [(101.3, 1), (99.7, -1)])
def test_unknown_path_recovers_current_only(price, side):
    strict, now = machine(), fresh()
    for e in (strict, now):
        e.receive(trade(T, 101))
        e.receive(trade(T+1, 100.8, 101))
    assert strict.press(T+1, 0).status == 'ambiguous_path'
    assert now.press(T+1, 0).status == 'ambiguous_price'
    for e in (strict, now):
        e.receive(trade(T+2, price))
    assert strict.press(T+2, 1).status == 'ambiguous_path'
    s = now.press(T+2, 1)
    assert s.status == 'ok' and s.side == side and s.extension == pytest.approx(.5)
    assert len(s.vector) == 8 and s.vector[-1] == s.extension
    assert not s.history_known and not now.crossings and not now.counts
    assert not any(hasattr(s, k) for k in ('count', 'opposite', 'age'))
    assert now.press(T+2, 1) is None
    assert now.press(T+S+3, 2).status == 'stale'


def test_same_stamp_cannot_recover_and_same_zone_preserves_history():
    e = fresh()
    e.receive(trade(T, 101, 101.5))
    s = e.press(T, 0)
    assert s.status == 'ambiguous_price' and s.history_known
    e.receive(trade(T, 101, delay=1))
    assert e.press(T+1, 1).status == 'ambiguous_price'
    e.receive(trade(T+2, 100))
    assert e.press(T+2, 2).history_known
    e.receive(trade(T+2, 101, delay=1))
    s = e.press(T+3, 3)
    assert s.status == 'ambiguous_price' and not s.history_known
    e.receive(trade(T+2, 101, delay=2))
    assert e.press(T+4, 4).status == 'ambiguous_price'
    e.receive(trade(T+5, 100.5))
    assert e.press(T+5, 5).status == 'inside'


@pytest.mark.parametrize('reason', ['disconnect', 'reset', 'gap', 'reconnect', 'out_of_order'])
def test_real_failure_after_tie_survives_clean_trade_and_chart(reason):
    e = fresh()
    e.receive(trade(T+1, 100, 101))
    e.receive(trade(T, 101, delay=2) if reason == 'out_of_order' else Event(reason, T+2, T+2))
    e.receive(bar(5))
    e.receive(trade(T+MIN, 101))
    assert e.press(T+MIN, 0).status == reason
    assert closed(e, 5).raw is None
    strict = machine()
    strict.receive(trade(T, 100, 101))
    strict.receive(Event('gap', T+1, T+1))
    assert closed(strict, 4).raw is None


def test_delayed_range_tie_and_future_edits_never_repair_a_press():
    prefix = [bar(j) for j in range(4)]+[trade(T, 100.9, 101), trade(T+1, 101), bar(4, delay=2)]
    key = (T+2, 'genuine', 'before')
    later = [replace(bar(4, delay=3), value=Bar(D(200), D(50), D(100), 10000)),
             trade(T+4, 100), Event('disconnect', T+5, T+5)]
    keys = [(T+2, 'before'), (T+3, 'after_revision')]
    a, b = [replay(fresh(0), rows, keys) for rows in (prefix, prefix+later)]
    assert a[T, 'grid', 300].status == 'incomplete_or'
    assert a[key] == b[key] and b[key].status == 'ok' and not b[key].history_known
    assert b[key].vector[1:] == b[T+3, 'genuine', 'after_revision'].vector[1:]
    assert b[T+S, 'grid', 301].status == 'disconnect'


def test_independent_feature_reasons_and_clock_minute():
    e = fresh(base=Baseline(DAY, {}))
    e.receive(trade(T, 100, 101))
    e.receive(trade(T+MIN, 101))
    s = e.press(T+MIN, 1)
    assert s.status == 'ok' and s.vector is None
    c = current.coverage([s])
    assert c['present_on_outside'] == {'extension': 1}
    reasons = c['missing_on_outside']
    assert reasons['vwap'] == {'incomplete': 1}
    assert reasons['change'] == reasons['minute'] == {'incomplete': 1, 'missing_baseline': 1}
    assert reasons['spread'] == {'unknown': 1}
    assert reasons['opening'] == {'missing_baseline': 1}
    e.receive(bar(5, delay=1))
    assert e.press(T+MIN+1, 2).vwap is not None
    e = fresh()
    e.receive(bar(6))
    e.receive(trade(T+2*MIN, 101))
    s = e.press(T+2*MIN, 3)
    assert s.vwap is None and s.volume.minute == s.volume.opening == 1 and s.volume.change is None


def test_tie_pairs_feature_errors_and_later_diagnostic():
    trial = current_trial()
    fixed = trial['arms']['fixed']
    assert fixed['strict']['both_outside'] == 3
    pairs = fixed['current']['pairs']
    assert pairs['groups']['all']['same_side_without_history'] == 5
    assert pairs['abs_error']['extension']['n'] == 8
    assert pairs['abs_error']['change']['n'] == 7 and pairs['change_sign_mismatch'] == 4
    assert trial['later']['minutes'] == 55 and trial['later']['change']['sign_mismatch'] == 2
    assert fixed['current']['live']['missing_on_outside']['spread'] == {'stale': 4}
    examples = fixed['current']['first_suppression_minute']
    assert examples['reference']['ambiguous_price'] == 5 and examples['live']['vwap_incomplete'] == 6
    assert trial['arms']['native']['current']['reference']['outside_without_history'] == 0


def test_disagreement_and_genuine_keys_stay_separate():
    a, b = fresh(), fresh()
    a.receive(trade(T, 100))
    b.receive(trade(T, 101))
    p = current.paired([(5*MIN, a.press(T, 0), b.press(T, 0))])
    assert p['groups']['all']['different_side'] == 1 and p['abs_error']['extension']['n'] == 0
    r = compare(*fixture(True), genuine=[(T, 'test')]*2, include_current=True)
    for arm in r['comparisons'].values():
        assert arm['grid']['current']['live']['requests'] == 3300
        assert arm['genuine']['current']['reference']['requests'] == 1
    assert r['current_trade_latency_control']['receipt_vs_source']['grid']['abs_error']['extension']['p95'] == 0


def test_sequence_jump_early_chart_revision_and_lag():
    a = Schwab(START)
    for i, (seq, delay) in enumerate([(1, -1), (1, 1), (1, 2), (3, 3)]):
        a.update('CHART_EQUITY', dict(CHART_TIME_MILLIS=START//MS, HIGH_PRICE=101,
                 LOW_PRICE=100, CLOSE_PRICE=100, VOLUME=100+i, SEQUENCE=seq),
                 START+MIN+delay*MS, i)
    a.update('CHART_EQUITY', dict(CHART_TIME_MILLIS=T//MS), T, 5)
    a.update('LEVELONE_EQUITIES', dict(LAST_PRICE=101, TRADE_TIME_MILLIS=T//MS), T+150*MS, 6)
    r = pilot.field_sanity(a, ATR, machine().baseline)
    assert r['first_complete_opening_lag_ms'] == [1, None, None, None, None]
    assert r['chart_flags'] == {'incomplete_bar': 1, 'ignored_revision': 2}
    assert r['level_one_lag_ms']['trade']['p50'] == 150
    assert a.stats['chart_sequence_jump'] == 1 and a.stats['chart_sequence_repeat'] == 2
    assert a.stats['chart_sequence_missing'] == a.stats['chart_missing_fields'] == 1
    assert any(e.kind == 'gap' for e in a.events)


def test_truncated_reference_does_not_mix_requests_or_score_prefix():
    class Broken:
        counts = Counter()

        def rows(self, *args, **kwargs):
            raise Truncated('test')

    a = Schwab(START)
    a.events = fixture(True)[2]
    r, = pilot.audit(DAY, {'X': a}, {'X': ATR}, {'X': machine().baseline}, Broken(),
                     {'X': [(T, 'example')]})
    assert r['reference_failed_or_truncated'] == 'Truncated' and 'comparisons' not in r
    assert r['live_only']['genuine']['current']['requests'] == 1
    assert r['live_only']['grid']['strict']['requests'] == 3300


def test_preopen_through_delayed_audit_offline(monkeypatch, capsys):
    day = pilot.mornings()[0]
    start = opening(day)
    now = start-60*S

    def advance(seconds):
        nonlocal now
        now += round(seconds*S)

    class API:
        offset = [-500, 500]

        def __init__(self, token):
            assert token == 'test'

        def baseline(self, d, symbol):
            return machine().baseline

    class Stream:
        _socket = SimpleNamespace(closed=True, close_code=1000)

        def __init__(self, *args, **kwargs):
            pass

        def add_level_one_equity_handler(self, cb):
            self.handler = cb

        def add_chart_equity_handler(self, cb):
            self.chart = cb

        async def login(self):
            assert now < start

        async def level_one_equity_subs(self, symbols, fields):
            assert symbols == ['X']

        async def chart_equity_subs(self, symbols):
            assert symbols == ['X']

        async def handle_message(self):
            advance(10)
            if now > start and (now-start) % MIN == 0:
                self.chart(dict(service='CHART_EQUITY', content=[dict(
                    key='X', SEQUENCE=(now-start)//MIN, CHART_TIME_MILLIS=(now-MIN)//MS,
                    HIGH_PRICE=101, LOW_PRICE=100, CLOSE_PRICE=100, VOLUME=100)]))
            self.handler(dict(service='LEVELONE_EQUITIES', content=[dict(
                key='X', TRADE_TIME_MILLIS=now//MS, LAST_PRICE=101)]))

    class History:
        def __init__(self, key_file):
            self.counts = Counter()

        def rows(self, d, symbols, kind, **kwargs):
            assert now > start+75*MIN
            if kind == 'bars':
                for i in range(60):
                    yield 'X', opening(d)+i*MIN, dict(h=101, l=100, c=100, v=100)
            if kind == 'trades':
                yield 'X', start+5*MIN, dict(c=['@'], s=1, i=1, p=101)

    capture = pilot.capture
    monkeypatch.setattr(pilot, 'capture', lambda *a: capture(*a, factory=Stream))
    monkeypatch.setattr(pilot, 'board', lambda d: ('fake.csv', {'X': ATR}, {}))
    monkeypatch.setattr(pilot, 'bearer', lambda: 'test')
    monkeypatch.setattr(pilot, 'ReadOnly', API)
    monkeypatch.setattr(pilot, 'History', History)
    monkeypatch.setattr(pilot, 'time', SimpleNamespace(time_ns=lambda: now,
                        monotonic_ns=lambda: now-start+100*S, sleep=advance))
    pilot.run(day, None)
    info, report, _ = map(json.loads, capsys.readouterr().out.splitlines())
    assert info['status'] == 'ended' and info['preopen_messages'] == 5
    assert info['max_wall_drift_ms'] == 0 and info['max_message_gap_ms'] == 10000
    assert report['live_counts']['chart_sequence_next'] == 58
    assert report['field_sanity']['first_complete_opening_lag_ms'] == [0]*5
    grid = report['comparisons']['native']['grid']
    assert grid['current']['pairs']['abs_error']['change']['n'] == 2
    assert grid['pairs']['groups']['all']['both_outside'] == 2
    assert 'LAST_PRICE' not in json.dumps(report)
