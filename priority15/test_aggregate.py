"""Offline synthetic tests for Priority 15. No market data, credentials or network."""
import copy
import json

import pytest

from . import aggregate as agg
from . import demo
from .aggregate import InputError, aggregate, extract
from .demo import CLEAN, fixture_record, press_block, reference_failure, session, symbol_record


def manifest(*ids, counts=None):
    return dict(schema=agg.MANIFEST_SCHEMA, synthetic=True,
                sessions=[dict(session=s, director=dict(counts=(counts or {}).get(s)))
                          for s in ids])


def run(records, ids=None, **kw):
    ids = ids or sorted({r['session'] for r in records})
    return aggregate(manifest(*ids, **kw), records)


def cell(result, sid, strictness='current', arm='native', kind='grid'):
    return result['arms'][strictness][arm][kind]['per_session'][sid]


def one(sid='2026-12-01', **symbols):
    return session(sid, sorted(symbols), symbols)


# ---------- fixture reuse ----------

def test_fixture_extract_reproduces_2i_counts():
    rec = fixture_record()
    native = rec['press']['arms']['native']['grid']
    assert (native['requests'], native['left_only'], native['right_only'], native['same_side'],
            native['opposite_side'], native['outside_union']) == (3300, 2, 1, 5, 0, 8)
    r = run([one(AAA=rec)])
    c = cell(r, '2026-12-01')
    assert c['same_side_over_union'] == 5/8 and c['opposite_side_over_union'] == 0
    assert c['counts']['E_support']['all'] == 5
    # Fixture baselines differ by 2x, so every finite paired change disagrees in sign.
    assert (c['counts']['change_sign_mismatch'], c['counts']['change_pairs']) == (5, 5)


def test_extract_reference_failure_and_no_comparison():
    report = dict(symbol='AAA', session='2026-12-01', sip_counts={'later_prints': 3},
                  reference_failed_or_truncated='TypeError', live_only={'grid': {}},
                  press_diagnostics=dict(version='press-v1', status='unavailable',
                                         reason='reference_failed_or_truncated'))
    rec = extract(report)
    assert rec['outcome'] == 'reference_failed_or_truncated'
    assert rec['exception_class'] == 'TypeError' and rec['live_only_present'] is True
    assert extract(dict(symbol='AAA', live_counts={}))['outcome'] == 'no_comparison'


def test_extract_keeps_no_raw_events():
    text = json.dumps(fixture_record())
    for forbidden in ('"events"', 'live_events', 'snapshots', 'request_id'):
        assert forbidden not in text


# ---------- demo and CLI ----------

def test_demo_is_deterministic_and_cli_reproduces_it(tmp_path):
    a = demo.write(tmp_path/'one')
    b = demo.write(tmp_path/'two')
    assert agg.dumps(a) == agg.dumps(b)
    assert (tmp_path/'one'/'aggregate.md').read_text() == (tmp_path/'two'/'aggregate.md').read_text()
    inputs = sorted((tmp_path/'one'/'inputs').glob('*.json'))
    out = tmp_path/'cli.json'
    md = tmp_path/'cli.md'
    assert agg.main(['--manifest', str(tmp_path/'one'/'manifest.json'), *map(str, inputs),
                     '--json', str(out), '--markdown', str(md)]) == 0
    assert out.read_text() == (tmp_path/'one'/'aggregate.json').read_text()
    assert md.read_text().startswith('# Priority 15')


def test_cli_rejects_with_exit_2(tmp_path, capsys):
    m = tmp_path/'m.json'
    m.write_text(json.dumps(dict(schema='p15-manifest-v0', sessions=[])))
    assert agg.main(['--manifest', str(m)]) == 2
    assert 'unsupported manifest schema' in capsys.readouterr().err


def test_demo_classifies_every_category():
    manifest_, sessions = demo.build()
    r = aggregate(manifest_, sessions)
    primary = {s: v['primary'] for s, v in r['sessions'].items()}
    assert primary == {'2026-12-07': 'complete', '2026-12-08': 'unavailable_reference',
                       '2026-12-09': 'failed_startup', '2026-12-10': 'absent',
                       '2026-12-11': 'shutdown_failure', '2026-12-14': 'partial_capture'}
    assert 'shutdown_code_only' in r['sessions']['2026-12-11']['flags']
    assert r['gate_decision'].startswith('not_computed')
    assert r['synthetic'] is True


