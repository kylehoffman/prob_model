# Phase 0 · Feasibility and preliminary evidence

Opened 2026-12-16 after [Stage 5](reviews/01/zoom_out_report.md). The [v0.2 snapshot](OPUS_EGM_01.md) remains unchanged. Defer Stage 6, the schema freeze, bulk history acquisition and production development. The first four tasks can proceed independently within data permissions.

## Director status · v0.3

| Task | Decision |
|---|---|
| [1 · SIP](ALPACA_CHECK.md) | Technical sample passed. [Basic intended use confirmed by Kyle](ALPACA_CHECK.md#support-update), including private inference for manual Schwab trades. Keep bulk work on hold pending evidence. |
| [2 · Observation](task2/REPORT.md) | [Task 2B offline accepted](task2/DIRECTOR_2B.md). 0/5 live mornings, no genuine keydowns. Astra returns the first paired morning before repeating. |
| [3 · Archived signal](task3/REPORT.md) | Complete. Expiry improved. No demonstrated target-vs-stop improvement. Stop bar-proxy optimization. |
| [4 · Universe](task4/THREE_SOURCE_RESULT.md) | [72-board audit](task4/BOARD_COVERAGE.md) loses 372/886 under the pilot rule or 248/886 with a traded-class check. [P4 and P5](task4/P4_P5.md) reduce estimated loss to 175/886. Keep recorded boards. Test fresh full membership next. |
| [5 · Revised design](SPEC.md) | v0.3 working draft. Finalize observation policy, support, rights and cost after pilot. |
| 6 · Review | Hold Stage 6. Rerun Stage 5 after incorporating remaining evidence. |

**Stage 5 resolution.** Z1 stays open. Z2–Z4 and C2 now have a decision criterion, preliminary study and scanner reuse plan. Z5–Z7 and Z10 are addressed by sequencing and a smaller design. Keep coarse replay for scanner fidelity (Z8), and check VWAP against the session convention (Z9). Adopt C1's shared engine. Defer C3–C5's extra infrastructure, temperature transfer and propensity weighting. Measure actual presses separately.

## Parallel feasibility work · December 17

- [Priority 6](task4/P6_DIRECTOR_REVIEW.md) awaits the first genuine refresh. Preserve the sealed protocol.
- [Priority 7](task4/p7/REPORT.md) complete. Keep archived boards. Review [Sharadar questions](task4/p7/PILOT.md#draft-questions--unsent) before considering a stock-only pilot. No purchase.
- [Priority 8](task4/p8/REPORT.md) complete. Fresh SEC class counts covered 8/27 traditional ETF candidate-days using cached Schwab prices. Keep this separate from the SIP estimate pending matched verification.
- [Priority 9](task4/p9/DESIGN.md) design and prototype received. All 11 offline tests passed independently. The [Alpaca update](ALPACA_CHECK.md#support-update) supersedes the earlier intended-use hold. Next offline task is a read-only historical window planner. Measure three boards only after Gate A.
- [Priority 10](priority10/REPORT.md) planning complete. Keep the [preregistration](priority10/PREREGISTRATION.md) in draft. Only the optimistic synthetic press scenario fit the proposed budget. Obtain observation evidence before locking eligibility, support requirements or statistical thresholds.

## Original scope and owners

The hotkey estimates target first, stop first or neither before 10:30 for a fresh trade from the current reference price, including later breaks. R = 15% of scan ATR14. The investment question is whether a discretionary trader can distinguish target from stop better than with time and direction alone. A gain driven entirely by expiry requires separate justification.

| Task | Owner and initial time box | Evidence and decision |
|---|---|---|
| 1. Historical SIP | Director, one research session plus any provider response | [Alpaca report](ALPACA_CHECK.md). Verify bars, trades, quotes, dates, gaps, timestamps, volume, costs and permission for local storage, training and private inference. Separate technical access from rights. Hold bulk work on unknown rights. |
| 2. Live observation | Primary implementer, first five market mornings | Compare Schwab receipt times, stale updates, missed crossings, rearm counts and side/extension at matched instants with a permitted ordered reference. Report paired disagreement by symbol, minute and break number. Proceed only with reproducible state, otherwise replay the sampled observation policy or revise features and retest. |
| 3. Cheap signal test | Workhorse, one analysis pass | On 72 archived boards compare class priors, time/side and L2 logistic regression using closed-minute price, volume and OR features. Use session walk-forward splits and bound ambiguous outcomes both ways. Report NLL, Brier, resolved target-vs-stop NLL and session uncertainty. No improvement under either bound weakens the case for bar features. It cannot rule out unobserved tick features. |
| 4. Point-in-time universe | Director, one pilot week plus historical edge fixtures | Reuse pinned scanner metrics and screens with a dated universe and isolated cache. Compare membership and cap around $10B to archived boards. Test splits, delistings, ticker changes and availability dates. Document exclusions. If unsupported, narrow the cohort explicitly or seek another source. |
| 5. Revise v0.3 | Director after evidence review | Record pass, hold or redesign for each dependency. Specify one deterministic replay/live feature engine, separate future labels, actual-press validation and a transparent cost estimate. Keep raw vs temperature-scaled CatBoost and simple baselines. Defer elaborate serving and competing calibrators. |
| 6. Independent review | Opus | Rerun Stage 5 on v0.3. Resolve blockers before Stage 6 comprehension review. |

For each trial record dates, input versions, denominators, missingness, uncertainty and unresolved questions. No changes to either scanner preregistration. A pilot result alone cannot authorize live display.
