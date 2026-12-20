# Priority 15 · Gate A discovery aggregate

**SYNTHETIC DEMONSTRATION. No real market data.** Gate decision: **not_computed: director adjudication required**. Session percentiles: unavailable: pair-level values are not retained. Arms are never summed together.


## Sessions

| Session | Primary | Flags | Evidence | Director counts | Eligible | Candidate exclusions | Supported | Observation failures |
|---|---|---|---|---|---:|---:|---:|---|
| 2026-12-07 | complete | — | — | True | 2 | 1 | 2 | — |
| 2026-12-08 | unavailable_reference | unavailable_reference | clock_evidence_incomplete | — | 2 | 0 | 1 | BBB: reference_failed_or_truncated |
| 2026-12-09 | failed_startup | failed_startup | — | False | 2 | 0 | 0 | AAA: session_failed_startup, BBB: session_failed_startup |
| 2026-12-10 | absent | absent | — | — | — | — | — | — |
| 2026-12-11 | shutdown_failure | shutdown_failure, shutdown_code_only | clock_uncertainty_unreported | — | 1 | 0 | 1 | — |
| 2026-12-14 | partial_capture | partial_capture | clock_evidence_absent | — | 1 | 0 | 1 | — |

Reference failures keep only the exception class. A class name cannot assign the cause to the provider, the diagnostic or the base comparison.

- 2026-12-08 BBB: KeyError (unattributed), SIP counts {"later_eligible": 118, "later_prints": 120}, live-only fallback True

## Coverage first, then price

Per session, disjoint per-symbol counts are summed before any ratio is taken. Outside union = live only + reference only + same + opposite. A dash marks an empty denominator.

### strict · native · grid

| Session | Requests | Union | Live only | Ref only | Same | Opposite | Same/union | Opp/union |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2026-12-07 | 6600 | 14 | 2 | 1 | 11 | 0 | 78.6% | 0.0% |
| 2026-12-08 (ref incomplete) | 3300 | 24 | 3 | 2 | 18 | 1 | 75.0% | 4.2% |
| 2026-12-11 | 3300 | 100 | 60 | 38 | 2 | 0 | 2.0% | 0.0% |
| 2026-12-14 | 3300 | 0 | 0 | 0 | 0 | 0 | — | — |

- Session-equal same_side_over_union: mean 51.9% over 3 informative sessions (range 2.0%–78.6%); empty: 2026-12-14.
- Session-equal opposite_side_over_union: mean 1.4% over 3 informative sessions (range 0.0%–4.2%); empty: 2026-12-14.
- Pooled by request (secondary): same/union 22.5%, opposite/union 0.7%, union 138.

### strict · native · genuine

Empty outside-union denominator in every supported session (2026-12-07, 2026-12-08, 2026-12-11, 2026-12-14); requests 0.

### strict · fixed · grid

| Session | Requests | Union | Live only | Ref only | Same | Opposite | Same/union | Opp/union |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2026-12-07 | 6600 | 14 | 2 | 1 | 11 | 0 | 78.6% | 0.0% |
| 2026-12-08 (ref incomplete) | 3300 | 24 | 3 | 2 | 18 | 1 | 75.0% | 4.2% |
| 2026-12-11 | 3300 | 100 | 60 | 38 | 2 | 0 | 2.0% | 0.0% |
| 2026-12-14 | 3300 | 0 | 0 | 0 | 0 | 0 | — | — |

- Session-equal same_side_over_union: mean 51.9% over 3 informative sessions (range 2.0%–78.6%); empty: 2026-12-14.
- Session-equal opposite_side_over_union: mean 1.4% over 3 informative sessions (range 0.0%–4.2%); empty: 2026-12-14.
- Pooled by request (secondary): same/union 22.5%, opposite/union 0.7%, union 138.

### strict · fixed · genuine

Empty outside-union denominator in every supported session (2026-12-07, 2026-12-08, 2026-12-11, 2026-12-14); requests 0.

### strict · fixed_delay250ms · grid

| Session | Requests | Union | Live only | Ref only | Same | Opposite | Same/union | Opp/union |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2026-12-07 | 6600 | 14 | 2 | 1 | 11 | 0 | 78.6% | 0.0% |
| 2026-12-08 (ref incomplete) | 3300 | 24 | 3 | 2 | 18 | 1 | 75.0% | 4.2% |
| 2026-12-11 | 3300 | 100 | 60 | 38 | 2 | 0 | 2.0% | 0.0% |
| 2026-12-14 | 3300 | 0 | 0 | 0 | 0 | 0 | — | — |

- Session-equal same_side_over_union: mean 51.9% over 3 informative sessions (range 2.0%–78.6%); empty: 2026-12-14.
- Session-equal opposite_side_over_union: mean 1.4% over 3 informative sessions (range 0.0%–4.2%); empty: 2026-12-14.
- Pooled by request (secondary): same/union 22.5%, opposite/union 0.7%, union 138.