# ---------- session classification and evidence ----------

def test_unconfirmed_closure_and_cancellation_flags():
    rec = session('2026-12-01', ['AAA'], {},
                  connection=dict(CLEAN, cleanup='failed', cleanup_reason='timeout',
                                  local_closed=False, abort_attempted=True,
                                  abort_result='returned', exit_code=1))
    s = run([rec])['sessions']['2026-12-01']
    assert s['primary'] == 'shutdown_failure'
    assert 'shutdown_closure_unconfirmed' in s['flags']
    assert s['accounting']['observation_failures'] == {'AAA': 'session_shutdown_failure'}
    cancelled = session('2026-12-01', ['AAA'], {},
                        connection=dict(CLEAN, cancelled=True))
    assert run([cancelled])['sessions']['2026-12-01']['primary'] == 'partial_capture'


def test_clock_evidence_kept_separate_from_drift_and_http_offset():
    rec = one(AAA=symbol_record(press_block(10, 1, 1, 1, 0)))
    rec['clock'] = None
    s = run([rec])['sessions']['2026-12-01']
    assert 'clock_evidence_absent' in s['evidence_flags']
    assert s['timing'] == {'max_wall_drift_ms': 4.2, 'http_server_minus_local_ms': [-640.0, 410.0]}
    assert s['primary'] == 'complete'  # evidence flags never change the data label
    rec['clock'] = dict(before=dict(offset_ms=1.0, uncertainty_ms=None), after=None)
    flags = run([rec])['sessions']['2026-12-01']['evidence_flags']
    assert flags == ['clock_evidence_incomplete', 'clock_uncertainty_unreported']


def test_connection_record_absent_is_not_complete():
    rec = session('2026-12-01', ['AAA'], {}, connection=None)
    s = run([rec])['sessions']['2026-12-01']
    assert s['primary'] == 'failed_startup'
    assert 'connection_record_absent' in s['flags']


# ---------- rejection ----------

def bad(records, ids=None, match=''):
    with pytest.raises(InputError, match=match):
        run(records, ids)


def test_conflicting_and_identical_duplicate_sessions():
    a = one(AAA=symbol_record(press_block(10, 1, 1, 1, 0)))
    r = run([a, copy.deepcopy(a)])
    assert r['notes'] == ['identical duplicate record for 2026-12-01 counted once']
    assert cell(r, '2026-12-01')['counts']['requests'] == 10  # counted once
    b = one(AAA=symbol_record(press_block(10, 2, 1, 1, 0)))
    bad([a, b], match='conflicting records')


def test_duplicate_manifest_id_and_unscheduled_session():
    a = one(AAA=symbol_record(press_block(10, 1, 1, 1, 0)))
    with pytest.raises(InputError, match='duplicate scheduled'):
        aggregate(manifest('2026-12-01', '2026-12-01'), [a])
    bad([a], ids=['2026-12-02'], match='not in the manifest')


def test_unsupported_versions():
    bad([one(AAA=symbol_record(press_block(10, 1, 1, 1, 0), version='press-v2'))],
        match='unsupported press version')
    rec = one(AAA=symbol_record(press_block(10, 1, 1, 1, 0)))
    rec['schema'] = 'p15-session-v0'
    bad([rec], match='unsupported session schema')


@pytest.mark.parametrize('mutate, message', [
    (lambda b: b.update(neither=b['neither']+1), 'partitions do not sum'),
    (lambda b: b.update(outside_union=b['outside_union']+1), 'outside_union'),
    (lambda b: b.update(same_side_over_union=0.99), 'same_side_over_union'),
    (lambda b: b['abs_E_error_R']['all'].update(n=0, median=None, p95=None), 'abs_E_error_R.all.n'),
    (lambda b: b['live']['status'].update(stale=b['live']['status']['stale']+1), 'status counts'),
    (lambda b: b.update(same_side_unknown_history=99), 'same_side_unknown_history'),
    (lambda b: b.update(left_only=-1), 'non-negative'),
    (lambda b: b['live']['outside_age_ms'].update(le_500ms=0), 'age bands'),
])
def test_impossible_press_totals(mutate, message):
    rec = symbol_record(press_block(100, 3, 2, 4, 1))
    mutate(rec['press']['arms']['fixed']['grid'])
    bad([one(AAA=rec)], match=message)


