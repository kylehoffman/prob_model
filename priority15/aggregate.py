"""Priority 15 · Cross-session aggregation of sanitized Gate A observation records.

Offline only. It reads a scheduled-session manifest and sanitized per-session aggregate
records (schema p15-session-v1), then writes Markdown and JSON. It never reads market
data, credentials or raw events, never makes a network call and never decides a gate.
The director decides which mornings count.

    python -B -m prob_model.priority15.aggregate --manifest M.json S1.json S2.json \
        [--json OUT.json] [--markdown OUT.md]
    python -B -m prob_model.priority15.aggregate --demo DIR
"""
import argparse
import json
import math
import sys
from pathlib import Path

MANIFEST_SCHEMA = 'p15-manifest-v1'
SESSION_SCHEMA = 'p15-session-v1'
RESULT_SCHEMA = 'p15-aggregate-v1'
PRESS_VERSIONS = ('press-v1',)
ARMS = ('native', 'fixed', 'fixed_delay250ms', 'fixed_sample1s')
KINDS = ('grid', 'genuine')
STRICTNESS = ('strict', 'current')
YOUNG, OLDER = 'le_500ms', 'gt_500_le_1000ms'
E_GROUPS = ('all', 'long', 'short', YOUNG, OLDER)
OUTCOMES = ('compared', 'reference_failed_or_truncated', 'no_comparison')
PRIMARY = ('absent', 'failed_startup', 'shutdown_failure', 'partial_capture',
           'unavailable_reference', 'complete')
CONVENTIONS = {
    'press': 'press-v1: median averages the middle two; p95 is nearest rank ceil(0.95n)',
    'current': 'current arm: p50 median; p95 interpolated (statistics.quantiles n=20, inclusive)',
}
# Each P10 section 3 measure: where it can come from in today's sanitized output.
P10_MEASURES = {
    'abs_H_error_at_key': ('unavailable', 'not emitted by press-v1 or the current arm'),
    'abs_L_error_at_key': ('unavailable', 'not emitted by press-v1 or the current arm'),
    'abs_E_error_R': ('per_symbol_only', 'press-v1 abs_E_error_R; no session percentile'),
    'abs_extension_error': ('per_symbol_only', 'current abs_error.extension'),
    'completed_vwap_distance': ('per_symbol_only', 'current abs_error.vwap'),
    'log_rvol_opening_minute': ('per_symbol_only', 'current abs_error.log1p_opening / log1p_minute'),
    'rvol_change_sign_mismatch': ('aggregable', 'change_sign_mismatch over abs_error.change.n'),
    'side_agreement_and_opposition': ('aggregable', 'press-v1 partition counts; strict groups.all'),
    'age_bands_0_5s': ('aggregable', 'press-v1 outside_age_ms band counts'),
    'unknown_history': ('aggregable', 'press-v1 and current history counts'),
    'market_to_receipt_lag': ('per_symbol_only', 'field_sanity.level_one_lag_ms.trade'),
    'minute_completion_lag': ('per_symbol_only', 'field_sanity.first_complete_lag_ms'),
    'range_lock': ('per_symbol_only', 'field_sanity.or_lock_lag_ms'),
    'sequence_resets': ('per_symbol_only', 'live_counts chart_sequence_* counters'),
    'independent_clock_offset': ('operator_only', 'not emitted by the pilot; operator record'),
    'within_day_p95_across_symbols': ('unavailable', 'needs pair-level values discarded in memory'),
    'revisions': ('per_symbol_only', 'field_sanity.chart_flags counts ignored bar revisions only'),
    'locked_edge_errors_R': ('per_symbol_only', 'abs_edge_error_R for native locked H and L when available'),
}


class InputError(ValueError):
    """A record is unsupported, inconsistent or impossible. Nothing is aggregated."""


def need(cond, where, msg):
    if not cond:
        raise InputError(f'{where}: {msg}')


def count(x, where):
    need(type(x) is int and x >= 0, where, f'expected a non-negative integer, got {x!r}')
    return x


def ratio(num, den):
    return num/den if den else None


def close(a, b):
    return (a is None and b is None) or (
        a is not None and b is not None and math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-12))


# ---------- validation of one symbol's blocks ----------

