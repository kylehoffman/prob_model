# H2 director review · December 18, 2026

**Accepted for synthetic coverage validation. Proceed to H1.** The [implementation report](REPORT_H2.md) satisfies the [handoff](../../H2_COVERAGE_PRIMARY.md) for generated paths. Market fitting remains on hold. No change to Monday’s observer or Gate A.

## Independent checks

- Reran Priority 11 in the isolated offline 11C environment. All 81 tests and 20 subtests passed. The example check passed. The 3,300-press benchmark reproduced 1,175 targets, 2,029 stops and 96 unresolved.
- Replayed the pre-H2 snapshot and current tree with the report’s comparison procedure. All 14,208 IDs and the input digest matched. All 1,858 targets and 8,767 stops retained side and hit time. All 719 first-press and 2,445 second-press unresolved cases became unknown. The 146 prior truncations changed reason only. Unknowns rose from 419 to 3,583.
- The original short replay correctly stopped before fitting because it lacked unresolved examples. The separate scheduled fixture completed all three classes with 460 unknowns. Its scheduled prices and the old midpoint return remain unsuitable for estimating predictive skill.
- The unchanged historical review had 7 passes and 12 failures. Its paths omit proof, and one assertion enshrines the old defect. In a scratch copy I supplied synthetic receipts to the semantic probes, updated the truncation reason and required unknown for the original bare flag. All 19 passed. The archived probes and example hashes still match.
- An additional exhaustive check agreed with both scalar and batch results on 51,840 decisions. For the last five nanoseconds before cutoff, vary all 32 coverage masks, all 81 four-print sequences at 99, 100 or 101, five press times, both directions, and stream versus one-row history pages. Entry is 100 and ATR is 1. Scan forward one nanosecond at a time until the first uncovered instant, touch or cutoff. Compare both outcome and hit time.

## One nonblocking diagnostic issue

[The labeler](labeler.py) takes the first session-wide acquisition issue when the required interval lacks coverage. With an empty path and segments [t−20,t−5) and [t,t+10) in nanoseconds, a no-touch press at t correctly yields unknown. Corrupt only the pre-press query ID and its reason changes from `incomplete_coverage` to `query_mismatch`. The actual decision interval is unchanged. Before M3 reporting by cause, scope reasons to the uncovered decision interval and keep unrelated acquisition errors in session diagnostics. Add a regression for reversing the segments. This affects attribution, not class membership.

## Next decision

Assign H1 to the primary implementer. Retain H2 and the two regression fixtures. Use full-horizon ATR-scaled synthetic trajectories with stochastic recrosses, a null, learnable signal and deliberate later-break harm. Evaluate first and subsequent presses separately. Follow the [remaining review conditions](../../DIRECTOR_12_15.md).

The synthetic clock is trusted by construction. A future provider adapter must independently establish continuity, completeness and finality for each required interval. Generating synthetic receipts from historical trades would recreate the original defect. An exhausted page chain alone cannot validate market silence.
