# Task 2I · Reference price and freshness at the press

**Ready for director review. Gate A remains 0/5.** The new `press-v1` diagnostic is off by default. This work used only synthetic inputs. No real boards, credentials, connections or provider calls were used. The [Monday handoff](../morning/2026-12-21/01_DUAL_APP_OBSERVATION.md) and its approved command remain unchanged. The [P10 thresholds](../priority10/PREREGISTRATION.md#3-gate-a-rights-and-timing-lock) remain proposals.

## Synthetic example

The offline fixture produced these **native grid** results for one synthetic symbol and session. The synthetic fixture has no genuine requests.

| Requests | Live only | SIP only | Same side | Opposite | Neither | Outside union |
|---:|---:|---:|---:|---:|---:|---:|
| 3,300 | 2 | 1 | 5 | 0 | 3,292 | 8 |

Agreement was **5/8 (62.5%)** and opposite sides were **0/8 (0%)**. All five matched prices agreed, with median and nearest-rank p95 both 0R. Three matches were long and two short. Two matches had local age ≤500 ms and three had age >500 through 1,000 ms. The price comparison excludes the three one-sided requests, which still count in both rate denominators.

| Outside trade age at press | n | ≤500 ms | >500 through 1,000 ms | Median | p95 |
|---|---:|---:|---:|---:|---:|
| Live | 7 | 4 | 3 | 500 ms | 900 ms |
| SIP | 6 | 3 | 3 | 510 ms | 900 ms |

A separate shifted-range test produced **0R extension error with 0.5R price error**. Keeping E identical on those shifted edges instead produced 0.5R extension error and 0R price error. These examples establish measurement behavior only.

## Interpretation and limits

- Each successful symbol/session report adds `press_diagnostics` with version, status and arms. Native, fixed to the live opening range, fixed with 250 ms delay and fixed with one-second sampling each have independent `grid` and `genuine` groups. The pilot collects no keyboard input. Supplied requests follow existing clock, receipt order and retry rules.
- Left is live and right is SIP. The union includes every request with at least one eligible outside side. Neither includes inside and suppressed states. Each feed's `status` counts retain the engine's reasons, including missing range or trade, stale, ambiguous price and individual disruption causes. Unknown history is counted separately overall, outside and on same-side pairs. Quotes, RVOL, complete vectors and known strict paths are unnecessary for a valid price.
- `age_ms` covers every eligible E, including inside. `outside_age_ms` restricts that set to outside. Ages use key time minus trade source time, with integer nanoseconds determining bands. Receipt lag and quote age remain separate. A quote cannot refresh a trade. Stale or uncertain prices never enter age quantiles or price errors.
- `abs_E_error_R` uses the absolute Decimal price difference divided by 0.15 times original scan ATR before conversion. The groups are all same-side pairs, long, short and the two **live** age bands. Median averages the middle two for even support. The p95 rank is ceil(0.95 × n) starting at one. Legacy extension and edge summaries retain their own definitions. Empty groups have zero support and null quantiles. Both rates are null for zero union.
- A failed or truncated reference returns `status=unavailable` and a reason alongside existing live-only evidence. No partial pair counts or rates are emitted. Successful replay still requires checking support. Grid observations can repeat the same trade. No pooling across symbols, inference about genuine press frequency, calibration, live equivalence or confirmation decision follows from these results.

## Changes

| File | Change |
|---|---|
| [current.py](current.py) | Freeze eligible Decimal E and source time while the current engine is paused at each aligned key. |
| [compare.py](compare.py) | Use transient per-feed snapshots in the existing comparison, with an explicit opt-in that enables the current arm. |
| [press.py](press.py) | Versioned counts, union rates, trade ages and same-side price errors. |
| [pilot.py](pilot.py) | Pass the opt-in through the existing delayed audit and mark reference failures unavailable. |
| [fixture.py](fixture.py) | Add a standalone synthetic invocation. |
| [test_press.py](test_press.py) | Eight offline tests, including a simulated dual-app CLI run through the delayed audit. |
| [REPORT_2I.md](REPORT_2I.md) | This review record. |

The eight current model fields, strict replay, 2G/2H work, startup and shutdown rules, subscriptions, timing, budgets and audit eligibility are unchanged. Only aggregate diagnostics leave the comparison. No event tapes, per-key identifiers, individual timestamps or prices are added to output.

## Measured overhead

One symbol, 3,300 grid requests, four reference arms, no supplied presses. The dense case uses the identical fixture's bars and baselines with one outside trade per second on each feed. Both modes include the existing current arm. Times are median wall milliseconds for six warmed comparisons per mode in alternating order using Python 3.13.5. Input construction, tracing and JSON encoding were outside those timings. Peak Python allocation used a separate `tracemalloc` run per mode.

| Synthetic workload | Off → on, ms | Off → on, peak MiB | Added JSON bytes |
|---|---:|---:|---:|
| Standard fixture | 131.0 → 135.2 | 12.782 → 12.785 | 8,740 |
| Continuous outside | 894.7 → 938.5 | 30.895 → 32.494 | 8,549 |

These are local replay measurements. Process RSS, network time and live capture performance were unmeasured. Snapshot space scales with eligible keys across the live and four reference views. Sorting is local to each summary. The single-pass test consumed each input once. The simulated three-symbol pilot observed 15 prior bar queries and one current bars, trades and quotes query per symbol, including a terminal-page failure. No additional feed reads are needed.

## Verification and opt-in

From the scanner root, **267 tests passed** with one existing legacy WebSocket deprecation warning. Both saved fixture comparisons exited 0 and the new offline invocation reproduced the example above.

```sh
.venv/bin/python -B -m pytest -q -p no:cacheprovider prob_model/task2
.venv/bin/python -B -m prob_model.task2.fixture | cmp - prob_model/task2/fixture_summary.json
.venv/bin/python -B -m prob_model.task2.fixture --current | cmp - prob_model/task2/fixture_current_2026-12-17.json
.venv/bin/python -B -m prob_model.task2.fixture --press-diagnostics
```

Tests cover all five partitions and exact reconciliation, identical feeds, both directions, shifted edges, sub-float price differences, 500 ms and 1 s plus their next nanosecond, delayed arrivals, quote-only updates, ambiguity, recovery with unknown history, gaps, retries, missing optional fields, future suffixes, null groups, nearest ranks, separate symbols, sanitization and a failed reference.

**Proposed command for director review only.** This was exercised with simulated boundaries only. Any operational use requires director review and separate observation authorization. The existing Monday command stays in force.

```sh
.venv/bin/python -Bu -m prob_model.task2.pilot --dual-app --observe --exclusive-stream --key-file prob_model/key.txt --press-diagnostics
```
