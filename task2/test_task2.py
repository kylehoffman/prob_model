"""Offline only. Scanner and credential files are not touched."""
import asyncio
import datetime as dt
import json
from collections import Counter
from dataclasses import replace
from decimal import Decimal as D
from math import log1p

import pytest

from . import pilot
from .adapters import MS, Schwab, policy, sip_quotes, sip_trades
from .compare import compare, closed
from .core import Bar, Engine, Event, replay
from .fixture import DAY, ATR, fixture
from .inputs import MIN, S, History, Truncated, board, opening, pages, prior
from .volume import Baseline

START = opening(DAY)
T = START+5*MIN


def bar(j, v=100, delay=0):
    t = START+j*MIN
    return Event('bar', t, t+MIN+delay, Bar(D(101), D(100), D('100.5'), v))


def trade(ns, *ps, delay=0):
    return Event('trade', ns, ns+delay, tuple(D(str(p)) for p in ps))


def machine(n=5):
    e = Engine(START, ATR, Baseline(DAY, {d: {i: 100 for i in range(60)} for d in prior(DAY)}))
    for i in range(n):
        e.receive(bar(i))
    return e


def test_complete_adapter_equivalence_and_retries():
    start, atr, a, b, bases = fixture(True)
    keys = [(T+S, 'a'), (T+S, 'a'), (T+S, 'b')]
    x, y = [replay(Engine(start, atr, base), stream, keys)
            for base, stream in zip(bases, (a, b))]
    assert len(x) == 3302 and x == y
    assert x[T+S, 'genuine', 'a'].count == 2
    assert x[T+S, 'grid', 301].vector is not None
    assert x[T+S, 'grid', 301].vector == y[T+S, 'genuine', 'b'].vector
    assert x[T+3*S, 'grid', 303].opposite


@pytest.mark.parametrize('price,side', [(101,1), (100,-1), ('101.10',1), ('99.90',-1)])
def test_clock_age_edges_and_contract(price, side):
    e = machine()
    t = T+12*S
    e.receive(trade(t, price))
    s = e.press(t, 0)
    assert s.side == side and s.vector[0] == 3288 and e.risk == D('.60')
    assert s.extension == pytest.approx(0 if type(price) is int else 1/6)
    assert e.press(t+S, 1).status == 'ok'
    assert e.press(t+S+1, 2).status == 'stale'
    assert e.press(START+60*MIN, 3).status == 'outside_window'


def test_delayed_lock_rearm_flip_and_revision():
    e = machine(4)
    e.receive(bar(4, delay=-1))
    e.receive(trade(T, 101))
    assert e.press(T, 'a').status == 'incomplete_or'
    e.receive(trade(T+1, 100.9))
    e.receive(bar(4, delay=2))
    assert e.press(T+2, 'b').status == 'inside'
    for i, p in enumerate([101, 101.5, 100, 99, 101], 3):
        e.receive(trade(T+i, p))
    s = e.press(T+8, 'c')
    assert (s.count, s.opposite, len(e.crossings)) == (3, True, 4)
    e.receive(replace(bar(4, delay=9), value=Bar(D(200), D(99), D(100), 9000)))
    assert e.edges == (101, 100) and e.volumes[4] == 100 and e.stats['ignored_revision'] == 1


def test_gap_hides_recross_and_reconnect_does_not_restore():
    e = machine()
    e.receive(trade(T, 101))
    for i, k in enumerate(('disconnect', 'gap', 'reconnect'), 1):
        e.receive(Event(k, T+i, T+i))
    e.receive(trade(T+4, 101))
    assert e.press(T+5, 0).status == 'disconnect' and len(e.crossings) == 1
    assert e.stats['reconnect'] == 1


