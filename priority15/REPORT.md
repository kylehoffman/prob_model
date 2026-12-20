# Priority 15 · Cross-session observation reporting · Workhorse report

**[Director follow-up](../DIRECTOR_12_15.md) · Accepted after corrections.** The revised suite passes 41 tests. Missing comparisons now flag partial capture. Input validation checks consistency across provenance, session history, strict counts and shutdown eligibility. The extractor retains additional chart, timing and fixed range-edge aggregates. See the [approved checklist](OPERATOR.md#1-evidence-to-preserve) for evidence retention. The original findings follow.

**Original submission. Offline and synthetic only. Gate A remains 0/5.** This adds an aggregation CLI for sanitized Gate A records. It also adds an [operator checklist](OPERATOR.md), a deterministic synthetic demo and 34 offline tests. No pilot, existing test, scanner, Monday command, schedule or collection code changed. No real market data, credentials, network, orders, model operations, press recording or saved raw tapes were used. The tool computes no gate decision.

## 1. Urgent gaps (for the director, before Monday)

[OPERATOR.md §1](OPERATOR.md#1-evidence-to-preserve) has the details. In short:

1. **The pilot writes everything to stdout and nothing to disk.** Unless someone keeps the lines, every aggregate is lost when the terminal clears. A decision is needed: may the operator save the pilot's stdout JSON lines? They hold aggregates only, no event records. The alternative is hand-copying the checklist fields.
2. **The pilot does not record the independent clock offset or its uncertainty.** `max_wall_drift_ms` and the 1-second HTTP `Date` bracket cannot substitute for them. Only the operator can capture this evidence.
3. **Session-level percentiles cannot be rebuilt.** Only per-symbol summaries survive, with two different conventions. The tool marks session percentiles unavailable (§6 proposes a fix).
4. **H and L errors at the key are never emitted.** They are unidentifiable.
5. **Eligible symbol names appear only on the per-symbol lines.** The operator should record the board's eligible list.
6. **A `reference_failed_or_truncated` keeps only the exception class.** The tool always records the failure as `attribution: unattributed`.

## 2. Files (all new, under `prob_model/priority15/`)

| File | Purpose |
|---|---|
| [OPERATOR.md](OPERATOR.md) | Field checklist, the evidence that disappears, a synthetic example. Delivered first. |
| [aggregate.py](aggregate.py) | Validation, classification, aggregation, Markdown/JSON output, CLI, and `extract()` from one in-memory pilot per-symbol report. |
| [demo.py](demo.py) | Deterministic synthetic sessions. It reuses the Task 2 press fixture through the real `compare()` and adds a generator for consistent sanitized blocks. |
| [test_aggregate.py](test_aggregate.py), [conftest.py](conftest.py) | 34 offline tests. The conftest fails any socket or DNS attempt. |
| [demo_output/](demo_output/) | Synthetic manifest, inputs and both outputs, produced by `--demo`. |

## 3. Input schema

**Manifest, `p15-manifest-v1`:** `{"schema", "synthetic"?, "sessions": [{"session": "YYYY-MM-DD", "director": {"counts": true|false|null, "note"?}}]}`. Session IDs must be unique. `director.counts` is copied through unchanged. Only the director sets it.

**Session record, `p15-session-v1`, one per scheduled session:**

| Field | Content |
|---|---|
| `session` | Must be in the manifest. A second identical record counts once and is noted. A conflicting record is rejected. |
| `clock.before`, `clock.after` | `{offset_ms, uncertainty_ms}` from the operator's independent check, or null. Kept apart from the timing fields. |
| `connection` | Sanitized connection-JSON subset (OPERATOR §3) plus `exit_code`. Null means the line is absent. |
| `board` | `name`, `eligible` (names), `candidate_exclusions` (symbol → reason). |
| `baseline_read_failed` | Symbols with an empty live baseline. They are flagged and remain compared. |
| `symbols.<SYM>` | `outcome` ∈ `compared`, `reference_failed_or_truncated`, `no_comparison`. A compared symbol carries `press` (the full press-v1 block per arm and kind), `strict` (`groups.all` per arm and kind) and `current` (`groups.all` plus `change_sign_mismatch`, `change_pairs` = `abs_error.change.n`, `abs_error`), with optional `diagnostics`. A failure carries `exception_class`, `sip_counts`, `page_completion`?, `live_only_present`. |

Arms are `native`, `fixed`, `fixed_delay250ms` and `fixed_sample1s`. Kinds are `grid` and `genuine`. `extract()` builds a symbol record from one parsed pilot per-symbol line. It never saves the line.

**Rejected inputs** (exit 2, nothing aggregated): an unsupported manifest, session or press version; a duplicate manifest ID; a session not in the manifest or a conflicting duplicate; an unscheduled symbol, a symbol that is both eligible and excluded, or a duplicate eligible symbol; a `requested_symbols` count that does not match; and paired counts without confirmed local closure. Impossible totals are also rejected:

- Partitions not summing to the request count.
- Union ≠ live only + reference only + same + opposite.
- Rates inconsistent with the counts.
- E support ≠ same side, long + short ≠ all, or age bands ≠ all.
- Feed status sums ≠ requests, or outside count ≠ partitions.
- Age bands not summing to n, or a median or p95 present when n = 0.
- Current-arm counts disagreeing with press-v1.
- `change_sign_mismatch` ≤ `change_pairs` ≤ same side violated.
- Strict `different_side` > `both_outside`.
- Negative or non-integer counts, or a missing arm or kind.
- A failed reference carrying available counts.

## 4. Classification and accounting

Each scheduled session gets one descriptive **primary** label, taken from the first that applies in this order: `absent`, `failed_startup`, `shutdown_failure`, `partial_capture`, `unavailable_reference`, `complete`. It also gets every applicable **flag** (for example `shutdown_code_only` vs `shutdown_closure_unconfirmed`, `symbols_missing_from_input`, `baseline_read_failed`, `connection_record_absent`) and separate **evidence flags** (`clock_evidence_absent`, `clock_evidence_incomplete`, `clock_uncertainty_unreported`). Evidence flags never change the primary label. A code-only shutdown failure keeps its comparison and is flagged. None of these labels counts a morning. Only `director.counts` does.

Each eligible symbol falls into exactly one bucket: supported, or an observation failure with a reason (`reference_failed_or_truncated`, `no_comparison`, `missing_from_input`, `session_failed_startup`, `session_shutdown_failure`). If the buckets do not add up, the input is rejected. Candidate exclusions are reported separately and never mixed with observation failures.

## 5. Aggregation rules implemented

- The tool keeps **strict and current**, the **four arms** and **grid and genuine** apart at every level. Nothing is summed across arms or kinds.
- **Within a session**, the disjoint per-symbol counts of supported symbols are summed first. Ratios are taken afterwards. Outside union = live only + reference only + same + opposite. The tool reports same/union, opposite/union, live-only/union, reference-only/union, opposite/both-outside, RVOL-change sign mismatch over paired finite changes, the live and reference outside-age ≤500 ms share over outside n, E support by group, feed status counts, and unknown history (overall, outside, same side) as separate counts.
- **Across sessions**, each ratio's primary summary weights every informative session equally (mean, min, max). Sessions with an empty denominator are listed by name. A second summary uses only director-counted sessions. Pooling by request is reported only as a secondary figure.
- **Incomplete references add nothing.** A failed symbol contributes neither requests nor zeros. The session is marked `reference_incomplete`. A session with no supported symbol has no row.
- **Percentiles are never averaged.** Per-symbol E errors (press-v1, nearest-rank p95) and current-arm `abs_error` summaries (interpolated p95) are kept per symbol, each labeled with its own convention. No session percentile and no joint break/side distribution is computed. `p10_measures` marks every P10 §3 measure as aggregable, per-symbol only, operator-only or unavailable.

## 6. Proposed smallest in-memory computation (for approval only, not implemented)

Within one pilot process, during `audit()`, keep a single list of floats per session × arm × kind: the absolute same-side E errors in R that `press.paired` already computes. Discard each list after use. Emit only `{n, median, p95_nearest_rank}` per session, alongside the existing per-symbol output. No timestamps, prices or IDs would be kept, and memory grows by one float per same-side pair. With that, P10's within-day nearest-rank p95 for E becomes identifiable. Doing the same for H and L would first need `current.py` to freeze H and L next to E at each key, and that touches the engine. It should be a separate decision. Neither change has been made.

## 7. Evidence

Run from the scanner root (`/Users/kyle/Documents/trading/orbScanner`), Python 3.13.5:

```sh
.venv/bin/python -B -m pytest -q -p no:cacheprovider prob_model/priority15
.venv/bin/python -B -m prob_model.priority15.aggregate --demo prob_model/priority15/demo_output
.venv/bin/python -B -m prob_model.priority15.aggregate --manifest prob_model/priority15/demo_output/manifest.json prob_model/priority15/demo_output/inputs/*.json | cmp - prob_model/priority15/demo_output/aggregate.json
.venv/bin/python -B -m pytest -q -p no:cacheprovider prob_model/task2
.venv/bin/python -B -m prob_model.task2.fixture | cmp - prob_model/task2/fixture_summary.json
.venv/bin/python -B -m prob_model.task2.fixture --current | cmp - prob_model/task2/fixture_current_2026-12-17.json
```

Results: **34 passed** (priority15). The demo was regenerated, and the CLI rerun on the demo inputs matched `aggregate.json` byte for byte. **267 passed** in task2 with its one existing websockets deprecation warning, unchanged from 2I. Both fixture comparisons exited 0.

The synthetic demo (`demo_output/aggregate.md`) covers one session per category. Examples, current · native · grid:

| Synthetic session | Primary | Union | Same/union | Note |
|---|---|---:|---:|---|
| 2026-12-07 | complete | 14 | 78.6% | Two fixture symbols via real `compare()`. Director-counted example. |
| 2026-12-08 | unavailable_reference | 24 | 75.0% | BBB KeyError, unattributed, contributes nothing. After-capture clock absent. |
| 2026-12-09 | failed_startup | — | — | Login 401, exit 0. Both symbols listed as `session_failed_startup`. |
| 2026-12-10 | absent | — | — | No record supplied. |
| 2026-12-11 | shutdown_failure (code only, 1006) | 100 | **2.0%** | E error median and p95 are 0R on n = 2: perfect price, poor coverage. |
| 2026-12-14 | partial_capture | 0 | — | Empty denominator, listed explicitly. No clock evidence. |

The fixture reproduces the 2I native-grid counts exactly (3,300 / 2 / 1 / 5 / 0 / union 8). Its baselines differ by a factor of 2, so all 5 of its paired finite RVOL changes disagree in sign. That is a property of the fixture, not a finding.

## 8. Limitations

- The tool trusts that the sanitized inputs were transcribed correctly. Its consistency checks catch impossible totals and conflicts, not a plausible but wrong number. It cannot tell a lost per-symbol line from a symbol that never printed. Both show as `missing_from_input`.
- `classify()` reads the pilot's connection fields as documented in 2H. If those fields change, the classification needs review.
- The strict-arm union is derived from `live_unavailable`, `reference_unavailable` and `both_outside`. Strict output has no press-style partition or E errors.
- Genuine requests are always zero today, because the pilot captures no keyboard input. Every genuine table is therefore reported as an explicitly empty denominator.
- `aggregate.json` is verbose (about 210 KB for the demo), because every arm × kind × strictness cell keeps its counts. The Markdown shows coverage before price.
- Field-level diagnostics (market-to-receipt, completion lag, range lock, sequence counters) are carried per symbol only. They are not aggregated.
- Pytest imports this package as `priority15` with `prob_model.task2` resolved from the scanner root. Run it from that root, as the commands show.

## 9. Potential input changes (none made, each needs approval)

1. Permission to keep the pilot's stdout aggregate JSON lines locally. This would remove hand transcription.
2. A pilot-side independent clock check before and after capture, or an explicit operator field in the session record (already in the schema).
3. Print the eligible symbol list in the connection JSON.
4. The per-session E error summary in §6. Freezing H and L at the key would be a separate decision.
5. Record which stage raised a `reference_failed_or_truncated` (the SIP stream vs the comparison), so it can be attributed without guessing from the class.
