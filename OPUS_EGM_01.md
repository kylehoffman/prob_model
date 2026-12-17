# ORB hotkey probability model · Opus EGM review 01

Design snapshot 0.2 · 2026-12-16 · scanner baseline 5299fca · proposed for initial independent review

## Feature specification

The user trades US equities selected by a premarket scanner. The opening range spans 09:30 through 09:34:59… ET. ORH is its high and ORL its low. The user takes at most one trade per symbol per day and uses rising relative volume (RVOL) as discretionary confirmation. They want an on-demand forecast for a **new** trade, including a later break after skipping an earlier one. Each forecast has three mutually exclusive probabilities summing to one. A local MacBook Air M4 with 16 GB RAM and a 256 GB SSD should respond almost immediately. The model is CatBoost MultiClass with independently tested temperature scaling.

The existing offline replay measures first breaks. In 72 archived pre-open boards through December 15, 346 of 836 first touches fell in the first minute after the range closed. In 169 of 836, that minute also spanned a possible barrier from the gap-aware edge. The order of prices within those bars is unknown. These counts describe the older replay population. No actual hotkey data or trained model exists yet. The existing scanner and its preregistered exit comparison remain unchanged.

## 1. One fresh forecast per hotkey press

Kyle watches the morning board and may skip a breakout, wait several seconds, or ask about a later breakout. The worker tracks each candidate continuously. A read-only hotkey captures the selected symbol and decision instant t in [09:35, 10:30) New York time. At that instant, given only observations already available, estimate which event happens first after t and strictly before 10:30. No order is submitted.

The proposed first version handles fresh entries while flat. Infer long when the latest eligible trade is at or above ORH, short when at or below ORL. Inside the range return unavailable. Show symbol, direction, timestamp, reference price, break number and all three probabilities together. A second press takes a new snapshot even within the same breakout. A skipped first break leaves the next one eligible. Maintain the scanner's one actual trade per ticker per day. The trader controls that rule because a query does not establish a fill. Do not interpret a new score as advice on an existing bracket.

| Index | Wire name | Meaning |
|---|---|---|
| 0 | `target` | Signed price displacement reaches +1.5R |
| 1 | `stop` | Signed price displacement reaches −1R |
| 2 | `unresolved` | Both barriers remain untouched throughout an observed path to cutoff |

E is the most recent eligible trade price available at the keypress, including extension beyond the edge. Let d be +1 above or at ORH and −1 below or at ORL. Kyle confirmed R = 0.15 × prior scan ATR14 (A), or 15% of A per share. Measure displacement as d × (trade price − E) / R. Use exact prices. Freeze E and R for this query. Re-entering the range does not cancel its hypothetical bracket. Later queries have independent reference prices and may have overlapping outcome paths. Ignore account size and trading decisions. An unresolved path can have nonzero P&L.

This estimates a price path from a transparent reference, **not** a probability of getting a particular execution. Neither stop execution through a gap nor a target touch guarantees a particular fill. Maintain an independent sensitivity replay using the scanner's fixed cost conventions. A later entry or different R changes the question. Never shift the reference on an existing triple.

Example. With ORH $101 and ATR $4, a first break reaches $101.10 and returns inside. A second break starts at $101.02. Three seconds later Kyle presses at $101.18. Use $101.18, stop $100.58, target $102.08. Earlier prices cannot settle this forecast. If the move has already reversed inside the range, show that state instead of resurrecting the old breakout. A pre-break forecast or management of an existing position would need its own specification.

## 2. Feature priorities

Time is an explicit input. A deadline in the labels does not tell CatBoost how long any one row has left. Use seconds remaining. The first benchmark is a model using only time and direction. Check whether any incremental gain separates target from stop among resolved cases, in addition to predicting expiry.

| Priority | Inputs | Question |
|---|---|---|
| Base | Time left, side, OR width / ATR, signed distance from regular-session VWAP, opening and latest minute RVOL, change versus the preceding three minutes | How far, how active and how much time remains? |
| First additions | Quoted spread / R, short-term range / R, signed three-minute price change / R | Is the spread large relative to the stop? Is there enough recent movement, and in which direction? |
| Live volume test | Trailing 60 seconds of participation at the press versus the same historical clock window | Does the current burst add information beyond closed bars? |
| Context tests | PM RVOL and gap, signed OR body, extension past the edge, price, cap, broad-market move | Does context improve probabilities across future sessions? |