def test_inconsistent_current_and_strict_blocks():
    rec = symbol_record(press_block(100, 3, 2, 4, 1))
    rec['current']['native']['grid']['left_outside'] += 1
    bad([one(AAA=rec)], match='disagree with press-v1')
    rec = symbol_record(press_block(100, 3, 2, 4, 1))
    rec['current']['native']['grid']['change_pairs'] = 9
    bad([one(AAA=rec)], match='change_pairs')
    rec = symbol_record(press_block(100, 3, 2, 4, 1))
    rec['strict']['native']['grid']['different_side'] = 99
    bad([one(AAA=rec)], match='different_side')
    rec = symbol_record(press_block(100, 3, 2, 4, 1))
    del rec['strict']['fixed_sample1s']
    bad([one(AAA=rec)], match='missing block')


def test_symbol_rules():
    ok = symbol_record(press_block(10, 1, 1, 1, 0))
    rec = session('2026-12-01', ['AAA'], {'AAA': ok, 'ZZZ': ok})
    bad([rec], match='unscheduled symbols')
    rec = session('2026-12-01', ['AAA'], {'AAA': ok}, excluded={'AAA': 'nonpositive_atr'})
    bad([rec], match='both eligible and a candidate exclusion')
    rec = session('2026-12-01', ['AAA', 'AAA'], {'AAA': ok})
    bad([rec], match='duplicate eligible')
    rec = session('2026-12-01', ['AAA'], {'AAA': ok})
    rec['connection']['requested_symbols'] = 3
    bad([rec], match='requested_symbols')
    failed = reference_failure()
    failed['press'] = ok['press']
    bad([one(AAA=failed)], match='must not carry available press')


def test_paired_counts_need_confirmed_local_closure():
    rec = session('2026-12-01', ['AAA'], {'AAA': symbol_record(press_block(10, 1, 1, 1, 0))},
                  connection=dict(CLEAN, cleanup='failed', cleanup_reason='timeout',
                                  local_closed=None))
    bad([rec], match='without confirmed local closure')


# ---------- accounting ----------

def test_every_scheduled_symbol_accounted_for():
    rec = session('2026-12-01', ['AAA', 'BBB', 'CCC'],
                  {'AAA': symbol_record(press_block(10, 1, 1, 1, 0)),
                   'BBB': reference_failure('ValueError')},
                  excluded={'DDD': 'nonpositive_atr', 'EEE': 'no_board_row'})
    rec['baseline_read_failed'] = ['AAA']
    s = run([rec])['sessions']['2026-12-01']
    a = s['accounting']
    assert a['supported'] == ['AAA']
    assert a['observation_failures'] == {'BBB': 'reference_failed_or_truncated',
                                         'CCC': 'missing_from_input'}
    assert a['candidate_exclusions'] == {'DDD': 'nonpositive_atr', 'EEE': 'no_board_row'}
    assert a['baseline_read_failed'] == ['AAA']
    assert {'symbols_missing_from_input', 'partial_capture', 'unavailable_reference',
            'baseline_read_failed'} <= set(s['flags'])
    assert s['reference_failures']['BBB']['attribution'] == 'unattributed'


# ---------- aggregation ----------

def test_counts_summed_before_ratio_within_session():
    r = run([one(AAA=symbol_record(press_block(100, 1, 0, 9, 0)),
                 BBB=symbol_record(press_block(1000, 50, 39, 1, 0)))])
    c = cell(r, '2026-12-01')
    assert c['outside_union'] == 100
    assert c['same_side_over_union'] == pytest.approx(0.10)  # not the 50.5% mean of symbols


