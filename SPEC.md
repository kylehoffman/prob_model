# ORB probability model · v0.3

**Director decision · 2026-12-17 · Continue feasibility work only.** Review the [observation contract](CONTRACT.md) and [validation plan](VALIDATION.md) alongside this design. The [v0.2 snapshot](OPUS_EGM_01.md) preserves the original detailed proposals. It is superseded, including its feature freeze, deployment thresholds and calibration experiments.

## User decision

Kyle watches the scanner's US equity candidates. While flat, he may press a hotkey when a stock is at or beyond its five-minute opening range, including after skipping an earlier breakout. The forecast should help him judge whether the current setup favors the target over the stop and how likely it is to remain open at 10:30 ET. He keeps discretion over entry, including his assessment of increasing relative volume. No order, automatic entry threshold, position sizing or change to the scanner's one-trade rule.

At each distinct press, estimate the probabilities of **target first, stop first, or neither before 10:30**, in that order, summing to one. Use the latest eligible observable trade at the press as reference E. With d = +1 for long and −1 for short, R = 0.15 × prior scan ATR14 per share, target = E + 1.5dR and stop = E − dR. Never update the reference of an earlier forecast. These are price touches. They do not predict actual fills or net profitability.

Example: OR high $101, ATR $4. Kyle skips a move to $101.10. Price comes back inside, then breaks again. At a press with a fresh $101.18 trade, the reference bracket is $100.58 to $102.08. A later press is a new question. The same bracket can be computed if the earlier recross was missed. No count is required for this calculation.

## What changed after Phase 0 studies

| Finding | Design decision |
|---|---|
| On 482 held-out minute-close examples, the richer logistic model improved overall log loss by 0.0412 nats versus a time/side prior. Expiry accounted for 0.0375. Target-vs-stop improvement was inconclusive. | Require separate evidence of target-vs-stop value before scaling. Stop tuning the bar proxy. Retain it as a benchmark. |
| On 136 paired archived candidate-days, median raw OR volume discrepancy was 15.82%, falling to 2.30% for feed-specific OR RVOL. The latter's 95th percentile was 11.72%. | Test separately normalized opening and minute RVOL. No global volume correction. Minute acceleration is unverified. |
| On one BP SIP replay, one-second sampling changed the count on five of five comparable later keys. The full path became ambiguous on 3,132 of 3,300 grid seconds. | Separate current observations from historical counts. Keep the exact crossing history as a diagnostic. One-symbol stress results do not measure Schwab performance. |
| [Task 2B](task2/DIRECTOR_2B.md) passed offline. Zero live mornings and zero actual presses have been measured. The runner currently produces synthetic keys only unless genuine events are supplied programmatically. | Complete the paired observation pilot before selecting a feed policy. A separate genuine-press study is required before display. |
| Historical SIP access worked. [Support](ALPACA_CHECK.md#support-update) confirmed personal training for an Alpaca account. Use for Schwab trading remains unresolved. The [72-board audit](task4/BOARD_COVERAGE.md) retained 514/886 candidates under the seven-issuer pilot rule and 638/886 with the traded class alone added to simple estimates. [Foreign issuers and trusts](task4/P4_P5.md) raise the provisional estimate to 711/886. Exclude fund net assets and unreconciled issued counts from that estimate. | Use recorded boards and original ATR for near-term work. No full-universe backfill, paid acquisition, cohort substitution or use of today's universe. |

## Architecture and sequencing

```text
Recorded board + calendar + prior baselines
                    |
Schwab adapter or dated historical adapter
                    |
Shared deterministic engine with receipt clock
       |                              |
Current observable state       Path diagnostics
       |                              |
Real press or simulated query ---- comparison log
       |
Frozen feature row ---- separate future path labeler
       |                              |
       +---- authorized local research dataset
                         |
                time-ordered evaluation
                         |
          approved model + calibrator only later
                         |
                read-only local display
```

Keep the scanner batch workflow intact. Reuse its pinned screens, metrics and calendar for authorized reconstruction behind dated provider, universe and cache adapters. Never use the live universe builder for past eligibility. Use one common state engine for simulation and observation. Adapters declare source-specific eligibility, corrections, latency, gaps and sampling. No future labels enter that engine.

The near-term deliverable is a paired observation report and an evidence-based choice of features. The next investment, conditional on that report and rights, is a bounded comparison on observed-board replay. CatBoost MultiClass with independent temperature scaling remains the leading candidate. Deployment depends on beating simpler alternatives. Defer alternate calibrators, staged temperature stopping, refitting with transferred T, propensity models, durable recorders, fallback artifacts and service operations.

If approved later, run the predictor in memory on the Mac, separate from the batch scanner. Show symbol, side, reference, as-of time, feed age and a single triple or an explicit unavailable reason. Clear old scores on new requests, symbol changes and cutoff. Check artifact identity, feature order and class order at startup. Keep permitted decision and outcome logs separate. Measure keydown-to-display p95 against a provisional 100 ms usability target, with market-to-receipt lag reported separately. No latency guarantee has been measured.