def check_summary(s, where):
    n = count(s.get('n'), where+'.n')
    for k in ('median', 'p95'):
        need((s.get(k) is None) == (n == 0), where, f'{k} must be null exactly when n is 0')
    return n


def check_feed(f, requests, where):
    status = f.get('status')
    need(isinstance(status, dict), where, 'status must be an object')
    total = sum(count(v, f'{where}.status.{k}') for k, v in status.items())
    need(total == requests, where, f'status counts sum to {total}, requests {requests}')
    ok, inside = status.get('ok', 0), status.get('inside', 0)
    count(f.get('unknown_history'), where+'.unknown_history')
    need(f['unknown_history'] <= requests, where, 'unknown_history exceeds requests')
    need(count(f.get('outside_unknown_history'), where) <= ok, where,
         'outside_unknown_history exceeds outside requests')
    for name, expected in (('age_ms', ok+inside), ('outside_age_ms', ok)):
        a = f.get(name) or {}
        n = check_summary(a, f'{where}.{name}')
        need(n == expected, where, f'{name}.n={n} but eligible status count is {expected}')
        need(count(a.get(YOUNG), where)+count(a.get(OLDER), where) == n, where,
             f'{name} age bands do not sum to n')
    return ok


def check_press(b, where):
    keys = ('requests', 'left_only', 'right_only', 'same_side', 'opposite_side', 'neither',
            'outside_union', 'same_side_unknown_history')
    c = {k: count(b.get(k), f'{where}.{k}') for k in keys}
    parts = c['left_only']+c['right_only']+c['same_side']+c['opposite_side']
    need(parts+c['neither'] == c['requests'], where, 'partitions do not sum to requests')
    need(c['outside_union'] == parts, where,
         'outside_union != live_only + reference_only + same + opposite')
    need(close(b.get('same_side_over_union'), ratio(c['same_side'], parts)), where,
         'same_side_over_union inconsistent with counts')
    need(close(b.get('opposite_side_over_union'), ratio(c['opposite_side'], parts)), where,
         'opposite_side_over_union inconsistent with counts')
    need(c['same_side_unknown_history'] <= c['same_side'], where,
         'same_side_unknown_history exceeds same_side')
    errors = b.get('abs_E_error_R') or {}
    n = {g: check_summary(errors.get(g) or {}, f'{where}.abs_E_error_R.{g}') for g in E_GROUPS}
    need(n['all'] == c['same_side'], where, 'abs_E_error_R.all.n != same_side')
    need(n['long']+n['short'] == n['all'], where, 'long + short != all')
    need(n[YOUNG]+n[OLDER] == n['all'], where, 'age bands of E errors != all')
    live_ok = check_feed(b.get('live') or {}, c['requests'], where+'.live')
    ref_ok = check_feed(b.get('reference') or {}, c['requests'], where+'.reference')
    need(live_ok == c['left_only']+c['same_side']+c['opposite_side'], where,
         'live outside count disagrees with partitions')
    need(ref_ok == c['right_only']+c['same_side']+c['opposite_side'], where,
         'reference outside count disagrees with partitions')
    return c


def check_current(b, where):
    c = {k: count(b.get(k), f'{where}.{k}') for k in
         ('requests', 'left_outside', 'right_outside', 'both_outside', 'different_side',
          'same_side', 'same_side_without_history', 'change_sign_mismatch', 'change_pairs')}
    need(c['same_side']+c['different_side'] == c['both_outside'], where,
         'same_side + different_side != both_outside')
    need(c['both_outside'] <= min(c['left_outside'], c['right_outside']), where,
         'both_outside exceeds one side')
    need(max(c['left_outside'], c['right_outside']) <= c['requests'], where,
         'outside count exceeds requests')
    need(c['same_side_without_history'] <= c['same_side'], where,
         'same_side_without_history exceeds same_side')
    need(c['change_sign_mismatch'] <= c['change_pairs'] <= c['same_side'], where,
         'need change_sign_mismatch <= change_pairs <= same_side')
    return c


def check_strict(b, where):
    c = {k: count(b.get(k), f'{where}.{k}') for k in
         ('requests', 'live_unavailable', 'reference_unavailable', 'both_outside',
          'different_side')}
    left, right = c['requests']-c['live_unavailable'], c['requests']-c['reference_unavailable']
    need(min(left, right) >= c['both_outside'] >= 0, where,
         'both_outside exceeds one side or unavailable exceeds requests')
    need(left + right - c['both_outside'] <= c['requests'], where,
         'strict outside union exceeds requests')
    need(c['different_side'] <= c['both_outside'], where, 'different_side exceeds both_outside')
    return c