def test_session_equal_summary_and_empty_denominators():
    s1 = one('2026-12-01', AAA=symbol_record(press_block(100, 0, 0, 10, 0)))
    s2 = one('2026-12-02', AAA=symbol_record(press_block(1000, 50, 40, 10, 0)))
    s3 = one('2026-12-03', AAA=symbol_record(press_block(100, 0, 0, 0, 0)))
    g = run([s1, s2, s3])['arms']['current']['native']['grid']
    e = g['session_equal']['same_side_over_union']
    assert e['informative_sessions'] == 2
    assert e['mean'] == pytest.approx((1.0+0.1)/2)
    assert e['empty_denominator_sessions'] == ['2026-12-03']
    assert g['pooled_secondary']['same_side_over_union'] == pytest.approx(20/110)


def test_never_sum_across_arms_and_kinds():
    rec = symbol_record(press_block(100, 1, 1, 8, 0),
                        genuine=press_block(4, 0, 1, 1, 0))
    fixed = press_block(100, 5, 5, 0, 0)
    rec['press']['arms']['fixed']['grid'] = fixed
    rec['current']['fixed']['grid'] = demo.current_block(fixed)
    rec['strict']['fixed']['grid'] = demo.strict_block(fixed)
    r = run([one(AAA=rec)])
    assert cell(r, '2026-12-01', arm='native')['same_side_over_union'] == 0.8
    assert cell(r, '2026-12-01', arm='fixed')['same_side_over_union'] == 0.0
    assert cell(r, '2026-12-01', arm='native', kind='genuine')['counts']['requests'] == 4
    assert cell(r, '2026-12-01', arm='native')['counts']['requests'] == 100


def test_strict_and_current_reported_separately():
    rec = symbol_record(press_block(100, 1, 1, 8, 0))
    rec['strict']['native']['grid'] = dict(requests=100, live_unavailable=96,
                                           reference_unavailable=97, both_outside=3,
                                           different_side=1)
    r = run([one(AAA=rec)])
    strict = cell(r, '2026-12-01', 'strict')
    assert strict['outside_union'] == 4+3-3
    assert (strict['counts']['same_side'], strict['counts']['opposite_side']) == (2, 1)
    assert cell(r, '2026-12-01', 'current')['same_side_over_union'] == 0.8


def test_sign_mismatch_uses_paired_change_denominator():
    rec = symbol_record(press_block(100, 0, 0, 10, 0), change_pairs=4, mismatch=1)
    c = cell(run([one(AAA=rec)]), '2026-12-01')
    assert c['change_sign_mismatch_over_paired_changes'] == 0.25


def test_age_bands_and_unknown_history_separate():
    rec = symbol_record(press_block(100, 2, 0, 3, 0, live_age_ms=800, same_unknown=2))
    c = cell(run([one(AAA=rec, BBB=symbol_record(press_block(100, 0, 0, 5, 0)))]), '2026-12-01')
    assert c['counts']['live_outside_age'] == {'n': 10, 'le_500ms': 5, 'gt_500_le_1000ms': 5}
    assert c['live_outside_age_le_500ms_share'] == 0.5
    assert c['counts']['same_side_unknown_history'] == 2


def test_impressive_price_hides_poor_coverage():
    poor = symbol_record(press_block(3300, 60, 38, 2, 0, errors=[0.0, 0.0]))
    r = run([one(AAA=poor)])
    c = cell(r, '2026-12-01')
    e = r['per_symbol_diagnostics']['2026-12-01']['AAA']['abs_E_error_R']['native/grid']['all']
    assert e['p95'] == 0.0 and e['n'] == 2  # the price result looks perfect
    assert c['same_side_over_union'] == pytest.approx(0.02)  # coverage does not
    md = agg.markdown(r)
    assert md.index('Coverage first') < md.index('Per-symbol E error')
    assert '| 2026-12-01 | 3300 | 100 | 60 | 38 | 2 | 0 | 2.0% |' in md