Treat these as hypotheses. The discretionary confirmation is continuous. The existing **premarket** screen retains its RVOL minimum. There is no new **intraday** RVOL threshold. Do not reintroduce the retired OR/ATR bands, a candle/gap direction filter or a spread cutoff from the sibling strategy. Reserve board size for monitoring because the [December follow-up](../PREREG_2026-10-25.md) did not confirm the association on earlier sessions. Defer ticker identity, catalyst grades, VIX, news text and large sets of correlated indicators.

## Implementation plan

### 3. Data routes and feasibility

[QuantConnect's terms §2.6](https://www.quantconnect.com/terms) restrict hosted data and Object Store exports. Keep cloud computations, rows and stored models inside QC under ordinary hosted access. Do not reuse the sibling export notebooks. For a Mac deployment, train on properly licensed local data, e.g. covered QC CLI downloads under the applicable agreement, or independently authorized history. Verify coverage, costs, storage, rights to local model use and live feed permissions before acquisition. Do not assume a free cloud-to-Mac path. No purchase or cloud job is part of this draft.

[AlgoSeek on QC](https://www.quantconnect.com/docs/v2/writing-algorithms/datasets/algoseek/us-equities) documents extended hours and multiple resolutions. [Morningstar on QC](https://www.quantconnect.com/docs/v2/writing-algorithms/datasets/morningstar/us-fundamental-data) documents coverage gaps for ETFs and ADRs and historical reference fields that can carry current values. Never infer historical listing status, venue or eligibility from current metadata. Start with a documented common coverage universe, publish omissions and abstain on unsupported instruments. Reconcile any historical universe approximation before calling it scanner-equivalent.

**Pilot order**

1. Use existing board/bar caches for scanner joins, time conventions, OR, event counts and fixtures. They cannot establish historical tick order, quoted spread or full RVOL history. No synthetic backfill of those fields for training.
2. In an authorized environment sample the first five trading sessions of January 2016, March 2020 and November 2022, with preceding history. Include a half-day and its following session, a split, ticker change, missing quotes and a delisting as separate fixtures. Check timestamps, extended hours, universe vintages, price basis, broker trade conditions, duplicate ticks and quote age. Test identical inputs in both feature builders. Keep overlap checks with 2026 scanner archives separate from model evaluation.
3. Build historical daily gates, then premarket aggregates, then OR and post-open minutes on survivors. Use minutes to locate candidate break/exit intervals. Refine with ordered trades and as-of quotes for entry and any ambiguous interval, checking against complete tick paths in the pilot. Read earlier ticks for rolling volume when needed. If minute and tick eligibility differ, use the ordered feed throughout. Partition by session, stream by symbol, cache rolling baselines and retain compact licensed event rows with lineage. Budget from measured bytes, peak RAM and throughput. Do not assume a multi-year tick archive fits the laptop.
4. In parallel with research once authorized, measure Schwab stream behavior without placing orders. The [stream interface](https://schwab-py.readthedocs.io/en/latest/streaming.html) needs empirical checks for conflation, timestamp precision, partial updates and missed crossings. Compare to a permitted ordered reference in the same environment. Require equivalent as-of state and excursion counts in training and serving. If sampled updates miss crossings, replay that same observation policy or disable the affected model.

### 4. Local serving

Add a separate long-running, read-only Python process under `prob_model/` consuming the pre-open scanner export and a live adapter. Keep inference **in process** inside that worker. The existing [batch scan](../src/orb_scanner/pipeline.py) does not run through the open. No network calls, history fetches, training, file reads or blocking logging in the prediction path.

- Pre-open, load a verified artifact, session calendar, frozen board, scan ATRs and historical curves. Warm one CPU thread with known vectors. Incrementally update per-symbol state. Lock the OR after its five bars have arrived. Buffer out-of-order messages only within a measured delay budget. If a missing earlier observation could change the current state, suppress the score.
- On keydown, reject auto-repeat and ambiguous symbol focus, atomically freeze symbol, timestamp and feed watermark, assemble the ordered numeric vector using the shared causal transformer, get CatBoost [raw scores](https://catboost.ai/docs/en/concepts/python-reference_catboostclassifier_predict), apply the frozen calibration and validate finite values, bounds and sum within 1e−9. Render a single timestamped snapshot. Mark it historical after the observation, clear at cutoff and never reuse on a later crossing. Restore state after restart only with verified complete replay.
- Return either `{status: ok, event_id, asof_utc, symbol, direction, reference_usd, r_usd, cutoff_utc, target, stop, unresolved, model_id, schema_id, feed_age_ms}` or `{status: unavailable, reason, asof_utc, symbol}`. Reasons include incomplete OR, unsupported universe, stale feed, missing baseline, duplicate event, invalid model and closed window. No default probability or trade suggestion.
- Package the CBM, class mapping, temperature, exact vector order and types, transform and label versions, calendar, feed policy, eligible cohort, training/calibration ranges, dependency versions, hashes and a golden input/output. Verify at startup. Promote atomically between sessions with rollback. A schema or class-order mismatch blocks scoring.
- Append asynchronously to a permissioned local log within feed rights. Record all decision attempts, omissions, vector and logits where permitted, data timestamps, version, latency and scores. Join labels later by event ID in separate storage. Monitor queue loss, lags, missingness, coverage, feature shifts, class frequencies, NLL and calibration by week and trailing 60 sessions. Diagnose changes before any refresh.
- Proposed M4 targets after warmup, subject to measurement: p95 ≤5 ms and p99 ≤10 ms from keydown to a validated score, including feature construction. Benchmark at least 10,000 replays including a simultaneous board burst. Report cold start, RSS, feed-to-receipt and receipt-to-display p50/p95/p99 separately. A fast model cannot remove feed delay. Suppress current display on a known feed gap or last trade age above 1 second, pending pilot review.

## Event and data contract 0.2

All schema names and feature order below are proposed for freeze after review. Time is New York exchange time in examples. Store UTC instants with source precision, an exchange session date and the original timestamp convention. Preserve sequence numbers when available. An earlier exchange timestamp alone does not prove that a message had arrived.

### 1. Tables and availability

Use typed Parquet partitions in the authorized environment. IDs and versions are strings, prices and monetary inputs use exact decimals, share counts and sequence numbers are integers, flags are booleans. Convert model inputs to finite float64 in the listed order. Keep the outcome table inaccessible to feature generation.

| Relation and key | Required fields beyond key |
|---|---|
| `board(session_date, sid, scan_id)` | ticker_asof, instrument type, venue, cap_usd, universe_vintage, available_at, scan_asof, prior_close, pm_last, gap_pct, pm_shares, pm_dollars, pm_baseline, pm_rvol, adv20, atr14, coarse and fine flags, passes_all, source, config_hash, coverage_reason |
| `bars(sid, start_utc, interval, source)` | end_utc, available_at, open, high, low, close, volume, price_basis, actual_or_synthetic, completeness |
| `tape(sid, event_utc, sequence, source)` | received_utc if measured, type, trade_price/size or bid/ask and side timestamps, condition, correction and quality flags |
| `event(event_id)` | session_date, sid, scan_id, request_id, request_kind, reference_trade_utc, feed_watermark, excursion_start_utc, side_count, total_count, decision_utc, direction, ORH, ORL, E, R, cutoff_utc, last_closed_minute_end, last_quote_utc, max_input_available_at, schema_id, feature vector, feed_id, timing_policy |
| `outcome(event_id, label_version)` | target_price, stop_price, class_id nullable, first_hit_utc and sequence nullable, last_pre_cutoff_price, signed_mark_R for unresolved, resolution, ambiguity_reason, coverage_end, label_available_at |
| `coverage(session_date, sid, scan_id, stage)` | status, reason and counts, including no eligible query, stale input, unavailable label, and unscored event |
| `prediction(event_id, model_id)` | request_utc, emitted_utc, status, reason, raw_logits, calibrated_probs, calibration_id, feature_hash, feed_age_ms, compute_ms |

Use a stable security identifier across symbol changes. Map live tickers using the mapping available that day. The event ID hashes contract version, session, SID, scan ID and request ID. Enforce one board version per session and SID. Preserve distinct requests and overlapping labels. Distinguish actual arrival from simulated availability in history. Use a frozen latency assumption tested against live arrival logs, and repeat with delayed inputs. No hindsight correction of features from revised bars or late prints.

### 2. Reconstruct the population

- Historical reference scan at **08:50:00 ET** using complete bars. Live board is the earliest valid scheduled pre-open scan, retaining actual timestamp and `passes_all`. Track scan-time differences, compare fixed and actual scan versions on overlapping sessions, and restrict deployment to validated scan times. Discard reconstructed post-open boards. Do not use the display limit, grades, share count, account size or whether Kyle entered.
- Use point-in-time membership and cap ≥ $10B. Match [universe semantics](../src/orb_scanner/universe.py), including NYSE/NASDAQ/ARCA and the seven-calendar-day cache policy. Anchor the simulated refresh on the first warmup session and refresh on the first session at least seven days later, repeating thereafter. Freeze the anchor in the manifest. Recheck that the SID is tradable each day. Respect actual publication times of fundamentals. The [sibling study](../../orbRVOL/docs/data_sourcing.md) observed next-calendar-day universe stamps. Verify each source before deriving the represented session. Preserve availability time, never backdate eligibility or shift ordinary price bars.
- Align daily bars, PM and intraday trades on that day's tradable price basis. Request raw prices. Reconcile any split adjustments in the scanner's daily/history feed. Convert prior prices and volumes to consistent share units using only actions effective as of the decision. Quarantine unreconciled windows. No future split factors. Use [exchange sessions](../src/orb_scanner/mcal.py), including DST, early closes and holidays.
- Match [pipeline](../src/orb_scanner/pipeline.py) and [ATR implementation](../src/orb_scanner/metrics/volatility.py). Request 25 prior full sessions. Over the available ordered full-session rows, require at least 15, first TR = high − low, then TR = max(high − low, |high − previous full close|, |low − previous full close|). Start at first TR and recurse A ← (13A + TR)/14. ADV = mean volume over the last up to 20 full sessions. Gap reference is the immediately preceding session close even after an early close. Use the authoritative pre-open scan ATR live and cross-check the replayed value.
- [Effective PM coverage](../README.md) starts at 07:00 ET despite configured 04:00. Use [07:00, scan_asof) for both numerator and history. PM last = latest positive-volume minute close. PM shares = sum of volume. PM dollars = sum of close × volume. Gap = 100 × (PM last / previous close − 1). Replicate [PM RVOL](../src/orb_scanner/metrics/rvol.py) using 20 previous sessions including early closes, confirmed quiet mornings as zeros, cumulative volume medians on 15-minute boundaries, linear interpolation of the medians to scan time, denominator ≥1,000 shares.
- Mirror [coarse and fine screens](../src/orb_scanner/screen.py) with [default thresholds](../config/default.yaml). For historical coarse quotes use PM last, prior close and PM shares per replay. Require price ≥$5, absolute coarse gap 1–30.5% inclusive, and last × shares ≥$250k. Live coarse quotes can differ. Fine gates are absolute gap 1.5–30% inclusive, PM RVOL ≥2, PM shares ≥100k **or** PM dollars ≥$10M, ADV ≥500k and ATR ≥$0.50. Missing enabled gate inputs fail. Record attrition per step. Do not pool all stage-2 survivors into the primary study.
- Confirm feed coverage before interpreting missing records as zero trading. No fill-forward prices for touches, quotes or OR extremes. Verify bar start/end labels using a known session on each adapter. A bar labelled 09:35 by its end represents [09:34,09:35). A scanner bar stamped 09:35 by its start represents [09:35,09:36).

### 3. Observation and features

Require five distinct, complete, positive-volume one-minute bars in [09:30,09:35), with H = maximum high strictly above L = minimum low. Freeze eligible trade conditions, auction treatment and sequencing per feed. Replay in arrival order with a validated policy for stale updates. Start in the inside state at 09:35. Classify each eligible price as above (≥H), below (≤L), or strictly inside. Transition into either outside state increments the total excursion count and that side's count. Repeated outside prints on the same side do not increment it. One inside print rearms the side. A direct jump to the opposite side starts a new excursion. Count even unqueried excursions. Test sensitivity to one-tick flicker.

Use the local keydown instant t on a synchronized clock. Freeze the latest eligible trade E received by t with market timestamp ≤t, age ≤1 second. Require complete state, valid board and an outside price. Never wait for a later print. Deduplicate retries by request ID. Track both market and receive times. Use only prices stamped strictly after t for outcomes, flag unresolved equal-time ordering in coarse data and require finer resolution if it could change the class. An outage, stale price or inside state returns a reason for this request only.

Let b = floor(t to minute), m the minute ending at b, C the last completed close. Use only data available at the decision with market timestamps ≤t. Completed-minute features end at b, even at 09:35:00. If those bars have not arrived, abstain. Quote uses the most recent valid two-sided state strictly before t on each side, positive bid < ask, both sides ≤2 seconds old for the proposed spread test. Never use the breakout QuoteBar's eventual close.

Define V(j) as actual volume in exchange minute j, B(j) as the mean for that exact clock minute over **15 previous trading sessions**, and r(j) = V(j)/B(j). Use actual clock alignment, including the opening auction consistently. This targets the concept in [RVOL_TOD](../thinkorswimStudies/RVOL_TOD.ts) while avoiding its positional approximation for missing minutes. Require complete historical coverage and positive denominators. Verified quiet minutes contribute zero. For current-session price windows require real complete bars. Use natural logs. No implicit imputation or future-derived fallback.

| ID | Ordered input | Definition |
|---|---|---|
| B1 | `seconds_left` | (10:30 − t) in seconds, 0 < value ≤3300 |
| B2 | `side` | d = +1 or −1 |
| B3 | `or_atr` | (H − L) / A |
| B4 | `vwap_distance` | d × (E − W) / A. W is Σ[(high + low + close)/3 × volume] / Σvolume on completed RTH minutes from 09:30 to b, a bar approximation to VWAP |
| B5 | `or_rvol` | log1p(total OR volume / mean total OR volume over those 15 sessions) |
| B6 | `minute_rvol` | log1p(r(m)) |
| B7 | `rvol_change` | log1p(r(m)) − log1p(mean(r(m−3), r(m−2), r(m−1))) |
| F1 | `spread_r` | (ask − bid) / R |
| P1 | `range3_r` | (max high − min low) / R over m−2 through m |
| P2 | `move3_r` | d × (C − open of m−2) / R |
| V1 | `live_rvol60` | log1p(volume in [t−60s,t) / mean volume in identical clock interval over 15 previous sessions). Exclude all events stamped t. Requires equivalent subminute history and stream |
| G1 | `pm_rvol` | log1p(scan PM RVOL) |
| G2 | `gap_aligned` | d × gap_pct |
| G3 | `or_body` | d × (OR close − OR open) / (H − L) |
| G5 | `log_price` | ln(E in USD) |
| G6 | `log_cap` | ln(cap in USD available at scan) |
| M1 | `market_move` | d × (SPY last completed close / SPY 09:30 open − 1), same cutoff b |
| Q1 | `side_count` | Number of excursions on this side through t, including the current one |
| Q2 | `prior_opposite` | 1 if total_count > side_count, else 0 |
| Q3 | `excursion_age_s` | Seconds from current excursion start (receipt time) to t |
| Q4 | `extension_r` | d × (E − current edge) / R |

B+Q is the proposed hotkey vector. Compare B alone to measure the value of breakout history. Other letters are separate experiments. Keep PM dollars, raw spread bps, minute baselines, quote age and cumulative RTH RVOL (volume from 09:30 to b / 15-session mean for the same interval) for diagnostics. Respond unavailable if a required input is invalid. A reduced vector needs a separately validated artifact. Compare richer and simpler vectors on the same eligible events and disclose lost coverage.

### 4. Outcomes and fixtures

Scan **strictly after** decision time t through trades with timestamp <10:30. Use ordered trades within the entry minute. In later complete bars a single touched barrier suffices for class, with interval precision recorded. Refine dual touches, opening gaps and tied timestamps using ordered finer data. Skip a label if direction or first barrier remains indeterminate. A data outage before resolution is missing, never unresolved. For a verified halt, keep the clock running, process any reopening jump before cutoff and flag stale marks. After an observed first hit, later missing prices cannot change that class. Log unresolved marks as d × (last eligible price before cutoff − E) / R, with age. The reference may be the last print.

Compare with [live_replay.py](../scripts/live_replay.py) separately. It skips the trigger bar, resolves ties adversely, uses a midpoint rule for dual entries and admits start stamps through 10:30 inclusive. Report differences from those conventions separately from slippage. The primary label has an exclusive deadline, includes post-decision entry-minute trades and never guesses sequence. Do not change either existing preregistration.

| Required fixture | Expected result |
|---|---|
| A = $4, H = $101, L = $100, keypress with latest trade $101.10 at 09:35:12 | Long, R = $0.60, target $102, stop $100.50, 3,288 seconds left. Latest completed RVOL is 09:34 versus 09:31–33 |
| Same inputs, keypress with latest trade $99.90 instead | Short, target $99, stop $100.50. A subsequent $100.70 print means stop even if the actual loss would exceed 1R |
| Stop level traded inside the OR before entry, then entry, then target, then stop in the same minute | Target. Swapping the two post-entry barrier touches must reverse the class |
| Press 10:29:59, next touch exactly 10:30:00, complete feed | Unresolved. A press exactly at 10:30 yields no event |
| Both edges or both barriers touched, no recoverable order affecting features or label | Unknown direction or label. Count and stress-test separately |
| Append or rewrite all prices and volume after t | Event features, including VWAP and RVOL, are identical. Only outcomes may change |
| Different account balances, identical tape | Byte-identical model vector, R and labels |
| H = $101. Trades $101.10, $100.90, $101.02, $101.18, then press twice with distinct IDs | Two long requests, each side count 2 and E = $101.18 if still fresh. Replaying one request ID adds no row |
| Press on $100.90 in that sequence with L = $100 | Inside range. No triple. Next outside press remains eligible |

## Validation, calibration and release plan 0.2

All thresholds below are **proposed design choices** for review before fitting. The target population is the set of eligible hotkey decisions on scanner candidates. No entry threshold, trading rule or profitability claim follows from this plan.

### 1. Hold back whole sessions

Use US exchange sessions, with all symbols and directions from each date together. Sort by availability. Exclude any training row whose label was unavailable at the next partition boundary. Purge overlapping label windows and leave one unused trading session immediately before each later block. All barriers expire intraday, so this buffer is a conservative choice. It cannot repair a noncausal feature. Earlier market observations, including those during a buffer, may supply causal lookbacks. No fitted transform, class prior, calibration parameter or selection statistic crosses forward from an evaluation block into the model being evaluated there.

| Period | Role |
|---|---|
| Before 2016 | Warmup only. Acquire enough full and early-close sessions for all required windows |
| 2016–2022 | Development. Annual expanding walk-forward evaluation for Y = 2019, 2020, 2021, 2022 |
| 2023 | Dedicated historical calibration year after development choices are frozen |
| 2024–2025 | Reserved chronological comparison on the new specification, sealed until review. Verify whether any relevant results were previously used |
| 2026 through design freeze | Already informed design through scanner and sibling work. Use for engineering and descriptive transfer checks only |
| First full sessions after artifact freeze | Prospective shadow evaluation, no displayed recommendations or orders |

For each development year Y, fit from 2016 through June of Y−2, choose iterations and tuning on July–December of Y−2, calibrate on Y−1 and evaluate on Y. Trim the **end of the preceding block** for each buffer. For example, the 2022 run tunes in H2 2020, fits final T in 2021 and scores 2022. Store exact session lists, row counts, class support, data versions and hashes. Retrain the chosen base once on fit + tuning history through the pre-calibration buffer using the fixed iteration count. Keep that base fixed during calibration and evaluation. Require all three classes in fit and calibration. If unsupported, report insufficient data.

For the reserved comparison use Y = 2024 with the same procedure. Lock the selected features, hyperparameters, tree count and calibration method before opening 2023. Fit the chosen calibration on 2023 and hold the resulting model and T fixed through December 2025. Produce both years together, with annual breakdown. No selecting variants from that readout. The sibling strategy already studied some overlapping periods. Call this a historical test of a new pipeline, with **prospective** evidence required for deployment. If the proposed test was already used for these model choices, mark it exploratory. Never relabel reused evidence as untouched.

### 2. Fixed comparisons

Historical sessions lack actual keypresses. Generate candidate queries at every whole second during the decision window with the same as-of and availability checks as live. Include first and subsequent excursions, both directions and later moments within an excursion. Use no future information to choose times. Retain overlapping hypothetical brackets even if an earlier simulated trade would have closed. Never infer actual acceptance from outcomes.

Primary historical estimand is a uniformly sampled eligible second, one equal-weight observation per second. Long excursions therefore contribute more. Compare equal total weight per ticker-day, equal weight per excursion, and fixed delays of 0, 2, 5 and 10 seconds from each crossing when still in that excursion. Evaluate subsecond keypresses separately. Keep each ticker-day entirely within a session partition. Report unique sessions, ticker-days, excursions and requests. Effective evidence is much smaller than row count.

The actual pressing policy is unknown. During shadow testing capture every real press before showing any scores, including declined trades and unavailable requests. Score actual presses separately and never substitute synthetic rows for them. Check reliability by first versus later same-side break, prior opposite break, elapsed time and extension. Compare the first press per excursion with all presses. A well calibrated grid does not establish calibration on Kyle's choices. If later breaks lack support, keep those forecasts in shadow. Any refit using presses requires a new forward window.

No balancing, oversampling, arbitrary class weights or profit-weighted loss. Report session-equal sensitivity. Fit all preprocessing solely on the applicable training block.

1. Class priors with one pseudocount per class. Include a time-and-side prior with the same smoothing, using fixed ET intervals [09:35,09:36), [09:36,09:40), [09:40,10:00), [10:00,10:15), [10:15,10:30) and back off to global priors for empty cells.
2. L2 multinomial logistic regression with standardized inputs, C in {0.1, 1, 10}, selected by tuning NLL. Include a full-feature logistic comparator and a time/side-only comparator.
3. CPU CatBoost `MultiClass`, explicitly ordered classes [0,1,2], seed 42, depth {4,6}, learning rate 0.05, L2 leaf regularization {3,10}, no class weights. Check 25, 50, …, 1,000 trees and choose lowest tuning NLL, ties to fewer trees then shallower trees then larger penalty. Record library version, resolved defaults and execution settings. No random row split.
4. For this section define Core = B+Q. Compare Core to B, Core without B7, Core without B1, Core+F, Core+P, Core+V, Core+G, Core+M and Core+F+P using feature IDs. Run V only with a validated matched feed. Measure paired changes on common events. Report excluded fractions and simpler-model performance on excluded rows. A gain on a restricted subset cannot stand in for full-board performance.

Choose features using raw CatBoost first, then choose whether to scale the selected vector. Choose the simplest variant within one session-block standard error of the best pooled development NLL on common support. Require that additions improve over Core in at least three of four development years and preserve ≥95% of Core coverage. Prefer fewer inputs, then the listed order. If intersections are too sparse to compare, retain Core and report the failed comparison. Explicit removal tests are diagnostics. Development results are selection evidence, never the final performance estimate.

### 3. Independent calibration

For the frozen base compute raw scores z on the calibration block. Fit one scalar log T by minimizing mean negative log likelihood of softmax(z / exp(log T)). Use stable log-sum-exp, search log T in [−4,4], report convergence, boundary hits and T = 1 baseline. A boundary hit triggers review. Store T with its exact base version. Never refit the tree model after estimating T. Temperature adjusts confidence without changing the class order. It guarantees neither confidence nor classwise calibration. See [Guo et al.](https://proceedings.mlr.press/v70/guo17a.html) and [Kull et al.](https://arxiv.org/abs/1910.12656).

- Compare raw and temperature-scaled predictions from **identical trees**. Use scaling only if it improves pooled development NLL, improves at least three annual folds and adds no more than 0.01 absolute ECE for any class on pooled development predictions. Otherwise use T = 1. Report the comparison even when T = 1 wins.
- Secondary [refinement stopping](https://arxiv.org/abs/2501.19195) experiment on the selected vector only. For each tree checkpoint fit a disposable temperature on July–September of the tuning half-year, compare scaled NLL on October–December after a one-session gap, and compare raw stopping on the same later subset. Discard those temperatures. Fit the deployment temperature only on the separate calibration year.
- Secondary ODIR Dirichlet comparator on the selected vector only. Use softmax(W log p + a), p = raw softmax clipped below at 1e−15, penalizing off-diagonal W and intercepts. Select a common mean-square penalty coefficient from {0.01, 0.1, 1} on a chronological H1 fit / H2 score split of the calibration year with the same buffer. Refit on the calibration block. Report only as a challenger. Neither secondary experiment can replace the primary model without a new review.

### 4. What to report

- Primary per-event mean −log p(true class) in nats. Secondary mean sum of squared deviations from the one-hot outcome across all three classes, without division by three. Compare identical event IDs. Show absolute metrics, paired differences and 95% percentile intervals using 2,000 paired five-session moving-block bootstrap replicates, seed 42, keeping all names per day and blocks inside evaluation years.
- For each class plot observed frequency versus mean prediction in ten fixed equal-width bins on [0,1], rightmost endpoint included. Show counts, session counts, block intervals, signed average prediction error and count-weighted absolute bin error (ECE). Flag cells below 100 events or 20 sessions as sparse. Inspect early versus late, long versus short, spread/R, OR/ATR, RVOL change, calendar year, event ambiguity and live versus historical feed coverage. Use fit-derived quartiles for continuous slices.
- Decompose performance into expiry versus resolution and target versus stop on resolved outcomes with q = p_target / (p_target + p_stop). Report binary log loss and reliability for both. Compare q to the analogous time-and-side forecast. A gain driven only by expiry is useful horizon information, with no evidence of better target/stop discrimination.
- Report data loss by stage, including missing quotes, uncertain order, unsupported instruments, halts and stale inputs. Stress-test assigning ambiguous exits to stop then target, and repeat with the scanner's break-bar exclusion. Report how many dual entries lack a known direction. Do not transform missing paths into timeouts. If conclusions depend on tie rules or unexplained coverage differences, block release.
- Show historical realized signed R by predicted probability bins, separately from an execution sensitivity replay. Use the [frozen 10/3 bps case](../PREREG_2026-12-16_exits.md), zero cost and 15/3 bps sensitivity. Re-anchor the execution bracket on the simulated fill, respect gaps and show unresolved marks. Do not subtract a second spread charge from fills already modeled with costs. No predicted expected R from three probabilities alone. A later model for conditional unresolved return and validated fill assumptions would be required for that display.

### 5. Decision gates

1. **Before scaling up**, verify exact event keys, class mapping and numeric feature parity (absolute or relative error ≤1e−9 on identical input), no future dependence under adversarial edits, coverage accounting and the timestamp examples. Compare actual vendor differences separately. Require complete accounting of disagreement causes and review the failure rates, especially for early crossings. Benchmark timing and memory as in serving.
2. **Before historical test**, archive the selected contract, data manifest, split code, comparison list, calibration decision, scoring script and release thresholds. Independent reviewer signs off. Test once. Candidate must beat each of global priors, time-and-side priors and full logistic regression in NLL with the upper paired 95% interval for candidate minus baseline below zero. Require no classwise ECE deterioration above 0.01 absolute versus raw on matched rows. Report annual stability and Brier regardless. If the comparison fails, retain research status.
3. **Before live display**, fit a versioned shadow candidate with the frozen procedure using the latest eligible history, reserving the last 12 complete months for calibration. Lock it for 60 consecutive trading sessions. Log all real presses, including skipped trades. Compute the following gates on real presses alone. Review only after the window, require ≥95% scored coverage of eligible actual keypresses in the supported universe, measured timing targets, all three classes represented, paired NLL improvement over the time-and-side prior, and absolute mean prediction error ≤0.05 per class. Report uncertainty, and keep shadow status if sample support or feed alignment is inconclusive. These are proposed engineering and statistical gates, not guarantees of trading value.
4. **Maintenance** starts after acceptance. Review monthly, evaluate a challenger quarterly with a fresh trailing year for T and strictly preceding training data. Never recalibrate on labels already used by the same base fit. Require versioned replay, independent review and a forward shadow comparison before replacement. Never auto-promote a drift-triggered refresh. A material change to the board, clock, stop, target, feed or calibration policy reopens design review.
