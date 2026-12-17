# Task 3 · Gemini Hydrogen · Is there signal in the archived bars?

Start at the orbScanner root. Work only in `prob_model/task3/`. Read [Phase 0](PHASE_0.md), [Stage 5 Z2/Z3](reviews/01/zoom_out_report.md), [timing audit](audit_timing.py), [live replay](../scripts/live_replay.py) and [VWAP](../scripts/vwap_test.py). The director owns Task 4. This is a one-pass exploratory test, independent of the live feed. No network, credentials, production changes, broker operations, new data, model sweep or changes to preregistrations. Do not read key.txt.

## Question and population

Can closed-minute features improve a time-and-side baseline, especially for target vs stop among resolved paths? The historical sample has already informed design. It cannot validate actual discretionary presses or rule out tick-level information.

- Freeze the analysis plan before reading outcomes. Reproduce the timing audit using archived earliest pre-09:20 passes_all boards and cached candidate bars from 2026-07-22 through 2026-12-15. Reconcile 72 boards, 886 candidate-days and 836 observed touches. Account for all exclusions. No share-size, grade or trade-acceptance filter.
- Primary proxy is the **first completed breakout minute whose close is outside or on an edge** after the 09:30–09:35 ET OR. At its end t, require t < 10:30 and a subsequent observation window. E = that close. d = +1 at/above H, −1 at/below L. One row per ticker-day. Record separately if earlier bars touched and reversed. Do not infer intraminute excursion counts. Report a sensitivity excluding the 09:35 bar as a decision bar. Never backdate a completed bar feature to the touch.
- R = 0.15 × scan ATR14. Start labels with the next bar starting at t. Target = E + d × 1.5R, stop = E − d × R. Use only bars starting before 10:30. Honor a gap past a barrier at open before checking extremes. For unknown dual hits repeat scoring with stop-first and target-first. Missing paths before resolution are unknown. Neither hit on a complete path is unresolved. These are price-touch classes, independent of execution costs.
- Separate diagnostic for the legacy first-touch proxy in Stage 5 Z3. Freeze features before the trigger minute, use gap-aware edge reference as in the timing audit, exclude unknown direction, and report both feasible conventions for a potential same-minute adverse touch (before entry vs after). Respect forced ordering, especially entry at open, and both orders if both barriers possible. Keep these results separate from close-entry scores. Scenarios are sensitivity checks, not statistical bounds on model gain.

## Fixed comparison

Use the first 32 board sessions for initial fitting and the next four consecutive ten-session blocks for expanding evaluation. Hold out the final preceding session as a buffer at each boundary. Keep entire sessions together. Report class support. No random split. Fit scaling on fit data only. Refit separately per scenario. Use equal event weights.

1. Training class frequencies with one pseudocount per class.
2. Time-by-side frequencies with identical smoothing, global backoff for empty buckets. Use elapsed decision time buckets [09:35,09:40), [09:40,10:00), [10:00,10:30).
3. L2 multinomial logistic regression (C=1) with time left and side only, then add OR/ATR, signed distance from cumulative RTH typical-price VWAP divided by ATR, trailing three-bar range/R and directional move/R, and log1p last completed volume minus mean log1p volume of the preceding three completed bars. This is a volume proxy. Do not fabricate 15-session RVOL, spread or missing history. Explicitly mask incomplete inputs and compare identical rows.

Report multiclass NLL, unscaled three-class Brier and binary NLL for q = p_target/(p_target+p_stop) on resolved rows. Include paired differences vs time/side, by fold and pooled, session-equal sensitivity and paired session bootstrap intervals (2,000 draws, seed 42). Report small-sample limitations and whether gains come mainly from expiry. Test long/short, both-hit and gap ordering, missing data, cutoff, session isolation and no future features. Do not tune to these results.

## Deliver

Save the plan, reproducible script, offline tests and `prob_model/task3/REPORT.md` with commands, code/config versions, attrition, tables and interpretation. Keep generated row data in an ignored directory. Report dependencies separately without changing the scanner environment. Return a recommendation on whether the bar proxy warrants further investment. No CatBoost, temperature fitting, trading rules or launch decision.