def partition_from_current(c):
    both = c['both_outside']
    return dict(requests=c['requests'], left_only=c['left_outside']-both,
                right_only=c['right_outside']-both, same_side=c['same_side'],
                opposite_side=c['different_side'])


def partition_from_strict(c):
    both = c['both_outside']
    return dict(requests=c['requests'], left_only=c['requests']-c['live_unavailable']-both,
                right_only=c['requests']-c['reference_unavailable']-both,
                same_side=both-c['different_side'], opposite_side=c['different_side'])


def check_symbol(rec, where):
    outcome = rec.get('outcome')
    need(outcome in OUTCOMES, where, f'unknown outcome {outcome!r}')
    if outcome != 'compared':
        press = rec.get('press')
        need(press is None or press.get('status') == 'unavailable', where,
             'a failed reference must not carry available press counts')
        need(not rec.get('strict') and not rec.get('current'), where,
             'a failed reference must not carry paired counts')
        return None
    press = rec.get('press') or {}
    need(press.get('version') in PRESS_VERSIONS, where,
         f'unsupported press version {press.get("version")!r}')
    need(press.get('status') == 'available', where, 'compared symbol needs available press-v1')
    out = {}
    for arm in ARMS:
        for kind in KINDS:
            w = f'{where}.{arm}.{kind}'
            try:
                p = check_press(press['arms'][arm][kind], w+'.press')
                cur = check_current(rec['current'][arm][kind], w+'.current')
                st = check_strict(rec['strict'][arm][kind], w+'.strict')
            except (KeyError, TypeError) as exc:
                raise InputError(f'{w}: missing block ({exc!r})') from None
            mine = partition_from_current(cur)
            need(all(mine[k] == p[k] for k in mine), w,
                 'current-arm pair counts disagree with press-v1 partitions')
            need(st['requests'] == p['requests'], w, 'strict and current request counts differ')
            need(cur['same_side_without_history'] == p['same_side_unknown_history'], w,
                 'unknown-history counts disagree')
            out[(arm, kind)] = dict(press=p, current=cur, strict=st,
                                    block=press['arms'][arm][kind],
                                    current_block=rec['current'][arm][kind])
    return out


# ---------- sessions ----------

def classify(rec):
    """Descriptive labels only. Never an adjudication."""
    conn = rec.get('connection')
    flags = []
    if conn is None:
        flags.append('connection_record_absent')
    subscribed = bool(conn) and conn.get('status') in ('subscribed', 'ended', 'partial')
    if not subscribed:
        flags.append('failed_startup')
    else:
        if conn.get('status') == 'partial' or conn.get('timing_gap') or conn.get('silence') \
                or conn.get('reached_open') is not True or conn.get('cancelled'):
            flags.append('partial_capture')
    if conn and conn.get('cleanup') == 'failed':
        code_only = (conn.get('local_closed') is True and
                     conn.get('cleanup_reason') in ('unexpected_code', 'missing_code'))
        flags.append('shutdown_failure')
        flags.append('shutdown_code_only' if code_only else 'shutdown_closure_unconfirmed')
    outcomes = [s.get('outcome') for s in rec.get('symbols', {}).values()]
    if subscribed and ('no_comparison' in outcomes or not outcomes):
        flags.append('no_comparison')
        if 'partial_capture' not in flags:
            flags.append('partial_capture')
    if 'reference_failed_or_truncated' in outcomes:
        flags.append('unavailable_reference')
    if rec.get('_missing_symbols') and subscribed:
        flags.append('symbols_missing_from_input')
        if 'partial_capture' not in flags:
            flags.append('partial_capture')
    if rec.get('baseline_read_failed'):
        flags.append('baseline_read_failed')
    primary = next(p for p in PRIMARY if p in flags or p == 'complete')
    clock = rec.get('clock') or {}
    evidence = []
    checks = [clock.get(k) for k in ('before', 'after')]
    have = [c is not None and c.get('offset_ms') is not None for c in checks]
    if not any(have):
        evidence.append('clock_evidence_absent')
    elif not all(have):
        evidence.append('clock_evidence_incomplete')
    if any(c and c.get('offset_ms') is not None and c.get('uncertainty_ms') is None
           for c in checks):
        evidence.append('clock_uncertainty_unreported')
    return primary, flags, evidence