def test_delta_size_quote_duplicate_and_reset():
    a = Schwab(START)
    for i, row in enumerate([
        dict(LAST_PRICE=101, TRADE_TIME_MILLIS=T//MS, TOTAL_VOLUME=100, LAST_SIZE=10),
        dict(BID_PRICE=100, BID_TIME_MILLIS=T//MS, TOTAL_VOLUME=200),
        dict(ASK_PRICE=101, ASK_TIME_MILLIS=T//MS, LAST_SIZE=5),
        dict(TRADE_TIME_MILLIS=T//MS),
        dict(TRADE_TIME_MILLIS=T//MS+4),
        dict(TOTAL_VOLUME=1)
    ]):
        a.update('LEVELONE_EQUITIES', row, T+i*MS, i)
    assert [x.kind for x in a.events] == ['trade', 'bid', 'ask', 'trade', 'reset']
    assert a.stats['trade_duplicate'] == 1 and a.events[3].value == (101,)
    assert a.stats['size_updates'] == 2 and a.stats['cumulative_updates'] == 3
    e = machine()
    for x in a.events:
        e.receive(x)
    assert e.press(T+S, 0).status == 'reset'


def test_order_and_ties():
    e = machine()
    e.receive(trade(T, 101, 101.2))
    assert e.press(T, 0).status == 'ambiguous_price'
    e.receive(trade(T+1, 101))
    assert e.press(T+1, 1).count == 1
    e.receive(trade(T+2, 100.99, 101))
    assert e.press(T+2, 2).status == 'ambiguous_path'
    e = machine()
    e.receive(trade(T+1, 101))
    e.receive(trade(T, 100.5, delay=2))
    assert e.press(T+3, 0).status == 'out_of_order'
    with pytest.raises(ValueError):
        e.press(T, 1)


def test_quote_strict_age_cross_and_missing_side():
    e = machine()
    for k, p in [('bid', 100), ('ask', 101)]:
        e.receive(Event(k, T-2*S, T, D(p)))
    e.receive(Event('bid', T, T, D('100.9')))
    e.receive(trade(T, 101))
    assert e.press(T, 0).spread == pytest.approx(1/.6)
    assert e.press(T+1, 1).spread is None
    for x in sip_quotes([(T+2, dict(bp=100, ap=101)), (T+2, dict(bp=99, ap=101))], Counter()):
        e.receive(x)
    assert e.press(T+3, 2).spread is None
    e.receive(Event('bid', T+4, T+4, D(102)))
    assert e.press(T+5, 3).spread is None


def test_source_conditions_and_sampling():
    stats = Counter()
    rows = [(T, dict(p=101, i=1, c=['@'], s=1))]*2
    rows += [(T, dict(p=100, i=2, c=['I'], s=10)),
             (T+1, dict(p=100.5, i=3, c=['B'], z='A', s=300)),
             (T+2, dict(p=101.2, i=4, c=['O'], s=10))]
    sales = list(sip_trades(rows, stats, START))
    assert stats['trade_duplicates'] == 1 and stats['later_odd_lot'] == 1
    assert len(sales) == 2
    assert list(policy(sales, delay=5, sample=S)) == [trade(T+2, 101.2, delay=S+3)]


def test_future_suffix_invariance_and_incomplete_bar():
    prefix = [bar(j) for j in range(5)]+[trade(T+12*S, 101.1)]
    key = (T+12*S, 'grid', 312)
    a = replay(machine(0), prefix)
    b = replay(machine(0), prefix+[trade(T+2, 100, delay=13*S), bar(5, v=999999)])
    assert a[key] == b[key] and a[key].volume.raw == 100
    e = machine()
    e.receive(trade(T+MIN, 100))
    state = e.press(T+MIN, 'x')
    assert state.vector is None and state.vwap is None and state.status == 'ok'
    e.receive(bar(5, delay=MIN))
    assert closed(e, 5).raw is None


def test_calendar_exact_15_and_rvol():
    assert dt.date(2026, 11, 27) in prior(DAY)
    assert dt.date(2026, 11, 26) not in prior(DAY)
    hist = {d: {j: 100*(j+1) for j in range(5)} for d in prior(DAY)}
    hist[DAY] = {4: 10**9}
    current = {0:100, 1:200, 2:300, 3:400, 4:1000, 5:10**9}
    v = Baseline(DAY, hist).at(current, 4)
    assert v.minute == 2 and v.opening == pytest.approx(4/3)
    assert v.change == pytest.approx(log1p(2)-log1p(1))
    del hist[prior(DAY)[-1]][3]
    v = Baseline(DAY, hist).at(current, 4)
    assert v.minute == 2 and v.change is None and v.opening is None


def test_diagnostics_native_fixed_and_sampling():
    r = compare(*fixture())
    fixed = r['comparisons']['fixed']
    assert fixed['crossings']['groups']['all'] == dict(live=6, reference=6, matched=5, missed=1, spurious=1)
    assert fixed['crossings']['matched_live_receipt_lag_ms']['p50'] == 120
    assert fixed['grid']['pairs']['groups']['reference_later']['different_count_same_side'] == 3
    assert r['comparisons']['native']['crossings']['groups']['all']['reference'] == 5
    assert r['comparisons']['fixed_sample1s']['grid']['pairs']['groups']['all']['different_count_same_side'] == 0
    assert r['volume']['decision_minutes']['change']['sign_mismatch'] == 2


def test_pages_tied_across_boundary_and_truncation():
    h = History.__new__(History)
    h.counts = Counter()
    def get(kind, params):
        assert params['end'].endswith('29:59.999999999-05:00')
        return {kind: {'BRK.B': [dict(t='2026-12-15T14:35:00.000000001Z',
                                      p=100 if 'page_token' in params else 101, c=['@'], s=2)]},
                'next_page_token': None if 'page_token' in params else 'more'}
    h.get = get
    rows = [(ns, r) for _, ns, r in h.rows(DAY, ['BRK/B'], 'trades')]
    assert len(rows) == 2 and rows[0][0] == T+1
    assert len(list(sip_trades(rows, Counter(), START))[0].value) == 2
    with pytest.raises(Truncated):
        list(pages(lambda *_: {'bars': {}, 'next_page_token': 'repeat'}, 'bars', {}))


def test_read_only_preflight_and_board(tmp_path):
    path = tmp_path/'token'
    path.write_text(json.dumps({'token': {'expires_at': 0, 'access_token': 'fake'}}))
    before = path.read_bytes()
    with pytest.raises(SystemExit, match='expired'):
        pilot.bearer(path)
    assert path.read_bytes() == before
    output = tmp_path/'output'
    output.mkdir()
    data = 'symbol,atr,passes_all,feed\nA,4,True,schwab\nB,3,False,schwab\nC,NaN,True,schwab\n'
    (output/'scan_20261215_0850.csv').write_text(data)
    (output/'scan_20261215_1000.csv').write_text(data.replace('A,4','A,9'))
    assert board(DAY, tmp_path)[1:] == ({'A': 4}, {'C': 'invalid_atr'})
    assert len(pilot.mornings()) == 5


def test_fake_subscription_and_interruption(monkeypatch):
    class Fake:
        def __init__(self, *args, **kwargs):
            self._socket = None

        def add_level_one_equity_handler(self, cb):
            self.cb = cb

        def add_chart_equity_handler(self, cb):
            pass

        async def login(self):
            pass

        async def level_one_equity_subs(self, symbols, fields):
            assert symbols == ['A'] and len(fields) == 9

        async def chart_equity_subs(self, symbols):
            pass

        async def handle_message(self):
            self.cb(dict(service='LEVELONE_EQUITIES', content=[dict(key='A', LAST_PRICE=101,
                         TRADE_TIME_MILLIS=(START-S)//MS)]))
            raise ConnectionError

    monkeypatch.setattr(pilot.time, 'time_ns', lambda: START-S)
    a, info = Schwab(START), {}
    asyncio.run(pilot.capture(pilot.ReadOnly('fake'), {'A': a}, START, info, factory=Fake))
    assert info['failure'] == 'ConnectionError'
    assert [e.kind for e in a.events] == ['trade', 'disconnect']


def test_latency_control_only_moves_observed_trades():
    from .compare import zero_trade_delay
    a, b = trade(T, 101, delay=100), trade(T+1, 100, delay=101)
    assert list(zero_trade_delay([bar(4), a, b], START)) == [bar(4), trade(T,101), trade(T+1,100)]
    assert zero_trade_delay([a, Event('gap', T+101, T+101), b], START) is None
    assert zero_trade_delay([b, a], START) is None


def test_propagates_truncation_after_cutoff():
    def records():
        yield bar(59)
        raise Truncated('failed terminal page')
    with pytest.raises(Truncated):
        replay(machine(), records())


def test_real_zero_vs_unobserved_minute():
    dates = prior(DAY)
    data = {d: dict.fromkeys(range(5), 100) for d in dates}
    data[dates[0]][4] = 0
    v = Baseline(DAY, data).at(dict.fromkeys(range(5), 100), 4)
    assert v.minute == pytest.approx(15/14) and v.opening == pytest.approx(75/74)
    del data[dates[0]][4]
    assert Baseline(DAY, data).at(dict.fromkeys(range(5), 100), 4).minute is None


def test_live_invalid_price_delta_and_monotonic_receipt_order():
    a = Schwab(START)
    a.update('LEVELONE_EQUITIES', dict(LAST_PRICE=101, TRADE_TIME_MILLIS=T//MS), T, 10)
    a.update('LEVELONE_EQUITIES', dict(LAST_PRICE=100), T+1, 11)
    assert a.events[-1].kind == 'gap' and a.stats['trade_unstamped'] == 1
    a.update('LEVELONE_EQUITIES', {}, T+2, 9)
    assert a.stats['clock_reversal'] == 1
