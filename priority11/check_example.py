"""Check the invented P11 example against the current observer, without a provider."""
import datetime as dt
import json
from decimal import Decimal as D
from pathlib import Path

from .model.fields import current_features
from ..task2.core import Bar, Engine, Event
from ..task2.inputs import MIN, S, opening, prior
from ..task2.volume import Baseline


def test_example():
    case = json.loads(Path(__file__).with_name('example.json').read_text())
    req = case['request']
    day = dt.date.fromisoformat(req['session'])
    start, t = opening(day), req['t_ns']
    assert start + 6*MIN == t and start + 60*MIN == req['cutoff_ns']
    history = {d: dict.fromkeys(range(6), 100) for d in prior(day)}
    engine = Engine(start, D(req['atr']), Baseline(day, history), current=True)
    bars = [('101', '99', '101', 400), ('101', '100', '101', 300),
            ('101', '100', '101', 100), ('101', '100', '100.50', 100),
            ('101', '100', '100.50', 100), ('101.18', '99.14', '101.18', 200)]
    for i, (high, low, close, volume) in enumerate(bars):
        ns = start + i*MIN
        if i == 5:
            engine.receive(Event('trade', t-S//4, t-S//5, (D(req['entry']),)))
        engine.receive(Event('bar', ns, ns+MIN, Bar(D(high), D(low), D(close), volume)))
    state = engine.press(t, req['request_id'])
    assert state.status == 'ok' and state.side == req['side']
    assert list(state.vector) == req['features'] and len(case['feature_order']) == 8
    named = current_features(engine, state, t)
    assert list(named) == case["feature_order"] and list(named.values()) == req["features"]
    # Hand check this single ordered, complete long path. No general labeler here.
    entry, risk = D(req['entry']), D(req['atr'])*D('0.15')
    target, stop = entry+D('1.5')*risk, entry-risk
    assert (target, stop) == (D('102.08'), D('100.58'))
    path = case['path']['trades']
    assert path[0][0] == t and D(path[0][1]) >= target
    assert t < path[1][0] < path[2][0] < path[3][0] < req['cutoff_ns']
    assert stop < D(path[1][1]) < target and D(path[2][1]) == target
    assert D(path[3][1]) == stop
    assert case['expected_label'] == dict(request_id=req['request_id'], outcome='target',
                                          reason=None, hit_ns=path[2][0])


if __name__ == '__main__':
    test_example()
    print('Synthetic example matches the eight observer features and first-touch timing.')