def check_session(rec, where):
    need(rec.get('schema') == SESSION_SCHEMA, where,
         f'unsupported session schema {rec.get("schema")!r}')
    board = rec.get('board') or {}
    eligible = board.get('eligible')
    need(isinstance(eligible, list) and all(isinstance(s, str) for s in eligible), where,
         'board.eligible must be a list of symbol names')
    need(len(set(eligible)) == len(eligible), where, 'duplicate eligible symbol')
    excluded = board.get('candidate_exclusions') or {}
    need(not set(eligible) & set(excluded), where,
         'a symbol is both eligible and a candidate exclusion')
    conn = rec.get('connection')
    if conn and conn.get('requested_symbols') is not None:
        need(conn['requested_symbols'] == len(eligible), where,
             'requested_symbols does not match the eligible list')
    symbols = rec.get('symbols') or {}
    extra = set(symbols) - set(eligible)
    need(not extra, where, f'unscheduled symbols in input: {sorted(extra)}')
    need(set(rec.get('baseline_read_failed') or ()) <= set(eligible), where,
         'baseline_read_failed names a symbol that is not eligible')
    checked = {s: check_symbol(r, f'{where}.{s}') for s, r in sorted(symbols.items())}
    if any(v is not None for v in checked.values()):
        need(conn is not None and conn.get('local_closed') is True, where,
             'paired counts present without confirmed local closure (pilot would skip them)')
        need(conn.get('status') in ('ended', 'partial') and not conn.get('cancelled')
             and (conn.get('cleanup'), conn.get('cleanup_reason')) in {
                 ('closed', 'normal'), ('failed', 'missing_code'), ('failed', 'unexpected_code')
             }, where, 'paired counts present despite ineligible audit')
    return checked


def load_inputs(manifest, records):
    need(manifest.get('schema') == MANIFEST_SCHEMA, 'manifest',
         f'unsupported manifest schema {manifest.get("schema")!r}')
    scheduled = [s.get('session') for s in manifest.get('sessions', [])]
    need(all(isinstance(s, str) for s in scheduled), 'manifest', 'each session needs an ID')
    need(len(set(scheduled)) == len(scheduled), 'manifest', 'duplicate scheduled session ID')
    by_id, notes = {}, []
    synthetic = manifest.get('synthetic', False)
    need(type(synthetic) is bool, 'manifest', 'synthetic must be boolean')
    for i, rec in enumerate(records):
        need(rec.get('synthetic', False) is synthetic, f'input[{i}]',
             'synthetic status disagrees with manifest')
        sid = rec.get('session')
        need(sid in scheduled, f'input[{i}]', f'session {sid!r} is not in the manifest')
        if sid in by_id:
            need(by_id[sid] == rec, f'input[{i}]', f'conflicting records for session {sid}')
            notes.append(f'identical duplicate record for {sid} counted once')
            continue
        by_id[sid] = rec
    return scheduled, by_id, notes


# ---------- aggregation ----------

def zero_session():
    return dict(requests=0, left_only=0, right_only=0, same_side=0, opposite_side=0,
                same_side_unknown_history=0, change_pairs=0, change_sign_mismatch=0,
                live_outside_age=dict(n=0, le_500ms=0, gt_500_le_1000ms=0),
                reference_outside_age=dict(n=0, le_500ms=0, gt_500_le_1000ms=0),
                live_unknown_history=0, reference_unknown_history=0,
                live_outside_unknown_history=0, reference_outside_unknown_history=0,
                live_status={}, reference_status={},
                E_support={g: 0 for g in E_GROUPS})


def add(total, part):
    for k, v in part.items():
        if isinstance(v, dict):
            add(total.setdefault(k, {}), v)
        else:
            total[k] = total.get(k, 0)+v


