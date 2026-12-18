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
| Historical SIP access worked. [Alpaca follow-up](ALPACA_CHECK.md#support-update) confirmed Basic for personal training and local inference using Schwab inputs for manual trades, per Kyle. The [72-board audit](task4/BOARD_COVERAGE.md) retained 514/886 candidates under the seven-issuer pilot rule and 638/886 with the traded class alone added to simple estimates. [Foreign issuers and trusts](task4/P4_P5.md) raise the provisional estimate to 711/886. Exclude fund net assets and unreconciled issued counts from that estimate. | Use recorded boards and original ATR for near-term work. No full-universe backfill, paid acquisition, cohort substitution or use of today's universe. |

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

## Research interfaces and failure behavior

The [contract](CONTRACT.md) governs observation timing and label semantics. The [acquisition schema](task4/p9/SCHEMA.md) proposes persistence and revision rules. The interfaces below describe the intended path from a scanner row to a forecast. The observation engine exists. The scorer and hotkey display are pending.

| Boundary | Required information | Behavior on failure |
|---|---|---|
| Board → observation | Earliest valid Schwab board before 09:20 ET, dated security ID, original positive ATR14, session and scan version | Log dropped rows and reasons. Never substitute membership or ATR from a later run. |
| Observation → request | Unique ID, focused symbol, flat status for genuine requests, press time, receipt watermark, feed policy and source timestamps | Deduplicate retries. A distinct intentional press starts a new request. Reject conflicting IDs and invalid focus. |
| Request → features | Five completed opening bars, current eligible trade at most one second old under the pilot policy, valid side and complete model-specific inputs | Return an unavailable reason for inside range, missing data, stale price, disruption or closed window. Clear any old score. |
| Features → scorer | Versioned field order, units, policy, class order, frozen tree model and matching temperature | Reject incompatible artifacts, nonfinite scores or invalid probability triples. Never silently drop an input. |
| Request → labeler | Frozen E, direction and R plus an independent future trade path strictly after the press and before 10:30 ET | An incomplete path before resolution or indistinguishable barrier order yields an unknown label. Exclude it from scored outcomes and report the loss. |

### Observable state

The [current-state comparison](task2/core.py) assembles eight diagnostic fields in order. These are seconds to cutoff, direction, opening range divided by ATR, signed VWAP distance divided by ATR, log-transformed opening RVOL, log-transformed completed-minute RVOL, change versus the preceding three minutes, and signed extension from the touched edge divided by R. The [volume implementation](task2/volume.py) uses 15 matching prior sessions per feed. Quote spread divided by R is evaluated separately. Feature selection awaits live comparison.

The engine distinguishes a temporarily ambiguous price from a broken feed. A later clean trade can restore a current decision after a tied crossing while the earlier excursion history remains unknown. A disconnect or true sequence gap requires independent reconstruction. The strict arm remains available for comparison. Real requests, simulated grid requests and minute-close proxies must remain distinguishable in every result.

### Scoring and evaluation

For raw logits z in target, stop, unresolved order, the proposed scorer computes softmax(z/T) using a stable log-sum-exp calculation. T is a single positive scalar. The unscaled reference has T = 1. Estimate T only on independent calibration data after freezing the trees. Select the output policy in development, then apply it unchanged to fresh confirmation sessions. A replacement tree model requires its own calibration assessment.

The proposed successful response includes request ID, symbol, as-of time, side, E, cutoff, the ordered triple, feed age and model/schema versions. An unavailable response carries the request identity and reason without probabilities. Only a complete observed future path with no touches is an unresolved outcome. It is never a substitute for an unavailable prediction.

Read [Priority 10](priority10/PREREGISTRATION.md) as a proposed evaluation design. Numerical acceptance thresholds, feature versions and a live observation policy still require a pre-outcome decision. The [central validation gates](VALIDATION.md) remain controlling.
