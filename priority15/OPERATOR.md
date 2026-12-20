# Priority 15 · Operator checklist for Gate A discovery mornings

**Approved for discovery reporting.** Use the [Monday handoff](../morning/2026-12-21/01_DUAL_APP_OBSERVATION.md) for the single authorized run and [director review](../DIRECTOR_12_15.md) for interpretation. The example below is synthetic.

## 1. Evidence to preserve

1. **Keep the pilot's aggregate stdout JSON lines privately.** Use the handoff's local wrapper. Exclude stderr, authentication output, raw events and credentials. If saving fails, preserve the available aggregate fields by hand. Never rerun to recover output.
2. **The pilot does not record the independent clock check.** The only timing evidence it emits is `max_wall_drift_ms` (wall clock against monotonic clock) and `http_server_minus_local_ms`, the coarse HTTP `Date` offset, which is a 1-second-resolution bracket. Neither one is an independent clock offset or uncertainty. If the operator does not write down the before-capture and after-capture checks (for example `sntp`/`chronyc tracking`/`timedatectl`), that evidence never existed. P10 proposes ≤50 ms independent clock error, and that cannot be assessed from what the pilot emits.
3. **No session-level percentile can be rebuilt.** press-v1 emits a nearest-rank median and p95 for each symbol. The current-arm and legacy summaries interpolate. The underlying values are discarded. P10's "within-day nearest-rank p95" over a session's pairs therefore cannot be computed from saved output. Averaging per-symbol p95s is invalid. The report will mark it **unavailable**. Section 6 of [REPORT.md](REPORT.md) proposes the smallest in-memory change, for approval only.
4. **No H and L errors at the key.** press-v1 compares E only. The current arm compares extension, VWAP, log RVOL, change and spread. P10's absolute H and L errors at the press are not emitted anywhere, so they are unidentifiable. Keep the separate fixed range differences in `abs_edge_error_R` where available.
5. **The eligible symbol list is printed only implicitly.** The connection JSON has `requested_symbols` (a count) and `dropped` (a map from symbol to reason), but the names of the eligible symbols appear only in the per-symbol lines. If a symbol's line is lost, it cannot be accounted for. Write down the eligible list from the scan or pre-open check.
6. **A `reference_failed_or_truncated` symbol shows only the exception class.** It does not show where the exception came from. The comparison catches `Truncated`, `KeyError`, `ValueError` and `TypeError` around both the SIP stream and the base comparison, including the press diagnostic. The class name alone cannot assign the failure to the provider, the diagnostic or the base code. Record it as "unattributed".

## 2. Before capture

| # | Field | Source | Notes |
|---|---|---|---|
| 1 | `session` (ET date) | `TZ=America/New_York date` | One record per scheduled session. If a session was not run, record that too (see section 5). |
| 2 | Authorization confirmed (observation, delayed comparison, exclusive streamer) | Kyle, in writing | Yes/no only. Never copy a credential or token. |
| 3 | Independent clock check **before** capture: offset in ms, uncertainty in ms (or "not reported"), tool and server class | Operator | Record "absent" if not done. Never fill it in from `max_wall_drift_ms`. |
| 4 | Board name, eligible symbols (names), candidate exclusions (symbol → reason) | Scan / pre-open check, connection JSON `board` and `dropped` | The pre-open drops are **candidate exclusions**, not observation failures. |
| 5 | `baseline_read_failed` symbols | Connection JSON | This is an observation issue, not a candidate exclusion. The pilot still compares the symbol with an empty live baseline, so live RVOL fields go missing. The symbol stays supported, and the issue is flagged. |

## 3. From the connection JSON (first stdout JSON line)

Copy these values exactly. Write `null` for a field that is present but null. Write **absent** when the line itself is missing.

- Startup: `status`, `startup_stage`, `http_status`, `startup_completed` list, `preopen_lead_s`, `reached_open`.
- Capture: `timing_gap`, `silence`, `failure`, `cancelled`, `max_message_gap_ms`, `preopen_messages`, `unmapped`.
- Timing, each in its own field: `max_wall_drift_ms` and `http_server_minus_local_ms` (a two-element bracket). They must not be merged with each other or with the independent clock check.
- Shutdown, separately from capture: `cleanup`, `cleanup_reason`, `socket_close_code`, `local_closed`, `abort_attempted`, `abort_result`, `cleanup_s`, `socket_close_failed`.
- Process exit code. Exit 0 alone does not establish startup. Exit 1 after a confirmed local closure with a code-only failure can still carry an eligible comparison.