### strict · fixed_delay250ms · genuine

Empty outside-union denominator in every supported session (2026-12-07, 2026-12-08, 2026-12-11, 2026-12-14); requests 0.

### strict · fixed_sample1s · grid

| Session | Requests | Union | Live only | Ref only | Same | Opposite | Same/union | Opp/union |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2026-12-07 | 6600 | 14 | 2 | 1 | 11 | 0 | 78.6% | 0.0% |
| 2026-12-08 (ref incomplete) | 3300 | 24 | 3 | 2 | 18 | 1 | 75.0% | 4.2% |
| 2026-12-11 | 3300 | 100 | 60 | 38 | 2 | 0 | 2.0% | 0.0% |
| 2026-12-14 | 3300 | 0 | 0 | 0 | 0 | 0 | — | — |

- Session-equal same_side_over_union: mean 51.9% over 3 informative sessions (range 2.0%–78.6%); empty: 2026-12-14.
- Session-equal opposite_side_over_union: mean 1.4% over 3 informative sessions (range 0.0%–4.2%); empty: 2026-12-14.
- Pooled by request (secondary): same/union 22.5%, opposite/union 0.7%, union 138.

### strict · fixed_sample1s · genuine

Empty outside-union denominator in every supported session (2026-12-07, 2026-12-08, 2026-12-11, 2026-12-14); requests 0.

### current · native · grid

| Session | Requests | Union | Live only | Ref only | Same | Opposite | Same/union | Opp/union | E support | Sign mismatch / paired changes | Live ≤500 ms / outside |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2026-12-07 | 6600 | 14 | 2 | 1 | 11 | 0 | 78.6% | 0.0% | 11 | 5/11 | 7/13 |
| 2026-12-08 (ref incomplete) | 3300 | 24 | 3 | 2 | 18 | 1 | 75.0% | 4.2% | 18 | 2/18 | 22/22 |
| 2026-12-11 | 3300 | 100 | 60 | 38 | 2 | 0 | 2.0% | 0.0% | 2 | 0/2 | 62/62 |
| 2026-12-14 | 3300 | 0 | 0 | 0 | 0 | 0 | — | — | 0 | 0/0 | 0/0 |

- Session-equal same_side_over_union: mean 51.9% over 3 informative sessions (range 2.0%–78.6%); empty: 2026-12-14.
- Session-equal opposite_side_over_union: mean 1.4% over 3 informative sessions (range 0.0%–4.2%); empty: 2026-12-14.
- Session-equal RVOL-change sign mismatch: 18.9% over 3 sessions; empty: 2026-12-14.
- Pooled by request (secondary): same/union 22.5%, opposite/union 0.7%, union 138.

### current · native · genuine

Empty outside-union denominator in every supported session (2026-12-07, 2026-12-08, 2026-12-11, 2026-12-14); requests 0.

### current · fixed · grid

| Session | Requests | Union | Live only | Ref only | Same | Opposite | Same/union | Opp/union | E support | Sign mismatch / paired changes | Live ≤500 ms / outside |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2026-12-07 | 6600 | 14 | 2 | 1 | 11 | 0 | 78.6% | 0.0% | 11 | 5/11 | 7/13 |
| 2026-12-08 (ref incomplete) | 3300 | 24 | 3 | 2 | 18 | 1 | 75.0% | 4.2% | 18 | 2/18 | 22/22 |
| 2026-12-11 | 3300 | 100 | 60 | 38 | 2 | 0 | 2.0% | 0.0% | 2 | 0/2 | 62/62 |
| 2026-12-14 | 3300 | 0 | 0 | 0 | 0 | 0 | — | — | 0 | 0/0 | 0/0 |

- Session-equal same_side_over_union: mean 51.9% over 3 informative sessions (range 2.0%–78.6%); empty: 2026-12-14.
- Session-equal opposite_side_over_union: mean 1.4% over 3 informative sessions (range 0.0%–4.2%); empty: 2026-12-14.
- Session-equal RVOL-change sign mismatch: 18.9% over 3 sessions; empty: 2026-12-14.
- Pooled by request (secondary): same/union 22.5%, opposite/union 0.7%, union 138.

### current · fixed · genuine

Empty outside-union denominator in every supported session (2026-12-07, 2026-12-08, 2026-12-11, 2026-12-14); requests 0.

### current · fixed_delay250ms · grid

| Session | Requests | Union | Live only | Ref only | Same | Opposite | Same/union | Opp/union | E support | Sign mismatch / paired changes | Live ≤500 ms / outside |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2026-12-07 | 6600 | 14 | 2 | 1 | 11 | 0 | 78.6% | 0.0% | 11 | 6/11 | 7/13 |
| 2026-12-08 (ref incomplete) | 3300 | 24 | 3 | 2 | 18 | 1 | 75.0% | 4.2% | 18 | 2/18 | 22/22 |
| 2026-12-11 | 3300 | 100 | 60 | 38 | 2 | 0 | 2.0% | 0.0% | 2 | 0/2 | 62/62 |
| 2026-12-14 | 3300 | 0 | 0 | 0 | 0 | 0 | — | — | 0 | 0/0 | 0/0 |