def contribution(strictness, d):
    """Disjoint per-symbol counts for one arm, kind and strictness."""
    if strictness == 'strict':
        return partition_from_strict(d['strict'])
    b, cur = d['block'], d['current']
    out = {k: d['press'][k] for k in
           ('requests', 'left_only', 'right_only', 'same_side', 'opposite_side',
            'same_side_unknown_history')}
    out.update(change_pairs=cur['change_pairs'], change_sign_mismatch=cur['change_sign_mismatch'])
    for feed in ('live', 'reference'):
        f = b[feed]
        a = f['outside_age_ms']
        out[f'{feed}_outside_age'] = dict(n=a['n'], le_500ms=a[YOUNG], gt_500_le_1000ms=a[OLDER])
        out[f'{feed}_unknown_history'] = f['unknown_history']
        out[f'{feed}_outside_unknown_history'] = f['outside_unknown_history']
        out[f'{feed}_status'] = dict(f['status'])
    out['E_support'] = {g: b['abs_E_error_R'][g]['n'] for g in E_GROUPS}
    return out


def session_ratios(strictness, t):
    union = t['left_only']+t['right_only']+t['same_side']+t['opposite_side']
    r = dict(outside_union=union,
             same_side_over_union=ratio(t['same_side'], union),
             opposite_side_over_union=ratio(t['opposite_side'], union),
             live_only_over_union=ratio(t['left_only'], union),
             reference_only_over_union=ratio(t['right_only'], union),
             opposite_over_both_outside=ratio(t['opposite_side'],
                                              t['same_side']+t['opposite_side']))
    if strictness == 'current':
        r['change_sign_mismatch_over_paired_changes'] = ratio(t['change_sign_mismatch'],
                                                              t['change_pairs'])
        for feed in ('live', 'reference'):
            a = t[f'{feed}_outside_age']
            r[f'{feed}_outside_age_le_500ms_share'] = ratio(a[YOUNG], a['n'])
    return r


def equal_weight(per_session, key):
    values = {s: r[key] for s, r in per_session.items() if r[key] is not None}
    empty = sorted(s for s, r in per_session.items() if r[key] is None)
    xs = list(values.values())
    return dict(informative_sessions=len(xs), empty_denominator_sessions=empty,
                mean=sum(xs)/len(xs) if xs else None,
                min=min(xs) if xs else None, max=max(xs) if xs else None)


