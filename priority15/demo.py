"""Deterministic synthetic inputs for Priority 15. Every record is marked synthetic.

Two sources: the offline Task 2 press fixture, run through compare() and extract() in
memory, and a small generator that builds internally consistent sanitized blocks.
"""
import json
from pathlib import Path

from prob_model.task2 import press
from prob_model.task2.adapters import MS
from prob_model.task2.compare import compare
from prob_model.task2.fixture import fixture
from .aggregate import (ARMS, KINDS, MANIFEST_SCHEMA, SESSION_SCHEMA, aggregate, dumps,
                        extract, markdown)


def feed_block(requests, outside_ages_ms, inside=0, unknown=0, outside_unknown=0):
    ok = len(outside_ages_ms)
    inside_ages = [700]*inside
    status = {k: v for k, v in (('ok', ok), ('inside', inside),
                                ('stale', requests-ok-inside)) if v}
    to_ns = lambda xs: [int(x*MS) for x in xs]
    return dict(status=status, unknown_history=unknown, outside_unknown_history=outside_unknown,
                age_ms=press.ages(to_ns(outside_ages_ms+inside_ages)),
                outside_age_ms=press.ages(to_ns(outside_ages_ms)))


def press_block(requests, left_only, right_only, same, opposite, errors=None, sides=None,
                live_age_ms=300, ref_age_ms=400, same_unknown=0):
    errors = [0.0]*same if errors is None else list(errors)
    sides = ([1, -1]*same)[:same] if sides is None else list(sides)
    assert len(errors) == len(sides) == same
    union = left_only+right_only+same+opposite
    groups = {k: [] for k in ('all', 'long', 'short', press.YOUNG, press.OLDER)}
    for e, s in zip(errors, sides):
        for g in ('all', 'long' if s == 1 else 'short', press.band(int(live_age_ms*MS))):
            groups[g].append(e)
    return dict(requests=requests, left_only=left_only, right_only=right_only,
                same_side=same, opposite_side=opposite,
                neither=requests-union, outside_union=union,
                same_side_over_union=same/union if union else None,
                opposite_side_over_union=opposite/union if union else None,
                same_side_unknown_history=same_unknown,
                live=feed_block(requests, [live_age_ms]*(left_only+same+opposite)),
                reference=feed_block(requests, [ref_age_ms]*(right_only+same+opposite)),
                abs_E_error_R={k: press.summary(v) for k, v in groups.items()})


def current_block(p, change_pairs=None, mismatch=0):
    same, opp = p['same_side'], p['opposite_side']
    return dict(requests=p['requests'], left_outside=p['left_only']+same+opp,
                right_outside=p['right_only']+same+opp, both_outside=same+opp,
                different_side=opp, same_side=same,
                same_side_without_history=p['same_side_unknown_history'],
                change_sign_mismatch=mismatch,
                change_pairs=same if change_pairs is None else change_pairs,
                abs_error={'change': {'n': same if change_pairs is None else change_pairs}})


def strict_block(p):
    both = p['same_side']+p['opposite_side']
    return dict(requests=p['requests'],
                live_unavailable=p['requests']-p['left_only']-both,
                reference_unavailable=p['requests']-p['right_only']-both,
                both_outside=both, different_side=p['opposite_side'])


def symbol_record(grid, genuine=None, mismatch=0, change_pairs=None, version=press.VERSION):
    """Use one grid block for every arm. Genuine defaults to zero requests."""
    genuine = genuine or press_block(0, 0, 0, 0, 0)
    arms, cur, strict = {}, {}, {}
    for arm in ARMS:
        for kind, block in (('grid', grid), ('genuine', genuine)):
            arms.setdefault(arm, {})[kind] = block
            cp = change_pairs if kind == 'grid' else None
            mm = mismatch if kind == 'grid' else 0
            cur.setdefault(arm, {})[kind] = current_block(block, cp, mm)
            strict.setdefault(arm, {})[kind] = strict_block(block)
    return dict(outcome='compared',
                press=dict(version=version, status='available', arms=arms),
                current=cur, strict=strict)