- Session-equal same_side_over_union: mean 51.9% over 3 informative sessions (range 2.0%–78.6%); empty: 2026-12-14.
- Session-equal opposite_side_over_union: mean 1.4% over 3 informative sessions (range 0.0%–4.2%); empty: 2026-12-14.
- Session-equal RVOL-change sign mismatch: 21.9% over 3 sessions; empty: 2026-12-14.
- Pooled by request (secondary): same/union 22.5%, opposite/union 0.7%, union 138.

### current · fixed_delay250ms · genuine

Empty outside-union denominator in every supported session (2026-12-07, 2026-12-08, 2026-12-11, 2026-12-14); requests 0.

### current · fixed_sample1s · grid

| Session | Requests | Union | Live only | Ref only | Same | Opposite | Same/union | Opp/union | E support | Sign mismatch / paired changes | Live ≤500 ms / outside |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2026-12-07 | 6600 | 14 | 2 | 1 | 11 | 0 | 78.6% | 0.0% | 11 | 5/11 | 7/13 |
| 2026-12-08 (ref incomplete) | 3300 | 24 | 3 | 2 | 18 | 1 | 75.0% | 4.2% | 18 | 2/18 | 22/22 |
| 2026-12-11 | 3300 | 100 | 60 | 38 | 2 | 0 | 2.0% | 0.0% | 2 | 0/2 | 62/62 |
| 2026-12-14 | 3300 | 0 | 0 | 0 | 0 | 0 | — | — | 0 | 0/0 | 0/0 |

- Session-equal same_side_over_union: mean 51.9% over 3 informative sessions (range 2.0%–78.6%); empty: 2026-12-14.
- Session-equal opposite_side_over_union: mean 1.4% over 3 informative sessions (range 0.0%–4.2%); empty: 2026-12-14.
- Session-equal RVOL-change sign mismatch: 18.9% over 3 sessions; empty: 2026-12-14.
- Pooled by request (secondary): same/union 22.5%, opposite/union 0.7%, union 138.

### current · fixed_sample1s · genuine

Empty outside-union denominator in every supported session (2026-12-07, 2026-12-08, 2026-12-11, 2026-12-14); requests 0.

## Per-symbol E error diagnostics (native · grid)

press-v1: median averages the middle two; p95 is nearest rank ceil(0.95n). Never averaged into a session percentile.

| Session | Symbol | n | Median R | p95 R | Long n | Short n |
|---|---|---:|---:|---:|---:|---:|
| 2026-12-07 | AAA | 5 | 0.0 | 0.0 | 3 | 2 |
| 2026-12-07 | BBB | 6 | 0.0 | 0.0 | 4 | 2 |
| 2026-12-08 | AAA | 18 | 0.01 | 0.4 | 9 | 9 |
| 2026-12-11 | AAA | 2 | 0.0 | 0.0 | 1 | 1 |
| 2026-12-14 | AAA | 0 | — | — | 0 | 0 |

## P10 section 3 measures

| Measure | Status | Source |
|---|---|---|
| abs_H_error_at_key | unavailable | not emitted by press-v1 or the current arm |
| abs_L_error_at_key | unavailable | not emitted by press-v1 or the current arm |
| abs_E_error_R | per_symbol_only | press-v1 abs_E_error_R; no session percentile |
| abs_extension_error | per_symbol_only | current abs_error.extension |
| completed_vwap_distance | per_symbol_only | current abs_error.vwap |
| log_rvol_opening_minute | per_symbol_only | current abs_error.log1p_opening / log1p_minute |
| rvol_change_sign_mismatch | aggregable | change_sign_mismatch over abs_error.change.n |
| side_agreement_and_opposition | aggregable | press-v1 partition counts; strict groups.all |
| age_bands_0_5s | aggregable | press-v1 outside_age_ms band counts |
| unknown_history | aggregable | press-v1 and current history counts |
| market_to_receipt_lag | per_symbol_only | field_sanity.level_one_lag_ms.trade |
| minute_completion_lag | per_symbol_only | field_sanity.first_complete_lag_ms |
| range_lock | per_symbol_only | field_sanity.or_lock_lag_ms |
| sequence_resets | per_symbol_only | live_counts chart_sequence_* counters |
| independent_clock_offset | operator_only | not emitted by the pilot; operator record |
| within_day_p95_across_symbols | unavailable | needs pair-level values discarded in memory |
| revisions | per_symbol_only | field_sanity.chart_flags counts ignored bar revisions only |
| locked_edge_errors_R | per_symbol_only | abs_edge_error_R for native locked H and L when available |
