# Evidence and validation plan · v0.3

## What the archived experiment establishes

[Task 3](task3/REPORT.md) tested a first outside minute close, not a mid-minute hotkey. Across 72 boards the 808 evaluable closes yielded 482 evaluation rows in 40 sessions, of which 428 resolved. Each of four expanding folds held out an intervening session. The volume proxy was based on recent raw bars. True time-normalized RVOL, live bid/ask and intraminute state were absent.

For a triple (pT, pS, pU), define q = pT/(pT+pS). Mean multiclass negative log likelihood equals binary expiry loss plus the resolved fraction times binary loss for q on resolved rows. Smaller is better. Report each term. Do not interpret q as the unconditional target probability.

| Stop-first sensitivity, difference vs comparator | Overall loss | Expiry loss | Resolved loss (95% session bootstrap interval) |
|---|---:|---:|---:|
| Rich logistic minus bucketed time/side prior | −0.0412 | −0.0375 | −0.0042 [−0.0171, +0.0087] |
| Rich logistic minus time/side logistic | −0.0461 | −0.0464 | +0.0003 [−0.0081, +0.0085] |

An improvement in timing is real evidence for this proxy. Neither comparison establishes better target-versus-stop forecasts. Alternate tie handling, omitting the first minute and legacy touch proxies did not change the investment decision. Do not search for a winning subset or retune the proxy. This sample informed design and cannot confirm a new method.

## Gate A · Observation and rights

Complete the [paired pilot](TASK_2B_PRIMARY.md). Compare native and common boundaries and the strict and current-state arms. Count complete and partial sessions, matched event support, unavailable reasons, paired sides, input differences, RVOL-change sign and dependence on delay. Denominators include disagreements and suppressed observations. Actual presses and synthetic seconds remain distinct. Five mornings can reject an observation policy or identify missing measurements. They cannot prove calibration.

Reject a feature when its inputs cannot be reconstructed causally. Hold features with insufficient evidence. Select the simplest supported policy from observations alone, freeze the version and field-specific tolerances before a separate confirmation sample. Do not tune the policy on outcomes. Require a representative current side, E, OR and clock for any hotkey experiment. Missing earlier counts alone need not block it. If these minimum observations fail, change feed or redesign before training. Where the strict comparison lacks coverage, report that directly.

Kyle reports [Alpaca Basic approval](ALPACA_CHECK.md#support-update) for the proposed private training and manual Schwab workflow. This closes the Alpaca intended-use question only. Confirm applicable rights to each feed, storage, derived data, local fitting and private inference before the corresponding use. No bulk export from hosted QuantConnect. The initial eligible cohort is verified archived boards. Multi-year reconstruction requires a separate unselected-board check of false additions, omissions, class identity and cap vintage. Keep unsupported cohorts out of claims and display.

## Gate B · Next bounded investment

Only after Gate A, budget a small paired study. First measure a quiet, typical and busy board. Report completed pages, bytes, wall time, peak RAM/disk, permitted retention and missing paths per name. A ten-page quote sample already returned roughly 11 MB per capped request in 9–12 seconds. At 31,000 candidate mornings, ten pages each would mean roughly 341 GB of cumulative traffic for quotes alone. This is a scenario, not a measured average. Start with candidate trades and selected quotes. No decade-scale acquisition decision before review.

Before examining new labels, register the cohort, primary comparison, feature groups, chronological windows, stopping point based on session-level precision and minimum useful gain. Keep all same-day and overlapping requests together. Fit preprocessing only on earlier sessions. Leave a one-session buffer between fit, selection, calibration and evaluation blocks and purge unobserved or overlapping labels. Preserve unseen sessions for confirmation. Do not promise specific historical years until the population and rights support them.

- Primary question: do matched current state and **validated** participation or friction inputs improve resolved target-vs-stop log loss over time/side logistic? Also compare to the same model without each incremental group. Keep global and bucketed priors, full L2 logistic and raw CatBoost as comparators. Use identical evaluation IDs and disclose lost coverage.
- Secondary guard: improve three-class log loss and inspect multiclass Brier, classwise reliability, expiry and calibration by side, delay, first/later when independently observable, and early/late decisions. Report session-block paired intervals, event-weighted and session-equal sensitivity. A gain confined to expiry fails the investment criterion for this use.
- Use CatBoost MultiClass without class balancing. Select tree count and features in development only. Freeze trees before scalar T > 0 is fitted to independent held-out logits by minimizing multiclass loss of softmax(z/T). Retain T = 1 if scaling lacks repeatable forward benefit or degrades reliability. Do not refit the base underneath the chosen T.
- A one-second grid overweights long excursions. Compare equal ticker-day weighting and genuine presses separately. Never count thousands of grid seconds as thousands of independent trades. If timing uncertainty changes the conclusion, hold. Require the preregistered gain and an upper paired confidence bound below zero on fresh data for the primary comparison before scaling. An inconclusive result does not authorize a larger sweep.

## Gate C · Before display

Assess a frozen model prospectively on real consenting hotkey requests, including declined trades, with scores hidden. Plan support and precision from observed press rates before setting a sample size. Do not substitute a fixed 60-session deadline or simulated keys for real evidence. Evaluate true eligibility and missingness by time and direction, all three probabilities, resolved performance, and feed lag. If later-break performance cannot be identified, explicitly limit the claim. Require independent review before any display. Realized execution sensitivity is a distinct study. The triple alone cannot value unresolved positions or guarantee better trading results.

## Priority 10 · Proposed statistical decision rules

The [planning report](priority10/REPORT.md), [draft preregistration](priority10/PREREGISTRATION.md) and [simulation table](priority10/scenarios.csv) are complete. The numerical rules below remain proposals. No synthetic scenario establishes a real press rate, effect or deployment probability.

- **Contrast.** On identical resolved requests, compute Δ as the candidate’s mean conditional binary log loss minus that of time-and-side logistic. Negative favors the candidate. Measure expiry and full-triple quality separately. For the primary historical analysis weight each contributing ticker-day equally. For genuine presses weight distinct paired requests equally. Preserve session grouping and report alternative weights.
- **Practical gain.** The proposal requires Δ ≤ −0.005 nats, the upper paired 95% bound below zero and confidence half-width ≤0.004. Claiming improvement beyond 0.005 requires the upper bound below −0.005. Meeting the primary contrast alone cannot override failures of calibration, coverage or robustness.
- **Feasibility.** At an assumed 2.5 genuine requests per scheduled session, 480 sessions yield about 741 resolved paired presses and a median half-width of 0.0105 nats. The central scenario misses the precision goal. The historical replay planning case requires 800 sessions. These are scenario calculations, not collection targets.
- **Before confirmation.** Reconcile the proposed 480-session cap per gate, blinded sizing update, subgroup support, calibration fallback, uncertainty method and practical threshold with the decision owners. Lock the pipeline, evaluation IDs, session splits, failure handling and single analysis date before seeing confirmation outcomes. If the required precision is infeasible, hold and redesign before accessing those outcomes.