def aggregate(manifest, records):
    scheduled, by_id, notes = load_inputs(manifest, records)
    director = {s['session']: (s.get('director') or {}) for s in manifest['sessions']}
    sessions, checked = {}, {}
    for sid in scheduled:
        rec = by_id.get(sid)
        d = director[sid]
        info = dict(director_counts=d.get('counts'), director_note=d.get('note'))
        if rec is None:
            sessions[sid] = dict(primary='absent', flags=['absent'], evidence_flags=[], **info,
                                 accounting=None)
            continue
        where = f'session {sid}'
        blocks = check_session(rec, where)
        eligible = rec['board']['eligible']
        symbols = rec.get('symbols') or {}
        missing = sorted(set(eligible)-set(symbols))
        rec = dict(rec, _missing_symbols=missing)
        primary, flags, evidence = classify(rec)
        failures = {s: r['outcome'] for s, r in symbols.items() if r['outcome'] != 'compared'}
        session_level = 'session_' + primary if primary in ('failed_startup', 'shutdown_failure') \
            and not any(blocks.values()) else 'missing_from_input'
        failures.update({s: session_level for s in missing})
        supported = sorted(s for s, b in blocks.items() if b is not None)
        accounting = dict(eligible=len(eligible),
                          candidate_exclusions=dict(sorted(
                              (rec['board'].get('candidate_exclusions') or {}).items())),
                          supported=supported,
                          observation_failures=dict(sorted(failures.items())),
                          baseline_read_failed=sorted(rec.get('baseline_read_failed') or ()))
        need(len(supported)+len(failures) == len(eligible), where,
             'symbol accounting does not close')
        sessions[sid] = dict(primary=primary, flags=flags, evidence_flags=evidence, **info,
                             accounting=accounting, clock=rec.get('clock'),
                             timing=dict((k, (rec.get('connection') or {}).get(k)) for k in
                                         ('max_wall_drift_ms', 'http_server_minus_local_ms')),
                             shutdown=dict((k, (rec.get('connection') or {}).get(k)) for k in
                                           ('cleanup', 'cleanup_reason', 'socket_close_code',
                                            'local_closed', 'abort_result', 'exit_code')),
                             reference_failures={s: dict(
                                 exception_class=r.get('exception_class'),
                                 attribution='unattributed',
                                 sip_counts=r.get('sip_counts'),
                                 page_completion=r.get('page_completion'),
                                 live_only_present=r.get('live_only_present'))
                                 for s, r in symbols.items()
                                 if r['outcome'] == 'reference_failed_or_truncated'})
        checked[sid] = (blocks, symbols)

    arms = {}
    for strictness in STRICTNESS:
        for arm in ARMS:
            for kind in KINDS:
                per_session, totals = {}, {}
                for sid, (blocks, _) in checked.items():
                    sup = {s: b for s, b in blocks.items() if b is not None}
                    if not sup:
                        continue
                    t = zero_session() if strictness == 'current' else {}
                    for s in sorted(sup):
                        add(t, contribution(strictness, sup[s][(arm, kind)]))
                    per_session[sid] = dict(counts=t, **session_ratios(strictness, t),
                                            supported_symbols=len(sup),
                                            reference_incomplete=bool(
                                                sessions[sid]['accounting']['observation_failures']))
                    add(totals, t)
                ratio_keys = [k for k in (session_ratios(strictness, totals) if totals else {})
                              if k != 'outside_union']
                arms.setdefault(strictness, {}).setdefault(arm, {})[kind] = dict(
                    per_session=per_session,
                    session_equal={k: equal_weight(per_session, k) for k in ratio_keys},
                    director_counted_session_equal={
                        k: equal_weight({s: v for s, v in per_session.items()
                                         if sessions[s]['director_counts'] is True}, k)
                        for k in ratio_keys},
                    pooled_secondary=(dict(counts=totals, **session_ratios(strictness, totals))
                                      if totals else None))

    diagnostics = {}
    for sid, (blocks, symbols) in checked.items():
        for s, b in blocks.items():
            if b is None:
                continue
            diagnostics.setdefault(sid, {})[s] = dict(
                abs_E_error_R={f'{arm}/{kind}': b[(arm, kind)]['block']['abs_E_error_R']
                               for arm in ARMS for kind in KINDS},
                abs_E_error_R_convention=CONVENTIONS['press'],
                current_abs_error={f'{arm}/{kind}': b[(arm, kind)]['current_block'].get('abs_error')
                                   for arm in ARMS for kind in KINDS},
                current_abs_error_convention=CONVENTIONS['current'],
                field_diagnostics=symbols[s].get('diagnostics'))
    return dict(schema=RESULT_SCHEMA,
                synthetic=bool(manifest.get('synthetic')) or any(
                    r.get('synthetic') for r in by_id.values()),
                gate_decision='not_computed: director adjudication required',
                notes=notes, scheduled_sessions=len(scheduled),
                sessions=sessions, arms=arms, per_symbol_diagnostics=diagnostics,
                session_percentiles='unavailable: pair-level values are not retained',
                p10_measures={k: dict(status=a, source=b) for k, (a, b) in P10_MEASURES.items()})


# ---------- extraction from one in-memory pilot per-symbol report ----------

