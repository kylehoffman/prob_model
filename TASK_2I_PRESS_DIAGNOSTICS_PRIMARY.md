# Task 2I · Reference price and freshness at the press

**Astra in Codex · Primary Implementer · High effort.** Start offline. Return to the director for review before using any changes on Monday. No real data, credentials, streamer connection, provider calls, changes to scheduling or changes to model inputs.

## Decision question

At the same simulated press, how often do Schwab and the independent SIP view agree on side, how far apart are their current reference prices in R, and how old are those prices? These measurements help decide whether a local hotkey can reproduce the historical decision state. They are especially important when Kyle skips a first break.

Read [contract](CONTRACT.md), [validation](VALIDATION.md), [draft P10 section 3](priority10/PREREGISTRATION.md#3-gate-a-rights-and-timing-lock), [2H decision](task2/DIRECTOR_2H_2026-12-18.md) and [Monday handoff](morning/2026-12-21/01_DUAL_APP_OBSERVATION.md). Inspect [core](task2/core.py), [current](task2/current.py), [comparison](task2/compare.py) and [audit](task2/pilot.py). Preserve the existing local 2G and 2H changes.

## Scope

The current comparison reports extension errors, native edge differences, quote age and other feature errors. The pilot measures source-to-handler lag. Neither extension nor receipt lag directly answers the two new questions. Equal extension on different native edges can hide a reference-price disagreement. A quickly delivered trade can still be stale at keydown.

1. Add a small, separately versioned aggregate diagnostic for the current-state arm. Reuse the existing causal replay and key alignment. Do not reread a single-pass feed. Freeze E and its source time at each key from the current engine before it advances. Never read terminal engine state as a historical snapshot. Keep these values transient and separate from the eight model fields. No dependence on strict history or future labels.
2. Compare native and fixed boundaries separately, keeping simulated grid and supplied genuine requests distinct. Reconcile all requests, left-only outside, right-only outside, same-side outside, opposite-side outside and neither. Show the outside union and same/opposite fractions with explicit denominators. Preserve unavailable reasons and unknown history. Never require optional RVOL, quotes or complete vectors to count an otherwise valid outside price.
3. For matched outside same-side pairs, compute absolute E difference divided by 0.15 × original scan ATR using exact prices before conversion. Keep existing extension and edge errors separate. Report count, median and nearest-rank p95 in R, overall and by side. Preserve empty groups as zero support with undefined rates and quantiles. Do not pool quantiles from separate symbols.
4. For each feed report age at keydown in milliseconds from key time minus eligible trade source time. Keep separate from source-to-handler and quote ages. Count ages up to 500 ms and over 500 through 1,000 ms. Account for stale, ambiguous, disrupted and missing states separately. Do not recover an invalid price from a later update or quote. Show same-side E errors by local age band. Keep all reports aggregate by session, symbol, arm and request kind. No raw prices, timestamps of individual events, per-request IDs, packets or stored tapes.
5. Keep old output and both fixtures byte-identical when diagnostics are disabled. Wire an explicit opt-in through the pilot's delayed comparison, with a tested offline invocation. Do not change the approved Monday launch command, observation policy, actual subscriptions, guards, close handling, provider budgets or audit eligibility. If the reference fails, report unavailable evidence. Do not silently count zero disagreement.

## Required evidence

Use synthetic tests with identical feeds, both directions, one-sided suppression, opposite sides, empty union, equal extension on shifted native ranges, and identical E with different extensions. Test ages at 500 ms, 500 ms plus one ns, 1 s and 1 s plus one ns. Include quote-only updates, ties, gaps, delayed receipts, repeated presses, missing optional fields and suffix invariance. Verify nearest-rank p95 on small samples, no extra feed reads, exact denominator reconciliation and sanitized output. Run the full Task 2 suite and both fixture comparisons from the scanner root.

```sh
.venv/bin/python -B -m pytest -q -p no:cacheprovider prob_model/task2
.venv/bin/python -B -m prob_model.task2.fixture | cmp - prob_model/task2/fixture_summary.json
.venv/bin/python -B -m prob_model.task2.fixture --current | cmp - prob_model/task2/fixture_current_2026-12-17.json
```

Write `prob_model/task2/REPORT_2I.md` with changed files, test results, a compact synthetic example, overhead, limits and the proposed opt-in command. Return for director review. This is discovery only. P10 thresholds remain proposals and Gate A stays at 0/5.