## 4. From each per-symbol line after 10:45 ET

Each per-symbol JSON line contains these, and the report needs them for each symbol:

- `symbol`, `session`.
- Either a compared report or `reference_failed_or_truncated` (exception class), plus `sip_counts` and `live_only`. On failure: record the class, the SIP counts, whatever page-completion evidence the line shows (`sip_counts` totals; the trailing `h.counts` line's `failed_prior_queries`), and whether `live_only` is present. The press status should then read `unavailable / reference_failed_or_truncated`. **Do not assign the cause.**
- `press_diagnostics` (press-v1): for every arm in `native`, `fixed`, `fixed_delay250ms`, `fixed_sample1s` and every kind in `grid`, `genuine`, take the whole block. That covers the five partition counts, `outside_union`, both rates, `same_side_unknown_history`, both feeds' `status`, `unknown_history`, `outside_unknown_history`, `age_ms` and `outside_age_ms` bands, and `abs_E_error_R` for all, long, short and the two live age bands. A zero count must stay distinct from a missing block.
- Strict arm, for each arm and kind: `comparisons.<arm>.<kind>.pairs.groups.all` (requests, live_unavailable, reference_unavailable, both_outside, different_side).
- Current arm, for each arm and kind: `comparisons.<arm>.<kind>.current.pairs.groups.all`, `change_sign_mismatch`, and `abs_error.change.n` (the paired finite change denominator). Keep the other `abs_error` summaries **with their convention**, which is interpolated inclusive p95 named `p50`/`p95`.
- `field_sanity`: `first_complete_lag_ms`, `or_lock_lag_ms`, `level_one_lag_ms.trade` (market-to-receipt), `chart_flags`, `receipt_minus_chart_stamp`; `live_counts` chart sequence counters (`chart_sequence_jump`, `chart_sequence_missing`, `clock_reversal`).

`extract()` in [aggregate.py](aggregate.py) makes this reduction mechanically from one parsed per-symbol line, without saving the line, if the director permits it to be used on the in-memory output.

## 5. After capture

| Field | Notes |
|---|---|
| Independent clock check **after** capture: offset, uncertainty | Same tool as before. Record "absent" if not done. |
| Any shutdown failure | Stop for director review before counting or repeating. |
| Session outcome as observed | One of: absent, failed startup, partial capture, unavailable reference, shutdown failure, complete. Where more than one applies, list all of them. The director, not the operator or the tool, decides whether the morning counts. |

## 6. Evidence that disappears when memory clears

- Every pilot stdout line (section 1, item 1), including `live_counts` on failed cleanup and the trailing History counts.
- Per-key snapshots, ages and E values in press-v1. These are transient by design and must not be kept.
- Per-symbol pair-level errors behind each median and p95. Only the summaries survive.
- Exception tracebacks. The pilot keeps only `type(exc).__name__`.
- The pilot does not have the independent clock offset at all.

## 7. Synthetic example (synthetic aggregates only)

```json
{
  "schema": "p15-session-v1",
  "synthetic": true,
  "session": "2026-12-14",
  "clock": {"before": {"offset_ms": 3.1, "uncertainty_ms": 9.0},
            "after": {"offset_ms": null, "uncertainty_ms": null}},
  "connection": {"status": "ended", "reached_open": true, "max_wall_drift_ms": 4.2,
                 "http_server_minus_local_ms": [-640.0, 410.0],
                 "cleanup": "closed", "cleanup_reason": "normal",
                 "socket_close_code": 1000, "local_closed": true,
                 "abort_result": "not_needed", "exit_code": 0},
  "board": {"name": "SYNTH", "eligible": ["AAA", "BBB"],
            "candidate_exclusions": {"CCC": "nonpositive_atr"}},
  "baseline_read_failed": [],
  "symbols": {
    "AAA": {"outcome": "compared", "press": {"...": "press-v1 block per arm/kind"},
            "strict": {"...": "groups.all per arm/kind"},
            "current": {"...": "groups.all + change sign per arm/kind"}},
    "BBB": {"outcome": "reference_failed_or_truncated", "exception_class": "KeyError",
            "sip_counts": {"later_prints": 120}, "live_only_present": true}
  }
}
```

In this example the after-capture clock check is recorded as null, so the session is flagged `clock_evidence_incomplete`. BBB is an observation failure, not a candidate exclusion. It contributes **no** pair counts and is listed as an unsupported symbol. It does not count as zero coverage. CCC is a candidate exclusion. A full machine-readable version is produced by `--demo` (see [REPORT.md](REPORT.md)).