def _plain(x):
    if isinstance(x, dict):
        return {str(k): _plain(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_plain(v) for v in x]
    return x


def extract(report):
    """Reduce one pilot per-symbol report to a p15 symbol record. Keeps aggregates only."""
    report = _plain(report)
    if 'reference_failed_or_truncated' in report:
        return dict(outcome='reference_failed_or_truncated',
                    exception_class=report['reference_failed_or_truncated'],
                    sip_counts=report.get('sip_counts'),
                    live_only_present='live_only' in report,
                    press=report.get('press_diagnostics'))
    if 'comparisons' not in report:
        return dict(outcome='no_comparison')
    strict, cur = {}, {}
    for arm in ARMS:
        for kind in KINDS:
            c = report['comparisons'][arm][kind]
            g = c['pairs']['groups'].get('all', {})
            strict.setdefault(arm, {})[kind] = {k: g.get(k, 0) for k in
                                                ('requests', 'live_unavailable',
                                                 'reference_unavailable', 'both_outside',
                                                 'different_side')}
            p = c['current']['pairs']
            ga = p['groups'].get('all', {})
            cur.setdefault(arm, {})[kind] = dict(
                {k: ga.get(k, 0) for k in ('left_outside', 'right_outside', 'both_outside',
                                           'different_side', 'same_side',
                                           'same_side_without_history')},
                requests=ga.get('requests', 0),
                change_sign_mismatch=p['change_sign_mismatch'],
                change_pairs=p['abs_error'].get('change', {}).get('n', 0),
                abs_error=p['abs_error'])
    sanity = report.get('field_sanity') or {}
    counts = report.get('live_counts') or {}
    return dict(outcome='compared', press=report.get('press_diagnostics'), strict=strict,
                current=cur, diagnostics=dict(
                    abs_edge_error_R=report.get('abs_edge_error_R'),
                    chart_flags=sanity.get('chart_flags'),
                    receipt_minus_chart_stamp=sanity.get('receipt_minus_chart_stamp'),
                    market_to_receipt_ms=(sanity.get('level_one_lag_ms') or {}).get('trade'),
                    first_complete_lag_ms=sanity.get('first_complete_lag_ms'),
                    or_lock_lag_ms=sanity.get('or_lock_lag_ms'),
                    sequence={k: v for k, v in counts.items()
                              if k.startswith('chart_sequence') or k == 'clock_reversal'}))


# ---------- Markdown ----------

def fmt(x, pct=True):
    if x is None:
        return '—'
    return f'{100*x:.1f}%' if pct else str(x)


def markdown(result):
    out = []
    banner = '**SYNTHETIC DEMONSTRATION. No real market data.** ' if result['synthetic'] else ''
    out.append('# Priority 15 · Gate A discovery aggregate\n')
    out.append(f'{banner}Gate decision: **{result["gate_decision"]}**. Session percentiles: '
               f'{result["session_percentiles"]}. Arms are never summed together.\n')
    for n in result['notes']:
        out.append(f'- Note: {n}')
    out.append('\n## Sessions\n')
    out.append('| Session | Primary | Flags | Evidence | Director counts | Eligible | '
               'Candidate exclusions | Supported | Observation failures |')
    out.append('|---|---|---|---|---|---:|---:|---:|---|')
    for sid, s in result['sessions'].items():
        a = s['accounting']
        fails = '' if not a else ', '.join(f'{k}: {v}' for k, v in
                                          a['observation_failures'].items())
        out.append(f'| {sid} | {s["primary"]} | {", ".join(s["flags"]) or "—"} | '
                   f'{", ".join(s["evidence_flags"]) or "—"} | '
                   f'{fmt(s["director_counts"], False)} | '
                   f'{a["eligible"] if a else "—"} | '
                   f'{len(a["candidate_exclusions"]) if a else "—"} | '
                   f'{len(a["supported"]) if a else "—"} | {fails or "—"} |')
    out.append('\nReference failures keep only the exception class. A class name cannot assign '
               'the cause to the provider, the diagnostic or the base comparison.\n')
    for sid, s in result['sessions'].items():
        for sym, f in (s.get('reference_failures') or {}).items():
            out.append(f'- {sid} {sym}: {f["exception_class"]} ({f["attribution"]}), SIP counts '
                       f'{json.dumps(f["sip_counts"], sort_keys=True)}, live-only fallback '
                       f'{f["live_only_present"]}')
    out.append('\n## Coverage first, then price\n')
    out.append('Per session, disjoint per-symbol counts are summed before any ratio is taken. '
               'Outside union = live only + reference only + same + opposite. '
               'A dash marks an empty denominator.\n')
    for strictness in STRICTNESS:
        for arm in ARMS:
            for kind in KINDS:
                g = result['arms'][strictness][arm][kind]
                out.append(f'### {strictness} · {arm} · {kind}\n')
                if not g['per_session']:
                    out.append('No supported session.\n')
                    continue
                if all(r['outside_union'] == 0 for r in g['per_session'].values()):
                    out.append('Empty outside-union denominator in every supported session ('
                               f'{", ".join(g["per_session"])}); requests '
                               f'{sum(r["counts"]["requests"] for r in g["per_session"].values())}.'
                               '\n')
                    continue
                head = ('| Session | Requests | Union | Live only | Ref only | Same | Opposite | '
                        'Same/union | Opp/union |')
                sep = '|---|---:|---:|---:|---:|---:|---:|---:|---:|'
                if strictness == 'current':
                    head += ' E support | Sign mismatch / paired changes | Live ≤500 ms / outside |'
                    sep += '---:|---:|---:|'
                out += [head, sep]
                for sid, r in g['per_session'].items():
                    c = r['counts']
                    row = (f'| {sid}{" (ref incomplete)" if r["reference_incomplete"] else ""} | '
                           f'{c["requests"]} | {r["outside_union"]} | {c["left_only"]} | '
                           f'{c["right_only"]} | {c["same_side"]} | {c["opposite_side"]} | '
                           f'{fmt(r["same_side_over_union"])} | '
                           f'{fmt(r["opposite_side_over_union"])} |')
                    if strictness == 'current':
                        a = c['live_outside_age']
                        row += (f' {c["E_support"]["all"]} | {c["change_sign_mismatch"]}/'
                                f'{c["change_pairs"]} | {a[YOUNG]}/{a["n"]} |')
                    out.append(row)
                se = g['session_equal']
                out.append('')
                for k in ('same_side_over_union', 'opposite_side_over_union'):
                    e = se[k]
                    out.append(f'- Session-equal {k}: mean {fmt(e["mean"])} over '
                               f'{e["informative_sessions"]} informative sessions '
                               f'(range {fmt(e["min"])}–{fmt(e["max"])}); empty: '
                               f'{", ".join(e["empty_denominator_sessions"]) or "none"}.')
                if strictness == 'current':
                    e = se['change_sign_mismatch_over_paired_changes']
                    out.append(f'- Session-equal RVOL-change sign mismatch: {fmt(e["mean"])} over '
                               f'{e["informative_sessions"]} sessions; empty: '
                               f'{", ".join(e["empty_denominator_sessions"]) or "none"}.')
                p = g['pooled_secondary']
                out.append(f'- Pooled by request (secondary): same/union '
                           f'{fmt(p["same_side_over_union"])}, opposite/union '
                           f'{fmt(p["opposite_side_over_union"])}, union {p["outside_union"]}.\n')
    out.append('## Per-symbol E error diagnostics (native · grid)\n')
    out.append(f'{CONVENTIONS["press"]}. Never averaged into a session percentile.\n')
    out.append('| Session | Symbol | n | Median R | p95 R | Long n | Short n |')
    out.append('|---|---|---:|---:|---:|---:|---:|')
    for sid, syms in result['per_symbol_diagnostics'].items():
        for sym, d in syms.items():
            e = d['abs_E_error_R']['native/grid']
            out.append(f'| {sid} | {sym} | {e["all"]["n"]} | {fmt(e["all"]["median"], False)} | '
                       f'{fmt(e["all"]["p95"], False)} | {e["long"]["n"]} | {e["short"]["n"]} |')
    out.append('\n## P10 section 3 measures\n')
    out.append('| Measure | Status | Source |')
    out.append('|---|---|---|')
    for k, v in result['p10_measures'].items():
        out.append(f'| {k} | {v["status"]} | {v["source"]} |')
    return '\n'.join(out)+'\n'


def dumps(obj):
    return json.dumps(obj, indent=2, sort_keys=True)+'\n'


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--manifest', type=Path)
    parser.add_argument('inputs', nargs='*', type=Path)
    parser.add_argument('--json', type=Path, help='write the machine-readable result here')
    parser.add_argument('--markdown', type=Path, help='write the Markdown report here')
    parser.add_argument('--demo', type=Path, help='write the deterministic synthetic demo here')
    args = parser.parse_args(argv)
    if args.demo:
        from . import demo
        demo.write(args.demo)
        print(f'synthetic demo written to {args.demo}')
        return 0
    if not args.manifest:
        parser.error('--manifest is required')
    try:
        manifest = json.loads(args.manifest.read_text())
        records = [json.loads(p.read_text()) for p in args.inputs]
        result = aggregate(manifest, records)
    except (InputError, json.JSONDecodeError) as exc:
        print(f'rejected: {exc}', file=sys.stderr)
        return 2
    if args.json:
        args.json.write_text(dumps(result))
    if args.markdown:
        args.markdown.write_text(markdown(result))
    if not (args.json or args.markdown):
        sys.stdout.write(dumps(result))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