def fixture_record(identical=False):
    """The offline Task 2 fixture through the real comparison, then a JSON round trip
    as the pilot would print it, then extract()."""
    report = compare(*fixture(identical), press_diagnostics=True)
    report = json.loads(json.dumps(report, default=str))
    return extract(report)


def reference_failure(exception_class='KeyError'):
    return dict(outcome='reference_failed_or_truncated', exception_class=exception_class,
                sip_counts={'later_prints': 120, 'later_eligible': 118},
                live_only_present=True,
                press=dict(version=press.VERSION, status='unavailable',
                           reason='reference_failed_or_truncated'))


CLEAN = dict(status='ended', reached_open=True, max_wall_drift_ms=4.2,
             http_server_minus_local_ms=[-640.0, 410.0], cleanup='closed',
             cleanup_reason='normal', socket_close_code=1000, local_closed=True,
             abort_attempted=False, abort_result='not_needed', exit_code=0)
CLOCK = dict(before=dict(offset_ms=3.1, uncertainty_ms=9.0),
             after=dict(offset_ms=2.7, uncertainty_ms=8.5))


def session(sid, eligible, symbols, connection=CLEAN, clock=CLOCK, excluded=None, **extra):
    conn = None if connection is None else dict(connection, requested_symbols=len(eligible))
    return dict(schema=SESSION_SCHEMA, synthetic=True, session=sid, clock=clock,
                connection=conn,
                board=dict(name='SYNTH', eligible=list(eligible),
                           candidate_exclusions=excluded or {}),
                baseline_read_failed=[], symbols=symbols, **extra)


def build():
    poor = press_block(3300, 60, 38, 2, 0, errors=[0.0, 0.0])
    empty = press_block(3300, 0, 0, 0, 0)
    sessions = [
        session('2026-12-07', ['AAA', 'BBB'],
                {'AAA': fixture_record(), 'BBB': fixture_record(identical=True)},
                excluded={'CCC': 'nonpositive_atr'}),
        session('2026-12-08', ['AAA', 'BBB'],
                {'AAA': symbol_record(press_block(3300, 3, 2, 18, 1,
                                                  errors=[0.01]*17+[0.4]), mismatch=2),
                 'BBB': reference_failure('KeyError')},
                clock=dict(before=CLOCK['before'], after=None)),
        session('2026-12-09', ['AAA', 'BBB'], {},
                connection=dict(status='startup_failed', startup_stage='login', http_status=401,
                                reached_open=False, max_wall_drift_ms=0.0, cleanup='not_needed',
                                cleanup_reason='no_socket', socket_close_code=None,
                                local_closed=None, abort_result='not_needed', exit_code=0)),
        session('2026-12-11', ['AAA'], {'AAA': symbol_record(poor)},
                connection=dict(CLEAN, cleanup='failed', cleanup_reason='unexpected_code',
                                socket_close_code=1006, exit_code=1),
                clock=dict(before=dict(offset_ms=5.0, uncertainty_ms=None),
                           after=dict(offset_ms=6.0, uncertainty_ms=None))),
        session('2026-12-14', ['AAA'], {'AAA': symbol_record(empty)},
                connection=dict(CLEAN, status='partial', timing_gap=True),
                clock=dict(before=None, after=None)),
    ]
    manifest = dict(schema=MANIFEST_SCHEMA, synthetic=True, sessions=[
        dict(session='2026-12-07', director=dict(counts=True,
                                                 note='synthetic adjudication example')),
        dict(session='2026-12-08', director=dict(counts=None)),
        dict(session='2026-12-09', director=dict(counts=False)),
        dict(session='2026-12-10', director=dict(counts=None)),  # absent: no record supplied
        dict(session='2026-12-11', director=dict(counts=None)),
        dict(session='2026-12-14', director=dict(counts=None)),
    ])
    return manifest, sessions


def write(directory):
    d = Path(directory)
    (d/'inputs').mkdir(parents=True, exist_ok=True)
    manifest, sessions = build()
    (d/'manifest.json').write_text(dumps(manifest))
    for rec in sessions:
        (d/'inputs'/f'{rec["session"]}.json').write_text(dumps(rec))
    result = aggregate(manifest, sessions)
    (d/'aggregate.json').write_text(dumps(result))
    (d/'aggregate.md').write_text(markdown(result))
    return result