def test_per_symbol_percentiles_preserved_never_averaged():
    a = symbol_record(press_block(100, 0, 0, 2, 0, errors=[0.1, 0.1]))
    b = symbol_record(press_block(100, 0, 0, 2, 0, errors=[0.5, 0.5]))
    r = run([one(AAA=a, BBB=b)])
    d = r['per_symbol_diagnostics']['2026-12-01']
    assert d['AAA']['abs_E_error_R']['native/grid']['all']['p95'] == 0.1
    assert d['BBB']['abs_E_error_R']['native/grid']['all']['p95'] == 0.5
    assert 'nearest rank' in d['AAA']['abs_E_error_R_convention']
    c = cell(r, '2026-12-01')
    assert c['counts']['E_support']['all'] == 4
    assert not any('p95' in k or 'median' in k for k in c)
    assert r['session_percentiles'].startswith('unavailable')
    assert r['p10_measures']['abs_H_error_at_key']['status'] == 'unavailable'
    assert r['p10_measures']['within_day_p95_across_symbols']['status'] == 'unavailable'


def test_incomplete_reference_does_not_invent_coverage():
    rec = one(AAA=symbol_record(press_block(100, 0, 0, 10, 0)), BBB=reference_failure())
    c = cell(run([rec]), '2026-12-01')
    assert c['supported_symbols'] == 1 and c['reference_incomplete'] is True
    assert c['counts']['requests'] == 100  # BBB adds neither zeros nor requests
    only_failed = one('2026-12-02', BBB=reference_failure())
    r = run([only_failed])
    assert r['arms']['current']['native']['grid']['per_session'] == {}


def test_director_counted_subset_only():
    s1 = one('2026-12-01', AAA=symbol_record(press_block(100, 0, 0, 10, 0)))
    s2 = one('2026-12-02', AAA=symbol_record(press_block(100, 10, 0, 0, 0)))
    g = run([s1, s2], counts={'2026-12-01': True, '2026-12-02': None})
    sub = g['arms']['current']['native']['grid']['director_counted_session_equal']
    assert sub['same_side_over_union']['informative_sessions'] == 1
    assert sub['same_side_over_union']['mean'] == 1.0


def test_explicit_no_comparison_is_not_complete():
    rec = one(AAA=extract({'live_counts': {}}))
    result = run([rec])
    day = result['sessions'][rec['session']]
    assert day['primary'] == 'partial_capture'
    assert day['accounting']['observation_failures'] == {'AAA': 'no_comparison'}
    assert not result['arms']['current']['native']['grid']['per_session']


@pytest.mark.parametrize('changes', [
    dict(cancelled=True), dict(status='startup_failed'),
    dict(cleanup='failed', cleanup_reason='timeout')])
def test_ineligible_audit_rejected_even_if_socket_closed(changes):
    rec = one(AAA=symbol_record(press_block(10, 1, 1, 1, 0)))
    rec['connection'].update(changes)
    bad([rec], match='ineligible audit')


def test_mixed_synthetic_inputs_rejected():
    rec = one(AAA=symbol_record(press_block(10, 1, 1, 1, 0)))
    rec['synthetic'] = False
    bad([rec], match='synthetic status')


def test_strict_union_and_history_reconciled():
    rec = one(AAA=symbol_record(press_block(10, 1, 1, 1, 0)))
    block = rec['symbols']['AAA']
    block['strict']['native']['grid'].update(live_unavailable=0, reference_unavailable=0)
    bad([rec], match='strict outside union')
    block['strict']['native']['grid'] = block['strict']['fixed']['grid']
    block['current']['native']['grid']['same_side_without_history'] = 1
    bad([rec], match='unknown-history counts')


def test_native_edge_and_chart_aggregates_survive_extraction():
    report = demo.compare(*demo.fixture(), press_diagnostics=True)
    report['field_sanity'] = dict(chart_flags={'ignored_revision': 2},
                                  receipt_minus_chart_stamp={'under_60s': 3})
    d = extract(report)['diagnostics']
    assert len(d['abs_edge_error_R']) == 2
    assert d['abs_edge_error_R'] == report['abs_edge_error_R']
    assert d['chart_flags']['ignored_revision'] == 2
    assert d['receipt_minus_chart_stamp']['under_60s'] == 3
