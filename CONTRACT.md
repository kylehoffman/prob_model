# Observation and label contract · v0.3

**Offline pilot implemented.** The existing [Task 2 engine](task2/core.py) is the strict comparison arm. It invalidates the rest of a path on an ambiguous cross-zone tie. The [current-state comparison](task2/DIRECTOR_2B.md) passed offline checks. No live equivalence is claimed.

## Decision record

Use exchange sessions in America/New_York, preserving source precision, UTC timestamps, receipt order and monotonic time. Take every valid passes_all name on the earliest genuine Schwab board before 09:20 ET, ignoring rank, trades taken and account size. Record scan timestamp, source version and ATR. Keep unavailable names and reasons in denominators. A symbol maps to a dated security identity, with ambiguous mappings excluded.

Lock H and L from five distinct positive-volume completed minutes in [09:30,09:35) received by t. Require H > L. Freeze symbol, request ID, time t and the feed watermark at keydown in [09:35,10:30). Retries with the same ID are idempotent. Evaluate received events first on an exact clock tie. Never wait for the next trade or revise a feature using a later correction. Reject unknown symbol focus, stale or ambiguous current trade, missing range, unresolved feed disruption or invalid required inputs.

E is the most recent eligible trade actually observed by t, at most one second old under the pilot assumption. Require source time ≤t. Bid/ask changes alone never refresh E. At E ≥ H use long, at E ≤ L use short, otherwise inside and no forecast. Repeated and later requests are eligible regardless of whether an earlier query occurred. No inferred fills. Record genuine requests separately from one-second synthetic observations.

## Separate validity by dependency

| Condition | Current observation | Crossing history |
|---|---|---|
| Tied trades with uncertain final price or side | Suppress while uncertain. A later unambiguous fresh trade can restore E if the feed, bars and OR are valid. | If any ordering changes counts, prior side or age, mark affected history unknown. Never sort by price. |
| Inside print, then fresh outside trade | Evaluate at the new E. | One strictly inside print rearms. Direct side flip starts an opposite excursion. Repeated same-side outside trades do not increment. |
| Gap, reset, out-of-order failure, disconnect or restart | Fail closed pending independently verified reconstruction of every required input. A new last price alone is insufficient. | Unknown until complete, permitted replay proves the path. |
| Missing minute, baseline or stale quote | Suppress only models requiring the missing input. Never substitute zero or silently switch models. | Preserve any independently valid diagnostic. |

For the next test, keep strict and current-state outputs side by side. The current-state arm has no fields derived from the invalid path. Distinguish "outside" from "all required inputs present". Never repair past requests. Do not permit recovery from a true stream gap under the rule for a historical timestamp tie.

## Candidate feature groups

Let A = scan ATR14 and R = 0.15A. Let m be the minute ending at floor(t to minute). Completed-minute inputs must have arrived. Require same price basis and explicit trade conditions on both feeds. Feature order is provisional.

| Group | Computation and use |
|---|---|
| Clock and geometry | Seconds remaining to 10:30, d, (H−L)/A, and d × (E−touched edge)/R. Compare the same extension on native and identical boundaries. Extension is independent of the previous path. |
| Completed bars | d × (E−W)/A, where W is cumulative RTH typical-price VWAP through m. Test three-minute range/R and d × (last close−first open)/R as controls. Use the scanner's typical-price convention. |
| Participation | For each feed separately, r(j) = actual minute volume / mean volume of the identical clock minute over the preceding 15 trading sessions. Use log1p(r(m)) and log1p(r(m)) − log1p(mean(r(m−3), r(m−2), r(m−1))). OR feature = log1p(today's five-minute total / mean prior 15 OR totals). No thin or unknown denominators, bar-count offsets or current unfinished minute. Preserve the distinct premarket screen. |
| Friction | (ask−bid)/R only with valid positive uncrossed quotes, both source times strictly before the press and ages ≤2 s. Missingness must be measured. |
| Path diagnostics | Same-side excursion count, prior opposite break and time since current excursion began. Exclude from the initial model. Reconsider only with independently verified order, observability and incremental value. |
| Removed | Trailing 60-second volume, reconstructed tick counts from last size and global volume corrections. |

No actual-press model has been trained. For diagnostics store only permitted aggregates. Any later authorized dataset must link request, observation policy, feature version, availability and outcome by unique event ID. A date and symbol alone cannot identify repeated requests.

## Future outcomes

For each eligible request freeze E, side and R. Scan eligible trades strictly after t and before 10:30. First d × (price−E)/R ≥1.5 gives target, first ≤−1 gives stop, otherwise unresolved only on complete observation to cutoff. Use decimal or equivalent exact threshold comparisons. A gap through a level counts as a touch. A recross does not cancel this hypothetical bracket. A stop touched before the press does not count. No new trade at exactly 10:30. Never infer an execution price or zero return for unresolved cases.

Use the independently specified price path for labels even when predictors use sampled observations. Ambiguity in earlier excursion order alone does not invalidate a known fresh E. Missing future observations before resolution or conflicting barrier order produce an unknown label. Report excluded counts and both admissible order scenarios. No label from the trigger minute's full OHLC without causal sequencing. Test a second press after an uncertain crossing, known disconnection, duplicate IDs, stale prints, changing accounts, long/short symmetry, cutoff and future-suffix invariance.
